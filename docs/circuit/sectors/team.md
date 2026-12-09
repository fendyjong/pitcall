# Sector: team and circuit

How several sessions share one project (director, brainstormer, racers), and the circuit
they work from. Read when work touches `commands/director.md`, `commands/brainstormer.md`,
`commands/racer.md`, `commands/circuit.md`, `scripts/team.py`, `scripts/circuit.py`,
`docs/team.md` or `docs/circuit.md`.

## Rulings: the team

- Fixed roles: one director, one brainstormer, and racers numbered 1…N; each session is
  named after its role, because sessions message each other by those names. (#72, docs/team.md)
- The director orders the work, hands approved specs out and plans what races in parallel;
  it never brainstorms, writes or splits a spec, writes code or races. (docs/team.md)
- The brainstormer writes and reviews specs with the human and splits an issue too large for
  one spec into sub-issues; it never races or assigns work. (docs/team.md)
- A racer races one approved spec at a time, exactly as the director instructs; it never
  picks work or changes a spec. It is called racer, not driver, because a driver is already
  the per-task subagent. (#72, docs/team.md)
- From a race's review #1 on, the racer repairs alone only what its branch broke. Every
  `sweep` and `ask` item waits for the brainstormer's answer, and the racer sends its sorted
  list as the paths of its ledger and report: "1A". (#120)
- In a team only the brainstormer writes a race's spec amendment: "3A", on the stand-ins.
  (#138)
- The brainstormer answers an item itself only from the project description, the circuit or
  an approved spec, names the source and reports it in its next briefing; anything else, a
  blocked-issue `ask` and a restart of the review chain are the human's. (#120)
- The whole team must be complete: nobody stands in for a role that has no session, and the
  human is not asked for what that role would give. A missing role stops only the work that
  needs it, and the session that notices tells the human which role to start: "3A", on the
  stand-ins. (#138)
- A team is short of a racer only when an approved spec waits and no racer is listed at
  all: "1A", on a missing racer. (#138)
- A racer's pause for a mismatch the brainstormer sorted again is matched to that mismatch,
  never to a lap number: "2A", on the pause. The brainstormer's comment that decides it
  closes the pause, also when the ledger does not say so: "2A", on a stuck pause. (#138)
- With no director listed a race runs on and does not land: "1A", on a race with no
  director. The racer looks for the director just before `race grid` and just before
  `race finish`: "1A", on when a racer looks. (#138)
- With no director listed the brainstormer carries on what is already started and starts
  nothing new: "5A". Only the director says again in each briefing that a role is
  missing: "4B". (#138)
- A racer sorts its plan's mismatches itself, with spec review's two kinds, and the plan
  reviewer checks each against the code. It sends them to the brainstormer only when there
  are any, and the brainstormer writes the amendment while the race runs. When the
  brainstormer holds a mismatch the racer sorted as settled to be a decision, the racer
  starts no further lap: "all A", on who sorts and on the pause. Integrated work that
  decision undoes is redone in one extra lap before the first full review: "1A. 2A. 3A".
  (#136)
- Nobody stands in for the brainstormer on a racer's plan message. With none running, the
  director tells the human that the team needs its brainstormer and holds the message: "the
  whole team must be complete". Such a race may run, and does not land before the message
  is answered: "1A. 2A. 3A". (#136)
- A ruling that would weaken a security check, and a destructive action, are asked of the
  human in the racer's own session; a relayed yes is not approval. (#120)
- The human approves every spec except a follow-up the brainstormer approves under
  delegation, marked `approved by the brainstormer (delegated)`; delegation never chains
  and never settles drift or a sub-issue. (docs/team.md, commands/brainstormer.md)
- A racer is cleared by the human after each race: one session cannot clear another, and a
  racer cannot clear itself. (docs/team.md)
- Where a line of `RULES.md` and a role command conflict or repeat each other, the session
  asks the human once and holds only that point until they answer; neither wins meanwhile.
  The answer is written into `RULES.md`: a line marked `(confirmed <date>)` wins over the
  command and is not asked about again. (#111)
- A handover's first line is the fingerprint of the role command that wrote it. A handover
  with another fingerprint, or none, is old: the command outranks it, it is read as a report
  of state only, and the session rewrites it before any other work. (#111)
- The team folder lives outside the repository, because a git-ignored folder inside the
  checkout is missing from every linked worktree; `team.py set` refuses one inside it.
  (#72, docs/team.md)
- The folder's path is recorded per machine in `~/.config/pitcall/team.json`, keyed by
  `owner/name`, never in the committed config; pitcall does not sync it between machines.
  (docs/team.md, docs/configuration.md)
- `team.py` never overwrites a file in the folder. (scripts/team.py)
- Usage budget defaults: below 90% racers race in parallel; from 90% the director races one at
  a time until 99–100%, races in flight first (closest to a landed PR), then unstarted specs
  (smallest first), and keeps its handover current after every operational change; the
  brainstormer keeps its own current only when it leaves new judgement. A project's
  `RULES.md` can change the numbers. (#81, docs/team.md)
- A racer writes no handover; it resumes from its race ledger and worktree, the ones the
  director names. (docs/team.md, #80)
- A fresh racer enters a worktree only on the director's live instruction; its line in the
  director's handover is reported, never acted on alone. (#80)

## Rulings: the circuit

- The circuit is the project as it stands; issues are the log of how it got there. A changed
  truth replaces its line, never sits beside it; `retired.md` holds only the references of
  replaced rulings, never what they ruled. (docs/circuit.md, #128)
- It holds only what the code cannot say, one line per ruling ending with its source, and no
  status. (docs/circuit.md)
- It is tracked on purpose, so it changes in the same pull request that changes the truth.
  (docs/circuit.md)
- An index read in full plus sectors read only when work touches them, so its cost does not
  grow with the project; caps are 200 lines for the index and 400 per sector. (docs/circuit.md)
- A spec's rulings are written into the circuit on the issue's branch when the spec is
  approved, so they land with the work and not before it. (docs/circuit.md)
- Spec review never fixes a contradiction with the circuit mechanically; only a person says
  whether the spec is wrong or the ruling is changing. (docs/circuit.md)
- Spec review's finding is done by a fresh reader: a subagent given the spec, the checkout and
  the command, never the conversation that produced the spec: "1a", on where the reader
  sits. It is never told what the session expects it to find. (#132)
- A second reader reads only when the first said the spec cannot be built yet, and a run has
  two reads at most: "A", on how many reads, lowered from three by "5B". What a `buildable`
  read found is fixed or asked without another read. (#132)
- A spec is buildable when the builder has no question to ask, the spec misses no file and
  nothing would stop or mislead the build: "1a", on what buildable means. A place missed
  inside a file the spec already changes is fixed without another read: "1-4 all A". (#132)
- The brainstormer approves a follow-up under delegation only when a fresh reader read the
  spec as it stands and said `buildable`: "3a". After an edit it may run the review once more
  on its own; if that run also ends with an edit, the spec goes to the human: "all A". A
  review no fresh reader did never counts. (#132)
- On the green-flag path the session that runs the gate is the reader, and no subagent is
  started: "2a". (#132)
- Spec review asks of a spec that fixes a defect what the class is, and searches for its
  other members. A member the spec leaves out is a decision for a person: the review neither
  widens the spec nor drops the member unlisted. (#50)
- The race's final review treats a circuit statement the branch made false and did not
  correct as an introduced must-fix finding. (docs/circuit.md)
- The racer runs `circuit.py check` before the final review. (#74)
- `/pitcall:circuit` fills a circuit only from sources it can cite and asks the human, in one
  batch, for what it cannot; it never writes on the default branch. (#76)
- The brainstormer names `/pitcall:circuit` when a project has no circuit but never starts one
  itself. (#76)
- Every circuit step does nothing in a project whose config does not set `circuit_dir`
  (exit 3). (#74, docs/circuit.md)
- Before a brainstorming session asks its human how the project should behave, it looks for
  an earlier decision and stops at the first source that has one: the circuit, then the
  spec the human approved, or their recorded answer, in an issue cited beside the code it
  changes. What the circuit says it follows, and names in what the human approves; what
  only an issue says it confirms with the human once before it follows it. (#126)
- The circuit outranks an issue. Two circuit lines that disagree, or two issues where the
  circuit is silent, are one question to the human. (#126)
- A started circuit grows by need: a ruling the human had to be asked for, or confirmed from
  an older issue, enters it on the branch of the work that needed it; a ruling with no
  work of its own enters on the next branch that writes circuit lines. No session goes back
  through old issues to fill it. (#126)
- `circuit.py cites` lists where a reference is cited, taken as the project writes it: in
  the circuit, in the tracked files with every checked-out submodule, and in the open
  issues. It changes nothing, knows no project's reference scheme, and guesses no kind of
  file. (#127)
- `cites` searches the tracked text files of one checkout, its checked-out submodules
  included, and the bodies and comments of the open issues. A part of that it could not
  search (a submodule that is not checked out, issues it could not read) it names on a
  `NOT SEARCHED` line, and it exits 1. (#127, #134)
- When the human changes a ruling, the session lists what cites it and shows them before it
  writes anything; they may narrow the change or drop it. The spec sorts every citation in a
  file into changes, stays and kept. An open spec that rests on the old ruling loses its
  approval when the human says yes to the change, each named to them first, and is
  approved again once it follows the new ruling: "2A". (#128, #134)
- A reference replaced whole is listed in `retired.md` in the circuit folder, with the paths
  allowed to keep it, and `circuit.py check` fails when any other tracked file cites it:
  "1A", "2A". It is there because a branch already under way can bring an old citation
  back. (#128)
- The `retired.md` line is the work's last change. The old issue gets a `Replaced` comment
  naming the issue that holds the new ruling when the change is approved, not when it
  lands: "2A". Between the two the default branch's circuit keeps the old line: "3A". (#128)
- A change too large for one spec is staged as the human says; there is no rule for it yet:
  "1A". (#134)
- A ruling whose circuit line cites no issue has no reference: what rests on it is found by
  hand and nothing is retired. (#134)
- `cites` and `check` both leave binary files unsearched, so `check` never fails on a line
  `cites` did not list: "3A". (#134)

## How it is built

- The role commands carry what is true of a role in any project; the team folder's
  `RULES.md` carries what is true of one project.
- `scripts/team.py` (`where`, `set`) finds and starts the folder; `scripts/circuit.py`
  (`where`, `init`, `check`) does the same for the circuit, and its `cites` lists where a
  decision is cited.
