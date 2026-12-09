# The team

One session can take a spec to a landed pull request on its own. A project with more work
than that can run several sessions at once, each with one role:

| Session | Started with | Does | Never does |
|---|---|---|---|
| **director** (one) | `/pitcall:director` | finishes every approved spec: orders the work, hands approved specs to racers, plans what races in parallel, calls turns on shared resources, tracks the usage budget, writes the handover | brainstorm, write or split a spec, write code, race |
| **brainstormer** (one) | `/pitcall:brainstormer` | advances the project with you: writes complete specs, reviews each one, splits an issue too large for one spec into sub-issues, approves a follow-up under delegation, hands an approved spec to the director | race, assign work to racers, plan the parallel work |
| **racer N** | `/pitcall:racer N` | races one approved spec at a time with `pitcall:race`, exactly as the director instructs | pick work, brainstorm, change a spec |

A racer is a session. A *driver* is a subagent a race starts to implement one task, so a
racer starts drivers and is not one.

Name each session after its role (`director`, `brainstormer`, `racer 1`, …) before you
run its command: the sessions message each other by those names.

## How work moves

1. The director chooses which issue is brainstormed next.
2. The brainstormer first asks whether the issue is too large for one spec. If it is, it
   splits it into sub-issues, and each one is brainstormed with you on its own. Otherwise
   it writes the spec with you as a comment on the issue, runs
   `/pitcall:spec-review` on it, where a reader who was not in your conversation reads it,
   and asks for your approval. A follow-up whose every
   answer already comes from the project description, the circuit or a spec you approved
   it approves itself, marked `approved by the brainstormer (delegated)`.
3. The brainstormer claims the issue, makes its worktree, and hands the director the
   issue, the spec link and version, the worktree and branch, and what the racer must know.
4. The director gives it to a free racer, at the same time as every other approved spec
   that touches separate files and depends on nothing unlanded. It takes each spec as
   handed over and never splits or changes one. Each racer races its issue and lands it.
   A spec set back to draft, because you changed a ruling it rests on, waits until you
   approve it again.
5. The racer reports the pull request and every follow-up issue to the director. The
   director tells you the racer is ready to be cleared.
6. You run `/clear` in that racer and then `/pitcall:racer N` again. One session cannot
   clear another, and a racer cannot clear itself.

A racer's question about the spec goes to the director, who passes it to the brainstormer.
So do the places where its plan found that the spec does not fit the code, and its first
whole-branch review. A mismatch the code settles does not stop the race: the plan follows
the code and the brainstormer amends the spec. One that needs a decision stops the race
before its first lap. Nobody stands in for the brainstormer here: with none running, the
director tells you that the team needs one, and such a race does not land before one has
answered. After that review the racer repairs on its own only what its branch
broke. Everything else it would fix (the sweep) or ask (a design fork) waits for the
brainstormer's answer; the brainstormer answers from the approved spec and the circuit,
brings you what they do not settle, and writes any amendment to the spec itself.
You approve every spec except a delegated follow-up, and each of those is named to you in
the next briefing. Everything after the spec runs without asking you, except what your
`RULES.md` reserves for you. Your `RULES.md` can narrow the delegation or withdraw it.

**The whole team must be complete.** Nobody stands in for a role that has no session: no
session does another role's work, and you are not asked for the answer the missing role
would give. A missing role stops only the work that needs it, and the session that notices
tells you which role to start.

| Missing | Waits | Carries on |
|---|---|---|
| the brainstormer | a racer's question, plan message or first whole-branch review that needs an answer (the director holds each and passes it on); every new spec | a race with nothing to ask |
| the director | handing an approved spec over, choosing the next issue, anything a racer would send it, a race's pull request and its merge | the spec being written; a race, up to its pull request |
| every racer | an approved spec | brainstorming |

Two things are still asked of you in a racer's own session: a ruling that would weaken a
security check, and a destructive action. A project that wants a stand-in says so in its
`RULES.md`.

When the work drifts (off track, sidetracked, or no longer serving the project's vision or
goal), the brainstormer brainstorms it with you before anything else is specified in that
direction. The director reports drift it sees and does not correct course itself.

The team works from the project's **circuit** when it has one ([`circuit.md`](circuit.md)):
the brainstormer reads it before each spec and writes the spec's rulings into it, spec
review checks the spec against it, and the race's final review checks the branch kept it
true.

## The usage budget

You read the usage meter and tell the director the number.

- **Below 90%** racers race in parallel.
- **At 90%** the director pauses every racer at a safe point, then races one at a time
  until the meter reaches 99–100%: first the races in flight, the one closest to a landed
  pull request first, then approved specs not yet started, the smallest first. If the
  limit arrives mid-race, the least work is left half-done.
- **From 90%** the director keeps its handover current after every operational change,
  and the brainstormer keeps its own current whenever it leaves new judgement.
- **At 99–100%** both handovers are already final.

Your `RULES.md` can set other numbers.

## The team folder

What the sessions share between one session and the next is kept in one folder per
project:

| File | Written by | Holds |
|---|---|---|
| `RULES.md` | you; a session writes in an answer you gave | this project's own rules: the board, what only one racer may use at a time, what is reserved for you, the rules a racer must carry |
| `HANDOVER-director.md` | the director | the `command:` mark, then the state of the default branch, one line per racer, the order of work, approved specs waiting |
| `HANDOVER-brainstormer.md` | the brainstormer | the `command:` mark, then how you want to be worked with, what was approved, where each unfinished spec stands, changed decisions that have not landed |

A racer writes no handover. It resumes from its race ledger and its worktree, the ones
the director names.

**The folder is outside the repository.** A git-ignored folder inside the checkout exists
only in the checkout that made it, and racers work in linked worktrees, where it would be
missing. `team.py set` refuses a folder inside the checkout for that reason.

**The path is recorded per machine**, in `~/.config/pitcall/team.json`, keyed by the
repository's `owner/name`. It is not a key of `.pitcall/config.json`, which is committed
and shared by every machine. On a second machine the folder starts empty unless you copy
or sync it yourself; pitcall does not.

```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/team.py set <folder>     # record it, write a starter RULES.md
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/team.py where            # which folder, and what is in it
```

`set` never overwrites a `RULES.md` that is already there. `/pitcall:setup` offers to run
it, and a role command that finds no folder asks you for one.

## What a fresh session does

Each role command runs `team.py where` and reads the folder without being told:

| It finds | It does |
|---|---|
| the folder and a handover its command wrote (current) | reads `RULES.md` and the handover, checks them against the live state, and resumes; a racer reports its line in the director's handover and waits for the director |
| the folder and a handover an older command wrote | follows the command, reads the handover as a report of state, checks it against the live state, and rewrites it before other work |
| the folder, no handover | reads `RULES.md` and starts as the first session of its role |
| no folder recorded (exit 3), or a recorded folder that is not there (exit 4) | asks you which folder to use; a racer stops and tells you instead |

A command's argument can name another folder for one session.

## Where the rules live

The commands carry what is true of the role in any project. `RULES.md` carries what is
true of your project. Where a line of `RULES.md` conflicts with a command or repeats it,
the session asks you once and holds only that point until you answer. It writes your
answer into `RULES.md`: a line marked `(confirmed <date>)` wins over the command from then
on, and a line you drop is deleted. Remove the mark from a line to be asked about it
again.
