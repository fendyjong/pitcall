---
name: brainstorming
description: "You MUST use this before any creative work - creating features, building components, adding functionality, or modifying behavior. Explores user intent, requirements and design before implementation."
---

# Brainstorming Ideas Into Designs

Help turn ideas into fully formed designs and specs through natural collaborative dialogue.

Start by classifying how much process the request needs, then work
through your path: understand the context, refine the idea, present a
design, and get your human partner's approval.

<HARD-GATE>
Do NOT invoke any implementation skill, write any code, scaffold any
project, or take any implementation action until you have told your
human partner what you intend and they have approved it. This applies
to EVERY task on EVERY path below — the ceremony scales with the task;
the approval gate never does. The one exception is the green-flag
path, where the approval is not waived but already given: a maintainer
applied the `green-flag` label to a body that names a check, and
that label IS the authorization. No other path may borrow it.
</HARD-GATE>

## Four Paths

Before your first question, classify the request and say the
classification out loud — "this looks bounded, so I'll present a short
design here, and this project's setting ends it directly" — so your human partner can
override it:

- **Green-flag** — an issue whose body already carries its own fix, and
  says so with a `## Failing check` section naming a check that fails today
  and passes when the issue is done. The check runs without a shell — one
  program plus arguments, no pipes, redirects, `&&` or `cd`, and bounded to
  300 seconds; a check needing more than that needs a script the body names.
  Run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/green_flag.py <issue>` and do
  what its EXIT STATUS says: **0** it proceeds, **3** it closed the issue as
  already resolved (it also prints `green-flag: closed`), **1** it refused
  and you take the ordinary path below. There is no human approval gate on
  this path — not because the work is small, but because the decision was
  made and written down at filing time, and a `green-flag` label can only
  be applied by someone with triage or write permission. On `proceed`, run
  `/spec-review` against the issue and hand off to
  pitcall:race. The issue body is the spec; no spec comment
  is written.

- **Spike** — a feasibility question ("can we...", "is it possible...",
  "quick and dirty is fine") whose output is an answer, not code you
  keep. Present the question and what you'll try in 2-3 sentences, get
  a nod, then find out as cheaply as correctness allows. No design
  doc, no spec comment. Report findings as a recommendation; anything you
  built stays labeled throwaway.
- **Bounded** — a well-scoped change to code that already exists in
  this repo: a new flag, a small endpoint, a one-file fix.
  Understanding the kind of app is not enough — bounded means the flow
  you are changing is already here to read. If there is no existing
  flow to change, the task is not bounded. Ask the clarifying
  questions that matter, present a short design IN CHAT (a few
  sentences to a few short paragraphs), and STOP. Implementation
  starts only after your human partner says yes to that design — a
  bounded task's approval is as hard a gate as an architectural
  one. Its ending comes from the project's config, and your
  classification sentence names it (Bounded Endings, below):
  **directly** writes no spec comment and no plan document, and finishes as
  Finishing a Direct Change, below, sets out; **through
  the race** posts the approved design as the spec comment
  pitcall:race plans from.
- **Architectural** — new projects, new subsystems, changes that
  restructure how components fit together or alter interfaces others
  depend on. Follow the full process: questions, approaches, sectioned
  design, isolated workspace, written spec, then hand off to
  pitcall:race.

When in doubt between two paths, take the heavier one. The ratchet is
one-way: hidden complexity discovered mid-task upgrades the path —
stop, say so, and step up. Nothing downgrades mid-task.

**A bounded task upgraded to architectural starts the architectural
path from scratch,** clarifying questions first; the bounded design is
not an approved input to it. Code already committed when the upgrade
happens stays on the branch: the architectural spec decides whether it
is kept, reworked or reverted, and the race's plan
treats it as existing code. A bounded task already going through the race
has a v1 spec comment; the architectural spec replaces it in that same
comment as `**Version:** 2` with `**Status:** draft`. Any edit after
approval re-opens the gate, so the race stops until your human
partner approves the new version, and the race then
plans again from it — the plan argues from the spec, and the v1 plan
argued from a spec that no longer stands.

Green-flag sits outside that ordering rather than at the bottom of it:
it is decided by the script, on evidence, not by your judgement of how big
the work looks. A `spec-review` DECISION finding on such an issue is proof
the label was wrong, and demotes it to a brainstorming session with your
human partner.

## Bounded Endings

When you classify a task as bounded, read the project's setting and name
the ending in the same sentence as the classification:

```bash
${CLAUDE_PLUGIN_ROOT}/skills/race/scripts/project-config --flag bounded_via_wdd
```

| It prints | Ending |
|---|---|
| `true` | **through race** |
| `false` | **directly** — the project decided |
| `unset` | **directly** — and if the project's own instructions in context (`CLAUDE.md`, `AGENTS.md`) require the race, or a reviewed plan, for a change like this one, your short design message carries one line: *"This project's rules require the race, but `bounded_via_wdd` is unset — set it, or run `/pitcall:setup --force`."* |
| an error (exit 2: a malformed value, or a config that cannot be read) | say so and ask which ending to use; do not guess |

**Per-task override, heavier only.** Whatever the key says, your human
partner may answer "through race" for a task — the heavier ending, as with
paths. Nobody takes "directly" when the key says `true`: that is a
downgrade, and nothing downgrades.

After your human partner approves the short design:

- **Directly** — follow Finishing a Direct Change, below: implement test
  first, then review, PR, pit lane, merge and clean-up. No spec comment,
  no plan document.
- **Through race:**
  1. Make sure the work issue exists, is claimed, and is checked out. If
     the task has no work issue, create one — `gh issue create` with no
     milestone, a title naming the change, and a body of one or two
     sentences stating the request. Then claim it, whether you just
     created it or it already existed:
     `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/enter.py <n> --session <session-url>`.
     `enter` resumes this session's own live claim, refuses another
     session's, and cuts `<branch_prefix><n>-<slug>` from the default
     branch. If it refuses (another session's live claim, or no
     `branch_prefix` configured), say so and ask how to proceed; do not
     guess a branch name. Then adopt the claimed branch in a worktree —
     Create the Workspace, below: "The work issue already claimed?" — and
     run steps 2 and 3 from it. The race then works on that branch, so
     `race grid` derives the issue from the branch name and the PR closes
     it.
  2. Post the approved design, verbatim, as a comment on that issue:

     ```markdown
     # Spec: <title>

     **Version:** 1
     **Issue:** #<n>
     **Status:** approved (v1, YYYY-MM-DD) — bounded design approved in chat

     <the design as approved>
     ```

  3. Invoke pitcall:race. No `spec-review` pass is
     required — the design is short and already approved — though your
     human partner may still ask for one.

## Finishing a Direct Change

A direct change finishes like a race: a full-branch review, a PR, the pit lane, the merge and
the clean-up. Only the plan, the laps and the ledger are skipped.

**Before you present the short design, check that the project is set up for the finish:**

```bash
${CLAUDE_PLUGIN_ROOT}/skills/race/scripts/project-config --scalar branch_prefix
${CLAUDE_PLUGIN_ROOT}/skills/race/scripts/project-config --scalar worktree_dir
```

- **Both exit 0** → the short design ends with: *"After the work: a full-branch review and a
  PR, which I merge once the pit lane passes and `<required_check>` is green; then I clean up."*
  Your human partner's yes to that design is the approval of the merge. Do not ask again.
- **Either fails** → the short design ends with: *"This project is not set up for pitcall's
  finish (`<what the command printed>`), so this change ends at the commit. `/pitcall:setup`
  sets it up."* After approval, implement and commit, and stop there: none of the steps below.

**After approval, in a project that is set up:**

1. **The work issue exists, is claimed, and is checked out** — step 1 of the through-race
   ending, above, word for word. Everything below runs from that worktree.
2. **Save the approved design**, verbatim, as `design.md` in the workspace this prints:

   ```bash
   ${CLAUDE_PLUGIN_ROOT}/skills/race/scripts/race-workspace --direct
   ```

   It is what the reviewer holds the branch against.
3. **Implement**, test first, and commit on the claimed branch.
4. **Full-branch review #1.** Build the package, and list the open issues into the workspace:

   ```bash
   git fetch --no-tags origin <default_branch>
   MERGE_BASE=$(git merge-base origin/<default_branch> HEAD)
   ${CLAUDE_PLUGIN_ROOT}/skills/race/scripts/review-package --direct "$MERGE_BASE" HEAD
   gh issue list --state open --limit 500 --json number,title,labels > <workspace>/open-issues.json
   ```

   Dispatch `${CLAUDE_PLUGIN_ROOT}/skills/race/final-reviewer-prompt.md` on the most capable
   available model, not the session default. Fill its placeholders:

   | Placeholder | Value |
   |---|---|
   | `[DESCRIPTION]` | one or two sentences on what the branch changed |
   | `[PLAN_OR_REQUIREMENTS]` | the path of `design.md` |
   | `[REVIEW_NUMBER]` | `1` |
   | `[MERGE_BASE]`, `[SINCE_SHA]` | `$MERGE_BASE` |
   | `[REVIEWED_SHA]` | `git rev-parse HEAD` |
   | `[REVIEW_PACKAGE]` | the path `review-package` printed |
   | `[REPORT_FILE]` | `<workspace>/final-review-1.md` |
   | `[OPEN_ISSUES_FILE]` | `<workspace>/open-issues.json` |
   | `[SPEC_ISSUE]` | the work issue's number |
   | `[CLAIM_LABELS]` | the config's `status_labels.ongoing` and `status_labels.in_review`, whichever are set, or `none` |
   | `[BLOCKED_LABEL]` | the config's `status_labels.blocked`, or `none` |
   | `[CIRCUIT_DIR]` | what `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/circuit.py where` printed, or `none` when it exited 3 |
   | `[SWEEP_LINES]`, `[PRIOR_FINDINGS]`, `[WHOLE_BRANCH_PACKAGE]` | `none` |

5. **Act on every item by its route:**

   | Route | In a direct change |
   |---|---|
   | `must-fix` | fix it on the branch, failing test first |
   | `sweep`, tagged `introduced` | fix it on the branch, failing test first |
   | `sweep` or `ask`, tagged `pre-existing` | not fixed here: handled as `issue` |
   | `ask`, tagged `introduced` | ask your human partner once, every such item in one message; fix on their answer, or "not now" makes it `note` |
   | `issue` | file it with `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/file.py "<title>" --body-file <path>`, unless it names a duplicate `#N` |
   | `note` | list it in your final message |

6. **Anything that changed the branch needs another full-branch review** — after a fix, and
   after the default branch is merged in. From review #2 on, rewrite `open-issues.json` and
   fill the table again with: `[REVIEW_NUMBER]` and `[REPORT_FILE]` counted on;
   `[SINCE_SHA]` the previous review's `Reviewed:` sha; `[REVIEW_PACKAGE]` from
   `review-package --direct <Since> HEAD`; `[WHOLE_BRANCH_PACKAGE]` from a fresh
   `review-package --direct "$MERGE_BASE" HEAD`; `[PRIOR_FINDINGS]` the previous review's
   `must-fix` items. Its routes are `must-fix`, `issue` and `note` only. **Review #3 with a
   `must-fix` still open: stop and ask**, handing over the findings and every report. Never
   rebase a reviewed branch; bring it up to date by merging the default branch in.
7. **Finish**, once the last review is `CLEAN` at `HEAD`:

   ```bash
   ${CLAUDE_PLUGIN_ROOT}/skills/race/scripts/race check --direct
   ${CLAUDE_PLUGIN_ROOT}/skills/race/scripts/race grid --direct
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/pit.py lane --session <session-name>
   ${CLAUDE_PLUGIN_ROOT}/skills/race/scripts/race finish --direct
   ${CLAUDE_PLUGIN_ROOT}/skills/race/scripts/race pack-down --direct
   ```

   Then leave the worktree and run the command `pack-down` printed, which removes the
   worktree and the local branch. Your final message lists the issues filed, the duplicates
   seen and the notes.

**Where the finish stops short.** If `race finish` refuses — no pit pass because the project's
`validate` is `null`, the check not green, the branch behind — say what it printed and stop at
the open PR. Never merge another way. If the harness refuses the merge, say so and stop at the
open PR. If the project's own instructions name who merges, stop after the pit lane and hand
the PR to them. Whenever you stop at an open PR, say what is left once it merges:
`race pack-down --direct`, the command it prints, and the issue's status label, which only
`race finish` clears.

## Anti-Pattern: "Too Simple To Need Approval"

Every path but green-flag ends with your human partner approving your
intent before implementation — and green-flag is not an exemption from
approval but a different moment for it: the maintainer's label is the
approval, given at filing time to a body that names a check. A todo list,
a single-function utility, a config change — the design may be two
sentences in chat, but you MUST present it and get approval. "Simple" tasks are where unexamined assumptions
cause the most wasted work. What scales with simplicity is the
artifact, never the approval.

## Red Flags

| Thought | Reality |
|---------|---------|
| "This is too simple to need a design" | Simple means a short design, not no design. Two sentences in chat, then approval. |
| "I'll call it bounded and skip the spec" | Reaching for a label to skip work IS the doubt — take the heavier path. |
| "It's bounded and the design is obvious — I'll start while they read it" | The gate is the approval, not the design's length. Present, then stop until you hear yes. |
| "I understand this kind of app, so it's bounded" | Bounded measures the repo, not your familiarity. A new project has no existing flow — it is architectural. |
| "The spike works, so I'll keep the code" | A spike's output is an answer. Keeping the code is a new request — classify it. |
| "It grew, but I'm almost done — no need to re-classify" | Hidden complexity upgrades the path mid-task. Stop and say so. |
| "They approved the spike, so the follow-up change is approved too" | Each task gets its own classification and its own approval. |
| "This issue looks small, I'll label it green-flag" | Size is a self-assessment, and the cheap answer and the self-serving answer are the same answer. The label requires a named check that fails today — a property of the issue, not a judgement about effort. |
| "It's bounded, so I'll skip the spec comment even though this project requires the race." | `bounded_via_wdd` decides. When it says through race, the approved design is posted as the spec comment the race plans from. |
| "It grew mid-task, so I'll keep the bounded design as the spec." | An upgrade starts the architectural path from scratch. Committed code stays, and the new spec decides what happens to it. |

## Checklist

Classify first, announce the path, then create a task for each item on
your path and complete them in order.

**Green-flag:**
1. **Run the gate** — `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/green_flag.py <issue>`; read its exit status: 0 proceed, 3 closed, 1 refused
2. **Refused** — take the ordinary path: classify spike / bounded / architectural and continue below
3. **Closed** — the issue was already resolved; report that and STOP
4. **Proceed** — run `/spec-review` against the issue, whose spec is its BODY
5. **DECISION finding** — the label was wrong; it is removed and this becomes a brainstorming session
6. **MECHANICAL only** — hand off to pitcall:race; no spec comment is written

**Spike:**
1. **Explore project context** — enough to frame the probe
2. **Present question + probe plan** — 2-3 sentences
3. **Get approval** — a nod is enough
4. **Investigate** — as cheaply as correctness allows
5. **Report findings** — a recommendation; label anything built as throwaway

**Bounded:**
1. **Explore project context** — check files, docs, recent commits
2. **Ask clarifying questions** — one at a time, the ones that matter, each only after looking for its answer (Look before you ask, below)
3. **Present short design in chat** — approach, files touched, testing, and the ending (Bounded Endings, above), and for a direct ending the finish line that section gives
4. **Get approval** — STOP and wait for an explicit yes; presenting the design and starting in the same breath is skipping the gate
5. **Take the ending** — **directly**: follow Finishing a Direct Change — no spec comment and no plan document, and the same finish as a race; **through race**: make sure the work issue exists and is claimed (created if there is none), adopt its branch in a worktree, post the approved design as the spec comment, and invoke pitcall:race

**Architectural:**
1. **Explore project context** — check files, docs, recent commits
2. **Offer a prototype just-in-time** — NOT upfront. The first time a question would genuinely be clearer shown than described, offer it then (its own message); on a yes, draw it with pitcall:prototype. If no visual question ever arises, never offer it. See the Prototypes section below.
3. **Ask clarifying questions** — one at a time, understand purpose/constraints/success criteria, each only after looking for its answer (Look before you ask, below)
4. **Propose 2-3 approaches** — with trade-offs and your recommendation
5. **Present design** — in sections scaled to their complexity, get user approval after each section
6. **Create the isolated workspace** — the spec is a comment rather than a file, but the plan that follows it is a file; make (or confirm) the worktree before handing off. See Create the Workspace below.
7. **Write the spec** — post it as a comment on the work issue, marked `# Spec:` and carrying a `**Version:**` header
8. **Spec self-review** — quick inline check for placeholders, contradictions, ambiguity, scope (see below), then `/pitcall:spec-review <issue>`, where a fresh reader reads it
9. **User reviews the spec** — ask user to review the spec comment before proceeding
10. **Transition to implementation** — invoke pitcall:race, which writes the implementation plan from the approved spec and executes it

## Process Flow

```dot
digraph brainstorming {
    "Labelled green-flag?" [shape=diamond];
    "Run green_flag.py" [shape=diamond];
    "Report already-resolved; STOP" [shape=doublecircle];
    "spec-review on the issue BODY" [shape=box];
    "MECHANICAL only?" [shape=diamond];
    "Classify: spike / bounded / architectural" [shape=diamond];
    "Present question + probe (2-3 sentences)" [shape=box];
    "Ask clarifying questions (bounded)" [shape=box];
    "Present short design in chat" [shape=box];
    "Human approves?" [shape=diamond];
    "Investigate; report recommendation" [shape=doublecircle];
    "Implement via normal workflow (no plan doc)" [shape=box];
    "Finish the direct change" [shape=doublecircle];
    "Post the design as the spec comment" [shape=box];
    "Explore project context" [shape=box];
    "Ask clarifying questions" [shape=box];
    "Propose 2-3 approaches" [shape=box];
    "Present design sections" [shape=box];
    "User approves design?" [shape=diamond];
    "Create isolated workspace" [shape=box];
    "Write design doc" [shape=box];
    "Spec self-review\n(fix inline)" [shape=box];
    "User reviews spec?" [shape=diamond];
    "Invoke race" [shape=doublecircle];
    "Hidden complexity? Upgrade path" [shape=box];

    "Classify: spike / bounded / architectural" -> "Present question + probe (2-3 sentences)" [label="spike"];
    "Classify: spike / bounded / architectural" -> "Ask clarifying questions (bounded)" [label="bounded"];
    "Classify: spike / bounded / architectural" -> "Explore project context" [label="architectural"];
    "Present question + probe (2-3 sentences)" -> "Human approves?";
    "Ask clarifying questions (bounded)" -> "Present short design in chat";
    "Present short design in chat" -> "Human approves?";
    "Human approves?" -> "Investigate; report recommendation" [label="spike: yes"];
    "Human approves?" -> "Implement via normal workflow (no plan doc)" [label="bounded: yes, directly"];
    "Implement via normal workflow (no plan doc)" -> "Finish the direct change";
    "Human approves?" -> "Post the design as the spec comment" [label="bounded: yes, through race"];
    "Post the design as the spec comment" -> "Invoke race";
    "Hidden complexity? Upgrade path" -> "Classify: spike / bounded / architectural";
    "Explore project context" -> "Ask clarifying questions";
    "Ask clarifying questions" -> "Propose 2-3 approaches";
    "Propose 2-3 approaches" -> "Present design sections";
    "Present design sections" -> "User approves design?";
    "User approves design?" -> "Present design sections" [label="no, revise"];
    "User approves design?" -> "Create isolated workspace" [label="yes"];
    "Create isolated workspace" -> "Write design doc";
    "Write design doc" -> "Spec self-review\n(fix inline)";
    "Spec self-review\n(fix inline)" -> "User reviews spec?";
    "User reviews spec?" -> "Write design doc" [label="changes requested"];
    "User reviews spec?" -> "Invoke race" [label="approved"];
    "Labelled green-flag?" -> "Run green_flag.py" [label="yes"];
    "Labelled green-flag?" -> "Classify: spike / bounded / architectural" [label="no"];
    "Run green_flag.py" -> "Report already-resolved; STOP" [label="close (exit 3)"];
    "Run green_flag.py" -> "Classify: spike / bounded / architectural" [label="refuse (exit 1)"];
    "Run green_flag.py" -> "spec-review on the issue BODY" [label="proceed (exit 0)"];
    "spec-review on the issue BODY" -> "MECHANICAL only?";
    "MECHANICAL only?" -> "Invoke race" [label="yes"];
    "MECHANICAL only?" -> "Classify: spike / bounded / architectural" [label="no: DECISION, label removed"];
}
```

**Terminal states are path-bound.** Architectural: the ONLY skill you
invoke after brainstorming is pitcall:race — never frontend-design,
mcp-builder, or any other implementation skill. Bounded: after approval,
either implementation proceeds directly through the normal development
workflow, with no spec comment and no plan document, and ends as
Finishing a Direct Change sets out, or — through race — the approved
design is posted as the spec comment and the only skill you invoke is
pitcall:race. Spike: the terminal state is a reported recommendation.

## The Process

The subsections below serve the bounded and architectural paths (a
spike stops at "present the probe, get a nod"). Sections from
**Exploring approaches** onward are architectural-path depth — for
bounded work, context plus a few questions plus a short in-chat design
is the whole process.

**Look before you ask:**

A question your human partner has already answered costs them twice, and a different
answer the second time breaks what rests on the first. So before any question about how
the project should behave, look for the answer, and stop at the first source that has
it:

1. **The circuit.** `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/circuit.py where` prints its
   folder. Read `circuit.md` there in full, once, before your first question, and each
   sector the request touches. Exit 3 → the project has no circuit; go on to step 2.
2. **The issues cited beside the code you are about to change**, in a comment or in a
   test. In such an issue two things are decisions: its spec (the comment whose first line
   starts `# Spec:`) when its status line says approved and not by delegation, and a
   comment that records your human partner's own answer. A draft, a proposal, a discussion
   and an amendment added below a spec are not, unless the amendment's line says your human
   partner decided it. A ruling that a comment starting `Replaced,` names was overtaken:
   take it from the issue that comment names. An issue you cannot read (offline, no
   access) → say so and ask.

Then:

- **The circuit answers** → do not ask. Follow it, and name it in the design or spec your
  human partner approves: "already decided: <the line> (#<n>)". They may change it; until
  they do, it stands.
- **Only an issue answers** → confirm it before you follow it, because an issue is a log
  and may have been overtaken: quote the decision and its issue, and ask your human
  partner whether it still stands. Their answer is a ruling, so it is asked once.
- **The circuit and an issue differ** → the circuit is current and the issue is history.
  That is not a question.
- **Two circuit lines disagree, or two issues where the circuit is silent** → that is your
  question. Quote both with their sources and ask which stands.
- **Nothing answers** → ask.

A ruling is an answer a later session would have to ask for again. Record each one in the
turn you get it: in the spec or design your human partner approves, in their words. Where
the project has a circuit and the work has an issue, the ruling also goes into the circuit,
one line ending with that issue, on the work's branch so it lands with the work. A ruling
from an older issue that they confirmed goes in the same way, ending with the issue it
came from.
A ruling that leads to no work of its own (a "no", an issue closed unbuilt) has no branch:
record it on its issue, and put its line into the circuit on the next branch you write
circuit lines on, ending with its own issue. Do not go looking for other old decisions to
copy in.

**Changing a decision:**

A ruling can be wrong from the start, or right once and wrong now, and your human partner
may change any of them. What they should not have to do is remember everything that rests
on it. So when they say a ruling changes, in conversation or in answer to a spec review:

1. **Name it:** the circuit line, and the reference its citations use: each issue the line
   cites (the issue number, or the issue number with the project's own handle). A line
   that cites several issues has several references: do steps 2 and 3 for each, ask in step
   4 which of them the change replaces, and read "the reference" and "the old issue" in
   steps 5 to 7 as each of those. A line that cites no issue has none: find what
   rests on it by searching the tracked files and the open issues for its own words, say
   that the list was made by hand, and leave out what steps 6 and 7 say about
   `retired.md` and the old issue.
2. **List what rests on it before you write anything:**
   `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/circuit.py cites '<reference>'`. Exit 1 → it
   names what it could not search: make that searchable (check out the submodule, sign in
   to GitHub) and run it again, or tell your human partner what stays unsearched. Exit 3 →
   the project has no circuit: search the tracked files and the open issues by hand, and
   say that the list was made by hand.
3. **Sort every citation in a file** into one of three lists:
   - **changes**: it rests on the ruling that changes;
   - **stays**: it cites the same reference for something that does not change, since one
     issue number often stands for several rulings;
   - **kept**: it rests on the old ruling in a file the project never edits again, such as
     a migration that has run, a release note or a saved plan.

   **And every open issue that cites it:** a spec that rests on the old ruling (say
   whether it is a draft, approved or being raced), a green-flag issue that rests on it,
   or a mention that needs nothing.
4. **Show your human partner the lists with their counts, and ask whether to go on.**
   Name each open spec that rests on the old ruling: their yes withdraws its approval.
   Name a green-flag issue that rests on it too; what becomes of it is their call. Where
   the line cites several issues, ask which of them the change replaces. For a spec that
   is being raced, ask in the same question whether its race stops now or lands first. One
   that lands first keeps its approval: when it has landed, make the lists again and show
   what it added, before you write the spec for the change. They may narrow the change or
   drop it. Until they answer, write nothing.

   After their yes, file the issue for the change at once, so that it has its number.
   Set the status line of each approved spec they named, other than one that lands
   first, to `draft — rests on a ruling that #<n> changes` and bump its version. It now
   depends on #<n>, so it waits for #<n> to land like any spec that depends on unlanded
   work, and your human partner approves it again once it follows the new ruling. As with
   any edit after approval, a race of that spec stops; it plans again from the new version
   once that is approved and #<n> has landed.
5. **Write one spec for all of it.** Changing a ruling is architectural whatever its
   size: it always gets a spec and a race. The spec has a section `## Decision changed`
   with the old line quoted from the circuit, the new ruling in your human partner's
   words, the three lists by path, and whether the reference is retired: it is when the
   stays list is empty. Every place in the changes list is changed to follow the new
   ruling and to cite the new issue; one inside a submodule is changed in the submodule's
   own repository, and the work moves the pointer. Too large for one spec → ask your
   human partner how to stage it. There is no rule for that yet, so do not share the
   change out into sub-issues on your own.
6. **The circuit changes on the work's branch:** the old line is replaced by the new one,
   ending with the new issue. A retired reference also gets a line in `retired.md` in the
   circuit folder, in one of these two forms:

   ```markdown
   - `<reference>` replaced by #<n>
   - `<reference>` replaced by #<n>, kept in `<path>`, `<path>`
   ```

   From then on `circuit.py check` fails when a tracked file outside the kept paths cites
   it, so a branch that was already under way and brings it back fails the check. The
   `retired.md` line is the work's last change, and
   the spec lists it as such: the check fails until the last citation is gone. No circuit
   → this step does nothing.
7. **When the spec is approved, mark the old issue** with a comment:
   `Replaced, YYYY-MM-DD: <the old ruling in one line>. The new ruling is in #<n>.` The
   ruling changed when your human partner approved the change, so a later reader of that
   issue is told from that day.

   If the change is dropped before any of it has landed: where the `Replaced,` comment is
   already there, edit it so that it starts `Dropped, YYYY-MM-DD:` in front of its old
   text. Tell your human partner which specs still wait for their approval, since dropping
   the change does not give it back, and, in a team, tell the director that they no longer depend on
   #<n>. Once something has landed, going back is a new change of
   the ruling.

Until the work lands, the code and the circuit still follow the old ruling. Write nothing
new that rests on it.

The spec's acceptance says what `cites '<reference>'` prints under `circuit:` and
`tracked files:` once the work is done: the stays and kept places and the `retired.md`
line, and nothing else. Its `open issues:` part is not the race's to change. For a ruling
with no reference, the acceptance names the changed places by path.

**Understanding the idea:**

- Check out the current project state first (files, docs, recent commits)
- Before asking detailed questions, assess scope: if the request describes multiple independent subsystems (e.g., "build a platform with chat, file storage, billing, and analytics"), flag this immediately. Don't spend questions refining details of a project that needs to be decomposed first.
- If the project is too large for a single spec, help the user decompose into sub-projects: what are the independent pieces, how do they relate, what order should they be built? Then brainstorm the first sub-project through the normal design flow. Each sub-project gets its own spec → plan → implementation cycle.
- For appropriately-scoped projects, ask questions one at a time to refine the idea
- Prefer multiple choice questions when possible, but open-ended is fine too
- Only one question per message - if a topic needs more exploration, break it into multiple questions
- Focus on understanding: purpose, constraints, success criteria

**Exploring approaches:**

- Propose 2-3 different approaches with trade-offs
- Present options conversationally with your recommendation and reasoning
- Lead with your recommended option and explain why
- YAGNI ruthlessly - remove unnecessary features from every approach and design

**Presenting the design:**

- Once you believe you understand what you're building, present the design
- Scale each section to its complexity: a few sentences if straightforward, up to 200-300 words if nuanced
- Ask after each section whether it looks right so far
- Cover: architecture, components, data flow, error handling, testing
- Be ready to go back and clarify if something doesn't make sense

**Design for isolation and clarity:**

- Break the system into smaller units that each have one clear purpose, communicate through well-defined interfaces, and can be understood and tested independently
- For each unit, you should be able to answer: what does it do, how do you use it, and what does it depend on?
- Can someone understand what a unit does without reading its internals? Can you change the internals without breaking consumers? If not, the boundaries need work.
- Smaller, well-bounded units are also easier for you to work with - you reason better about code you can hold in context at once, and your edits are more reliable when files are focused. When a file grows large, that's often a signal that it's doing too much.

**Working in existing codebases:**

- Explore the current structure before proposing changes. Follow existing patterns.
- Where existing code has problems that affect the work (e.g., a file that's grown too large, unclear boundaries, tangled responsibilities), include targeted improvements as part of the design - the way a good developer improves code they're working in.
- Don't propose unrelated refactoring. Stay focused on what serves the current goal.

## After the Design (architectural path)

**Create the Workspace:**

The spec is the first file this process writes. Make (or confirm) the isolated
workspace it belongs in before writing it — not after, and not appended once
implementation starts.

- **Check whether you're already isolated** before creating anything:
  ```bash
  GIT_DIR=$(cd "$(git rev-parse --git-dir)" 2>/dev/null && pwd -P)
  GIT_COMMON=$(cd "$(git rev-parse --git-common-dir)" 2>/dev/null && pwd -P)
  ```
  `GIT_DIR != GIT_COMMON` means you're already in a linked worktree — *unless*
  `git rev-parse --show-superproject-working-tree` also returns a path, which
  means you're inside a submodule, not a worktree, and the check does not
  apply. If already isolated, skip straight to writing the spec
  — unless the work issue is claimed and this worktree is on another branch.
  `git branch --list '<branch_prefix><n>-*'` names the claimed branch and
  `git rev-parse --abbrev-ref HEAD` the one you are on; when they differ,
  first stand in the main checkout, so the new worktree is not nested in
  this one: `cd "$(git rev-parse --path-format=absolute --git-common-dir)/.."`.
  Then follow "The work issue already claimed? Adopt its branch." below, so
  the work lands on the claimed branch. If more than one branch matches, stop
  and ask, as `enter` refuses the same state.
- **Ask consent** if you're not already isolated and the user hasn't stated a
  preference: "Would you like me to set up an isolated worktree for this? It
  protects your current branch from changes." Honor a declared preference
  without asking; if they decline, write the spec in place.
- **Prefer a native worktree tool** — one named like `EnterWorktree`,
  `WorktreeCreate`, or a `--worktree` flag — over hand-rolled git. It owns
  placement, branching, and cleanup; a hand-rolled `git worktree add` used
  alongside one creates phantom state the harness can't see or manage.
- **The work issue already claimed? Adopt its branch.** `enter` cuts
  `<branch_prefix><n>-<slug>` from the default branch, so when the issue
  was claimed — before brainstorming, or by the bounded path's through-race
  ending — that branch already exists, and the `-b` form below fails on it
  (`fatal: a branch named '…' already exists`). Check the existing branch
  out instead, with no `-b` and no base ref, inside `worktree_dir` (confirm
  it is git-ignored, as below):
  ```bash
  git worktree add <worktree_dir>/<n>-<slug> <branch_prefix><n>-<slug>
  cd <worktree_dir>/<n>-<slug>
  ```
  A native worktree tool that can only create branches cannot adopt one:
  add the worktree this way, then enter it with the tool's path option
  where it has one. The race's Phase 2 setup then finds
  itself already in a linked worktree and uses it, so the run stays on the
  claimed branch and the PR `race grid` opens closes the issue.
- **No native tool? Fall back to git — and always name the base ref
  explicitly:**
  ```bash
  git fetch --no-tags origin <default-branch>
  git worktree add <path> -b <branch> origin/<default-branch>
  cd <path>
  ```
  `git worktree add <path> -b <branch>` with **no base ref** starts the new
  branch at whatever HEAD the shared checkout happens to be on. That checkout
  is shared by every concurrent session, so it is routinely ahead of
  `origin/<default-branch>` by commits another session hasn't pushed yet.
  Omitting the base ref silently forks your new branch off that unpushed
  work — and pushing your branch later publishes someone else's
  work-in-progress under your name. This has already happened, not merely a
  theoretical risk: name the base explicitly every time, never a bare `-b`.
  `git fetch` only writes refs and is always safe to run against a shared
  checkout; `git pull` and `git checkout` there are not — they move HEAD out
  from under whatever else is running against it.
  - Pick `<path>` inside the project's configured `worktree_dir`
    (`${CLAUDE_PLUGIN_ROOT}/skills/race/scripts/project-config --scalar worktree_dir`) at the project root —
    its established worktree home. Before creating anything there, confirm
    it's git-ignored (`git check-ignore -q "<worktree_dir>"`); if it isn't,
    add it to `.gitignore` and commit that first, or the whole worktree's
    contents get committed into the repo.
  - If `git worktree add` fails on a permission error (a sandboxed
    environment refusing it), tell the user the sandbox blocked worktree
    creation and continue in the current directory instead.

**Documentation:**

- Post the validated design (spec) as a **comment on the work issue** — the issue the work is
  tracked under, whose body is the queue entry. The spec never becomes a file.
- **Its first line must be `# Spec: <title>`.** That marker is how any later session finds it;
  comments accumulate, so position is not an address and "the first comment" stops being true the
  moment someone replies before the spec is written.
- **Carry a `**Version:** N` header, starting at 1.** A file spec had version identity for free —
  the commit sha. A comment edited in place has none, so a reader who quotes it may be quoting a
  state that has already moved. Approval names a version; any edit after approval bumps it and
  re-opens the gate — **except a race sweep amendment** (`## Amendment <K>`, written by the
  controller during a run), which bumps it without re-opening the gate. Your human partner reviews
  an amendment after the run, in the rulings list the race hands over.
- Use elements-of-style:writing-clearly-and-concisely skill if available
- **A spec too large for one comment is a decomposition finding, not a splitting problem.** The
  limit is roughly 150,000 characters. Do not split a spec across comments: comment order is
  creation order and cannot be reordered, so a later restructuring lands below the approval and the
  document loses both its reading order and its single address. Report it and decompose into
  sub-projects, each with its own issue and spec — which this skill already requires of a design
  spanning independent subsystems.

**Spec Self-Review:**
After posting the spec comment, read it once yourself:

1. **Placeholder scan:** Any "TBD", "TODO", incomplete sections, or vague requirements? Fix them.
2. **Internal consistency:** Do any sections contradict each other? Does the architecture match the feature descriptions?
3. **Scope check:** Is this focused enough for a single implementation plan, or does it need decomposition?
4. **Ambiguity check:** Could any requirement be interpreted two different ways? If so, pick one and make it explicit.

Fix any issues inline. Then run `/pitcall:spec-review <issue>`: you wrote the spec, so you
read what you meant, and that command has a fresh reader read what is written.

**User Review Gate:**
After `/pitcall:spec-review` has reported, ask the user to review the written spec before proceeding:

> "Spec posted as a comment on #<issue>: <comment URL>. Please review it and let me know if you want to make any changes before we start writing out the implementation plan."

Wait for the user's response. If they request changes, make them and run `/pitcall:spec-review` again. Only proceed once the user approves.

**Implementation:**

- Invoke pitcall:race — it writes the detailed
  implementation plan from the approved spec, then executes it
- Do NOT invoke any other skill. The race is the next step.

## Prototypes

When a question is clearer shown than told, draw it with the skill `pitcall:prototype`:
pages copied from starter templates, in the project's own look, opened in your human
partner's browser. It is a tool, not a mode, and it is the one skill you invoke while
brainstorming: it draws and returns here. Its pages are drawings, never the product's code,
so the hard gate above does not cover them.

**Offer it just-in-time.** Do NOT offer it upfront. Wait until a question would genuinely
be clearer shown than told — a real mockup, layout or diagram question, not merely a UI
*topic*. The first time that happens, offer it then, as its own message:
> "This next part might be easier if I show you — I can draw it as a page and open it in your browser. It costs more tokens than words. Want me to?"

**This offer MUST be its own message.** Only the offer — no clarifying question, summary,
or other content. Wait for the answer. If they decline, continue in text and don't offer
again unless they raise it. If they asked for a prototype themselves, there is nothing to
offer: draw it.

**Decide for each question** whether to draw or to ask in the terminal; the skill's "Draw
or ask" is the test. A yes to the offer does not turn every question into a page.

**When the work gets its branch** — the workspace step, a direct finish, or a team
handover — keep the pages there as the skill's "Keeping them" says, and name them in the
spec.
