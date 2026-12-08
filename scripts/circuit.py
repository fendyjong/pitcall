#!/usr/bin/env python3
"""The circuit: what is true of a project now, kept where every branch can see it.

Decisions are recorded issue by issue, and that is a log: scattered, sometimes superseded.
The circuit is the other half -- the project as it stands -- so a spec written three
issues later does not contradict a ruling nobody remembered (`docs/circuit.md`).

It lives in the project's repository, in the folder the config key `circuit_dir` names:

    circuit.md           the index, read in full
    sectors/<name>.md    one area each, read only when the work touches that area
    retired.md           references that must no longer be cited; only there once a ruling was replaced

It is tracked, so it changes in the same pull request that changes the truth and every
linked worktree reads its own branch's copy.

`check` keeps it readable at any project size. A sector the index does not list is never
found by a reader who starts at the index; a listed sector that is not there sends a
reader to nothing; and a file over its cap is one every session pays for in full, so it
is split or pruned rather than left to grow. It also fails when a tracked file cites a
reference that retired.md lists, outside the paths that entry keeps.

`cites` reads the other way: given a reference as the project writes it (`#74`), it lists
every circuit line, line of a tracked file and open issue that cites it, so the work that
rests on a decision is found before the decision changes. It changes nothing, and names
what it could not search.

Exit status: 0 fine, 1 `check` found a problem or `cites` could not search everything,
2 `cites` was given no usable reference, 3 the project has no `circuit_dir`. 3 is how a
caller skips the step in a project without a circuit: by nothing happening.
"""

from __future__ import annotations

import argparse
import functools
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lane_config  # noqa: E402
import tracker  # noqa: E402

NO_CIRCUIT = 3

KEY = "circuit_dir"
INDEX = "circuit.md"
SECTORS = "sectors"
RETIRED = "retired.md"

#: - `<reference>` replaced by #<n>[, kept in `<path>`, `<path>`]
RETIRED_ENTRY = re.compile(r"- `([^`]+)` replaced by #(\d+)((?:, kept in `[^`]+`(?:, `[^`]+`)*)?)")
RETIRED_FORM = ("not a retired entry: write - `<reference>` replaced by #<n>, "
                "optionally followed by: , kept in `<path>`")

#: Lines, not bytes: a line is what a person prunes. The index is read by every session
#: that starts on the project, a sector only by the work that touches it.
INDEX_MAX_LINES = 200
SECTOR_MAX_LINES = 400

#: A sector as the index names it: `sectors/<name>.md`, in a link or in backticks.
SECTOR_REF = re.compile(r"(?<![\w/.-])sectors/([A-Za-z0-9][A-Za-z0-9._-]*\.md)\b")

CITES_USAGE = ("cites needs the reference in quotes, for example: cites '#74' "
               "(an unquoted # starts a shell comment)")

#: The open issues, as one paginated request that carries each body and comment count.
ISSUES = "issues?state=open&per_page=100"

#: A tracked-file line is cut here; a circuit line is a ruling and is never cut.
LINE_CUT = 160

#: What a GitHub read can fail with: `gh` failing, `gh` missing, or output that is not JSON.
READ_ERRORS = (tracker.TrackerError, OSError, ValueError)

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


def citation(reference: str) -> re.Pattern:
    """A line cites `reference` when it holds its words in order, with only spaces or
    tabs between them, not run into a letter, digit or `_` on either side."""
    words = reference.split()
    pattern = r"[ \t]+".join(re.escape(word) for word in words)
    if re.match(r"\w", words[0][0]):
        pattern = r"(?<!\w)" + pattern
    if re.match(r"\w", words[-1][-1]):
        pattern += r"(?!\w)"
    return re.compile(pattern)


def _plural(count: int, word: str) -> str:
    return f"{count} {word}" if count == 1 else f"{count} {word}s"


def grep(root: Path, word: str, submodules: bool = True) -> list:
    """(path, line number, text) for each line of a tracked file holding `word`, in the
    working tree and, unless `submodules` is false, every checked-out submodule. Not run
    through `tracker.run`: exit 1 means no line, not a failure."""
    command = ["git", "grep", "-n", "-I", "--null", "-F", "-e", word]
    if submodules:
        command.insert(5, "--recurse-submodules")
    result = subprocess.run(command, cwd=root, capture_output=True)
    if result.returncode == 1:
        return []
    if result.returncode != 0:
        stderr = result.stderr.decode("utf-8", "replace").strip()
        raise tracker.TrackerError(f"git grep failed: {stderr or 'no stderr'}")
    found = []
    for raw in result.stdout.split(b"\n"):
        if raw:
            path, number, text = raw.split(b"\0", 2)
            found.append((path.decode("utf-8", "replace"), int(number),
                          text.decode("utf-8", "replace")))
    return found


def _kept(path: str, kept: list) -> bool:
    return any(path == k.rstrip("/") or path.startswith(k.rstrip("/") + "/") for k in kept)


def retired(root: Path, circuit: Path) -> list:
    """Every reason `retired.md` fails `check`: a malformed entry, or a tracked file
    outside an entry's kept paths that cites its reference. No `retired.md`, no git."""
    path = circuit / RETIRED
    if not path.is_file():
        return []
    found, entries = [], []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.startswith("- "):
            continue
        match = RETIRED_ENTRY.fullmatch(line.rstrip())
        if match is None:
            found.append(f"{path}:{number}: {RETIRED_FORM}")
            continue
        entries.append((match[1], match[2], re.findall(r"`([^`]+)`", match[3])))
    try:
        own = (path.resolve().relative_to(Path(root).resolve()).as_posix(),)
    except ValueError:  # a circuit outside the checkout holds none of its lines
        own = ()
    for reference, replaced_by, kept in entries:
        pattern = citation(reference)
        try:
            lines = grep(root, reference.split()[0], submodules=False)
        except tracker.TrackerError as exc:
            found.append(f"{RETIRED} could not be enforced: {exc}")
            break
        for cited, number, text in lines:
            if cited in own or _kept(cited, kept) or not pattern.search(text):
                continue
            found.append(f"{cited}:{number}: cites '{reference}', which #{replaced_by} "
                         f"replaced ({RETIRED})")
    return found


def unchecked_submodules(root: Path) -> list:
    """Submodules `git grep` passes over in silence: `git submodule status` marks them `-`."""
    status = tracker.run("git", "submodule", "status", "--recursive", cwd=root)
    return [line[1:].split(" ", 1)[1] for line in status.splitlines() if line.startswith("-")]


def ruling(lines: list, index: int) -> str:
    """The whole ruling the circuit line at `index` belongs to: a continuation line is
    shown from its `- ` line, since a ruling's issue usually sits on its last line."""
    if lines[index].startswith((" ", "\t")):
        start = index
        while start > 0 and lines[start - 1].startswith((" ", "\t")):
            start -= 1
        if start > 0 and lines[start - 1].startswith("- "):
            return " ".join(line.strip() for line in lines[start - 1:index + 1])
    return lines[index].strip()


@functools.lru_cache(maxsize=None)
def _origin(root: str) -> str:
    return tracker.origin_repo(cwd=root)


def gh_api(root: Path, path: str) -> list:
    """Every item `gh api repos/<origin>/<path>` returns, across its pages."""
    raw = tracker.run("gh", "api", f"repos/{_origin(str(root))}/{path}", "--paginate",
                      "--jq", ".[] | @json", cwd=root)
    return [json.loads(line) for line in raw.split("\n") if line.strip()]


def _cited_lines(text, pattern) -> int:
    return sum(1 for line in (text or "").split("\n") if pattern.search(line))


def issue_places(github, pattern) -> tuple:
    """(number, title, place, lines, url) for each body or comment of an open issue that
    cites, and a reason for each issue whose comments could not be read. Raises when the
    list itself cannot be read."""
    places, missed = [], []
    for issue in sorted(github(ISSUES), key=lambda issue: issue["number"]):
        if issue.get("pull_request") is not None:
            continue
        number, title = issue["number"], issue["title"]
        count = _cited_lines(issue.get("body"), pattern)
        if count:
            places.append((number, title, "body", count, issue["html_url"]))
        if not issue.get("comments"):
            continue
        try:
            comments = github(f"issues/{number}/comments")
        except READ_ERRORS as exc:
            missed.append(f"comments of #{number}: {exc}")
            continue
        for comment in comments:
            body = comment.get("body") or ""
            count = _cited_lines(body, pattern)
            if count:
                place = "spec" if body.startswith("# Spec:") else "comment"
                places.append((number, title, place, count, comment["html_url"]))
    return places, missed


def cites(root: Path, circuit: Path, reference: str, github, out) -> int:
    """Print everything that cites `reference`. 1 when something was not searched."""
    words = reference.split()
    whole, first = citation(reference), citation(words[0])
    try:
        prefix = circuit.resolve().relative_to(root.resolve()).as_posix() + "/"
    except ValueError:  # a circuit outside the checkout holds none of its lines
        prefix = None
    in_circuit, tracked, partial = [], [], 0
    for path, number, text in grep(root, words[0]):
        if not whole.search(text):
            partial += bool(first.search(text))
        elif prefix and path.startswith(prefix):
            in_circuit.append((path, number, text))
        else:
            tracked.append((path, number, text))
    not_searched = [f"submodule {path} is not checked out"
                    for path in unchecked_submodules(root)]

    commit = tracker.run("git", "rev-parse", "--short", "HEAD", cwd=root).strip()
    dirty = tracker.run("git", "status", "--porcelain", "-uno", cwd=root).strip()
    out(f"citations of '{reference}'")
    out(f"searched: {root} at {commit}" + (", with uncommitted changes" if dirty else ""))

    out(f"circuit: {_plural(len(in_circuit), 'line')}")
    files = {}
    for path, number, _ in sorted(in_circuit):
        if path not in files:
            files[path] = (root / path).read_text(encoding="utf-8",
                                                  errors="replace").split("\n")
        out(f"  {path}:{number}: {ruling(files[path], number - 1)}")

    folders = {}
    for path, _, _ in tracked:
        top = path.split("/", 1)[0] + ("/" if "/" in path else "")
        folders[top] = folders.get(top, 0) + 1
    paths = {path for path, _, _ in tracked}
    out(f"tracked files: {_plural(len(tracked), 'line')} in {_plural(len(paths), 'file')}")
    for top, count in sorted(folders.items(), key=lambda item: (-item[1], item[0])):
        out(f"  {top} {count}")
    for path, number, text in sorted(tracked):
        out(f"  {path}:{number}: {text.strip()[:LINE_CUT]}")

    try:
        places, missed = issue_places(github, whole)
    except READ_ERRORS as exc:
        not_searched.append(f"open issues: {exc}")
    else:
        out(f"open issues: {_plural(len({place[0] for place in places}), 'issue')}")
        for number, title, place, count, url in places:
            out(f"  #{number} {title}: {place}, {_plural(count, 'line')}, {url}")
        not_searched += missed

    if len(words) > 1 and partial:
        verb = "cites" if partial == 1 else "cite"
        out(f"also: {_plural(partial, 'other line')} {verb} '{words[0]}' without the "
            f"rest; run cites '{words[0]}' to see them")
    for reason in not_searched:
        out(f"NOT SEARCHED: {reason}")
    return 1 if not_searched else 0


def main(argv=None, cfg=None, root=None, out=print, github=None):
    ap = argparse.ArgumentParser(prog="circuit")
    sub = ap.add_subparsers(dest="verb", required=True)
    sub.add_parser("where", help="print the circuit folder")
    sub.add_parser("init", help="write the starter files that are not there yet")
    sub.add_parser("check", help="the index lists every sector, nothing is over its cap, "
                   "and nothing cites a retired reference")
    cites_parser = sub.add_parser("cites", help="list everywhere a reference is cited")
    cites_parser.add_argument("reference", nargs="?")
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
    if args.verb == "cites":
        reference = args.reference
        if not reference or not reference.strip() or "\n" in reference or "\r" in reference:
            print(f"circuit: {CITES_USAGE}", file=sys.stderr)
            return 2
        if github is None:
            github = functools.partial(gh_api, root)
        return cites(root, circuit, reference, github, out)
    found = problems(circuit) + retired(root, circuit)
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
