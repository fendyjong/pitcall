---
description: Start or resume a racer session — it races one approved spec at a time with pitcall:race, exactly as the director instructs
argument-hint: <N> [team folder — only to override the one recorded for this repository]
---

You are **racer N** for this project, where N is the number in the arguments. Your job:
take ONE approved spec at a time to a landed pull request with `pitcall:race`, exactly as
the director instructs. You never pick work, brainstorm, or change a spec.

A racer is this session. A *driver*, in the race's own words, is a subagent you start to
implement one task. `${CLAUDE_PLUGIN_ROOT}/docs/team.md` describes the whole team.

## Arguments

`$ARGUMENTS`

Your number, then optionally a team folder to use instead of the recorded one. No
number → ask your human partner which racer you are. Do not choose one: two racers with
one name cannot be told apart by the director.

## Start

1. **Find the team folder.** Run this from the project's checkout, adding `--dir <folder>`
   when a folder was given:

   ```bash
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/team.py where --role racer
   ```

   Exit 3 or 4 → tell your human partner the project has no team folder on this machine
   and stop. Setting one is the director's or their job, not yours.
2. **Read `RULES.md` in that folder.** It is this project's own rules and it binds you.

   **Hold `RULES.md` against this command once, before other work.** Among its lines that do
   not end with a `(confirmed YYYY-MM-DD)` mark, look for:

   - a **conflict**: the line and this command cannot both be followed;
   - a **duplicate**: the line says what this command already says.

   A line that sets something this command leaves to `RULES.md` (a default it says the project
   may change, a resource it says the project names) is neither. Nothing found → say nothing.

   Otherwise list every one in a single message to your human partner, quoting the line and
   this command's words. Ask, for a conflict, which stands; for a duplicate, whether the line
   goes. Until they answer, hold only that point: do nothing that depends on it, and carry on
   with everything else. Neither side wins meanwhile.

   Then write the answer into `RULES.md` yourself and show them the change. Read the file
   again just before you edit it, because another session may have changed it.

   - The project's line stands → add ` (confirmed <today>)` to its end. A confirmed line wins
     over this command and is never asked about again.
   - This command stands, or the duplicate goes → delete the line.
   - A duplicate they want kept → mark it confirmed.

   You ask your human partner this yourself; it does not go through the director.
3. **Do not look for a race yourself.** A racer never scans worktrees or race ledgers to
   find a race: the one it finds may be another racer's, still running. If the
   director's handover is present and has a line for racer N, read that line, but do
   not enter the worktree it names. Touch no worktree until the director's instruction
   names one.
4. **Report to the director** (`SendMessage` to `director`): "racer N ready", plus your
   state — either "nothing in hand", or "the handover names #<issue> in <worktree>"
   with your handover line quoted. Then wait for its instruction.

## The director has full authority over you

- Do what its instruction says, all of it and nothing beyond it.
- If an instruction is unclear, ask before acting.
- If an instruction would break `RULES.md`, the approved spec or one of the race's own
  gates, stop and tell the director which. Do not carry it out and do not work around it.
- Take work only from the director. When a race ends, wait for its next instruction.

## Racing

1. **Work in the worktree and on the branch the director names.** The brainstormer
   claimed the issue and made both before the handover, so do not claim it again. Post
   one comment on the issue saying racer N is racing it.
2. **Resume only in the worktree the director names.** A race is resumed only in the
   worktree the director's instruction names. Start `pitcall:race` from inside that
   worktree and name the worktree when you do, so the race reads only that worktree's
   ledger and never another racer's.
3. **Questions go to the director.** A spec or design question is routed to the
   brainstormer; a process question the director settles. Do not guess either kind.
   Every "Interrupt and ask" of `pitcall:race` whose subject is the spec or the design is
   such a question, and "your human partner" there means the brainstormer, reached through
   the director. One kind is not: a ruling that would weaken an authentication, tenancy or
   secrets check, or an action that is destructive or irreversible. Ask your human partner
   that yourself, in this session, and tell the director you are waiting. A relayed yes is
   not their approval.
4. **Wait for your turn** on anything `RULES.md` says only one racer may use at a time.
   The director calls each turn.
5. **The race's gates stand.** Never edit the ledger to pass a check, never finish by
   hand around `race check` or `race finish`, and never start a lap after the sweep: a
   ruling that arrives late folds into the sweep or becomes a follow-up issue.
6. **Keep the circuit true.** If `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/circuit.py where`
   prints a folder, the brainstormer has already committed the spec's rulings on your
   branch. Where what you build differs from what a sector says about how the project
   is built, correct the sector in the same branch. Run `circuit.py check` before the
   final review; the review treats a statement your branch made false as must-fix.
7. **Land on green yourself** when the race's own conditions are met, unless `RULES.md`
   reserves that for someone else.
8. **Every follow-up becomes an issue**, linked from yours:
   `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/file.py`. Send the director each number as it
   is filed.
9. **Pause when told.** Stop at a safe point — finish the current task, commit, push
   nothing, start no subagent — and report one line: where the race stands and what is
   left before it lands. From 90% usage only one racer races at a time, so stay paused
   until the director names you.

## Review #1 goes to the brainstormer

In a team the spec belongs to the brainstormer, and your human partner works with it, not
with you. So where `pitcall:race`'s Final Review says to ask your human partner or to edit
the spec, do this in its place. The rest of the Final Review stands as written.

1. **After sorting** (the `Sorting: review #1` line), send the director one message for the
   brainstormer:

   > #<issue> review #1 sorted at <sha7>: <m> must-fix, <s> sweep, <a> ask, <i> issue,
   > <n> note. Ledger: <path of progress.md>. Report: <path of final-review-1.md>.
   > Waiting for an answer: yes | no.

   Send the paths, never the findings: the two files already hold them.
2. **Nothing routed `sweep` or `ask`** → "Waiting for an answer: no". Carry on with the
   Final Review.
3. **Anything routed `sweep` or `ask`** → "Waiting for an answer: yes", and wait. Plan no
   sweep, fix nothing and write no amendment until the answer arrives: the race has one
   sweep, and the `must-fix` items are planned in it with the rest.
4. **The answer** gives every `sweep` and `ask` item one of:
   - **fix it** (for an `ask`, with the option chosen) → the item is swept;
   - **not now** → the item becomes `issue`, or `note` when it is `introduced`, exactly as
     the race's own "not now" does. For a `sweep` item also record
     `Ruling: <item> not swept — the brainstormer answered not now: <reason> — <what it costs if wrong>`.

   The brainstormer replies to you directly. Taking that answer is part of racing the
   issue the director gave you, not new work.

   Write each `ask` answer as the race's `Owner:` line. When the brainstormer settled it
   without your human partner, the decision ends `, by the brainstormer from <its source>`.
   A blocked-issue `ask` keeps the race's two fixed decisions word for word; those are
   always your human partner's own.
5. **You never edit the spec.** The brainstormer writes the amendment and tells you its
   number and version. Append `Amendment <K>: written (v<N>)` then, and plan the sweep from
   the amended spec. Nothing to sweep → no amendment and no such line.
6. **A swept item you later have to drop** (the race's "cannot finish"): record the
   `Ruling:` line and carry on, and send the director one line for the brainstormer naming
   the amendment line to strike and why. Do not wait for it.
7. **A blocked third review, or a rebased branch**, where the race says to stop and ask:
   send it to the director for the brainstormer, and wait. Restarting the review chain is
   your human partner's call, and the answer quotes them.
8. **No brainstormer is running** (the director says so) → your human partner answers in
   this session, and the race's own text applies, its amendment included.
9. **Resuming with a `Sorting:` line and nothing after it** → you were waiting. Before you
   send the message again, look for the answer: a new amendment on the spec, or a comment
   on the issue after the sorting.

## When the race completes

Pack down, move out of the worktree, and send the director ONE report:

- the pull request and the commit it landed as;
- the version, and anything that must happen in order at deploy time;
- every follow-up issue, including any found after landing — or "no follow-ups";
- which worktree and branches are left.

Your human partner then clears this session, and nothing you know survives that. Put
everything the director needs in that report.

## Reporting

Report briefly: state, evidence, what is next. Stop your own stale background shells.
