"""The parallel-hazards composite action, run the way CI runs it (#109).

run.sh is executed as a file against pull-request-shaped checkouts from
hazard_fixtures, so these tests assert the exact exit status and words that
the workflow's uses: steps can only see as failed or passed.
"""
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ACTION = ROOT / ".github" / "actions" / "parallel-hazards"
RUN_SH = ACTION / "run.sh"
CHECKER = ROOT / "scripts" / "parallel_hazards.py"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hazard_fixtures  # noqa: E402


def run_sh(path, base="main"):
    env = {k: v for k, v in os.environ.items() if k != "HAZARDS_BASE"}
    env["HAZARDS_PATH"] = str(path)
    if base is not None:
        env["HAZARDS_BASE"] = base
    return subprocess.run(["bash", str(RUN_SH)], env=env, capture_output=True, text=True)


def checker(path):
    return subprocess.run([sys.executable, str(CHECKER), "--base", "origin/main"],
                          cwd=str(path), capture_output=True, text=True)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    return hazard_fixtures.build(tmp_path_factory.mktemp("hazards"),
                                 only=("clean", "dup", "never", "rewind"))


@pytest.fixture
def canary(tmp_path):
    return hazard_fixtures.build(tmp_path, only=("canary",))["canary"]


def test_clean_passes(built):
    r = run_sh(built["clean"])
    assert r.returncode == 0, r.stderr
    assert "OK   [migrations]" in r.stdout


def test_duplicate_migration_number_fails(built):
    r = run_sh(built["dup"])
    assert r.returncode == 1, r.stdout + r.stderr
    assert "FAIL [migrations]" in r.stderr


def test_never_commit_path_fails(built):
    r = run_sh(built["never"])
    assert r.returncode == 1, r.stdout + r.stderr
    assert "FAIL [never-commit]" in r.stderr


def test_rewound_submodule_fails_with_no_lists_configured(built):
    r = run_sh(built["rewind"])
    assert r.returncode == 1, r.stdout + r.stderr
    assert "FAIL [submodules]" in r.stderr
    assert "migration homes: none configured" in r.stdout
    assert "never-commit paths: none configured" in r.stdout


def test_canary_without_the_fetch_has_no_verdict(canary):
    r = checker(canary)
    assert r.returncode == 3
    assert "NO VERDICT" in r.stderr


def test_canary_fetch_without_completing_has_no_verdict_and_run_sh_fixes_it(canary):
    hazard_fixtures.git(canary, "fetch", "-q", "--no-tags", "origin",
                        "+refs/heads/main:refs/remotes/origin/main")
    r = checker(canary)
    assert r.returncode == 3, r.stdout + r.stderr
    assert "NO VERDICT" in r.stderr
    r = run_sh(canary)
    assert r.returncode == 0, r.stdout + r.stderr


def test_no_base_is_a_usage_error(canary):
    r = run_sh(canary, base=None)
    assert r.returncode == 2
    assert "no base branch" in r.stderr


def test_a_base_missing_on_origin_has_no_verdict(canary):
    r = run_sh(canary, base="no-such-branch")
    assert r.returncode == 3
    assert "NO VERDICT" in r.stderr


def test_head_is_the_base_itself_has_no_verdict(canary):
    assert run_sh(canary).returncode == 0
    hazard_fixtures.git(canary, "checkout", "-q", "--detach", "origin/main")
    r = run_sh(canary)
    assert r.returncode == 3
    assert "is 'main' itself" in r.stderr


def test_a_second_run_meets_a_complete_clone_and_agrees(canary):
    first, second = run_sh(canary), run_sh(canary)
    assert first.returncode == second.returncode == 0, second.stderr


def test_action_yml_puts_no_expression_on_a_run_line():
    for line in (ACTION / "action.yml").read_text().splitlines():
        if re.match(r"\s*run:", line):
            assert "${{" not in line, line


def test_run_sh_fetches_the_base_before_running_the_checker():
    lines = RUN_SH.read_text().splitlines()
    fetch = [i for i, l in enumerate(lines)
             if "git fetch" in l and '"+refs/heads/$base:refs/remotes/origin/$base"' in l]
    check = [i for i, l in enumerate(lines) if 'python3 "$checker"' in l]
    assert fetch and check, "run.sh must fetch the base and then run the checker"
    assert fetch[0] < check[0]
