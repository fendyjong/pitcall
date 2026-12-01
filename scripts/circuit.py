#!/usr/bin/env python3
"""The circuit: what is true of a project now, kept where every branch can see it.

Decisions are recorded issue by issue, and that is a log: scattered, sometimes superseded.
The circuit is the other half -- the project as it stands -- so a spec written three
issues later does not contradict a ruling nobody remembered (`docs/circuit.md`).

It lives in the project's repository, in the folder the config key `circuit_dir` names:

    circuit.md           the index, read in full
    sectors/<name>.md    one area each, read only when the work touches that area

It is tracked, so it changes in the same pull request that changes the truth and every
linked worktree reads its own branch's copy.

`check` keeps it readable at any project size. A sector the index does not list is never
found by a reader who starts at the index; a listed sector that is not there sends a
reader to nothing; and a file over its cap is one every session pays for in full, so it
is split or pruned rather than left to grow.

Exit status: 0 fine, 1 `check` found a problem, 3 the project has no `circuit_dir`. 3 is
how a caller skips the step in a project without a circuit: by nothing happening.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lane_config  # noqa: E402
import tracker  # noqa: E402

NO_CIRCUIT = 3

KEY = "circuit_dir"
INDEX = "circuit.md"
SECTORS = "sectors"

#: Lines, not bytes: a line is what a person prunes. The index is read by every session
#: that starts on the project, a sector only by the work that touches it.
INDEX_MAX_LINES = 200
SECTOR_MAX_LINES = 400

#: A sector as the index names it: `sectors/<name>.md`, in a link or in backticks.
SECTOR_REF = re.compile(r"(?<![\w/.-])sectors/([A-Za-z0-9][A-Za-z0-9._-]*\.md)\b")

STARTER_INDEX = """\
# The circuit: {project}

What is true of this project now. A session reads this file in full before it designs or
reviews anything, and reads a sector only when its work touches that area.

Rules for editing it:

- **Current truth only.** Replace a statement that stopped being true; never append the
  new one beside it. The history is in the issue each line names.
- **Only what the code cannot say:** what things are called, what was ruled, why the
  parts are arranged as they are.
- **Change it in the pull request that changes the truth.**
- **No status.** Where the work stands is read from the tracker, not written here.

## What this project is

Two or three sentences: who it is for and what it does for them.

## Vocabulary

| Word | Means |
|---|---|

## Standing rulings

Rulings that hold across every sector. One line each, ending with the issue that made it.

## How it is built

The parts and what each one owns, in a few lines. Detail belongs in a sector.

## Sectors

| Sector | Covers |
|---|---|
"""


def folder(cfg, root) -> Path | None:
    """The circuit folder, or None when the project has none.

    Absent and `null` are the same answer. Anything else that is not a non-empty string
    is a failure: a caller that skipped on it would skip a circuit the project meant to
    have.
    """
    value = cfg.get(KEY)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise tracker.TrackerError(
            f"{KEY} must be a folder path or null, not {value!r}"
        )
    return Path(root) / value


def line_count(path: Path) -> int:
    try:
        return len(path.read_text(encoding="utf-8").splitlines())
    except UnicodeDecodeError as exc:
        raise tracker.TrackerError(f"{path} is not UTF-8: {exc}") from exc


def problems(circuit: Path) -> list:
    """Every reason this circuit fails `check`; empty when it passes."""
    index = circuit / INDEX
    if not index.is_file():
        return [f"{index} is missing: run `circuit.py init`"]
    found = []
    lines = line_count(index)
    if lines > INDEX_MAX_LINES:
        found.append(
            f"{index} has {lines} lines, over the cap of {INDEX_MAX_LINES}: move "
            f"detail into a sector, or prune what stopped being true"
        )
    listed = set(SECTOR_REF.findall(index.read_text(encoding="utf-8")))
    sector_dir = circuit / SECTORS
    present = {p.name for p in sector_dir.glob("*.md")} if sector_dir.is_dir() else set()
    for name in sorted(present - listed):
        found.append(
            f"{sector_dir / name} is not listed in {INDEX}: a reader who starts at "
            f"the index never finds it"
        )
    for name in sorted(listed - present):
        found.append(f"{INDEX} lists {SECTORS}/{name}, which does not exist")
    for name in sorted(present):
        lines = line_count(sector_dir / name)
        if lines > SECTOR_MAX_LINES:
            found.append(
                f"{sector_dir / name} has {lines} lines, over the cap of "
                f"{SECTOR_MAX_LINES}: split the sector, or prune what stopped being true"
            )
    return found


def init(circuit: Path, project: str) -> list:
    """Create the starter files that are not there yet. Never overwrites."""
    lines = []
    (circuit / SECTORS).mkdir(parents=True, exist_ok=True)
    index = circuit / INDEX
    if index.exists():
        lines.append(f"kept the existing {index}")
    else:
        index.write_text(STARTER_INDEX.format(project=project), encoding="utf-8")
        lines.append(f"wrote a starter {index}: fill it in, then commit it")
    lines.append(f"sectors go in {circuit / SECTORS}/<name>.md, each listed in {INDEX}")
    return lines


def main(argv=None, cfg=None, root=None, out=print):
    ap = argparse.ArgumentParser(prog="circuit")
    sub = ap.add_subparsers(dest="verb", required=True)
    sub.add_parser("where", help="print the circuit folder")
    sub.add_parser("init", help="write the starter files that are not there yet")
    sub.add_parser("check", help="the index lists every sector and nothing is over its cap")
    args = ap.parse_args(argv)

    root = Path(root) if root is not None else lane_config.worktree_root()
    cfg = cfg if cfg is not None else tracker.config(root)
    circuit = folder(cfg, root)
    if circuit is None:
        out(f"this project has no circuit: {KEY} is not set in its pitcall config")
        return NO_CIRCUIT

    if args.verb == "where":
        out(str(circuit))
        return 0
    if args.verb == "init":
        for line in init(circuit, root.name):
            out(line)
        return 0
    found = problems(circuit)
    for line in found:
        out(line)
    if not found:
        out(f"circuit ok: {circuit}")
    return 1 if found else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (tracker.TrackerError, RuntimeError) as exc:
        sys.exit(f"circuit: {exc}")
