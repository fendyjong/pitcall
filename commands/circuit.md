---
description: Start this project's circuit — set where it lives, write the starter files, and fill the index and first sectors from what the project already knows, citing every ruling
argument-hint: [folder — default docs/circuit/]
---

Start this project's **circuit**: the tracked description of the project as it stands.
`${CLAUDE_PLUGIN_ROOT}/docs/circuit.md` says what a circuit is and what belongs in one;
read it in full before doing anything below. Where this command and that file disagree,
the file is right.

This command runs in the project being described, never in this plugin's own checkout.

## Arguments

`$ARGUMENTS`

Empty, or the folder to keep the circuit in, relative to the checkout.

---

# Step 1 — Find out where things stand

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/circuit.py check
```

- **Exit 0** → the project has a circuit and it passes. Report the folder and stop. Extend
  it only if your human partner asks, and then from Step 4.
- **Exit 1** → it has one with problems. Report each line. Fix what is mechanical (list an
  unlisted sector in the index, drop a row for a sector that is gone); a file over its cap
  is split or pruned with your human partner, not by you alone. A line about a retired
  reference or about `retired.md` is not mechanical: report it and change no citation;
  what happens to it is your human partner's call. Then stop.
- **Exit 3** → the project has no circuit. Continue.
- Any other failure (no config at all) → say that `/pitcall:setup` comes first, and stop.

# Step 2 — Work on a branch

The circuit and the config are tracked. Never write either on the default branch. If you
are on it, make a branch for this work the way the project makes its branches — claim an
issue for it with `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/enter.py <issue>` when the
project works from issues — and continue there.

# Step 3 — Set the key and write the starter files

1. The folder is the argument when one was given, `docs/circuit/` otherwise. Say which
   you are using and that it is this tool's convention when it is.
2. Add `"circuit_dir": "<folder>"` to `.pitcall/config.json`, changing nothing else in it.
3. Run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/circuit.py init`. It never overwrites.

# Step 4 — Fill it from what the project already knows

Read, in this order, and stop reading a source once it stops yielding anything new:

1. the README and the project's instruction files (`CLAUDE.md`, `AGENTS.md`, rules folders);
2. its design and architecture docs;
3. the team folder's `RULES.md` and handovers, when
   `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/team.py where` exits 0 — a handover's "what a
   newcomer would get wrong" is a list of rulings;
4. issues that carry rulings: a parent issue's rulings comment, an approved `# Spec:`
   comment. Read the ones the sources above name; do not sweep the whole tracker.

Then write:

- **The index** (`circuit.md`): what the project is, its vocabulary, the rulings that
  hold across every area, how it is built in a few lines, and one row per sector.
- **One sector per area** that has rulings of its own (`sectors/<name>.md`): that area's
  rulings and how it is built. Start with the areas in flight; a sector nobody is working
  in can wait for the first spec that touches it.

Rules, each of which is what keeps the circuit from being a second thing that drifts:

- **Every ruling ends with its source:** an issue number, or the file it came from. A
  ruling you cannot source is not written. Collect those as questions.
- **Your summary is not a ruling.** Where a source gives your human partner's own words,
  use them. Where two sources disagree, that is a question, never a choice you make.
- **Current truth only.** A ruling a later one replaced is left out.
- **Only what the code cannot say.** No copy of a schema, an API or a file listing.
- **No status.** Nothing about what is in progress, merged or deployed.
- Check each statement about how the project is built against the default branch before
  writing it. A layout that was reorganised reads exactly like one that was not.

# Step 5 — Ask what you could not source

Put the questions from Step 4 to your human partner in one batch, each with what you
found and where. Write their answers in, in their words, sourced as "ruled <date>".
What they leave unanswered stays out of the circuit.

# Step 6 — Check, and hand back

Run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/circuit.py check` and fix what it reports. Do
not commit, push or open a pull request unless your human partner asks: they read the
circuit before it becomes the thing every later spec is held against.

# Output

1. The folder, and that `circuit_dir` was added to the config.
2. Each file written, with its line count and the sources it drew on.
3. The questions asked and how each was answered, and any left open.
4. What `circuit.py check` printed.
5. That nothing is committed, and what branch the work is on.
