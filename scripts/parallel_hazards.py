#!/usr/bin/env python3
"""What parallel branches break that git merges cleanly (#108).

Three checks, each comparing the branch with its base:

    migrations     a migration number reused, undercut, or claimed twice
    submodules     a submodule pointer that does not move forward
    never-commit   a file under a path listed in `never_commit_paths`

    python3 parallel_hazards.py [--base REF] [--check NAME]...

The checker never passes on what it could not establish: an unreadable base, a
missing merge base or a submodule history it cannot complete is NO VERDICT, an
exit apart from a violation.

Exit status: 0 every check OK, 1 at least one FAIL, 3 no FAIL but at least one
NO VERDICT, 2 usage or config.
"""
from __future__ import annotations

import argparse
import os
import posixpath
import re
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lane_config  # noqa: E402

CHECKS = ("migrations", "submodules", "never-commit")
FETCH_TIMEOUT = 120


class Result(NamedTuple):
    status: str  # "OK" | "FAIL" | "NO VERDICT"
    problems: list[str]


class NoVerdict(Exception):
    """Something a check needed could not be established; the message says what."""


def _git(cwd: Path, *args: str, ok: tuple[int, ...] = (0,)) -> subprocess.CompletedProcess:
    """Run git in `cwd`; an exit status outside `ok` is a NoVerdict naming the command."""
    r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True)
    if r.returncode not in ok:
        err = r.stderr.decode("utf-8", "replace").strip()
        raise NoVerdict(f"git {' '.join(args)} failed (exit {r.returncode}): {err}")
    return r


def _out(cwd: Path, *args: str) -> str:
    return _git(cwd, *args).stdout.decode("utf-8", "replace").strip()


def _paths(cwd: Path, *args: str) -> list[str]:
    """A `-z` path list, every name verbatim."""
    return [os.fsdecode(p) for p in _git(cwd, *args).stdout.split(b"\0") if p]


def _result(fails: list[str], unknown: list[str]) -> Result:
    status = "FAIL" if fails else "NO VERDICT" if unknown else "OK"
    return Result(status, fails + unknown)


def _number(name: str, rx: re.Pattern) -> str | None:
    """The migration number in a file name, or None when it is not a migration."""
    m = rx.match(name)
    return m.group(0) if m and m.group(0) else None


def _key(n: str) -> tuple:
    """Equal keys claim one number: equal text, or all digits and equal as integers."""
    return ("int", int(n)) if n.isascii() and n.isdigit() else ("text", n)


def _highest(numbers) -> str | None:
    """The highest all-digit number; order exists only between those."""
    digits = [n for n in numbers if _key(n)[0] == "int"]
    return max(digits, key=int) if digits else None


def _home_numbers(root: Path, tree: str, home: str, rx: re.Pattern) -> dict[str, str]:
    """{path: number} for the migrations directly in `home` at `tree`."""
    found = {}
    for path in _paths(root, "ls-tree", "--name-only", "-z", tree, f"{home}/"):
        n = _number(posixpath.basename(path), rx)
        if n is not None:
            found[path] = n
    return found


def high_water(root: Path, home: str, path: str, mb: str, pattern: str):
    """(highest all-digit number in `home` when `path` was added, or None; the add-commit).

    Raises NoVerdict when the commit before the add-commit is not in this clone.
    """
    rx = re.compile(pattern)
    sha = _out(root, "log", "--no-renames", "--diff-filter=A", "--format=%H", "-1",
               f"{mb}..HEAD", "--", path)
    if not sha:
        # The file arrived in a merge commit's own changes.
        return _highest(_home_numbers(root, mb, home, rx).values()), mb
    header = _out(root, "cat-file", "commit", sha).split("\n\n", 1)[0]
    parents = [line[len("parent "):] for line in header.splitlines() if line.startswith("parent ")]
    if not parents:
        return None, sha  # a true first commit: nothing existed
    try:
        numbers = _home_numbers(root, parents[0], home, rx)
    except NoVerdict:
        raise NoVerdict(
            f"{path}: the commit before {sha[:8]} is not in this clone (a shallow clone), "
            f"so the number cannot be checked. Run where the history is complete.") from None
    return _highest(numbers.values()), sha


def check_migrations(root: Path, base: str, mb: str, homes: list[str], pattern: str) -> Result:
    rx = re.compile(pattern)
    fails, unknown = [], []
    try:
        added = _paths(root, "diff", "--name-only", "--no-renames", "-z",
                       "--diff-filter=A", mb, "HEAD")
    except NoVerdict as exc:
        return Result("NO VERDICT", [str(exc)])
    for home in homes:
        try:
            taken = _home_numbers(root, base, home, rx)
        except NoVerdict as exc:
            unknown.append(str(exc))
            continue
        top = _highest(taken.values())
        by_key = {}
        for path, n in taken.items():
            by_key.setdefault(_key(n), path)

        def above(n: str) -> str:
            return f" Give it a number above {top}." if top and _key(n)[0] == "int" else ""

        mine = {p: _number(posixpath.basename(p), rx) for p in added
                if posixpath.dirname(p) == home and p not in taken}
        mine = {p: n for p, n in mine.items() if n is not None}

        left = {}
        for path, n in mine.items():  # rule 1: reuse
            if _key(n) in by_key:
                fails.append(f"{path} reuses migration number {n}, already taken on {base} "
                             f"by {by_key[_key(n)]}.{above(n)}")
            else:
                left[path] = n

        groups = {}
        for path, n in left.items():  # rule 3: same change
            groups.setdefault(_key(n), []).append(path)
        for paths in groups.values():
            if len(paths) > 1:
                fails.append(f"{', '.join(paths)} all claim {left[paths[0]]} in this change.")

        for paths in groups.values():  # rule 2: undercut
            if len(paths) > 1:
                continue
            path = paths[0]
            n = left[path]
            if _key(n)[0] != "int":
                continue
            try:
                high, sha = high_water(root, home, path, mb, pattern)
            except NoVerdict as exc:
                unknown.append(str(exc))
                continue
            if high is not None and int(n) <= int(high):
                fails.append(f"{path} claims {n}, at or below {high}, which was already in "
                             f"{home} when {sha[:8]} added it.{above(n)}")
    return _result(fails, unknown)


def default_fetch(subdir: Path, args: list[str], timeout: int) -> None:
    """`git <args>` in a submodule, unable to wait on a prompt; its exit status is ignored."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    env.setdefault("GIT_SSH_COMMAND", "ssh -oBatchMode=yes")
    subprocess.run(["git", *args], cwd=str(subdir), env=env,
                   capture_output=True, timeout=timeout)


def submodule_paths(root: Path) -> list[str] | None:
    """The paths in HEAD's `.gitmodules`, or None when it has none."""
    if _git(root, "cat-file", "-e", "HEAD:.gitmodules", ok=(0, 1, 128)).returncode:
        return None
    r = _git(root, "config", "--blob", "HEAD:.gitmodules", "-z",
             "--get-regexp", r"^submodule\..*\.path$", ok=(0, 1))
    return [os.fsdecode(e.split(b"\n", 1)[1]) for e in r.stdout.split(b"\0") if b"\n" in e]


def _pointer(root: Path, commit: str, path: str) -> str | None:
    """The submodule commit `path` points at in `commit`, or None when it is no submodule."""
    for entry in _git(root, "ls-tree", "-z", commit, "--", path).stdout.split(b"\0"):
        info, _, name = entry.partition(b"\t")
        mode, _, rest = info.partition(b" ")
        if mode == b"160000" and os.fsdecode(name) == path:
            return rest.split(b" ")[-1].decode()
    return None


def _present(sub: Path, sha: str) -> bool:
    return _git(sub, "cat-file", "-e", f"{sha}^{{commit}}", ok=(0, 1, 128)).returncode == 0


def _shallow(sub: Path) -> bool:
    return _out(sub, "rev-parse", "--is-shallow-repository") == "true"


def _submodule(root: Path, mb: str, path: str, fetch) -> tuple[str, str] | None:
    """(status, sentence) for one submodule, or None when its pointer is fine."""
    old, new = _pointer(root, mb, path), _pointer(root, "HEAD", path)
    if not old or not new or old == new:
        return None
    move = f"{old[:8]} -> {new[:8]}"
    sub = root / path
    if not (sub / ".git").exists():
        return ("NO VERDICT", f"{path}: the pointer moved {move} but the submodule is not "
                f"checked out, so the move cannot be verified. Run git submodule update "
                f"--init {path}.")
    for sha in (old, new):
        if _present(sub, sha) and not _shallow(sub):
            continue
        args = (["fetch", "--quiet", "--unshallow", "origin"] if _shallow(sub)
                else ["fetch", "--quiet", "origin", sha])
        try:
            fetch(sub, args, FETCH_TIMEOUT)
        except subprocess.TimeoutExpired:
            return ("NO VERDICT", f"{path}: cannot verify {move}: fetching {sha[:8]} timed "
                    f"out. This is the network, not this branch. Do not bump the submodule "
                    f"again; run the check again.")
        if not _present(sub, sha):
            return ("NO VERDICT", f"{path}: cannot verify {move}: {sha[:8]} is not in this "
                    f"checkout and fetching it did not help. This is the environment, not "
                    f"this branch. Do not bump the submodule again; run where the "
                    f"submodule's history is complete.")
    code = _git(sub, "merge-base", "--is-ancestor", old, new, ok=(0, 1)).returncode
    if code == 0:
        return None
    if _shallow(sub):
        # With the history between them missing, a true ancestor also exits 1.
        return ("NO VERDICT", f"{path}: cannot verify {move}: the submodule's clone is "
                f"shallow, so its history between them is missing and \"not an ancestor\" "
                f"cannot be trusted. Do not bump the submodule again; run where the "
                f"submodule's history is complete.")
    return ("FAIL", f"{path}: the pointer moved {move}, which is not a fast-forward. "
            f"Another branch has most likely advanced this submodule, and merging this "
            f"would revert it. Update the submodule so it contains {old[:8]}, then bump again.")


def check_submodules(root: Path, base: str, mb: str, fetch=default_fetch) -> Result:
    try:
        paths = submodule_paths(root)
    except NoVerdict as exc:
        return Result("NO VERDICT", [str(exc)])
    fails, unknown = [], []
    for path in paths or []:
        try:
            found = _submodule(root, mb, path, fetch)
        except NoVerdict as exc:
            found = ("NO VERDICT", f"{path}: {exc}")
        if found:
            (fails if found[0] == "FAIL" else unknown).append(found[1])
    return _result(fails, unknown)


def check_never_commit(root: Path, base: str, mb: str, paths: list[str]) -> Result:
    if not paths:
        return Result("OK", [])
    try:
        # Deletions are left out, so the change that removes such files passes.
        changed = _paths(root, "diff", "--name-only", "--no-renames", "-z",
                         "--diff-filter=ACMT", mb, "HEAD")
    except NoVerdict as exc:
        return Result("NO VERDICT", [str(exc)])
    fails = []
    for path in paths:
        hits = [f for f in changed if f == path or f.startswith(path + "/")]
        if hits:
            more = f" (+{len(hits) - 5} more)" if len(hits) > 5 else ""
            fails.append(f"{len(hits)} file(s) under {path} are in this change: "
                         f"{', '.join(hits[:5])}{more}. {path} is listed in "
                         f"never_commit_paths. Take them out: git rm -r --cached {path}, "
                         f"then commit.")
    return _result(fails, [])


def _listed(items: list[str]) -> str:
    return ", ".join(items) if items else "none configured"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", help="the ref to compare with (default origin/<default_branch>)")
    parser.add_argument("--check", action="append", choices=CHECKS,
                        help="a check to run; repeatable (default: all three)")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(line_buffering=True)  # keep stdout and stderr lines in order when piped
    checks = list(dict.fromkeys(args.check or CHECKS))

    try:
        root = lane_config.worktree_root()
        try:
            cfg = lane_config.load_config(root)
        except lane_config.ConfigNotFound:
            cfg = None
        homes, pattern = lane_config.migration_settings("parallel hazards")
    except RuntimeError as exc:
        print(exc, file=sys.stderr)
        return 2

    never = (cfg or {}).get("never_commit_paths")
    if never is None:
        never = []
    if not isinstance(never, list) or not all(isinstance(p, str) for p in never):
        print(f"parallel hazards: never_commit_paths in {lane_config.config_path(root)} "
              f"must be a list of paths, not {never!r}", file=sys.stderr)
        return 2
    for entry in never:
        # An absolute entry, or one with a `.`, `..` or empty segment, matches no
        # repo-relative path, so it would enforce nothing. An empty entry splits to [""].
        if entry.startswith("/") or any(
                seg in ("", ".", "..") for seg in lane_config.normalize_path(entry).split("/")):
            print(f"parallel hazards: never_commit_paths in {lane_config.config_path(root)}"
                  f": {entry!r} is not a path relative to the project root", file=sys.stderr)
            return 2
    never = [lane_config.normalize_path(p) for p in never]

    base = args.base
    if base is None:
        if cfg is None:
            print("parallel hazards: there is no config, so --base is required", file=sys.stderr)
            return 2
        branch = cfg["default_branch"]
        if not isinstance(branch, str) or not branch:
            print(f"parallel hazards: default_branch in {lane_config.config_path(root)} "
                  f"must be a branch name, not {branch!r}", file=sys.stderr)
            return 2
        base = f"origin/{branch}"

    try:
        _git(root, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}")
    except NoVerdict:
        hint = ""
        if base.startswith("origin/"):
            name = base[len("origin/"):]
            hint = (f" Fetch it first: git fetch --no-tags origin "
                    f"'+refs/heads/{name}:refs/remotes/origin/{name}'")
        print(f"NO VERDICT: base ref '{base}' is not in this clone, so nothing can be "
              f"compared.{hint}", file=sys.stderr)
        return 3
    try:
        found = _git(root, "merge-base", base, "HEAD", ok=(0, 1))
        head = _out(root, "rev-parse", "HEAD")
    except NoVerdict as exc:
        print(f"NO VERDICT: {exc}", file=sys.stderr)
        return 3
    if found.returncode == 1:
        # Without this, `git diff <base>...HEAD` exits 128 and an empty diff would pass.
        print(f"NO VERDICT: {base} and HEAD have no merge base (a shallow clone, or "
              f"unrelated histories), so nothing can be compared.", file=sys.stderr)
        return 3
    mb = found.stdout.decode().strip()

    try:
        subs = submodule_paths(root)
        sub_line = "no .gitmodules" if subs is None else f"{len(subs)} in .gitmodules"
    except NoVerdict as exc:
        sub_line = f"cannot be read: {exc}"
    print(f"parallel hazards: base {base} (merge base {mb[:8]}), head {head[:8]}")
    print(f"  migration homes: {_listed(homes)}")
    print(f"  never-commit paths: {_listed(never)}")
    print(f"  submodules: {sub_line}")

    run = {
        "migrations": lambda: check_migrations(root, base, mb, homes, pattern),
        "submodules": lambda: check_submodules(root, base, mb),
        "never-commit": lambda: check_never_commit(root, base, mb, never),
    }
    statuses = []
    for name in checks:
        result = run[name]()
        statuses.append(result.status)
        if result.status == "OK":
            print(f"OK   [{name}]")
            continue
        print(f"{result.status} [{name}]", file=sys.stderr)
        for problem in result.problems:
            print(f"  - {problem}", file=sys.stderr)
    if "FAIL" in statuses:
        return 1
    return 3 if "NO VERDICT" in statuses else 0


if __name__ == "__main__":
    sys.exit(main())
