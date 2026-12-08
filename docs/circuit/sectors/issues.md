# Sector: issues

Claiming, blocking and filing issues, and the green-flag path. Read when work touches
`scripts/enter.py`, `scripts/red_flag.py`, `scripts/file.py`, `scripts/green_flag.py` or
`scripts/tracker.py`.

## Rulings

- `enter` claims with a comment and cuts `<branch_prefix><issue>-<slug>` from
  `default_branch`; it refuses an issue with a live claim, or one where more than one branch
  matches and nothing tells which holds the work. (README.md)
- Work on a claimed issue happens on its claimed branch: a session already standing in a
  worktree on another branch adopts the claimed branch instead of working where it stands.
  (#53)
- The claim comment (`claimed by <session>`) and `claim_expiry_hours` keep their form across
  versions, so a claim made before an upgrade is still recognised. (#58)
- A claim is judged from claim comments, not labels: a label is absent when
  `status_labels.ongoing` is unset, and survives a claim going stale. (README.md)
- An expired claim whose branch cannot be found is unmeasured, not stale: `enter` refuses it,
  `--take` included, until the branch is visible or a person deletes the claim comment. (#26)
- `enter --next` takes the lowest-numbered open issue nothing holds, so the oldest work
  surfaces rather than starving. It passes a stale claim over unless `--take` is given,
  because naming an issue yourself and letting a selector choose which abandoned claim to take
  are different acts. (README.md)
- The status label follows the work: `race grid` swaps `ongoing` for `in_review` once the PR
  closes the issue, and `race finish` removes both once the PR lands. (README.md)
- Blocking is not unclaiming: `red_flag` adds the blocked label beside the claim and touches
  neither, because dropping a blocked issue's claim is how a second session duplicates its
  work. The label is the state; the `blocked on:` comment is only the reason. (README.md)
- `enter` refuses a blocked issue, `--take` included, until the block is cleared; a session
  resuming its own claim goes through. With `status_labels.blocked` unset, nothing counts as
  blocked. (README.md)
- `file` files into `backlog_milestone`, never the milestone in flight. `--notes` files into
  `notes_milestone`: a decision that was ruled, closed when its reason stops being true, kept
  apart so the backlog's open count still means work outstanding. (README.md)
- A missing config key these scripts need is a loud refusal, never a guess. (README.md)
- The `green-flag` label is what authorizes an unattended run, because only a user with triage
  or write permission can apply it; it never asserts the fix is correct. (README.md)
- A green-flag issue must carry a `## Failing check` section, matched literally, whose command
  fails today and passes when done, with an `Expected today:` line holding the failure's
  distinguishing text in backticks. Without the backticked fragment no failure was ever
  observed, which is a refusal. (README.md)
- The `## Failing check` section ends at the next level-1 or level-2 heading outside a code
  fence; its command and its `Expected today:` line are read from inside it only. (#29)
- The check runs without a shell, one program and its arguments, bounded to 300 seconds; an
  unmeasured check is never a passed one. (README.md)
- A check whose program is `cd`, or that carries a shell operator as a whole argument, quoted
  or not, is refused. (#29)
- `green_flag.py`'s outcomes are told apart by exit status: 0 proceed, 3 closed as already
  resolved, 1 refused. Close is a do-not-proceed outcome, which is why it is not 0. (README.md)
- The closing comment carries what the passing check printed on stdout, or on stderr when
  stdout was empty; a failing check is matched against both streams. (#85)

## How it is built

- Each script is a CLI a person runs from this checkout and a skill runs inside the project it
  drives as `${CLAUDE_PLUGIN_ROOT}/scripts/<name>.py`. `scripts/tracker.py` is their shared
  GitHub layer.
