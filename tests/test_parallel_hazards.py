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


# --- migrations --------------------------------------------------------------

@pytest.fixture
def mig(tmp_path):
    """`main` with db/0001 and db/0002, and a branch `work` checked out from it."""
    r = new_repo(tmp_path / "repo")
    commit(r, {"db/0001_a.sql": "a\n", "db/0002_b.sql": "b\n"}, "init")
    git(r, "checkout", "-q", "-b", "work")
    return r


def migrations(repo, pattern=r"\d+", homes=("db",)):
    return ph.check_migrations(repo, "main", merge_base(repo), list(homes), pattern)


def test_a_new_highest_number_passes(mig):
    commit(mig, {"db/0003_c.sql": "c\n"})
    assert migrations(mig) == ph.Result("OK", [])


def test_a_lower_number_added_before_the_base_moved_on_passes(mig):
    commit(mig, {"db/0003_c.sql": "c\n"})
    git(mig, "checkout", "-q", "main")
    commit(mig, {"db/0004_d.sql": "d\n"})
    git(mig, "checkout", "-q", "work")
    git(mig, "merge", "-q", "--no-edit", "main")
    assert migrations(mig) == ph.Result("OK", [])


def test_a_number_taken_on_base_is_reuse(mig):
    commit(mig, {"db/0002_c.sql": "c\n"})
    assert migrations(mig) == ph.Result("FAIL", [
        "db/0002_c.sql reuses migration number 0002, already taken on main by "
        "db/0002_b.sql. Give it a number above 0002."])


def test_a_number_at_or_below_the_high_water_is_undercut(mig):
    commit(mig, {"db/0005_e.sql": "e\n"})
    sha = commit(mig, {"db/0004_d.sql": "d\n"})
    assert migrations(mig) == ph.Result("FAIL", [
        f"db/0004_d.sql claims 0004, at or below 0005, which was already in db when "
        f"{sha[:8]} added it. Give it a number above 0002."])


def test_two_files_with_one_number_in_one_commit(mig):
    commit(mig, {"db/0003_x.sql": "x\n", "db/0003_y.sql": "y\n"})
    assert migrations(mig) == ph.Result("FAIL", [
        "db/0003_x.sql, db/0003_y.sql all claim 0003 in this change."])


def test_two_files_with_one_number_in_two_commits(mig):
    commit(mig, {"db/0003_x.sql": "x\n"})
    commit(mig, {"db/0003_y.sql": "y\n"})
    assert migrations(mig) == ph.Result("FAIL", [
        "db/0003_x.sql, db/0003_y.sql all claim 0003 in this change."])


def test_a_renamed_migration_is_treated_as_added(mig):
    git(mig, "mv", "db/0002_b.sql", "db/0001_b.sql")
    git(mig, "commit", "-q", "-m", "renumber")
    result = migrations(mig)
    assert result.status == "FAIL"
    assert result.problems[0].startswith("db/0001_b.sql reuses migration number 0001")


def test_a_file_with_no_number_is_ignored(mig):
    commit(mig, {"db/README.md": "notes\n"})
    assert migrations(mig) == ph.Result("OK", [])


def test_a_file_in_a_subfolder_of_a_home_is_ignored(mig):
    commit(mig, {"db/old/0001_x.sql": "x\n"})
    assert migrations(mig) == ph.Result("OK", [])


def test_a_file_also_on_base_is_skipped(mig):
    commit(mig, {"db/0003_c.sql": "c\n"})
    git(mig, "checkout", "-q", "main")
    commit(mig, {"db/0003_c.sql": "c\n"}, "landed by another route")
    git(mig, "checkout", "-q", "work")
    assert migrations(mig) == ph.Result("OK", [])


def test_a_first_commit_that_adds_a_migration_passes(tmp_path):
    r = new_repo(tmp_path / "repo")
    commit(r, {"README": "x\n"}, "base")
    git(r, "checkout", "-q", "--orphan", "work")
    git(r, "rm", "-q", "-rf", ".")
    commit(r, {"db/0001_a.sql": "a\n"}, "root")
    git(r, "merge", "-q", "--no-edit", "--allow-unrelated-histories", "main")
    assert migrations(r) == ph.Result("OK", [])


def test_equal_as_integers_is_reuse(tmp_path):
    r = new_repo(tmp_path / "repo")
    commit(r, {"db/0003_y.sql": "y\n"})
    git(r, "checkout", "-q", "-b", "work")
    commit(r, {"db/3_x.sql": "x\n"})
    assert migrations(r) == ph.Result("FAIL", [
        "db/3_x.sql reuses migration number 3, already taken on main by "
        "db/0003_y.sql. Give it a number above 0003."])


def test_numbers_that_are_not_all_digits_get_reuse_and_duplicates_only(tmp_path):
    r = new_repo(tmp_path / "repo")
    commit(r, {"db/V1_a.sql": "a\n", "db/V2_b.sql": "b\n"})
    git(r, "checkout", "-q", "-b", "work")
    commit(r, {"db/V9_z.sql": "z\n"})
    commit(r, {"db/V8_w.sql": "w\n"})  # below V9, but there is no order to undercut
    commit(r, {"db/V2_c.sql": "c\n", "db/V7_x.sql": "x\n", "db/V7_y.sql": "y\n"})
    assert migrations(r, pattern=r"V\d+") == ph.Result("FAIL", [
        "db/V2_c.sql reuses migration number V2, already taken on main by db/V2_b.sql.",
        "db/V7_x.sql, db/V7_y.sql all claim V7 in this change."])


def test_high_water_in_a_shallow_clone_is_no_verdict(mig, tmp_path):
    commit(mig, {"other": "o\n"})
    sha = commit(mig, {"db/0003_c.sql": "c\n"})
    mb = merge_base(mig)
    clone = tmp_path / "clone"
    git(tmp_path, "clone", "-q", "--depth", "1", "--no-single-branch",
        f"file://{mig}", str(clone))
    git(clone, "checkout", "-q", "work")
    with pytest.raises(ph.NoVerdict) as caught:
        ph.high_water(clone, "db", "db/0003_c.sql", mb, r"\d+")
    assert str(caught.value) == (
        f"db/0003_c.sql: the commit before {sha[:8]} is not in this clone (a shallow "
        f"clone), so the number cannot be checked. Run where the history is complete.")
