#!/usr/bin/env python3
"""Planted parallel-hazard checkouts for the composite action's self-test (#109).

`python3 tests/hazard_fixtures.py <dir>` builds one checkout per case under <dir>,
each made the way actions/checkout makes one for a pull request (a depth-1 fetch of
refs/pull/1/merge, detached, no base branch), and prints their paths. Stdlib only,
and every git option is passed with -c, so it needs no git config on the machine.
"""
import json
import subprocess
import sys
from pathlib import Path

CASES = ("clean", "dup", "never", "rewind", "canary")

_ID = ("-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
       "-c", "init.defaultBranch=main", "-c", "protocol.file.allow=always")

_LISTS = {"migration_homes": ["db/migrations"], "never_commit_paths": ["build"]}
_MIGRATIONS = {"db/migrations/0001_init.sql": "-- 1\n", "db/migrations/0002_more.sql": "-- 2\n"}
_CLEAN_PR = {"db/migrations/0003_new.sql": "-- 3\n", "src/x.txt": "x\n"}
_PR = {
    "clean": _CLEAN_PR,
    "dup": {"db/migrations/0002_again.sql": "-- 2 again\n"},
    "never": {"build/out.bin": "bin\n"},
    "canary": _CLEAN_PR,
}


def git(cwd, *args) -> str:
    out = subprocess.run(["git", *_ID, *args], cwd=str(cwd),
                         capture_output=True, text=True, check=True)
    return out.stdout.strip()


def _config(**optional) -> str:
    cfg = {"out_lap": None, "validate": None, "default_branch": "main",
           "required_check": "ci", **optional}
    return json.dumps(cfg, indent=2) + "\n"


def _write(repo: Path, files: dict) -> None:
    for rel, text in files.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        git(repo, "add", "--", rel)


def _new_repo(path: Path) -> Path:
    path.mkdir(parents=True)
    git(path, "init", "-q", "-b", "main")
    return path.resolve()


def _origin(origins: Path, case: str) -> Path:
    """An origin on `main`, a `pr` branch from it, and refs/pull/1/merge as GitHub makes it."""
    origin = _new_repo(origins / case)
    if case == "rewind":
        lib = _new_repo(origins / "rewind-lib")
        _write(lib, {"a.txt": "1\n"})
        git(lib, "commit", "-q", "-m", "lib 1")
        first = git(lib, "rev-parse", "HEAD")
        _write(lib, {"a.txt": "2\n"})
        git(lib, "commit", "-q", "-m", "lib 2")
        _write(origin, {".pitcall/config.json": _config()})
        git(origin, "submodule", "add", "-q", f"file://{lib}", "lib")
        git(origin, "commit", "-q", "-m", "base")
        git(origin, "checkout", "-q", "-b", "pr")
        git(origin / "lib", "checkout", "-q", first)
        git(origin, "add", "lib")
    else:
        _write(origin, {".pitcall/config.json": _config(**_LISTS), **_MIGRATIONS})
        git(origin, "commit", "-q", "-m", "base")
        git(origin, "checkout", "-q", "-b", "pr")
        _write(origin, _PR[case])
    git(origin, "commit", "-q", "-m", "pr")
    # First parent the base, second the branch: the merge commit a pull request checks out.
    git(origin, "checkout", "-q", "--detach", "main")
    git(origin, "merge", "-q", "--no-ff", "pr", "-m", "Merge pr into main")
    git(origin, "update-ref", "refs/pull/1/merge", "HEAD")
    git(origin, "checkout", "-q", "main")
    return origin


def _checkout(origin: Path, path: Path, submodules: bool) -> Path:
    """A checkout the way actions/checkout makes one for a pull request."""
    path = _new_repo(path)
    git(path, "remote", "add", "origin", f"file://{origin}")
    git(path, "fetch", "-q", "--no-tags", "--depth=1", "origin",
        "+refs/pull/1/merge:refs/remotes/pull/1/merge")
    git(path, "checkout", "-q", "--detach", "refs/remotes/pull/1/merge")
    if submodules:
        git(path, "submodule", "update", "-q", "--init")
    return path


def build(root: Path, only: tuple = CASES) -> dict:
    """Build each case in `only` under `root`; return {case: checkout path}."""
    root = Path(root)
    built = {}
    for case in only:
        origin = _origin(root / "_origins", case)
        built[case] = _checkout(origin, root / case, submodules=(case == "rewind"))
    return built


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: hazard_fixtures.py <dir>")
    for path in build(Path(sys.argv[1])).values():
        print(path)
