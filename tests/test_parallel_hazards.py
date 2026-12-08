"""The parallel-hazard checker, against real throwaway repositories (#108).

No git call is mocked: each test builds the history the rule is about and asks
the script, or one of its check functions, for a verdict. The one stand-in is
the submodule fetch, a parameter, so a test can pass one that times out.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "parallel_hazards.py"
sys.path.insert(0, str(SCRIPT.parent))
import parallel_hazards as ph  # noqa: E402

# Per command, so the repositories build on a machine with no git identity.
_ID = ("-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
       "-c", "protocol.file.allow=always")


def git(cwd, *args):
    out = subprocess.run(["git", *_ID, *args], cwd=str(cwd),
                         capture_output=True, text=True, check=True)
    return out.stdout.strip()


def new_repo(path: Path) -> Path:
    path.mkdir(parents=True)
    path = path.resolve()
    git(path, "init", "-q", "-b", "main")
    # The config is written into the working tree but must never be committed.
    (path / ".git" / "info" / "exclude").write_text(".pitcall/\n")
    return path


def commit(repo: Path, files: dict, msg: str = "change") -> str:
    """Write (text) or delete (None) each file, commit them, return the sha."""
    for rel, text in files.items():
        p = repo / rel
        if text is None:
            git(repo, "rm", "-q", "--", rel)
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
            git(repo, "add", "--", rel)
    git(repo, "commit", "-q", "--allow-empty", "-m", msg)
    return git(repo, "rev-parse", "HEAD")


def write_config(repo: Path, **optional) -> None:
    """The four required keys, plus only the optional ones a test passes."""
    cfg = {"out_lap": None, "validate": "true", "default_branch": "main",
           "required_check": "ci", **optional}
    (repo / ".pitcall").mkdir(exist_ok=True)
    (repo / ".pitcall" / "config.json").write_text(json.dumps(cfg))


def run(repo: Path, *args):
    out = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=str(repo),
                         capture_output=True, text=True)
    return out.returncode, out.stdout, out.stderr


def merge_base(repo, base="main"):
    return git(repo, "merge-base", base, "HEAD")


@pytest.fixture
def repo(tmp_path):
    """`main` with one commit, and a branch `work` checked out from it."""
    r = new_repo(tmp_path / "repo")
    commit(r, {"README": "x\n"}, "init")
    git(r, "checkout", "-q", "-b", "work")
    return r


# --- entry point -------------------------------------------------------------

def test_missing_base_is_no_verdict_with_the_fetch_command(repo):
    code, _, err = run(repo, "--base", "origin/main")
    assert code == 3
    assert "NO VERDICT: base ref 'origin/main' is not in this clone" in err
    assert ("git fetch --no-tags origin "
            "'+refs/heads/main:refs/remotes/origin/main'") in err


def test_no_merge_base_is_no_verdict(repo):
    git(repo, "checkout", "-q", "--orphan", "other")
    commit(repo, {"other": "y\n"}, "unrelated")
    code, out, err = run(repo, "--base", "main")
    assert code == 3
    assert "NO VERDICT" in err
    assert "OK" not in out


def test_no_config_and_no_base_is_a_usage_error(repo):
    code, _, err = run(repo)
    assert code == 2
    assert "--base" in err


def test_header_lists_what_is_enforced(repo):
    git(repo, "update-ref", "refs/remotes/origin/main", "main")
    write_config(repo, migration_homes=["db"], never_commit_paths=["gen", "out.txt"])
    code, out, _ = run(repo)
    assert code == 0
    head8 = git(repo, "rev-parse", "HEAD")[:8]
    assert out.splitlines()[:4] == [
        f"parallel hazards: base origin/main (merge base {head8}), head {head8}",
        "  migration homes: db",
        "  never-commit paths: gen, out.txt",
        "  submodules: no .gitmodules",
    ]


def test_header_says_none_configured(repo):
    write_config(repo, never_commit_paths=[])
    code, out, _ = run(repo, "--base", "main")
    assert code == 0
    assert "  migration homes: none configured" in out
    assert "  never-commit paths: none configured" in out


def test_a_wrongly_typed_never_commit_paths_is_a_config_error(repo):
    write_config(repo, never_commit_paths="gen")
    code, _, err = run(repo, "--base", "main")
    assert code == 2
    assert "never_commit_paths" in err


def test_check_selects_and_orders(repo):
    code, out, _ = run(repo, "--base", "main",
                       "--check", "never-commit", "--check", "migrations")
    assert code == 0
    lines = [l for l in out.splitlines() if l.startswith("OK")]
    assert lines == ["OK   [never-commit]", "OK   [migrations]"]


def test_a_fail_beside_a_no_verdict_exits_1(repo):
    # A submodule pointer moved with nothing checked out (NO VERDICT) and a
    # never-commit file (FAIL) in one change.
    one = commit(repo, {"a": "1\n"}, "one")
    two = commit(repo, {"a": "2\n"}, "two")
    git(repo, "checkout", "-q", "main")
    (repo / ".gitmodules").write_text('[submodule "sub"]\n\tpath = sub\n\turl = ./x\n')
    git(repo, "add", ".gitmodules")
    git(repo, "update-index", "--add", "--cacheinfo", f"160000,{one},sub")
    git(repo, "commit", "-q", "-m", "sub at one")
    git(repo, "checkout", "-q", "-b", "bump")
    git(repo, "update-index", "--cacheinfo", f"160000,{two},sub")
    git(repo, "commit", "-q", "-m", "sub at two")
    commit(repo, {"gen/x": "x\n"}, "generated")
    write_config(repo, never_commit_paths=["gen"])
    code, _, err = run(repo, "--base", "main")
    assert code == 1
    assert "FAIL [never-commit]" in err
    assert "NO VERDICT [submodules]" in err
