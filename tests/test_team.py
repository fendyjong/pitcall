"""The team folder: found per repository, per machine, and never overwritten."""

import json
import os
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
    expected = "(present)" if role == "racer" else "(present, no command mark)"
    assert lines[2] == f"handover: {folder / name} {expected}"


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


def _fp_of(role):
    return team.fingerprint(team.COMMANDS / f"{role}.md")


@pytest.mark.parametrize("role, name", [
    ("director", "HANDOVER-director.md"),
    ("brainstormer", "HANDOVER-brainstormer.md"),
])
def test_where_marks_a_handover_by_the_command_that_wrote_it(env, tmp_path, role, name):
    """A handover whose first line is another command's fingerprint, or none, is old (#111)."""
    folder = tmp_path / "t"
    run(["set", str(folder)], env)
    mark = _fp_of(role)
    handover = folder / name

    _, lines = run(["where", "--role", role], env)
    assert lines[2:] == [f"handover: {handover} (missing)", f"command: {mark}"]

    for content, state in [
        ("state\n", "present, no command mark"),
        ("", "present, no command mark"),
        (f"command: {mark}\nstate\n", "present, current"),
        ("command: 000000000000\nstate\n", "present, written by an older command"),
    ]:
        handover.write_text(content)
        _, lines = run(["where", "--role", role], env)
        assert lines[2:] == [f"handover: {handover} ({state})", f"command: {mark}"], content


def test_where_for_a_racer_prints_no_command_line(env, tmp_path):
    folder = tmp_path / "t"
    run(["set", str(folder)], env)
    (folder / "HANDOVER-director.md").write_text("state\n")
    _, lines = run(["where", "--role", "racer"], env)
    assert lines[2:] == [f"handover: {folder / 'HANDOVER-director.md'} (present)"]


def test_the_fingerprint_is_12_hex_digits_and_follows_the_bytes(tmp_path):
    a, b = tmp_path / "a.md", tmp_path / "b.md"
    a.write_bytes(b"one\n")
    b.write_bytes(b"one\n")
    fp = team.fingerprint(a)
    assert len(fp) == 12 and all(c in "0123456789abcdef" for c in fp)
    assert team.fingerprint(b) == fp
    b.write_bytes(b"one!\n")
    assert team.fingerprint(b) != fp


def test_a_one_byte_change_to_the_command_makes_the_handover_old(env, tmp_path, monkeypatch):
    commands = tmp_path / "commands"
    commands.mkdir()
    (commands / "director.md").write_bytes((team.COMMANDS / "director.md").read_bytes())
    monkeypatch.setattr(team, "COMMANDS", commands)
    folder = tmp_path / "t"
    run(["set", str(folder)], env)
    (folder / "HANDOVER-director.md").write_text(f"command: {_fp_of('director')}\n")
    _, lines = run(["where", "--role", "director"], env)
    assert lines[2].endswith("(present, current)")

    (commands / "director.md").write_bytes((commands / "director.md").read_bytes() + b"x")
    _, lines = run(["where", "--role", "director"], env)
    assert lines[2].endswith("(present, written by an older command)")


def test_an_unreadable_command_file_fails_naming_its_path(env, tmp_path, monkeypatch):
    monkeypatch.setattr(team, "COMMANDS", tmp_path / "nowhere")
    run(["set", str(tmp_path / "t")], env)
    with pytest.raises(team.TeamError, match=str(tmp_path / "nowhere" / "director.md")):
        run(["where", "--role", "director"], env)


def test_an_unreadable_command_file_exits_1(tmp_path):
    """The script's own entry point turns the failure into exit 1."""
    import subprocess
    import shutil
    shutil.copytree(ROOT / "scripts", tmp_path / "scripts")
    (tmp_path / "garage").symlink_to(ROOT / "garage")
    script = tmp_path / "scripts" / "team.py"
    folder = tmp_path / "t"
    folder.mkdir()
    proc = subprocess.run(
        [sys.executable, str(script), "where", "--role", "director",
         "--dir", str(folder), "--repo", REPO],
        capture_output=True, text=True, env={"HOME": str(tmp_path / "home"), "PATH": ""},
    )
    assert proc.returncode == 1
    assert str(tmp_path / "commands" / "director.md") in proc.stderr


def test_the_starter_rules_ask_instead_of_winning(env, tmp_path):
    folder = tmp_path / "t"
    run(["set", str(folder)], env)
    text = " ".join((folder / "RULES.md").read_text().split())
    assert ("Where a line here conflicts with a command or repeats it, the session asks "
            "you once and records your answer here.") in text
    assert "this file wins" not in text


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads a mode-000 file")
def test_an_unreadable_handover_fails_naming_its_path(env, tmp_path):
    """An unreadable handover is a `team:` failure (exit 1), not a traceback (#111)."""
    folder = tmp_path / "t"
    run(["set", str(folder)], env)
    handover = folder / "HANDOVER-director.md"
    handover.write_text("state\n")
    handover.chmod(0)
    try:
        with pytest.raises(team.TeamError, match=str(handover)):
            run(["where", "--role", "director"], env)
    finally:
        handover.chmod(0o644)
