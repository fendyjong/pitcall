# The circuit: pitcall

What is true of this project now. A session reads this file in full before it designs or
reviews anything, and reads a sector only when its work touches that area.

Rules for editing it:

- **Current truth only.** Replace a statement that stopped being true; never append the
  new one beside it. The history is in the issue each line names.
- **Only what the code cannot say:** what things are called, what was ruled, why the
  parts are arranged as they are.
- **Change it in the pull request that changes the truth.**
- **No status.** Where the work stands is read from the tracker, not written here.

## What this project is

pitcall is a Claude Code plugin for a disciplined, review-gated development workflow: it
takes a spec to a shipped change through planning, parallel execution in isolated worktrees,
code review and verification. It is installed once and drives many projects, each of which
describes itself in its own config. (README.md)

## Vocabulary

| Word | Means |
|---|---|
| race | an approved spec taken to a merged PR, by the skill `pitcall:race` (skills/race/SKILL.md) |
| qualifying | judging a plan before a race runs it (skills/race/SKILL.md) |
| lap | a set of tasks that run in parallel, each in its own worktree (skills/race/SKILL.md) |
| driver | the subagent implementing one task (skills/race/SKILL.md) |
| grid / finish / pack-down | push the branch and open the PR / the merge / the cleanup after it (skills/race/SKILL.md) |
| pit lane, pit pass | the machine-wide validation run, and its evidence that one commit passed (skills/race/SKILL.md) |
| out lap / in lap | bringing the project's stack up / taking it down (skills/race/SKILL.md) |
| red flag / green flag | an issue blocked on something outside it / an issue cleared to run straight from its own spec (skills/race/SKILL.md) |
| director, brainstormer, racer | the three team roles; a racer is a session and starts drivers, it is not one (docs/team.md) |
| team folder | one folder per project, outside the repository, holding `RULES.md` and the handovers (docs/team.md) |
| circuit, sector | this description of the project, and one area's file in it (docs/circuit.md) |
| prototype | HTML pages drawn for a human to look at, never the product (skills/prototype/SKILL.md) |
| garage | one pool of self-hosted runners on one machine serving every repo that joined it (docs/garage.md) |

## Standing rulings

- The plugin is generic: it cannot guess a project's stack or default branch, so each project
  tells it in a tracked config read from the checkout you stand in. (README.md)
- Presence is checked, never guessed: a missing required key is a loud failure naming
  itself; `null` means "there is no such step". (docs/configuration.md)
- `docs/configuration.md` is the one description of the config surface; `/pitcall:setup`
  executes it, and where they disagree the file is right. (docs/configuration.md)
- `/pitcall:setup` writes a pitcall block between markers into the project's root
  `CLAUDE.md`: a pointer that names skills and commands and copies nothing from them. It is
  written when absent and rewritten only with `--force`; text outside the markers is never
  touched. (#31)
- Scripts need only `python3`, `git` and a signed-in `gh`, and use nothing outside the
  standard library. (README.md)
- The plugin works with no other plugin installed: nothing names a skill or path that is not
  in this repository. (tests/test_plugin_closure.py)
- A skill document may name its own script by a bare `scripts/` path only when the skill's
  `SKILL.md` states that such paths are relative to the skill's own directory; otherwise the
  path is spelled from the plugin root. A test enforces it. (#38)
- The repository is public. Only shape rules against private content are published; the
  name denylist lives in a private repository as a pre-push check, because a published
  denylist is itself a disclosure. (tests/test_no_private_content.py)
- Scratch lives only under `.pitcall/`, and worktrees only under the project's
  `worktree_dir`; a second home is a silent failure. (tests/test_scratch_has_one_home.py,
  tests/test_worktrees_have_one_home.py)
- No name from before the 0.16.0 rename appears in a tracked file, except the README's
  "Upgrading to …" sections. (#58, #59; tests/test_no_old_names.py)
- Every change under `skills/`, `commands/`, `scripts/` or `garage/` raises the plugin
  version, because the install cache is keyed on it; the gate fails rather than skips when it
  cannot find its base. (tests/test_version_bumps_with_the_plugin.py)
- `pytest.ini`'s `testpaths` is the one list of suites, so CI and a bare local `pytest` run
  the same tests. (pytest.ini, .github/workflows/ci.yml)
- pitcall's own CI runs on GitHub-hosted runners and this repository is not joined to the
  garage: "for CI lets just use github". (ruled 2026-12-01)
- This repository's own test gates that scan tracked files read the git blob and fail on
  content they cannot decode: "I could not read this" never passes as clean.
  (tests/test_plugin_closure.py)
- Gates read git's path lists NUL-separated, through `tests/_git_paths.py`, so a path git
  would quote is listed, and scanned, like any other. (#34)
- User-facing names are F1 words a reader who never watched a race can still guess, with a
  glossary; skill and command descriptions keep plain words, because Claude picks a skill by
  its description, not its name. (#58)
- pitcall edits nobody's settings or memories, and touches a project's `CLAUDE.md` only
  between the markers of its own block, which `/pitcall:setup` writes (#31); release notes say
  what users must change themselves. (#58)
- The skills are derived from obra/superpowers 6.3.0 under MIT, reorganised rather than
  vendored; `ATTRIBUTION.md` says what was taken. (ATTRIBUTION.md)

## How it is built

- `skills/`: the three skills, `brainstorming` (idea to approved spec), `race` (approved
  spec to merged PR) and `prototype` (pages a human looks at); `race` and `prototype` come
  with their prompts, scripts or templates.
- `commands/`: the slash commands — setup, spec-review, circuit, garage,
  and the three team roles.
- `scripts/`: the stdlib CLIs a person or a skill runs (claims and filing, pit lane, team
  folder, circuit, garage front end).
- `garage/`: the garage service, copied out of the plugin when started and run from there.
- `tests/` and `skills/race/tests/`: the suites CI runs, including the repository's gates.
- `docs/`: the references the README points at.

## Sectors

| Sector | Covers |
|---|---|
| [race](sectors/race.md) | the race skill, its scripts, plans, the ledger and the pit lane |
| [issues](sectors/issues.md) | claiming, blocking and filing issues; the green-flag path |
| [team](sectors/team.md) | the director, brainstormer and racer sessions, the team folder, and the circuit |
| [garage](sectors/garage.md) | the shared pool of self-hosted runners |
| [prototype](sectors/prototype.md) | the prototype skill, its templates and where pages live |
