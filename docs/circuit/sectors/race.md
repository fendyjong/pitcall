# Sector: race

The skill that takes an approved spec to a merged PR, its scripts and the pit lane. Read
when work touches `skills/race/`, `scripts/pit.py`, `scripts/lane_config.py` or a plan's
format.

## Rulings

- Conflicts are prevented at planning time, not resolved at merge time: within a lap, tasks
  have disjoint file sets and none depends on a sibling, so merges are clean by construction
  and their order does not matter. (skills/race/SKILL.md)
- Three phases in order: plan and validate, execute, finish and pack down. Phase 2 never
  starts on a plan that has not passed qualifying, and Phase 3 never on a lap that has not
  integrated. (skills/race/SKILL.md)
- Each task goes to a driver with an isolated context, so the controller's own context is kept
  for coordination. (skills/race/SKILL.md)
- The human owns the spec, and that is the only automation boundary: from an approved spec
  the race runs unattended through planning, execution, the pit lane and the merge. It does
  not pause to check in between tasks or laps. (skills/race/SKILL.md)
- A merge needs no human permission because `race finish` is bound by a pit pass pinned to the
  exact commit, which is stronger evidence than asking. (skills/race/SKILL.md)
- `race finish` refuses a PR whose head does not contain the freshly fetched base, measured
  with git, so the refusal holds in a project with no up-to-date rule; the remedy is to merge
  the base in, never rebase. (#95)
- A bounded change that ends directly still finishes like a race: a work issue and its
  claimed branch, a full-branch review whose verdict chain covers the head, the pit lane,
  `race finish` and `race pack-down`, each with `--direct` in place of the plan file. Only
  the plan, the laps and the ledger are skipped, and the approved short design covers the
  merge. (#56)
- In a project that lacks `branch_prefix` or `worktree_dir`, or has no config, a direct
  change ends at the commit and its short design says so. (#56)
- A project that must not be reached unattended says so in its own config (`validate`,
  `outbound_allowlist`), where it shows in a diff, not in a habit of asking.
  (skills/race/SKILL.md, README.md)
- The race interrupts only for: a finding with no reproduction that would contradict the
  plan, a genuine design fork, an unresolvable BLOCKED or a validation failure implying the
  spec is wrong, a plan so broken every path is a guess, a decision its plan found where the
  spec does not fit the code, the one batched question after final review #1, and a ruling
  that would weaken an auth, tenancy or secrets check or do something destructive or
  irreversible. (skills/race/SKILL.md, #136)
- While it plans, the race holds the spec against the code it builds on, brought up to date
  first, once. A mismatch the code settles never stops it: the plan follows the code, says so
  in its Global Constraints, and the spec is amended to match. One that needs a decision
  stops the race before the first lap: "1a", on a mismatch the code settles. The plan
  records that the check ran even when it found nothing, and the ledger copies that:
  "all A", on when the racer reports. (#136)
- A reviewer finding backed by a working reproduction is resolved without asking, even against
  the plan's text; a rebuttal needs a demonstration too. Every ruling is a ledger line.
  (skills/race/SKILL.md)
- The ledger exists because conversation memory does not survive compaction: after a context
  loss, trust the ledger and `git log` over recollection. A task carrying `Task <N>: complete`
  is never re-dispatched. (skills/race/SKILL.md)
- The ledger is the run's evidence: never rewritten and never moved mid-run; a stop marker is
  resolved only by a later line for the same subject. (#58, skills/race/SKILL.md)
- A resume given a worktree reads only that worktree's ledger and never falls back to
  scanning the others; with none given, the scan is unchanged. (#80)
- `scripts/race-ledger` is the one parser of the ledger's line formats, and the skill's
  example is fed through it by the tests, so the two cannot drift. (skills/race/SKILL.md)
- `qualifying` is a script separate from `race`, because it judges a plan before any run or
  ledger exists. (#58)
- `qualifying` checks migration numbers only in the folders a project lists in
  `migration_homes`, and reads the number from a file name with the project's
  `migration_number_pattern` (unset: the leading digits); the plugin holds no stack's naming
  scheme. (#79)
- `parallel_hazards.py` in the plugin's scripts folder is the gate for what parallel
  branches break: a reused or undercut migration number, a submodule pointer that does not
  move forward, and a path listed in `never_commit_paths`. It reads `migration_homes` and
  `migration_number_pattern` through the same function as `qualifying`. (#108)
- The checker never passes on what it could not establish: an unreadable base, a missing
  merge base or a submodule history it cannot complete is `NO VERDICT`, a non-zero exit
  worded apart from a violation. (#108)
- In CI the checker runs through the composite action in `.github/actions/parallel-hazards`.
  The action fetches the base branch itself and completes a shallow checkout before the
  checker runs, so one `uses:` line cannot be written wrong; pitcall's own CI runs it against
  planted violations and asserts that each fails. (#109)
- The pit lane's lock, queue and guard files keep their `lane.*` names, so two plugin
  versions on one machine share one lock. (#58)
- The pit lane takes a machine-wide mutex; waiting for it is scheduling, not a decision.
  (skills/race/SKILL.md)
- A run whose `validate` is `null` never writes a pit pass, so nothing downstream can treat it
  as validated. (docs/configuration.md)
- Artifacts are handed over as file paths, never pasted through the controller's context.
  (skills/race/SKILL.md)
- `race` shows gh's stderr only when the gh call fails, as `scripts/tracker.py` does; a
  successful call's stderr is dropped, so what gh prints for agents never reaches the session
  as content. (#82)
- `race grid` reports every closing keyword in the PR body or the branch's commit messages
  that it did not add; it never strips or rewrites one, and the racer reopens an issue such a
  keyword closed against the spec. (#45)
- `race-workspace` alone computes the workspace directory; a test fails when the race skill
  or a script's header comment names a different directory under `.pitcall/`. (#35)

## How it is built

- `skills/race/SKILL.md` is the controller's instructions; its prompts brief drivers and
  reviewers.
- `skills/race/scripts/`: `qualifying` validates a plan, `race` runs Phase 3
  (`check`, `grid`, `finish`, `pack-down`), `race-ledger` parses the ledger, `lap-worktree`
  and `race-workspace` place the worktrees and scratch, `project-config` reads config values.
- `scripts/pit.py` is the pit lane (`out_lap` then `validate`, writing a pit pass on success);
  `scripts/lane_config.py` loads and checks the config.
- Phase 3 is a script rather than a menu of steps. (skills/race/SKILL.md)
