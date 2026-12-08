"""The team folder: found per repository, per machine, and never overwritten."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import team  # noqa: E402

REPO = "o/r"


@pytest.fixture
def env(tmp_path):
    """A home directory of its own, so no test reads or writes the real one."""
    return {"HOME": str(tmp_path / "home")}


def run(argv, env, **kwargs):
    lines = []
    status = team.main(argv, env=env, repo_of=lambda cwd=None: REPO,
                       roots_of=kwargs.pop("roots_of", lambda cwd=None: []),
                       out=lines.append, **kwargs)
    return status, lines


def test_the_machine_file_sits_beside_the_garage_config(env):
    assert team.machine_file(env) == Path(env["HOME"]) / ".config/pitcall/team.json"


def test_where_without_an_entry_exits_3_and_says_how_to_set_one(env):
    status, lines = run(["where"], env)
    assert status == team.NO_ENTRY
    assert REPO in lines[0] and "team.py set" in lines[1]


def test_set_records_the_folder_and_where_finds_it(env, tmp_path):
    folder = tmp_path / "teams" / "r"
    status, _ = run(["set", str(folder)], env)
    assert status == 0
    assert json.loads(team.machine_file(env).read_text()) == {"repos": {REPO: str(folder)}}

    status, lines = run(["where"], env)
    assert status == 0
    assert lines[0] == f"team folder: {folder}"
    assert lines[1] == f"rules: {folder / 'RULES.md'} (present)"


def test_set_writes_a_starter_rules_file_naming_the_repo(env, tmp_path):
    folder = tmp_path / "t"
    run(["set", str(folder)], env)
    text = (folder / "RULES.md").read_text()
    assert text.startswith(f"# Team rules for {REPO}\n")
    assert "## Budget" in text


def test_starter_budget_keeps_racing_and_handovers_current_from_90(env, tmp_path):
    """From 90% racing goes on one at a time until 99-100%, and handovers are kept
    current from 90% instead of written at the limit (#81)."""
    folder = tmp_path / "t"
    run(["set", str(folder)], env)
    text = " ".join((folder / "RULES.md").read_text().split())
    assert "races one at a time until 99-100%;" in text
    assert "from 90% on the director and the brainstormer keep their handovers current." in text
    assert "write their handovers" not in text


def test_set_never_overwrites_existing_rules(env, tmp_path):
    """The folder is the owner's. Pointing a second machine, or a second run, at a
    folder that already has rules must leave them as they are."""
    folder = tmp_path / "t"
    folder.mkdir()
    (folder / "RULES.md").write_text("mine\n")
    _, lines = run(["set", str(folder)], env)
    assert (folder / "RULES.md").read_text() == "mine\n"
    assert any("kept the existing" in line for line in lines)


def test_set_again_replaces_the_entry_and_says_what_it_replaced(env, tmp_path):
    run(["set", str(tmp_path / "a")], env)
    _, lines = run(["set", str(tmp_path / "b")], env)
    assert team.load(env) == {REPO: str(tmp_path / "b")}
    assert any(str(tmp_path / "a") in line for line in lines)


def test_set_keeps_other_repositories_entries(env, tmp_path):
    run(["set", str(tmp_path / "a"), "--repo", "o/other"], env)
    run(["set", str(tmp_path / "b")], env)
    assert team.load(env) == {"o/other": str(tmp_path / "a"), REPO: str(tmp_path / "b")}


def test_set_expands_a_home_relative_folder(env):
    run(["set", "~/teams/r"], env)
    assert team.load(env)[REPO] == str(Path(env["HOME"]) / "teams/r")


def test_set_makes_a_relative_folder_absolute(env, tmp_path):
    run(["set", "teams/r"], env, cwd=str(tmp_path))
    assert team.load(env)[REPO] == str(tmp_path / "teams/r")


def test_set_refuses_a_folder_inside_the_checkout(env, tmp_path):
    """A git-ignored folder in the checkout is absent from every linked worktree,
    which is where racers work: the reason the folder lives outside the repository."""
    checkout = tmp_path / "repo"
    checkout.mkdir()
    with pytest.raises(team.TeamError, match="linked worktree"):
        run(["set", str(checkout / ".pitcall" / "team")], env,
            roots_of=lambda cwd=None: [checkout])
    assert not (checkout / ".pitcall").exists()
    assert not team.machine_file(env).exists()


def test_set_refuses_a_path_that_is_a_file(env, tmp_path):
    target = tmp_path / "f"
    target.write_text("")
    with pytest.raises(team.TeamError, match="not a folder"):
        run(["set", str(target)], env)


def test_where_exits_4_when_the_recorded_folder_is_gone(env, tmp_path):
    """The second machine's case: the entry was copied, the folder was not."""
    team.save({REPO: str(tmp_path / "gone")}, env)
    status, lines = run(["where"], env)
    assert status == team.FOLDER_MISSING
    assert "(missing)" in lines[0]


@pytest.mark.parametrize("role, name", [
    ("director", "HANDOVER-director.md"),
    ("brainstormer", "HANDOVER-brainstormer.md"),
    ("racer", "HANDOVER-director.md"),
])
def test_where_reports_the_handover_a_role_reads(env, tmp_path, role, name):
    folder = tmp_path / "t"
    run(["set", str(folder)], env)
    _, lines = run(["where", "--role", role], env)
    assert lines[2] == f"handover: {folder / name} (missing)"

    (folder / name).write_text("state\n")
    _, lines = run(["where", "--role", role], env)
    assert lines[2] == f"handover: {folder / name} (present)"


def test_where_without_a_role_reports_no_handover(env, tmp_path):
    run(["set", str(tmp_path / "t")], env)
    _, lines = run(["where"], env)
    assert len(lines) == 2


def test_where_dir_reports_on_a_folder_that_is_not_recorded(env, tmp_path):
    folder = tmp_path / "elsewhere"
    folder.mkdir()
    status, lines = run(["where", "--dir", str(folder)], env)
    assert status == 0
    assert lines == [f"team folder: {folder}", f"rules: {folder / 'RULES.md'} (missing)"]
    assert not team.machine_file(env).exists()


@pytest.mark.parametrize("content", [
    "{", "[]", '{"repos": []}', '{"repos": {"o/r": 3}}', '{"repos": {"o/r": ""}}',
])
def test_a_malformed_machine_file_is_a_failure_not_an_empty_answer(env, content):
    """Reading it as empty would answer "no entry", and a session would ask its
    owner for a folder that was recorded all along."""
    path = team.machine_file(env)
    path.parent.mkdir(parents=True)
    path.write_text(content)
    with pytest.raises(team.TeamError, match="team.json"):
        run(["where"], env)


def test_inside_sees_through_a_linked_worktree_to_the_main_checkout(tmp_path):
    main_checkout, worktree = tmp_path / "repo", tmp_path / "repo" / ".worktrees" / "x"
    worktree.mkdir(parents=True)
    assert team.inside(main_checkout / "team", [worktree, main_checkout]) == main_checkout
    assert team.inside(tmp_path / "outside", [worktree, main_checkout]) is None


def test_checkout_roots_names_this_repository():
    assert ROOT in [p.resolve() for p in team.checkout_roots(str(ROOT))]
