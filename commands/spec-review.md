---
description: Final pass on a spec/plan/design doc — find ambiguities, redundancies, inconsistencies, gaps and clarity problems, then fix them in place so the spec ships clean
argument-hint: [path to spec | branch | PR# | blank = most recent spec touched] [--review-only]
allowed-tools: Read, Edit, Write, Grep, Glob, AskUserQuestion, TodoWrite, Agent, Bash(git status:*), Bash(git diff:*), Bash(git log:*), Bash(git show:*), Bash(git grep:*), Bash(git ls-files:*), Bash(grep:*), Bash(wc:*), Bash(gh pr view:*), Bash(gh pr diff:*), Bash(ls:*), Bash(find:*)
---

Take a specification through a **final pass before implementation**: find every ambiguity,
redundancy, inconsistency, gap and clarity problem — then **fix them in the document**, so what you
hand back is a clean spec, not a list of complaints.

## Target

`$ARGUMENTS`

**The spec is a comment on its work issue, not a file — except on the green-flag path, where
the issue BODY is the spec.** An issue carrying the `green-flag` label has no spec comment by
design: its body is the authority, and it is what you read, fix and PATCH.

Resolve the target:
- An issue number or issue URL → the spec comment on that issue — unless it carries the
  `green-flag` label, in which case see the last bullet.
- A comment URL or comment id → that comment directly.
- Empty → the issue this session is working. The branch name encodes it:
  `<branch_prefix><issue>-<slug>` (`branch_prefix` already includes its own
  separator), so `git rev-parse --abbrev-ref HEAD` names the issue.
- Nothing resolves → list the candidates and ask which. Do not guess.
- The issue carries the `green-flag` label → its **body** is the spec. Do not look for a
  `# Spec:` comment; there is none, and finding one would mean the issue is on the wrong path.

Read the labels before resolving anything else — every bullet above turns on whether
`green-flag` is present, and an agent that cannot tell falls back to the comment path and
silently bypasses the whole route:

```bash
gh issue view <n> --repo <owner>/<repo> --json labels --jq '.labels[].name'
```

Find the spec **by its `# Spec:` first line, never by position** — comments accumulate, so the
newest is not the spec and neither, once anyone has replied, is the first:

```bash
gh api "repos/<owner>/<repo>/issues/<n>/comments" \
  --jq '.[] | select(.body|startswith("# Spec:")) | .id'
```

**Never reach for `gh issue comment --edit-last`.** It targets the most recent comment by the
current user, which is the spec only until someone replies — after that it silently edits the wrong
comment, and the spec is left untouched while the report says it was fixed.

If `--review-only` appears in the arguments, have one fresh reader do Phases 1 and 2 and stop —
report, change nothing. Where "Who reads" has you read the spec yourself, do Phases 1 and 2 only.

Read the **entire** target before writing a single finding. Also read whatever the spec cites as
authority (referenced designs, schemas, ADRs, the repo's `CLAUDE.md` / `AGENTS.md`) when a finding
depends on it. Do not review from a skim, and do not review from memory of this conversation — the
document has to stand alone for a reader who wasn't here.

---

# Who reads

Phases 1 and 2 are done by a **fresh reader**: a subagent that has the spec, the checkout and
this file, and nothing of the conversation that produced the spec. The session that wrote a spec
cannot unsee what it meant. A reader who was not there can only read what is written, which is
all a racer will have.

Start one with the Agent tool, a new one for every read: never one continued from an earlier
read, and never a fork of this session, which would carry the conversation. Give it this prompt
with each `<…>` filled in, and nothing added:

```
You are a fresh reader of a specification. You have not seen the conversation that produced
it. Review it as someone who must build it without asking anyone.

Checkout: <absolute path of the checkout>. Change nothing in it and nothing on the tracker:
edit, create and delete no tracked file, commit nothing, and post, edit or close nothing.
Scratch (a clone, a probe file) goes only under <that path>/.pitcall/spec-review/.
The spec: <the command that prints it: the comment by its id>. Read the issue's body and its
other comments too.
Method: read ${CLAUDE_PLUGIN_ROOT}/commands/spec-review.md and carry out its Phase 1 and
Phase 2 exactly as written. Do not do Phases 3 to 6: ask nobody, fix nothing, start no reader
of your own. Sort every finding into MECHANICAL or DECISION as that file defines them.
Already considered, do not raise again: <each finding an earlier read raised and the session
declined, with its reason; or "nothing">.
Report: first one line, `buildable` or `not buildable`, as that file defines it under "Who
reads". Then each finding with its bucket, its category, the exact text
quoted with its heading, the concrete way it goes wrong, and the command and output behind
any claim about the repository. Every Phase 2 command you ran with what it returned, the
ones that agreed included. What you could not check.
```

Never tell the reader what you think of the spec, what you expect it to find, or what the
conversation decided. A reader handed your conclusion returns it confirmed.

A spec is **buildable** when check 7 found no file it does not name, check 8 left no question,
and nothing would stop or mislead whoever builds it: every file, name and passage the spec tells
them to change is there as the spec says, and every command it tells them to run gives what the
spec says. Whatever else the reader found is still a finding and is still listed. A place check 7
found inside a file the spec already changes is one of those: it is fixed without another read.

What comes back is a report, and a reader can be wrong. Check a finding before you act on it: a
command's output settles one that rests on it. Decline one only on evidence that refutes it. It
goes under `## Not fixed` with that evidence, and onto the next reader's "already considered"
list. A DECISION finding you decline is still shown to your human partner, with your reason.

- **The reader fails or returns no report** → that was not a read. Start another, once. If that
  one fails too, read the spec yourself, as the next line says.
- **This session has no Agent tool** → read it yourself: do Phases 1 and 2 once, take what you
  find through Phases 3 to 5, and say in the verdict line that no fresh reader read this spec.
  Phase 6 does not apply.
- **The green-flag path** → start no reader. The session that runs the gate did not write the
  body, so it is the fresh reader: do Phases 1 and 2 yourself, once. Phase 6 does not apply.
- Run `git status --short`, `git rev-parse HEAD` and `git branch --show-current` before each
  read and again after it. A difference the reader left is told to your human partner, never
  silently kept or reverted.
- Remove `.pitcall/spec-review/` after each read, before the next reader starts: a later reader
  must not find an earlier one's scratch.

---

# Phase 1 — Find

1. **Ambiguity** — a sentence two competent engineers would implement differently. Undefined terms,
   pronouns with no clear referent, "should"/"may"/"appropriately"/"as needed"/"handle gracefully"
   where a decision belongs. Passive voice hiding *who* does the thing. Numbers with no unit,
   timezone, or precision. "Fast", "soon", "large" with no threshold.
2. **Redundancy** — the same requirement in two places (→ they *will* drift; pick the canonical
   one), a section restating what a linked doc already owns, boilerplate carrying no decision,
   three examples where one teaches the rule.
3. **Inconsistency** — two statements that cannot both be true; a name/field/endpoint/status spelled
   differently across sections; prose contradicting a diagram, table, schema, or example; the spec
   contradicting the codebase or a doc it claims to follow; ordering or state transitions that
   don't line up.
4. **Gaps** — the expensive category, invisible on a read-through because you are looking for what
   is *absent*:
   - error paths, timeouts, retries, partial failure, and what the caller sees for each;
   - concurrency: two at once, out-of-order arrival, duplicate delivery, idempotency;
   - migration & rollout: existing data, backfill, rollback, and the window where old and new both live;
   - authz / tenancy / trust boundary: who may call this, whose data it may touch, which input is
     attacker-controlled and where it gets validated;
   - observability: how anyone knows this is working or broken in production;
   - limits: empty, one, max, unicode, null vs absent, clock skew, money/rounding;
   - exit criteria: what test or measurement makes this "done", and who decides.
5. **Clarity** — structure fighting the reader: the decision buried under context, prose that wanted
   a table, a table that wanted prose, undefined jargon on first use, ordering that forces a forward
   reference, length not earning itself.

Judgment rules:
- **Cite, don't paraphrase.** Every finding quotes the exact offending text with its heading. A
  finding the reader cannot locate is not a finding.
- **Name the failure.** Not "this is vague" — *"implemented as X or Y, both defensible; X breaks Z"*.
  Cannot name a concrete way it goes wrong → drop it.
- **Open questions ≠ gaps.** A decision the spec explicitly defers and marks deferred is a ledgered
  risk. One it silently never makes is a gap. Say which.
- **No scope creep.** Review the spec that exists; don't design a better one. "I'd have done this
  differently" is not a finding. "This cannot work because ___" is.
- **Uncertainty stated, not hidden.** A finding resting on an unverified assumption about the
  codebase is marked `unverified`, with what would settle it — and Phase 2 is where you settle
  it. A mark that survives into the report is one you could not check, never one you did not.
- **A clean spec gets a short report.** Never manufacture findings to fill the template.

Now **sort every finding into exactly one bucket** — this is the whole safety mechanism of Phase 4:

- **MECHANICAL** — the correct fix is determined by the document itself: wording an ambiguity to
  match what the spec plainly intends elsewhere, deleting a duplicate in favour of the canonical
  statement, aligning a name/field/status to its dominant spelling, fixing a contradiction where one
  side is clearly the stale one, restructuring for clarity, nits. **You apply these.**
- **DECISION** — the fix requires choosing something nobody has chosen yet: the retry policy, the
  rollback plan, who is authorised, the timeout value, which of two genuinely contradictory
  statements is right. **You do not know the answer, and neither does the document.** These go to
  Phase 3.

When unsure which bucket, it is a DECISION. Inventing an answer is the one failure mode that makes
the spec worse than leaving it broken: an invented policy reads as ratified and nobody ever revisits it.

---

# Phase 2 — Check (the spec against the tree)

Phase 1 read the document; this phase leaves it. Every claim the spec makes about anything outside
itself — a count, another file, a caller, a lookup — gets checked by **running a command**, and the
output wins. A claim you did not check is reported as unchecked, never as fine.

Each check below names something you type. "Be rigorous" is what Phase 1 already asks for, and it is
not what catches these.

1. **Measure every number.** Line counts, file counts, sizes, "N of M", percentages, "about half".
   `wc -l <paths>`, `git ls-files <path> | wc -l`, `git grep -c '<pat>' -- <path>` — then compare
   with what the spec says. A number carried from memory is a guess wearing precision, and on the
   page it is indistinguishable from a measured one.
2. **Grep every claim about another artefact, and pair each sweep with a known-positive control.**
   "X already does Y", "there is no more Z", "that logic lives in W" are searches, not assertions:
   `git grep -n '<term>' -- <path>`. Every path, filename and directory the spec names is a claim of
   the same kind — `ls <path>`, never recall, because a layout that has been reorganised reads
   exactly like one that has not. Then run the same sweep for a term you know is present. **The
   control is the check** — a sweep that found nothing and a sweep that never ran produce the same
   output, and both spell `0`. Not hypothetical: a sweep across twenty-two commits reported `0 hits`
   for every one of them because the loop running it had lost `git` from its `PATH`. A sweep whose
   control comes back empty measured nothing; repair it and run it again.
3. **Name each mechanism's caller, and check that the caller can satisfy it.** For every "the system
   records / writes / locks / reads …", answer two questions: *who invokes this*, and *can they do
   what the spec asks?* Read the caller; do not reason about it. A mechanism specified against no
   caller survives every reading pass, because there is nothing wrong with it as prose — it is
   merely impossible.
4. **For every lookup or resolution, name an input on which its cases diverge.** "Resolve the X",
   "find the current Y", "the Z for this run" is often several questions wearing one name, and they
   agree in the environment the author is sitting in — which is exactly why the author cannot see
   it. Name a concrete input where the answers differ. Failing to find one is a finding, not a
   clean result.

5. **Hold the spec against the circuit.** Read `circuit_dir` from the project's
   `.pitcall/config.json`. Unset or `null` → the project has no circuit; say so under
   `## Checked` and move on. Set → read `<circuit_dir>/circuit.md` in full, then every
   sector under `<circuit_dir>/sectors/` that the spec's work touches, whether or not the
   spec names it. For each statement there that the spec contradicts, quote both sides.
   A spec written without the circuit open reads perfectly: the ruling it breaks is in
   another file, made three issues ago.

6. **For a spec that fixes a defect, find the class.** Say in one sentence what makes the reported
   instance wrong, with that instance's own file and name taken out: that sentence is the class.
   Then search the tree for every other member — `git grep -n '<pattern>' -- <paths>` — with
   the instance the spec already names as the control: a search that does not find it measured
   nothing; repair it and run it again. A spec that fixes no defect → say so under `## Checked`
   and move on. An instance reads as the whole problem to whoever reported it: the report came
   from one place, and the sibling sits in a file nobody opened.

7. **Name every place the change reaches.** For each name, key, verb, file, message or rule the
   spec adds or changes, search for where its siblings are listed or described:
   `git grep -n '<sibling>'` across docs, tests, the config reference, command and skill files and
   docstrings, with a place the spec already names as the control. A hit the spec's changes do
   not cover is a finding, in a file they name or in one they do not. A spec lists the files its
   author had open; the list that also needs the new name is in one nobody opened.

8. **Plan it.** Write down every question you would have to ask someone before you could plan the
   build, each with the text that leaves it open. Every one is a finding.

Findings here sort into the same two buckets as Phase 1. There is no third:

- A **measurement that contradicts the spec** is MECHANICAL — the tree is the authority. Correct the
  number to what you measured, and report what you ran.
- A **mechanism no caller can satisfy**, or a **lookup that turns out to be two questions**, is a
  DECISION. The fix is a design choice nobody has made yet, and writing a plausible one here ratifies
  an impossible mechanism as though someone had chosen it.
- A **spec that contradicts the circuit** is a DECISION, always. Either the spec is wrong
  or a ruling is being changed, and the document cannot say which. If your human partner
  says the ruling changes, the spec says so in its own words and names the circuit line
  it replaces, so the race updates that line. A sector the spec's work touches and does
  not name is MECHANICAL: name it where the spec lists what it rests on.
- A **member of the class the spec does not cover** is a DECISION: is the class in scope, or
  only the instance? List each member with its file and line. If your human partner says the
  class is in scope, the spec is widened in their words; if not, the spec's out-of-scope
  section names each member it leaves. Never widen it yourself, and never drop a member
  unlisted.
- A **defect spec that does not state its class**, when the search found no member it leaves
  out, is MECHANICAL: add the class sentence and the search that found the set where the spec
  states its problem.
- A **place the change reaches that the spec does not name** is MECHANICAL when what changes
  there follows from the spec, such as a list that gains the new name: add it to the spec's
  changes. When it does not follow, it is a DECISION.
- A **planner's question** the spec answers somewhere else is MECHANICAL: say it where it is
  needed. One the spec answers nowhere is a DECISION.

Why a reading pass cannot substitute for this. Each of the following shipped in a reviewed spec:

- a line-count total for a set of files, given to the digit and wrong by ninety-nine lines;
- "those rules have already moved to the other component" — the other component contained none of them;
- liveness defined as a recorded process id, whose only writer is a short-lived subprocess: the value
  is dead by the time anyone reads it;
- one named function resolving "the project", which is two questions — which lock, which checkout —
  whose answers coincide in a main checkout and diverge in a linked worktree;
- "the run writes a pit pass", silent on when the recorded commit id is read back and whether the tree
  must be clean; both load-bearing.

**Every one of them reads perfectly, because every one is internally consistent and externally
false.** There is nothing in the document to notice. Three were caught by a later review and two by
whoever tried to build the thing and could not — none by reading the spec. The checks
above are earlier and cheaper than either.

---

# Phase 3 — Ask (only for DECISION findings)

Ask the user about a read's DECISION findings **in one batch**, before touching the file. Use
`AskUserQuestion` where the choice is between concrete options — give the real options with their
consequence, not "what should we do?". Cluster related decisions into one question when they share
an answer. Do not ask about MECHANICAL findings; do not ask permission to fix them.

**On the green-flag path a DECISION finding is proof the label was wrong.** Do not ask the
question and continue: remove the label, say which finding overturned it, and demote the issue to a
brainstorming session with the human. A label that survived a contradicting finding would be worse
than no label at all.

```bash
gh issue edit <n> --repo <owner>/<repo> --remove-label green-flag
```

If the user answers → their answer is what gets written, in their words where they gave words.
If the user skips, defers, or says "leave it" → that finding is **not** silently dropped; it becomes
an explicit marker in Phase 4.

Skip this phase entirely when there are no DECISION findings.

---

# Phase 4 — Fix

Edit the spec in place. Rules:

- **Minimal diff.** Change the sentences that are wrong. Do not rewrite sections that work, do not
  reformat untouched text, do not restructure the document because you'd have organised it
  differently. A large diff means you overstepped.
- **The author's voice, not yours.** Match the doc's existing tone, heading style, terminology,
  person, and formatting conventions. A reader must not be able to tell which paragraphs you touched.
- **Fix, don't annotate.** No "TODO: clarify", no review comments left in the prose, no changelog of
  what you fixed inside the document. The fixed text is the fix.
- **Redundancy = delete, and make the survivor authoritative.** Keep the canonical statement, delete
  the copies, and point anything that referenced a deleted copy at the survivor. Never leave both
  with a note saying they should agree.
- **Unanswered DECISIONs get an honest marker,** in the spec's own format:
  `**OPEN:** <the question> — blocks <what it blocks>. Decide before <the milestone it gates>.`
  Placed where the decision belongs, not in a footer. This is the *only* place a marker is allowed,
  and only for questions the user declined to settle.
- **Never invent a decision.** No default retry counts, no assumed timeouts, no guessed authz model,
  no plausible-sounding rollback plan. If it wasn't in the doc and the user didn't say it, it does
  not get written as though it were decided.
- **Preserve every load-bearing detail.** Tightening prose must not drop a constraint, a number, an
  edge case, or a caveat. Cutting length is not worth losing a requirement.
- **Update what the edits invalidate** — a table of contents, a summary section, cross-references,
  a diagram caption, an example that used the old field name. An internally inconsistent "fixed"
  spec is a worse outcome than the original.
- **Bump the `**Version:** N` header and reset `Status:` to draft, in the same edit.** Approval
  names a version, so an edit after approval has to re-open that gate. Leaving the version alone
  silently transfers an approval onto text nobody approved — the failure state sitting exactly where
  the safe state should be.
  Within one run of this command the version is bumped once, by its first edit: nobody approved
  anything between two reads.
  A green-flag issue body carries no `**Version:**` header — it was never approved at a version,
  because it was never put to a human. Nothing to bump there; leave the body's own headings alone.
- **Only the spec.** Do not write code, do not change other docs, do not touch any other comment or
  issue, do not commit. The edit lands on the comment itself:

  ```bash
  gh api --method PATCH "repos/<owner>/<repo>/issues/comments/<id>" \
    -f body="$(cat <edited-spec-file>)"
  ```

  **On the green-flag path the subject is the issue body, so PATCH the issue instead:**

  ```bash
  gh api --method PATCH "repos/<owner>/<repo>/issues/<n>" \
    -f body="$(cat <edited-spec-file>)"
  ```

  Write the edited text to a scratch file first and PATCH from it — passing a long body inline is
  how quoting mangles a spec.

---

# Phase 5 — Verify

Re-read the document as edited, whole, from the top, as a reader who wasn't here:

- Did every Must-fix and Should-fix finding actually get resolved in the text?
- Did the edits introduce a *new* inconsistency — a term now spelled two ways, a reference to a
  paragraph you deleted, a summary that no longer matches its section?
- Does any requirement, number, or caveat from the original no longer appear anywhere — other
  than a number Phase 2 measured and corrected?
- Does anything now read as decided that nobody decided?

Fix what this pass turns up before reporting. Do not report completion on an unverified edit.

---

# Phase 6 — Read again, while the spec cannot be built yet

What Phases 4 and 5 wrote is text no fresh reader has seen. Whether it needs another read depends
on what the last reader said.

- **`buildable`** → stop. What that read found went through Phases 3 to 5, and the result goes to
  your human partner with the approval question, not to another reader.
- **`not buildable`**, from the first read of this run → after Phase 5, start one more fresh
  reader on the spec as it now stands, and take what it finds through Phases 3 to 5 again.
- **Stop after two reads** in one run of this command, whatever the second said. If it said
  `not buildable`, its findings still go through Phases 3 to 5, the verdict is `still blocked`,
  and the report says that the spec as it now stands has not been read.
- **Your human partner left a decision open** in Phase 3 → start no further reader: it would
  only meet the same question. The verdict is `clean except N open decisions`, unless the
  second read said `not buildable`: then it is `still blocked`, and `## Left open` lists the
  decision all the same.
- Your human partner may always ask for one more read: run the command again.

---

# Output

Report to the user (not into the document):

```
## Verdict
<clean | clean except N open decisions | still blocked> — one sentence.

## Fixed (N)
One line each, worst first:
**[ambiguity|redundancy|inconsistency|gap|clarity]** § <section> — <what was wrong> → <what it says now>

## Reads (N)
One line per fresh read, in order: `read <k>: <buildable | not buildable>, <n> findings: <f> fixed,
<d> decisions, <x> declined`, then whether the spec was edited after the last read. A run with no
fresh reader says so here.

## Checked (N)
Every Phase 2 command, including the ones that agreed — the agreements are what show the phase ran.
One line each: `<command>` → <what it returned>; spec said <what>.

## Left open (N)
Only decisions the user declined to settle, now marked **OPEN:** in the doc.
One line each: the question, and what it blocks.

## Not fixed (N)
Findings deliberately left alone — out of scope, the fix belongs in a different document, or a
reader's finding you declined on evidence. One line each with the reason and where it belongs, or
with the evidence that refutes it.
```

Omit any section that is empty — except `## Reads` and `## Checked`: a clean verdict with nothing
under them is indistinguishable from a verdict nobody checked. If the spec was already clean, say
so in two lines, keep `## Reads` and `## Checked`, and stop — do not edit a document that did not
need editing.
