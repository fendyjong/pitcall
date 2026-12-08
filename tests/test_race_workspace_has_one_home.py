"""The race workspace has one home: whatever `race-workspace` computes (#35).

`skills/race/scripts/race-workspace` is the single source of truth for the
workspace directory. The scripts ask it; `skills/race/SKILL.md` cannot, because
it is prose, so it writes the path out, and two scripts' header comments do the
same. If the written path and the computed one ever disagree, a controller
resuming a run globs a path nothing writes, finds no ledger, reports "nothing to
resume" and dispatches finished tasks again.

So the test asks the script for the directory name, then checks every
`.pitcall/<name>/` the member files mention. A name that is neither the computed
one nor another home listed below fails, and someone decides which it is.
"""
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RACE_WORKSPACE = ROOT / "skills" / "race" / "scripts" / "race-workspace"

#: How many times, at least, each member must name the computed directory —
#: the control that keeps a pattern that stopped matching from passing on nothing.
MEMBERS = {
    "skills/race/SKILL.md": 4,
    "skills/race/scripts/review-package": 1,
    "skills/race/scripts/task-brief": 1,
}

#: Directories under `.pitcall/` that are deliberately not the race workspace.
OTHER_HOMES = ("pit-passes",)

PATTERN = re.compile(r"\.pitcall/([A-Za-z0-9_-]+)/")


def drift(text, name):
    """Every `(line, found)` naming a `.pitcall/` directory other than `name` or a listed home."""
    return [
        (number, match.group(1))
        for number, line in enumerate(text.splitlines(), 1)
        for match in PATTERN.finditer(line)
        if match.group(1) != name and match.group(1) not in OTHER_HOMES
    ]


@pytest.fixture(scope="module")
def computed_name(tmp_path_factory):
    """The directory after `.pitcall/` that `race-workspace` actually creates."""
    repo = tmp_path_factory.mktemp("repo")

    def git(*args):
        subprocess.run(["git", "-C", str(repo), *args], check=True,
                       capture_output=True)

    git("init", "-q")
    (repo / "plan.md").write_text("# plan\n")
    git("add", "plan.md")
    git("-c", "user.name=test", "-c", "user.email=test@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "-qm", "init")
    result = subprocess.run([str(RACE_WORKSPACE), "plan.md"], cwd=repo,
                            capture_output=True, text=True)
    out = result.stdout.strip()
    assert result.returncode == 0 and out, (
        f"race-workspace failed (exit {result.returncode}): "
        f"{result.stdout}{result.stderr}")
    parts = Path(out).resolve().relative_to(repo.resolve()).parts
    assert len(parts) == 3 and parts[0] == ".pitcall" and parts[2] == "plan", (
        f"race-workspace printed an unexpected path: {out}")
    return parts[1]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


@pytest.mark.parametrize("rel", MEMBERS)
def test_members_name_only_the_computed_workspace(rel, computed_name):
    found = drift(read(rel), computed_name)
    assert not found, "\n".join(
        f"{rel}:{line} names .pitcall/{name}/, but race-workspace computes "
        f".pitcall/{computed_name}/ (or add {name!r} to OTHER_HOMES if it is "
        f"another home)"
        for line, name in found)


@pytest.mark.parametrize("rel,minimum", MEMBERS.items())
def test_pattern_finds_the_computed_name(rel, minimum, computed_name):
    hits = [m for m in PATTERN.finditer(read(rel)) if m.group(1) == computed_name]
    assert len(hits) >= minimum, (
        f"{rel}: expected .pitcall/{computed_name}/ at least {minimum} times, "
        f"found {len(hits)}")


def test_gate_catches_a_drift(computed_name):
    text = read("skills/race/SKILL.md")
    assert drift(text, computed_name) == []
    drifted = text.replace(f".pitcall/{computed_name}/", ".pitcall/elsewhere/")
    assert drifted != text
    assert drift(drifted, computed_name)
    assert {name for _, name in drift(drifted, computed_name)} == {"elsewhere"}
