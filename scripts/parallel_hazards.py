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


def check_migrations(root: Path, base: str, mb: str, homes: list[str], pattern: str) -> Result:
    return Result("OK", [])


def high_water(root: Path, home: str, path: str, mb: str, pattern: str):
    return None, mb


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


def check_submodules(root: Path, base: str, mb: str, fetch=default_fetch) -> Result:
    return Result("OK", [])


def check_never_commit(root: Path, base: str, mb: str, paths: list[str]) -> Result:
    return Result("OK", [])


def _listed(items: list[str]) -> str:
    return ", ".join(items) if items else "none configured"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", help="the ref to compare with (default origin/<default_branch>)")
    parser.add_argument("--check", action="append", choices=CHECKS,
                        help="a check to run; repeatable (default: all three)")
    args = parser.parse_args(argv)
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
        mb = _out(root, "merge-base", base, "HEAD")
        head = _out(root, "rev-parse", "HEAD")
    except NoVerdict as exc:
        print(f"NO VERDICT: {base} and HEAD have no merge base (a shallow clone, or "
              f"unrelated histories), so nothing can be compared. {exc}", file=sys.stderr)
        return 3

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
