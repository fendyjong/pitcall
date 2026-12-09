# pitcall

A Claude Code plugin: a set of skills, commands, and a pit-lane script for a
disciplined, review-gated development workflow. It packages practices for turning a
spec into a shipped change — planning, parallel execution, code review, and
verification-before-completion — as reusable Claude Code skills.

## Install

pitcall is not in Claude Code's built-in plugin directory, so it does not show up under
`/plugin` → Discover until you add its marketplace. This repository is that marketplace: it
is named `pitcall` and holds one plugin, also named `pitcall`.

In Claude Code:

```
/plugin marketplace add fendyjong/pitcall
/plugin install pitcall@pitcall
```

Or from a shell:

```
claude plugin marketplace add fendyjong/pitcall
claude plugin install pitcall@pitcall
```

On Claude Code 2.1.275 or later, one line does both:
`claude plugin install pitcall --marketplace fendyjong/pitcall`.

Restart Claude Code, or run `/reload-plugins`, to load it. The install is per user by default;
add `--scope project` to the install line to record it in the repository's `.claude/settings.json`
for everyone who works there.

**What you get:** the skills `pitcall:brainstorming`, `pitcall:race` and `pitcall:prototype`, the commands
`/pitcall:setup`, `/pitcall:spec-review`, `/pitcall:circuit`, `/pitcall:director`,
`/pitcall:brainstormer`, `/pitcall:racer` and `/pitcall:garage`, and the scripts under
`scripts/`. The scripts need
`python3`, `git` and a signed-in [`gh`](https://cli.github.com); they use nothing outside the
standard library.

**Next:** run `/pitcall:setup` in each project you want pitcall to drive. It writes that
project's config; see "Project configuration", below. It also writes a short pitcall block into
the project's `CLAUDE.md`, between `<!-- pitcall-begin -->` and `<!-- pitcall-end -->`, so a
session in that project knows the workflow exists; commit it with the config.

**Update:**

```
claude plugin marketplace update pitcall
claude plugin update pitcall@pitcall
```

then restart Claude Code. Read the upgrade notes below before crossing a minor version. If you
run the garage, run `garage.py start` again after an update.

**Uninstall:** `claude plugin uninstall pitcall@pitcall`, then
`claude plugin marketplace remove pitcall`.

**From a clone,** to try a change without installing it:

```
git clone https://github.com/fendyjong/pitcall
claude --plugin-dir ./pitcall
```

That loads the checkout for one session only.

### Upgrading to 0.22.9

The whole team must be complete: nobody stands in for a role that has no session. With no
brainstormer running you no longer answer a racer's first whole-branch review in the
racer's session, and the racer no longer writes the spec amendment. With no director the
brainstormer no longer asks you for the order of work, and a race opens no pull request
and merges nothing. The session that notices tells you which role to start, and only the
work that needs it waits. Restart the director, the
brainstormer and every racer together after updating (`/clear`, then the role command), so
all of them follow the same rule.

### Upgrading to 0.22.8

A race now holds the spec against the code while it plans. Where the code settles a
difference (a file that moved, a function with another name), the plan follows the code and
the spec is amended to match. Where a difference needs a decision, the race stops before its
first lap and asks. In a team the racer sends both kinds to the brainstormer, who writes the
amendment. Nobody stands in for a brainstormer that is not running: the director asks you
for one, and such a race does not land before its plan message is answered. Restart the
director, the brainstormer and every racer together after updating (`/clear`, then the role
command), so all of them follow the same rule.

### Upgrading to 0.22.3

A brainstorming session now looks for an earlier decision before it asks you: in the circuit,
then in the issues cited beside the code it changes. What the circuit says it follows and
names in the design or spec you approve. What it finds only in an older issue it asks you to
confirm once. Either way the ruling reaches the circuit with the work.

### Upgrading to 0.22.1

In a team, a racer no longer repairs everything its first whole-branch review finds. It fixes
what its branch broke; what it would sweep or ask now waits for the brainstormer's answer, and
the brainstormer writes any amendment to the spec. Restart the director, the brainstormer and
every racer together after updating (`/clear`, then the role command), so all of them follow
the same rule. A race outside a team is unchanged.

### Upgrading to 0.22.0

The visual companion is gone: its local server, its click-to-answer channel and its guide.
`/pitcall:prototype` replaces it and serves nothing. A companion server still running from an
older session stops by itself when idle. Its scratch, `.pitcall/brainstorm/` in each project,
is no longer read and can be deleted.

### Upgrading to 0.21.1

- The first director and brainstormer sessions after the update rewrite their handovers: a
  handover now starts with a `command:` line naming the role command that wrote it, and
  one without it is read as a report of state only (#111).
- Each role asks you once about every `RULES.md` line that conflicts with its command or
  repeats it, including a starter file's "Where it disagrees with a command, this file
  wins". Your answer is written into `RULES.md`; a line marked `(confirmed <date>)` is not
  asked about again (#111).

### Upgrading to 0.21.0

- A direct bounded change (`bounded_via_wdd` `false` or unset) now needs a work issue and ends in a
  merged PR: full-branch review, pit lane, `race finish --direct`, `race pack-down --direct`. This
  holds in a project with `branch_prefix` and `worktree_dir` set. Other projects end at the commit
  as before, and the short design says so (#56).

### Upgrading to 0.20.3

- `qualifying` now checks migration numbers only in the folders `migration_homes` lists. Before,
  it checked every folder named `migrations`. A project that relied on that without listing its
  folders must list each one.
- A project whose migration names carry more than leading digits sets `migration_number_pattern`
  (see `docs/configuration.md`).

### Upgrading to 0.17.0

0.17.0 adds the garage (see "The garage", below) and removes everything 0.16.0 kept working for
the old names. Before upgrading:

- Every old spelling in 0.16.0's table is gone: the old skill, the old script paths and verbs, and
  `init`, the old name of `/pitcall:setup`. Update CLAUDE.md files, memories and allow rules first.
  Allow rules for the old paths can then be deleted.
- A config with `bringup` or `teardown` fails until those keys are renamed `out_lap` and `in_lap`.
- A plan with a `## Waves` table fails `qualifying` until the table is renamed `## Laps`, with
  columns `Lap` and `Tasks`.
- A run started before 0.16.0, meaning a ledger in `.pitcall/wdd/`, old ledger lines or a receipt
  in `.pitcall/receipts/`, has to be finished on 0.16.0 before upgrading.
- The `solution-ready` label no longer authorizes the green-flag path. Move those issues to
  `green-flag`.

### Upgrading to 0.16.0

0.16.0 renames pitcall's commands toward F1 words. Every old name keeps working
until 0.17.0, printing one line that names its replacement.

| Old | New |
|---|---|
| skill wave-driven-development | skill `pitcall:race` |
| wdd check / ship / merge / cleanup | `race check` / `grid` / `finish` / `pack-down` |
| `plan-tasks --validate` | `qualifying` |
| wave-worktree, wdd-ledger, wdd-workspace | `lap-worktree`, `race-ledger`, `race-workspace` |
| the init command | `/pitcall:setup` |
| scripts/claim.py, scripts/block.py | `scripts/enter.py`, `scripts/red_flag.py` |
| scripts/lane.py run / status / drop | `scripts/pit.py lane` / `status` / `drop` |
| scripts/solution_ready.py, label `solution-ready` | `scripts/green_flag.py`, label `green-flag` |
| lane receipt, `.pitcall/receipts/` | pit pass, `.pitcall/pit-passes/` |
| config `bringup` / `teardown` | config `out_lap` / `in_lap` |
| plan table `## Waves` | plan table `## Laps` |

What you change yourself — pitcall edits nobody's settings:

- **CLAUDE.md, AGENTS.md and memories** that name old commands, paths or the skill: update them by the table. They keep working until 0.17.0.
- **Allow rules.** A rule matching an old path or command needs a twin for the new one, or auto mode prompts for (or blocks) the new spelling: a rule for ${CLAUDE_PLUGIN_ROOT}/skills/wave-driven-development/scripts/wdd merge * needs a `${CLAUDE_PLUGIN_ROOT}/skills/race/scripts/race finish *` twin, a rule for ${CLAUDE_PLUGIN_ROOT}/scripts/lane.py run * a `${CLAUDE_PLUGIN_ROOT}/scripts/pit.py lane *` twin, claim.py an `enter.py` twin, block.py a `red_flag.py` twin. Keep the old rules until 0.17.0, since old instructions still call the old paths.
- **Config:** rename `bringup` to `out_lap` and `teardown` to `in_lap`, or run `/pitcall:setup --force`.
- **Repos that use the `solution-ready` label:** create `green-flag` and move the labelled issues across. The old label works until 0.17.0.
- **Plans** with a `## Waves` table and **runs in flight** keep working. One case does not: a session still on 0.15.0 cannot see a pit pass written by 0.16.0, so its wdd merge refuses, which is safe. Finish a run on the version it started on, or re-run the pit lane on the new one.
- **0.17.0 removes** every alias, the old config keys, `## Waves`, the old ledger lines, the `.pitcall/receipts/` and `.pitcall/wdd/` fallbacks and the old label.

### Upgrading to 0.10.0

WDD runs the validation lane itself. Through 0.9.0 the skill named the lane run as
the human's, and listed no step for it in Phase 3 — so wdd merge, which refuses
without a receipt, could never reach one on its own. The spec is now the only human
gate: from an approved spec the skill plans, executes, runs `lane run`, and merges.

**What this changes for a project**, and the reason it is a minor bump rather than a
patch: `bringup` and `validate` now run **unattended**. If either reaches something
that must not be touched without a person watching — a shared stack, a live endpoint,
real recipients — say so in that project's config (`validate`, `outbound_allowlist`),
where the constraint is visible in a diff, rather than relying on a human being asked
first. Nothing in the plugin ever enforced that asking.

### Upgrading to 0.7.0

WDD and brainstorm scratch moved from the upstream plugin's directory name into
`.pitcall/` (`.pitcall/wdd/`, `.pitcall/brainstorm/`). There is no fallback path:
a WDD run that is in flight when you upgrade loses track of its ledger and reads
as "nothing to resume". Finish in-flight runs before upgrading.

## Project configuration

The plugin is generic: it is installed once and drives many projects, so it cannot
guess what brings your stack up or what your default branch is called. Each project
tells it, in a config file — see [`docs/configuration.md`](docs/configuration.md)
for exactly where that file lives.

It is read from the checkout you are standing in, so a linked worktree reads the
copy on its own branch: a branch that changes its validate command is tested with
that command, and the change is visible in its own diff.

Copy `pitcall.config.example.json` into place and edit it, or run `/pitcall:setup` to have
the plugin propose it for you — the command reads
[`docs/configuration.md`](docs/configuration.md) itself and executes it, key by key,
rather than restating it. If you ever see

```
pit lane: no .pitcall/config.json or pitcall.config.json in <checkout> — that is the
checkout resolved from the current directory
```

this file is what it is asking for, and `<checkout>` is where to put it.

**Every key is documented in [`docs/configuration.md`](docs/configuration.md)** — its
meaning, whether it's required, what reads it, what happens when it's absent, and how
to recognise the right value in a project that has never seen this tool.

## Claiming and filing issues

`scripts/enter.py`, `scripts/red_flag.py` and `scripts/file.py` are CLIs. A person runs them by
hand from this repository's checkout, as below; the skills also run them inside the projects
they drive, spelled `${CLAUDE_PLUGIN_ROOT}/scripts/enter.py`,
`${CLAUDE_PLUGIN_ROOT}/scripts/red_flag.py` and `${CLAUDE_PLUGIN_ROOT}/scripts/file.py` —
brainstorming's bounded endings claim their work issue with `enter`, and
the race files what its sweep did not take with `file`, and clears a block its
sweep fixed with `red_flag`:

```
python3 scripts/enter.py <issue-number> [--session <url>] [--take]
python3 scripts/enter.py --next [--milestone <name>] [--session <url>] [--take]
python3 scripts/red_flag.py <issue-number> "<on what>"
python3 scripts/red_flag.py <issue-number> --clear
python3 scripts/file.py "<title>" [--body-file <path>]
```

`enter` posts a claim comment (and applies `status_labels.ongoing`, if configured) and
cuts `<branch_prefix><issue>-<slug>` from `default_branch` — refusing if the issue
already carries a live claim, or if more than one branch matches the issue and there
is no way to tell which holds the work. `--session` records the caller's session URL
in the comment, so a later run can recognise its own claim; `--take` reclaims a claim
that reads stale. A claim that has expired but whose branch cannot be found is not
stale: its activity could not be measured, so `enter` refuses it, `--take` included,
until the branch is visible (`git fetch origin`) or a person deletes the claim
comment. The label then follows the work: `race grid` swaps it for
`status_labels.in_review` once the PR closes the issue, and `race finish` removes both
once that PR lands.

`--next` picks the issue instead of taking one: the lowest-numbered open issue nothing
holds, so the oldest work surfaces rather than starving. It judges a claim from claim comments
rather than labels — a label is skipped entirely when `status_labels.ongoing` is unset,
and survives a claim going stale — and walks lazily, so the usual cost is one lookup
rather than one per open issue. A stale claim is passed over unless `--take` is given:
naming an issue yourself and letting a selector choose which abandoned claim to take
over are different acts. `--milestone` narrows what it considers, as a filter rather
than a gate; without it an issue carrying no milestone is still a candidate.

`red_flag` marks an issue blocked: it applies `status_labels.blocked` and posts a comment starting
`blocked on: ` that says on what. The label is the state and the comment only the reason; a later
mark supersedes an earlier one. `--clear` removes the label and posts nothing, and works on a
closed issue too. **Blocking is not unclaiming:** `blocked` sits beside `ongoing` or `in_review`
and neither is touched, because a blocked issue's branch and work are real, and dropping its claim
is how a second session ends up duplicating them. `enter --next` passes over a blocked issue,
judged from its label at no extra call, and `enter <issue-number>` refuses one, `--take` included,
naming what it is blocked on until the block is cleared; a session resuming its own claim goes
through. With `status_labels.blocked` unset, `red_flag` refuses and nothing counts as blocked.

`file` opens a new issue straight into `backlog_milestone` — never
the milestone in flight. `--notes` files into `notes_milestone` instead, for a decision
that was **ruled** rather than deferred: closing a backlog issue means the work got done,
closing a note means the reason it recorded stopped being true. Sharing one milestone makes
the two indistinguishable and the backlog's open count stops meaning "work outstanding".
`--notes` is a boolean, not a milestone name, so it cannot reach the one in flight. Both
refuse loudly, rather than guess, when a key they need is missing from the config; see
[`docs/configuration.md`](docs/configuration.md).

## Filing a green-flag issue

An issue whose body already carries its own fix can be labelled `green-flag`, and
`brainstorming` will route it without a human approval gate. Two things are required, and the
second is not optional:

**The `green-flag` label.** Only a user with triage or write permission can apply one, so the
label is what authorizes an unattended run. It never asserts that the fix is correct.

**A `## Failing check` section**, whose first fenced block is a command that **fails today and
passes when the issue is done**, followed by an `Expected today:` line recording the failure as you
observed it, with the distinguishing text in backticks:

````markdown
## Failing check

```
python3 -m pytest tests/test_widget.py -q
```

Expected today: FAILS with `AssertionError: 4 != 5`
````

The heading is matched literally: `## Failing check`, that spelling and that level. `### Failing
check` and `## Failing Check` are not found, and the run refuses for want of a section rather than
explaining itself.

**The check runs without a shell** — one program plus its arguments. No pipes, redirects, `&&`,
`;` or `cd`: those are shell syntax, and a check carrying one is refused rather than run with the
operator passed through as a literal argument. An operator passed as a quoted argument
(`grep '&&' README.md`) is refused as well, because the quotes are gone by the time the check is
tested; such a check names a script instead. A check that genuinely needs a shell needs a script,
which the fenced block can name instead — a script in the project the check runs against,
`./tools/check-widget.sh`, not one from this plugin. The check is also bounded to **300 seconds**;
a check that outruns that is a refusal, because an unmeasured check is never a passed one.

`python3 ${CLAUDE_PLUGIN_ROOT}/scripts/green_flag.py <issue>` runs that command and reads the
result both ways. It **fails as recorded** → the classification is verified and the work
proceeds. It **passes** → the issue is already resolved, and it is closed as completed with the
command's output as evidence. It **fails differently**, or the backticked fragment is missing →
the run refuses, and the issue takes the ordinary path with a human. The evidence is what the
check printed on stdout, or on stderr when it printed nothing on stdout.

The three outcomes are told apart by exit status, not by reading the prose: **0** proceed, **3**
closed (printing `green-flag: closed`), **1** refused with the reason on stderr. Close is a
do-NOT-proceed outcome, which is why it is not 0.

The backticked fragment is what makes the comparison mechanical rather than a judgement, and an
`Expected today:` line without one reads as *no failure was ever observed* — which is a refusal, not
a detail.

## Prototypes

`/pitcall:prototype <what to draw>` draws a UI/UX prototype: complete HTML pages copied from
three starter templates (a plain page, an application shell, a component sheet) and styled by
one theme file that holds the project's look. `pitcall:brainstorming` offers it when a question
is clearer shown than told. Drafts are scratch under `.pitcall/prototype/`; the pages a spec
rests on are committed under `prototype/` on the work's branch. Nothing is served: a page is
opened as a file, on the machine the session runs on. Pages load Tailwind from its CDN, so
viewing one needs the internet.

## The team

A project with more work than one session can carry runs several, each with one role: a
**director** orders the work and hands approved specs out, a **brainstormer** writes those specs
with you, and **racers** each take one spec to a landed pull request.

```
/pitcall:director
/pitcall:brainstormer
/pitcall:racer 1
```

Each command reads the project's team folder — its `RULES.md` and the last session's handover —
and resumes from it, except that a racer reports its line in the director's handover and waits
for the director. The folder is per project and lives outside the repository;
`python3 ${CLAUDE_PLUGIN_ROOT}/scripts/team.py set <folder>` records where it is on this machine.

[`docs/team.md`](docs/team.md) covers how work moves between the three, the usage-budget rules,
the folder's files, and why a racer has to be cleared by hand after each race.

## The circuit

Decisions are recorded issue by issue, which is a log. The circuit is the other half: a tracked
description of the project as it stands, so a spec written three issues later does not contradict
a ruling nobody remembered. It is an index, `circuit.md`, read in full, and one file per area
under `sectors/`, read only when the work touches that area.

A ruling can be changed. The session first lists everything that cites it, the work changes
all of it, and a reference replaced whole goes into `retired.md`, which `circuit.py check`
enforces: see "When a decision changes" in [`docs/circuit.md`](docs/circuit.md).

`/pitcall:circuit` starts one: it sets `circuit_dir` in the project's config, writes the starter
files and fills them from what the project already records. The script underneath:

```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/circuit.py init     # starter files, never overwriting
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/circuit.py check    # every sector listed, nothing over its size cap, no retired reference cited
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/circuit.py cites '#74'   # everywhere a decision is cited
```

`/pitcall:spec-review` checks a spec against it, and the race's final review checks that a branch
which made one of its statements false also corrected it. [`docs/circuit.md`](docs/circuit.md)
covers what belongs in it and who updates it.

## The garage

On a personal GitHub account a self-hosted runner belongs to one repo, so runners divided across
repos sit idle in one while jobs queue in another. The garage is one pool of runners on one machine
that serves every repo that joins it: a pitcall user service (systemd on Linux, launchd on macOS)
polls the joined repos for queued jobs and registers a one-job runner for whichever repo's turn it
is. It is off until you start it:

`python3 ${CLAUDE_PLUGIN_ROOT}/scripts/garage.py init|start|stop|status|join|leave|boost|unboost`

In a session, `/pitcall:garage <init|join|exit|boost|unboost|status>` runs the same commands;
`join` shows what joining means before it asks.

[`docs/garage.md`](docs/garage.md) covers the token it needs, the machine config, the Docker and
LXD recipes, joining a repo, what `status` shows, and the acceptance check to run on a real
machine.

## The parallel-hazard checker

Branches worked in parallel can each be green and still break each other once both land: two
migrations claiming one number, a submodule pointer moved backwards or sideways, generated output
committed by force. The checker compares what the branch changed against its base:

`python3 ${CLAUDE_PLUGIN_ROOT}/scripts/parallel_hazards.py [--base REF] [--check NAME]...`

- `migrations` — an added migration in a `migration_homes` folder may not reuse a number on the
  base, sit at or below the highest number there when it was added, or share a number with another
  file in the same change.
- `submodules` — every submodule pointer the branch moves must move forward.
- `never-commit` — no path listed in `never_commit_paths` may arrive in a commit.

`--base` defaults to `origin/<default_branch>`; `--check` is repeatable and defaults to all three.
Every run prints which lists it enforced. Exit 0 means every check passed, 1 a violation, 3
`NO VERDICT` (the checker could not establish an answer: a missing base, a shallow history, an
unreachable submodule commit), and 2 a usage or config error. It never passes on what it could not
establish. [`docs/configuration.md`](docs/configuration.md) describes the keys it reads.

In a GitHub workflow, use the action; it fetches the base branch for you:

```yaml
- uses: actions/checkout@v4
  with:
    submodules: recursive   # only when the repository has submodules
- uses: fendyjong/pitcall/.github/actions/parallel-hazards@<commit SHA>
  if: github.event_name == 'pull_request'
```

It reads `migration_homes`, `migration_number_pattern` and `never_commit_paths` from the
repository's `.pitcall/config.json` and needs `python3` and `git` on the runner. A default,
shallow checkout is enough: the action completes the history itself. Do not call the script
from a step you wrote by hand: without the fetch there is nothing to compare, and the gate can
only say `NO VERDICT`.

## License

Licensed under the MIT License — see `LICENSE`. This plugin vendors skills from an
upstream open-source project under the same license; see `ATTRIBUTION.md` for what was
taken and how it was adapted.
