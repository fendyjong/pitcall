"""The README's "What you get" names every command (#112).

It listed two of the plugin's commands while `commands/` held seven, so a reader
of the install section was told about two. This test lists the tracked command
files and checks each one is named in that paragraph.
"""
from pathlib import Path

from _git_paths import git_paths

ROOT = Path(__file__).resolve().parents[1]
OPENING = "**What you get:**"
#: The control: a listing that found nothing must not pass.
AT_LEAST = 6


def commands():
    """The command names, one per tracked `commands/<name>.md`."""
    return sorted(
        Path(p).stem
        for p in git_paths(ROOT, "ls-files", "--", "commands/*.md")
        if Path(p).parent.as_posix() == "commands"
    )


def what_you_get():
    """The README paragraph that opens with `**What you get:**`."""
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    for paragraph in text.split("\n\n"):
        if paragraph.lstrip().startswith(OPENING):
            return paragraph
    raise AssertionError(
        f"README.md has no paragraph starting with {OPENING!r}; "
        f"cannot check which commands it names"
    )


def test_enough_commands_are_found():
    found = commands()
    assert len(found) >= AT_LEAST, f"only {found} found under commands/"


def test_what_you_get_names_every_command():
    paragraph = what_you_get()
    missing = [name for name in commands() if f"/pitcall:{name}" not in paragraph]
    assert not missing, (
        "README.md's 'What you get' does not name: "
        + ", ".join(f"/pitcall:{name}" for name in missing)
    )
