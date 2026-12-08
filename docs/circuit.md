# The circuit

An issue records one decision: what was ruled, when, and why. That is a log, and a log is
scattered and sometimes superseded. Nothing in it says what is true of the project *now*,
so a spec written three issues later can contradict a ruling nobody remembered, and every
session rebuilds the same picture from surveys and old threads.

The circuit is the other half: the project as it stands, written down once and kept true.

| | Issues and specs | The circuit |
|---|---|---|
| Records | each decision, and why | what is true now |
| Shape | a log | one current description |
| Changes | a new comment | the old line is replaced |

## What it is

A folder in the project's repository, named by the config key `circuit_dir`
(`docs/circuit/` by convention):

```
circuit.md           the index, read in full
sectors/<name>.md    one area each, read only when the work touches that area
retired.md           references that must no longer be cited; only there once a ruling was replaced
```

`circuit.md` holds what the project is, its vocabulary, the rulings that hold across every
area, how it is built in a few lines, and a table of the sectors. A sector holds one area's
rulings and how that area is built.

It is tracked on purpose. It changes in the same pull request that changes the truth, the
change is reviewed in that diff, and every linked worktree reads its own branch's copy.

## What belongs in it

- **Current truth only.** A statement that stopped being true is replaced. The new one is
  never appended beside it; the history is in the issue. The one thing kept about a
  replaced ruling is its reference, in `retired.md`, so that nothing cites it again.
- **Only what the code cannot say:** what things are called, what was ruled, why the parts
  are arranged as they are. Not a copy of the schema or the API.
- **One line per ruling, ending with its issue.** The reason lives in the issue.
- **No status.** Where the work stands is read from the tracker, never written here: a
  status section edited by several branches at once conflicts on every pull request.

## Who reads it, and when

It is split so that its cost does not grow with the project.

| Reader | Reads | When |
|---|---|---|
| the session writing a spec | the index once; then the sectors the issue touches | per spec |
| a session about to ask its human how the project should behave | the index; the sector the question is about | before asking |
| `/pitcall:spec-review` | the index and the sectors the spec's work touches | once per review |
| the race's final review | the index and the sectors the branch's changes touch | once per review |
| a driver implementing one task | nothing | the spec and the plan carry what it needs |

## Who updates it

- **When a spec is approved,** the session that wrote it puts the spec's rulings into the
  circuit on the issue's branch, so they land with the work and not before it.
- **During the race,** where what gets built differs from what a sector says about how the
  project is built, the sector is corrected in the same branch.
- **When a session had to ask,** or had a ruling from an older issue confirmed, the line
  goes in on the branch of the work that needed it. Once `/pitcall:circuit` has started a circuit,
  that is how it grows: by need, never by going back through old issues.

## What keeps it true

- **Spec review** (`/pitcall:spec-review`, Phase 2) holds the spec against the circuit. A
  spec that contradicts it is never fixed mechanically: either the spec is wrong or a
  ruling is changing, and only a person can say which.
- **The final review** of a race treats a circuit statement the branch made false, and did
  not correct, as an introduced must-fix finding.
- **`circuit.py check`** keeps it readable: the index lists every sector, every listed
  sector exists, and no file is over its cap (200 lines for the index, 400 for a sector).
  A file at its cap is split or pruned. It also fails when a tracked file cites a
  reference that `retired.md` lists.

## What rests on a decision

A circuit line ends with its issue, and so do the comments and tests that follow a ruling.
Those citations are the map from a decision to what rests on it. `circuit.py cites` reads
it:

```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/circuit.py cites '#74'
```

Give it the reference as the project writes it, in quotes: an unquoted `#` starts a shell
comment. It lists the circuit lines, the lines of tracked files (with every checked-out
submodule) counted by top-level folder, and the open issues whose body, spec or comments
cite it. `#74` never matches `#745`.

It changes nothing. It exits 0 when it searched everything, also when nothing cites the
reference. What it could not search (a submodule that is not checked out, the open issues
when GitHub cannot be read) it names on a `NOT SEARCHED` line, and it exits 1.

It searches the checkout it runs in and the open issues. Other branches, closed issues and
binary files are not searched. A citation written as a link is found by asking for that form
(`cites 'issues/74'`). One that a line break splits in two is not found; for a reference of
several words, a closing line counts the lines that cite its first word without the rest.

## When a decision changes

Any ruling may be changed by the person who made it. This is what makes that safe:

- **Before anything is written,** the session lists what cites the ruling with
  `circuit.py cites` and shows it. Each citation in a file is sorted: it changes, it stays
  (the same reference, another ruling), or it is kept (a file that is never edited again).
- **An open spec that rests on the old ruling loses its approval** when the person says yes
  to the change, each one named to them first. Its status line goes back to draft with the
  reason; it then depends on the change's issue, and it is approved again once it follows
  the new ruling. For one being raced, they choose: its race stops, or it lands first
  and the lists are made again.
- **A ruling whose line cites no issue** has no reference. What rests on it
  is found by searching for its words, by hand, and nothing is retired.
- **A change too large for one spec** is staged as the person says. There is no rule for
  that yet.
- **On the work's branch,** the circuit line is replaced, and every place in the changes
  list follows the new ruling and cites the new issue.
- **Afterwards,** a reference that was replaced whole is listed in `retired.md`, beside
  `circuit.md`:

  ```markdown
  - `#74` replaced by #200
  - `#81` replaced by #203, kept in `migrations/`, `CHANGELOG.md`
  ```

  `circuit.py check` then fails, with one line per place, when a tracked file cites a
  listed reference outside its kept paths (a path is kept when it equals one or lies under
  it, counted from the checkout's root). `retired.md` itself is not searched, and neither
  are submodules: `check` gives the same answer in every checkout. Binary files are not
  searched, by `check` or by `cites`, so `check` never fails on a line `cites` did not
  list. A line of `retired.md` that starts with `- ` and is not in one of the two forms is
  itself a problem.

A branch that was under way when the decision changed can bring the old citation back;
with `check` in the project's CI, it cannot land. The old issue also gets a comment that
starts `Replaced,` and names the issue holding the new ruling, from the day the change is
approved; when a change is dropped before any of it landed, that comment is edited to
start `Dropped,`. Until the work lands, the code and the circuit still follow the old
ruling.

A reference that still stands for other rulings is not retired: its citations are sorted
in the spec, and nothing guards them afterwards.

## Commands

```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/circuit.py where    # the folder
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/circuit.py init     # starter index and sectors folder; never overwrites
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/circuit.py check    # exit 1 and one line per problem
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/circuit.py cites '#74'   # everywhere a decision is cited
```

Each exits 3 and writes nothing in a project whose config does not set `circuit_dir`. That
is how every step above is skipped in a project without a circuit: nothing happens.

To start one, run `/pitcall:circuit`: it sets `circuit_dir`, runs `init`, and fills the
index and the first sectors from what the project already records, citing each ruling and
asking you what it cannot source. By hand, the same thing is: set
`"circuit_dir": "docs/circuit/"` in `.pitcall/config.json`, run `init`, fill in the index,
and commit both. Add `circuit.py check` to the project's own CI if you
want the caps and the index enforced on every pull request.
