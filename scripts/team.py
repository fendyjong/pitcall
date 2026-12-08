#!/usr/bin/env python3
"""The team folder: where one project's rules and handovers live on this machine.

A team is several sessions on one project: a director, a brainstormer and racers
(`docs/team.md`). What they share between sessions -- `RULES.md` and the handovers -- is
kept in one folder per project, OUTSIDE the repository. A git-ignored folder inside the
checkout exists only in the checkout that made it, so every racer working in a linked
worktree would not see it.

The path differs per machine, so it is not a key of the project's committed config. It
is recorded in the machine file `$XDG_CONFIG_HOME/pitcall/team.json`, keyed by the
repository's `owner/name`:

    {"repos": {"owner/name": "/absolute/path/to/the/folder"}}

`where` answers for the checkout it runs in and says which of the files a fresh session
reads are there. For the director and the brainstormer it also says whether the handover
was written by the role command as it is now, and prints the `command:` line a handover
written now starts with. `set` records a folder and gives it a starter `RULES.md`.
Neither ever overwrites a file in the folder.

Exit status of `where`: 0 the folder exists, 3 this repository has no entry, 4 its entry
names a folder that is not there. 1 is any other failure.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "garage"))
import garage_paths  # noqa: E402
import tracker  # noqa: E402

NO_ENTRY = 3
FOLDER_MISSING = 4

RULES = "RULES.md"

#: The handover a role reads when it starts. A racer has none of its own: it resumes from
#: its race ledger and worktree, and the director's handover carries one line for it.
HANDOVERS = {
    "director": "HANDOVER-director.md",
    "brainstormer": "HANDOVER-brainstormer.md",
    "racer": "HANDOVER-director.md",
}

#: Where the role commands are. A handover's first line is `command: <fingerprint>` of the
#: command that wrote it, so a session can tell a handover an older command wrote (#111).
COMMANDS = HERE.parent / "commands"

#: The roles that write a handover. A racer writes none.
MARKED_ROLES = ("director", "brainstormer")

STARTER_RULES = """\
# Team rules for {repo}

The source of truth for how work flows in this project. Every team session reads this file
first. What each role does is in the pitcall commands (`/pitcall:director`,
`/pitcall:brainstormer`, `/pitcall:racer`); this file holds only what is specific to this
project. Where a line here conflicts with a command or repeats it, the session asks you
once and records your answer here.

Delete a heading that does not apply. Keep each rule to what a session can act on.

## Sessions

Who is on the team and how many racers run in parallel. Any session beyond the three
roles (a deploy session, for example) and whose word it acts on.

## The board

Where the state of every managed issue is kept, and what one entry looks like.

## How a spec moves

Anything this project adds to: brainstorm, spec comment, review, approval, handover to
the director, race. By default the brainstormer approves a follow-up itself when every
answer already comes from the project description, the circuit or a spec you approved;
narrow that here, or withdraw it.

## Merging

What "green" means here, and who decides the order when two branches compete.

## Lanes and shared resources

What only one racer may use at a time (a shared database, a device, a test suite) and
how a turn is called.

## Project rules racers must carry

Security, data and tooling rules a racer must follow without being reminded.

## Budget

Who reads the usage meter. Change the defaults here if this project uses other numbers:
at 90% the director pauses every racer and races one at a time until 99-100%; from 90% on
the director and the brainstormer keep their handovers current.

## Deploys

Who may deploy, on whose approval.
"""


class TeamError(RuntimeError):
    """A failure the caller reports and exits 1 on."""


def machine_file(env=None) -> Path:
    return garage_paths.config_home(env) / "pitcall" / "team.json"


def load(env=None) -> dict:
    """`{repo: folder}` from the machine file; empty when the file does not exist.

    A file that is there but unreadable is a failure, never an empty answer: "no entry"
    sends a session to ask its owner for a folder that was in fact recorded.
    """
    path = machine_file(env)
    try:
        raw = path.read_text()
    except FileNotFoundError:
        return {}
    except OSError as exc:
        raise TeamError(f"cannot read {path}: {exc}") from exc
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise TeamError(f"{path} is not valid JSON: {exc}") from exc
    repos = data.get("repos") if isinstance(data, dict) else None
    if not isinstance(repos, dict) or not all(
        isinstance(k, str) and isinstance(v, str) and v for k, v in repos.items()
    ):
        raise TeamError(
            f'{path} must be {{"repos": {{"owner/name": "/path/to/folder"}}}}'
        )
    return repos


def save(repos: dict, env=None) -> Path:
    path = machine_file(env)
    path.parent.mkdir(parents=True, exist_ok=True)
    scratch = path.with_name(path.name + ".tmp")
    scratch.write_text(json.dumps({"repos": repos}, indent=2, sort_keys=True) + "\n")
    os.replace(scratch, path)
    return path


def absolute(folder: str, env=None, cwd=None) -> Path:
    path = garage_paths.expand(folder, env)
    if not path.is_absolute():
        path = Path(cwd or os.getcwd()) / path
    return Path(os.path.normpath(path))


def checkout_roots(cwd=None) -> list:
    """The checkout this runs in and, from a linked worktree, the main one too."""
    roots = []
    for args in (("--show-toplevel",),
                 ("--path-format=absolute", "--git-common-dir")):
        try:
            out = tracker.run("git", "rev-parse", *args, cwd=cwd).strip()
        except tracker.TrackerError:
            continue
        if out:
            path = Path(out)
            roots.append(path.parent if args[-1] == "--git-common-dir" else path)
    return roots


def inside(folder: Path, roots) -> Path | None:
    for root in roots:
        try:
            folder.resolve().relative_to(Path(root).resolve())
        except ValueError:
            continue
        return Path(root)
    return None


def fingerprint(path) -> str:
    """The first 12 hex digits of the SHA-256 of the command file's bytes."""
    try:
        data = Path(path).read_bytes()
    except OSError as exc:
        raise TeamError(f"cannot read the command file {path}: {exc}") from exc
    return hashlib.sha256(data).hexdigest()[:12]


def handover_state(path: Path, mark: str) -> str:
    """`missing`, or which command wrote the handover, judged by its first line."""
    if not path.is_file():
        return "missing"
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            first = handle.readline().rstrip("\r\n")
    except OSError as exc:
        raise TeamError(f"cannot read the handover {path}: {exc}") from exc
    if first == f"command: {mark}":
        return "present, current"
    if first.startswith("command: "):
        return "present, written by an older command"
    return "present, no command mark"


def describe(folder: Path, role=None) -> list:
    """The lines `where` prints for a folder that exists."""
    def line(label, name):
        path = folder / name
        return f"{label}: {path} ({'present' if path.is_file() else 'missing'})"

    lines = [f"team folder: {folder}", line("rules", RULES)]
    if role in MARKED_ROLES:
        mark = fingerprint(COMMANDS / f"{role}.md")
        path = folder / HANDOVERS[role]
        lines += [f"handover: {path} ({handover_state(path, mark)})", f"command: {mark}"]
    elif role:
        lines.append(line("handover", HANDOVERS[role]))
    return lines


def where(repo, role=None, folder=None, env=None, cwd=None):
    """`(exit status, lines)` for the repo's team folder, or for `folder` when given."""
    if folder is None:
        recorded = load(env).get(repo)
        if recorded is None:
            return NO_ENTRY, [
                f"no team folder is recorded for {repo} on this machine "
                f"({machine_file(env)}).",
                "Ask the owner which folder to use, then run: team.py set <folder>",
            ]
        path = absolute(recorded, env, cwd)
    else:
        path = absolute(folder, env, cwd)
    if not path.is_dir():
        return FOLDER_MISSING, [
            f"team folder: {path} (missing)",
            "The folder is not on this machine. Ask the owner whether to create it "
            "here or use another, then run: team.py set <folder>",
        ]
    return 0, describe(path, role)


def set_folder(repo, folder, env=None, cwd=None, roots=()):
    """Record `folder` for `repo`, create it, and give it a starter RULES.md."""
    path = absolute(folder, env, cwd)
    root = inside(path, roots)
    if root is not None:
        raise TeamError(
            f"{path} is inside the checkout {root}. A folder there is missing from "
            f"every linked worktree, where racers work. Choose a folder outside the "
            f"repository."
        )
    if path.exists() and not path.is_dir():
        raise TeamError(f"{path} exists and is not a folder")
    repos = load(env)
    before = repos.get(repo)
    path.mkdir(parents=True, exist_ok=True)
    lines = []
    rules = path / RULES
    if rules.exists():
        lines.append(f"kept the existing {rules}")
    else:
        rules.write_text(STARTER_RULES.format(repo=repo))
        lines.append(f"wrote a starter {rules}: fill it in before the first session")
    repos[repo] = str(path)
    saved = save(repos, env)
    if before and before != str(path):
        lines.append(f"replaced the earlier folder {before}")
    lines.insert(0, f"team folder for {repo}: {path} (recorded in {saved})")
    return lines


def main(argv=None, env=None, cwd=None, repo_of=tracker.origin_repo,
         roots_of=checkout_roots, out=print):
    ap = argparse.ArgumentParser(prog="team")
    sub = ap.add_subparsers(dest="verb", required=True)
    w = sub.add_parser("where", help="the team folder for this repository")
    w.add_argument("--role", choices=sorted(HANDOVERS),
                   help="also report the handover this role reads when it starts")
    w.add_argument("--dir", dest="folder",
                   help="report on this folder instead of the recorded one")
    s = sub.add_parser("set", help="record the team folder for this repository")
    s.add_argument("folder")
    for p in (w, s):
        p.add_argument("--repo", help="owner/name; default: this checkout's origin")
    args = ap.parse_args(argv)

    repo = args.repo or repo_of(cwd)
    if args.verb == "where":
        status, lines = where(repo, args.role, args.folder, env, cwd)
    else:
        status, lines = 0, set_folder(repo, args.folder, env, cwd, roots_of(cwd))
    for line in lines:
        out(line)
    return status


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (TeamError, tracker.TrackerError) as exc:
        sys.exit(f"team: {exc}")
