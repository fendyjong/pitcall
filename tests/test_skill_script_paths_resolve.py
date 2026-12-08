"""A bare `scripts/…` path in a skill document must resolve from where it executes.

Skill documents are executable instructions, and they run with the cwd set to the
*adopting project* — not to this plugin. A bare `scripts/foo` in one therefore names
a directory belonging to somebody else's repository. It is correct only when the
document means its own skill's script, and even then nothing mechanical resolves
it — this repository's own prose does, at
`skills/race/SKILL.md:368-369`: "script paths here and in
Phase 2 are relative to this skill's own directory, wherever the plugin is
installed." A reader follows that sentence; there is no loader chdir that makes
a bare path land inside its own skill on its own. The mechanically-correct
spelling for an own-skill script is `${CLAUDE_SKILL_DIR}`, which Claude Code's
documentation resolves "regardless of the current working directory" — this
repository does not use it anywhere today, and this file does not require it,
but a future reader should know the escape hatch exists.

`skills/brainstorming/SKILL.md` shipped a bare `scripts/project-config`, which lives
in `race`. It fails loudly (`no such file or directory`) rather
than silently, which is why it was deferred rather than treated as critical — but it
is the same class as a command reading a foreign document.

Neither existing gate covers it, and the reasons are worth keeping:

- `tests/test_scripts_named_in_prose_exist.py` asks whether a cited script exists
  ANYWHERE — its `resolves()` accepts a path when any tracked path ends with it, so
  the offending citation matched the race skill's copy and the gate stayed green.
- `tests/test_plugin_closure.py`'s plugin-rooted check is scoped to `commands/*.md`
  naming `docs/` paths, so skill documents sit outside it entirely.

Reads the git BLOB for each tracked path (`git cat-file -p :<path>`), never
`path.read_text()` on the working tree, and fails rather than skips on content that
is not valid UTF-8 — the same two properties, for the same reasons, as
`tests/test_worktrees_have_one_home.py`.

A Markdown file directly under `skills/` has no owning skill and therefore no
`scripts/` directory a bare path could resolve into, so any bare reference in one is
a violation rather than a skip. There is no such file today; the rule is stated so a
future one fails closed instead of silently passing.

A second rule (#38): in a skill whose `SKILL.md` does not state that its script paths are
"relative to this skill's own directory", no document may contain a bare `scripts/…`
path at all. `${CLAUDE_SKILL_DIR}` is no remedy in a supporting file: Claude Code
substitutes it only in a `SKILL.md` body.
"""
import re
import subprocess
from pathlib import Path

import pytest
from _git_paths import git_paths

ROOT = Path(__file__).resolve().parents[1]

#: A `scripts/<name>` citation that is NOT already anchored. The lookbehind rejects a
#: match preceded by `/` (an absolute or plugin-rooted path), by `$` or `{` (a variable
#: expansion), or by a word character, `.` or `-` (a longer token that merely ends in
#: "scripts").
BARE = re.compile(r'(?<![/\w${.-])scripts/([A-Za-z0-9._-]+)')

SKILL_ROOT = "skills/"


def tracked_files():
    return git_paths(ROOT, "ls-files")


def skill_docs():
    return [f for f in tracked_files()
            if f.startswith(SKILL_ROOT) and f.endswith(".md")]


def blob_text(rel):
    """The git-tracked blob for `rel`, decoded, or a failure — never a skip."""
    result = subprocess.run(["git", "cat-file", "-p", f":{rel}"], cwd=ROOT,
                            capture_output=True, check=True)
    try:
        return result.stdout.decode("utf-8")
    except UnicodeDecodeError:
        pytest.fail(
            f"{rel}: content is not valid UTF-8 — cannot verify which scripts it "
            "names, so the gate fails closed instead of skipping it"
        )


def test_enumeration_is_not_empty():
    """A gate that checks zero files exits 0 and looks exactly like a pass."""
    docs = skill_docs()
    assert len(docs) >= 5, f"only {len(docs)} skill document(s) — the gate did not run"


@pytest.mark.parametrize("rel", skill_docs())
def test_bare_script_paths_resolve_inside_their_own_skill(rel):
    parts = rel.split("/")
    owner = "/".join(parts[:2]) if len(parts) > 2 else None
    tracked = set(tracked_files())

    for match in BARE.finditer(blob_text(rel)):
        name = match.group(1)
        if owner is None:
            pytest.fail(
                f"{rel}: names `scripts/{name}` but sits directly under "
                f"{SKILL_ROOT!r}, so it belongs to no skill and has no "
                f"`scripts/` directory that path could resolve into. Spell it "
                f"`${{CLAUDE_PLUGIN_ROOT}}/…`."
            )
        own = f"{owner}/scripts/{name}"
        assert own in tracked, (
            f"{rel}: names `scripts/{name}`, which does not exist at {own!r}. "
            f"A skill document runs with the adopting project's cwd, so a bare "
            f"path resolves into THAT repository — this repository's own "
            f"convention (skills/race/SKILL.md:368-369) permits "
            f"a bare path only when it names its own skill's script. Spell it "
            f"`${{CLAUDE_PLUGIN_ROOT}}/…` instead."
        )


#: The sentence that lets a skill's documents use bare `scripts/…` paths (#38).
ANCHOR = "relative to this skill's own directory"


def unanchored_bare_paths(skill_md, docs):
    """`(rel, line, path)` for each bare `scripts/…` path in `docs` when `skill_md`
    lacks ANCHOR (whitespace runs collapsed); empty when it carries it."""
    if ANCHOR in " ".join(skill_md.split()):
        return []
    return [(rel, text.count("\n", 0, m.start()) + 1, m.group(0))
            for rel, text in docs.items() for m in BARE.finditer(text)]


def skills_with_docs():
    by_skill = {}
    for rel in skill_docs():
        parts = rel.split("/")
        if len(parts) > 2:
            by_skill.setdefault(parts[1], []).append(rel)
    return by_skill


@pytest.mark.parametrize("skill", sorted(skills_with_docs()))
def test_bare_script_paths_need_the_skills_stated_convention(skill):
    skill_md = f"{SKILL_ROOT}{skill}/SKILL.md"
    tracked = set(tracked_files())
    md_text = blob_text(skill_md) if skill_md in tracked else ""
    docs = {rel: blob_text(rel) for rel in skills_with_docs()[skill]}
    found = unanchored_bare_paths(md_text, docs)
    assert not found, "\n".join(
        f"{rel}:{line}: bare `{path}` in a skill whose SKILL.md never says such "
        f"paths are {ANCHOR!r}. Spell it from `${{CLAUDE_PLUGIN_ROOT}}/…`, or "
        f"state the convention in {skill_md}."
        for rel, line, path in found)


def test_rule_fails_a_made_up_skill_with_no_anchor():
    found = unanchored_bare_paths("# Demo\n\nNo convention here.\n",
                                  {"skills/demo/guide.md": "x\nrun scripts/go.sh\n"})
    assert found == [("skills/demo/guide.md", 2, "scripts/go.sh")]


def test_rule_passes_the_same_skill_once_it_carries_the_anchor():
    skill_md = "# Demo\n\nScript paths are relative to this\nskill's own directory.\n"
    assert unanchored_bare_paths(skill_md, {"skills/demo/guide.md": "run scripts/go.sh\n"}) == []


def test_race_skill_carries_the_anchor():
    """Control: the rule has something to allow, so it is not trivially strict."""
    assert ANCHOR in " ".join(blob_text("skills/race/SKILL.md").split())
