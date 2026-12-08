"""The circuit: found from the config, and kept readable by `check`."""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import circuit  # noqa: E402
import tracker  # noqa: E402

CFG = {"circuit_dir": "docs/circuit/"}


def run(argv, root, cfg=CFG):
    lines = []
    return circuit.main(argv, cfg=cfg, root=root, out=lines.append), lines


def made(tmp_path, sectors=(), listed=None, index_extra=""):
    """A circuit with these sector files, its index listing `listed` (default: all)."""
    home = tmp_path / "docs" / "circuit"
    (home / "sectors").mkdir(parents=True)
    for name in sectors:
        (home / "sectors" / f"{name}.md").write_text(f"# {name}\n")
    rows = "".join(f"| [{n}](sectors/{n}.md) | x |\n"
                   for n in (sectors if listed is None else listed))
    (home / "circuit.md").write_text("# The circuit\n\n## Sectors\n\n" + rows + index_extra)
    return home


@pytest.mark.parametrize("cfg", [{}, {"circuit_dir": None}])
@pytest.mark.parametrize("argv", [["where"], ["init"], ["check"], ["cites", "#74"]])
def test_a_project_without_the_key_exits_3_and_writes_nothing(tmp_path, cfg, argv):
    """How a caller skips the step in a project with no circuit: nothing happens."""
    status, lines = run(argv, tmp_path, cfg)
    assert status == circuit.NO_CIRCUIT
    assert "circuit_dir" in lines[0]
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("value", ["", "  ", 3, [], True])
def test_a_key_that_is_not_a_path_is_a_failure_not_a_skip(tmp_path, value):
    with pytest.raises(tracker.TrackerError, match="circuit_dir"):
        run(["check"], tmp_path, {"circuit_dir": value})


def test_where_resolves_the_folder_against_the_checkout(tmp_path):
    status, lines = run(["where"], tmp_path)
    assert (status, lines) == (0, [str(tmp_path / "docs/circuit")])


def test_init_writes_a_starter_index_and_the_sectors_folder(tmp_path):
    status, _ = run(["init"], tmp_path)
    home = tmp_path / "docs" / "circuit"
    assert status == 0
    assert (home / "sectors").is_dir()
    text = (home / "circuit.md").read_text()
    assert text.startswith(f"# The circuit: {tmp_path.name}\n")
    assert "## Standing rulings" in text and "## Sectors" in text


def test_a_starter_circuit_passes_check(tmp_path):
    run(["init"], tmp_path)
    status, lines = run(["check"], tmp_path)
    assert status == 0 and lines[0].startswith("circuit ok")


def test_init_never_overwrites_an_index(tmp_path):
    home = made(tmp_path)
    (home / "circuit.md").write_text("ours\n")
    _, lines = run(["init"], tmp_path)
    assert (home / "circuit.md").read_text() == "ours\n"
    assert any("kept the existing" in line for line in lines)


def test_check_without_an_index_fails_and_names_init(tmp_path):
    status, lines = run(["check"], tmp_path)
    assert status == 1
    assert "circuit.md is missing" in lines[0] and "init" in lines[0]


def test_check_passes_when_every_sector_is_listed(tmp_path):
    made(tmp_path, sectors=("billing", "chat"))
    assert run(["check"], tmp_path)[0] == 0


def test_a_sector_the_index_does_not_list_fails(tmp_path):
    """A reader starts at the index, so an unlisted sector is never read."""
    made(tmp_path, sectors=("billing", "chat"), listed=("billing",))
    status, lines = run(["check"], tmp_path)
    assert status == 1
    assert len(lines) == 1 and "chat.md is not listed" in lines[0]


def test_a_listed_sector_that_does_not_exist_fails(tmp_path):
    made(tmp_path, sectors=("billing",), listed=("billing", "gone"))
    status, lines = run(["check"], tmp_path)
    assert status == 1
    assert lines == ["circuit.md lists sectors/gone.md, which does not exist"]


def test_a_sector_named_in_backticks_counts_as_listed(tmp_path):
    made(tmp_path, sectors=("billing",), listed=(), index_extra="See `sectors/billing.md`.\n")
    assert run(["check"], tmp_path)[0] == 0


def test_a_path_that_only_ends_like_a_sector_is_not_a_listing(tmp_path):
    made(tmp_path, sectors=("billing",), listed=(),
         index_extra="Old copy: archive/sectors/billing.md\n")
    status, lines = run(["check"], tmp_path)
    assert status == 1 and "not listed" in lines[0]


def test_the_index_cap_is_inclusive(tmp_path):
    home = made(tmp_path)
    (home / "circuit.md").write_text("x\n" * circuit.INDEX_MAX_LINES)
    assert run(["check"], tmp_path)[0] == 0
    (home / "circuit.md").write_text("x\n" * (circuit.INDEX_MAX_LINES + 1))
    status, lines = run(["check"], tmp_path)
    assert status == 1
    assert f"{circuit.INDEX_MAX_LINES + 1} lines" in lines[0]


def test_a_sector_over_its_cap_fails_and_says_to_split_or_prune(tmp_path):
    home = made(tmp_path, sectors=("billing",))
    (home / "sectors" / "billing.md").write_text("x\n" * (circuit.SECTOR_MAX_LINES + 1))
    status, lines = run(["check"], tmp_path)
    assert status == 1
    assert "billing.md" in lines[0] and "split the sector" in lines[0]


def test_check_reports_every_problem_at_once(tmp_path):
    home = made(tmp_path, sectors=("a", "b"), listed=("a", "gone"))
    (home / "sectors" / "a.md").write_text("x\n" * (circuit.SECTOR_MAX_LINES + 1))
    status, lines = run(["check"], tmp_path)
    assert status == 1 and len(lines) == 3


def test_a_file_that_is_not_utf8_is_a_failure(tmp_path):
    home = made(tmp_path, sectors=("billing",))
    (home / "sectors" / "billing.md").write_bytes(b"\xff\xfe")
    with pytest.raises(tracker.TrackerError, match="not UTF-8"):
        run(["check"], tmp_path)


# --- cites ---------------------------------------------------------------------------

USAGE = ("circuit: cites needs the reference in quotes, for example: cites '#74' "
         "(an unquoted # starts a shell comment)\n")

INDEX = {"docs/circuit/circuit.md": "# The circuit\n\n| [team](sectors/team.md) | x |\n"}

SECTOR = (
    "# team\n"
    "\n"
    "- One line ruling. (#15)\n"
    "- A ruling that runs\n"
    "  over two lines. (#15)\n"
    "\n"
    "## Notes\n"
    "\n"
    "A paragraph that names #15 in passing.\n"
)


def git(cwd, *args):
    subprocess.run(("git", "-c", "user.name=t", "-c", "user.email=t@example.com",
                    "-c", "protocol.file.allow=always", *args),
                   cwd=cwd, check=True, capture_output=True)


def repo(tmp_path, files, name="repo"):
    """A committed scratch repository holding `files` (name -> text or bytes)."""
    root = tmp_path / name
    root.mkdir()
    git(root, "init", "-q")
    for path, text in files.items():
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            target.write_bytes(text)
        else:
            target.write_text(text)
    git(root, "add", "-A")
    git(root, "commit", "-qm", "start")
    return root


def no_issues(path):
    return []


def pages(table, failing=()):
    """A `github` reader over a fixed table of paths; a path in `failing` raises."""
    def github(path):
        if path in failing:
            raise tracker.TrackerError(f"{path} failed")
        return table[path]
    return github


def cites(root, *args, github=no_issues):
    lines = []
    status = circuit.main(["cites", *args], cfg=CFG, root=root, out=lines.append,
                          github=github)
    return status, lines


@pytest.mark.parametrize("line, cited", [
    ("(#15)", True), ("#15.", True), ("see #15 and #153", True),
    ("ISSUE#15", True), ("owner/repo#15", True),
    ("#153", False), ("#15a", False), ("#15_x", False),
])
def test_the_matching_table(line, cited):
    assert bool(circuit.citation("#15").search(line)) is cited


@pytest.mark.parametrize("line, cited", [
    ("#15 item-4", True), ("#15  item-4", True), ("#15\titem-4", True),
    ("#15 item-2, item-4", False), ("#15 item-40", False), ("#15", False),
])
def test_a_reference_of_two_words(line, cited):
    assert bool(circuit.citation("#15 item-4").search(line)) is cited


def test_a_reference_that_starts_with_a_letter_is_not_matched_inside_a_word():
    assert circuit.citation("item-4").search("see item-4.")
    assert not circuit.citation("item-4").search("subitem-4")


def test_cites_reports_the_circuit_apart_and_counts_tracked_files_by_folder(tmp_path):
    root = repo(tmp_path, {
        **INDEX,
        "docs/circuit/sectors/team.md": SECTOR,
        "commands/a.md": "see #15 here\nand (#15) again\n",
        "commands/b.md": "#153 is another issue\n",
        "scripts/x.py": "# ISSUE#15\n",
        "my notes.md": "#15.\n",
    })
    status, lines = cites(root, "#15")
    assert status == 0
    assert lines[0] == "citations of '#15'"
    assert lines[1].startswith(f"searched: {root} at ")
    assert not lines[1].endswith("uncommitted changes")
    assert lines[2:] == [
        "circuit: 3 lines",
        "  docs/circuit/sectors/team.md:3: - One line ruling. (#15)",
        "  docs/circuit/sectors/team.md:5: - A ruling that runs over two lines. (#15)",
        "  docs/circuit/sectors/team.md:9: A paragraph that names #15 in passing.",
        "tracked files: 4 lines in 3 files",
        "  commands/ 2",
        "  my notes.md 1",
        "  scripts/ 1",
        "  commands/a.md:1: see #15 here",
        "  commands/a.md:2: and (#15) again",
        "  my notes.md:1: #15.",
        "  scripts/x.py:1: # ISSUE#15",
        "open issues: 0 issues",
    ]


def test_nothing_cites_it_and_everything_was_searched(tmp_path):
    root = repo(tmp_path, INDEX)
    status, lines = cites(root, "#15")
    assert status == 0
    assert lines[2:] == ["circuit: 0 lines", "tracked files: 0 lines in 0 files",
                         "open issues: 0 issues"]


def test_one_of_each_is_singular_and_a_long_line_is_cut(tmp_path):
    root = repo(tmp_path, {**INDEX, "a.md": "#15 " + "x" * 300 + "\n"})
    _, lines = cites(root, "#15")
    assert "tracked files: 1 line in 1 file" in lines
    listed = [line for line in lines if line.startswith("  a.md:1: ")][0]
    assert len(listed) == len("  a.md:1: ") + 160


def test_the_working_tree_is_searched_and_the_searched_line_says_so(tmp_path):
    root = repo(tmp_path, {**INDEX, "a.md": "nothing\n"})
    (root / "a.md").write_text("now #15\n")
    _, lines = cites(root, "#15")
    assert lines[1].endswith(", with uncommitted changes")
    assert "  a.md:1: now #15" in lines


def test_a_file_that_is_not_utf8_is_decoded_not_dropped(tmp_path):
    root = repo(tmp_path, {**INDEX, "a.md": b"#15 caf\xe9\n"})
    _, lines = cites(root, "#15")
    assert "  a.md:1: #15 caf�" in lines


def test_a_two_word_reference_counts_what_cites_only_its_first_word(tmp_path):
    root = repo(tmp_path, {**INDEX,
                           "a.md": "#15 item-4\n#15 item-2, item-4\nends with #15\nitem-4 next\n"})
    status, lines = cites(root, "#15 item-4")
    assert status == 0
    assert "tracked files: 1 line in 1 file" in lines
    assert lines[-1] == ("also: 2 other lines cite '#15' without the rest; "
                         "run cites '#15' to see them")


def test_no_also_line_when_every_line_cites_the_whole_reference(tmp_path):
    root = repo(tmp_path, {**INDEX, "a.md": "#15 item-4\n"})
    _, lines = cites(root, "#15 item-4")
    assert not any(line.startswith("also:") for line in lines)


def with_submodule(tmp_path):
    sub = repo(tmp_path, {"inner.md": "inner #15\n"}, name="sub")
    root = repo(tmp_path, {**INDEX, "top.md": "top #15\n"})
    git(root, "submodule", "add", str(sub), "mod")
    git(root, "commit", "-qm", "add mod")
    return root


def test_a_checked_out_submodule_is_searched(tmp_path):
    root = with_submodule(tmp_path)
    status, lines = cites(root, "#15")
    assert status == 0
    assert "  mod/inner.md:1: inner #15" in lines


def test_a_submodule_that_is_not_checked_out_is_named_and_exits_1(tmp_path):
    root = with_submodule(tmp_path)
    git(root, "submodule", "deinit", "-f", "mod")
    status, lines = cites(root, "#15")
    assert status == 1
    assert "  top.md:1: top #15" in lines
    assert not any("inner.md" in line for line in lines)
    assert lines[-1] == "NOT SEARCHED: submodule mod is not checked out"


URL = "https://github.com/o/r/issues/"


def test_open_issues_are_listed_by_place(tmp_path):
    root = repo(tmp_path, INDEX)
    github = pages({
        circuit.ISSUES: [
            {"number": 9, "title": "a spec", "body": "rests on #15\nand #15 again",
             "comments": 3, "html_url": URL + "9"},
            {"number": 8, "title": "a pull", "body": "#15", "comments": 0,
             "html_url": "https://github.com/o/r/pull/8", "pull_request": {}},
            {"number": 7, "title": "unrelated", "body": "#153", "comments": 0,
             "html_url": URL + "7"},
        ],
        "issues/9/comments": [
            {"body": "# Spec: thing\n\nsee #15", "html_url": URL + "9#c1"},
            {"body": "plain #15", "html_url": URL + "9#c2"},
            {"body": "nothing here", "html_url": URL + "9#c3"},
        ],
    })
    status, lines = cites(root, "#15", github=github)
    assert status == 0
    assert lines[-4:] == [
        "open issues: 1 issue",
        f"  #9 a spec: body, 2 lines, {URL}9",
        f"  #9 a spec: spec, 1 line, {URL}9#c1",
        f"  #9 a spec: comment, 1 line, {URL}9#c2",
    ]


def test_unreadable_open_issues_keep_the_tracked_lines_and_print_no_count(tmp_path):
    root = repo(tmp_path, {**INDEX, "a.md": "#15\n"})
    status, lines = cites(root, "#15", github=pages({}, failing={circuit.ISSUES}))
    assert status == 1
    assert "  a.md:1: #15" in lines
    assert not any(line.startswith("open issues:") for line in lines)
    assert lines[-1] == f"NOT SEARCHED: open issues: {circuit.ISSUES} failed"


def test_one_issue_whose_comments_fail_is_named_and_the_rest_are_listed(tmp_path):
    root = repo(tmp_path, INDEX)
    github = pages({circuit.ISSUES: [
        {"number": 9, "title": "nine", "body": "", "comments": 1, "html_url": URL + "9"},
        {"number": 10, "title": "ten", "body": "#15", "comments": 0, "html_url": URL + "10"},
    ]}, failing={"issues/9/comments"})
    status, lines = cites(root, "#15", github=github)
    assert status == 1
    assert f"  #10 ten: body, 1 line, {URL}10" in lines
    assert lines[-1] == "NOT SEARCHED: comments of #9: issues/9/comments failed"


@pytest.mark.parametrize("args", [[], [""], ["  "], ["#15\n#16"]])
def test_no_usable_reference_exits_2_with_the_quoting_hint(tmp_path, capsys, args):
    lines = []
    status = circuit.main(["cites", *args], cfg=CFG, root=tmp_path, out=lines.append,
                          github=no_issues)
    assert status == 2
    assert capsys.readouterr().err == USAGE
    assert lines == []


def test_the_config_reference_names_every_verb_that_reads_circuit_dir():
    """`docs/configuration.md` is the one description of the config surface (#127)."""
    row = next(line for line in (ROOT / "docs" / "configuration.md").read_text().splitlines()
               if line.startswith("| `circuit_dir` |"))
    assert "`scripts/circuit.py` (`where`, `init`, `check`, `cites`)" in row


def retiring(tmp_path, entries, files):
    """A committed repository whose circuit has `retired.md` holding `entries`."""
    return repo(tmp_path, {**INDEX, "docs/circuit/sectors/team.md": "# team\n",
                           "docs/circuit/retired.md": entries, **files})


def check(root):
    lines = []
    return circuit.main(["check"], cfg=CFG, root=root, out=lines.append), lines


def test_no_retired_md_runs_no_git_and_passes_outside_a_repository(tmp_path, monkeypatch):
    made(tmp_path)
    def no_git(*args, **kwargs):
        raise AssertionError("check ran a command without a retired.md")
    monkeypatch.setattr(circuit.subprocess, "run", no_git)
    status, lines = run(["check"], tmp_path)
    assert status == 0 and lines[0].startswith("circuit ok")


def test_a_tracked_file_citing_a_retired_reference_is_a_problem(tmp_path):
    root = retiring(tmp_path, "- `#74` replaced by #200\n", {"a.md": "x\nsee #74 here\n"})
    status, lines = check(root)
    assert status == 1
    assert lines == ["a.md:2: cites '#74', which #200 replaced (retired.md)"]


def test_kept_folder_and_kept_file_are_left_out_but_a_lookalike_folder_is_not(tmp_path):
    root = retiring(
        tmp_path,
        "- `#74` replaced by #200, kept in `migrations/`, `CHANGELOG.md`\n",
        {"migrations/0001.sql": "-- #74\n", "CHANGELOG.md": "#74\n",
         "migrations-old/0001.sql": "-- #74\n"})
    status, lines = check(root)
    assert status == 1
    assert lines == ["migrations-old/0001.sql:1: cites '#74', which #200 replaced (retired.md)"]


def test_retired_md_citing_its_own_reference_is_not_a_problem(tmp_path):
    root = retiring(tmp_path, "- `#74` replaced by #200\n", {})
    status, lines = check(root)
    assert status == 0 and lines[0].startswith("circuit ok")


def test_a_circuit_sector_ending_with_a_retired_reference_is_a_problem(tmp_path):
    root = retiring(tmp_path, "- `#15` replaced by #200\n",
                    {"docs/circuit/sectors/team.md": SECTOR})
    status, lines = check(root)
    assert status == 1
    assert ("docs/circuit/sectors/team.md:3: cites '#15', which #200 replaced (retired.md)"
            in lines)


def test_a_retired_reference_does_not_match_a_longer_number(tmp_path):
    root = retiring(tmp_path, "- `#74` replaced by #200\n", {"a.md": "see #745\n"})
    status, lines = check(root)
    assert status == 0 and lines[0].startswith("circuit ok")


def test_a_dash_line_in_neither_form_is_a_problem_and_other_lines_are_ignored(tmp_path):
    root = retiring(
        tmp_path,
        "# Retired\n\nA paragraph about #74.\n\n- #74 replaced by #200\n", {})
    status, lines = check(root)
    home = root / "docs" / "circuit"
    assert status == 1
    assert lines == [
        f"{home / 'retired.md'}:5: not a retired entry: write - `<reference>` replaced "
        f"by #<n>, optionally followed by: , kept in `<path>`"]


def test_a_checked_out_submodule_is_not_searched_by_check(tmp_path):
    root = with_submodule(tmp_path)
    (root / "docs/circuit/retired.md").write_text("- `#15` replaced by #200\n")
    (root / "top.md").write_text("top\n")
    (root / "docs/circuit/sectors").mkdir()
    (root / "docs/circuit/sectors/team.md").write_text("# team\n")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "retire")
    status, lines = check(root)
    assert not any("inner.md" in line for line in lines)
    assert status == 0, lines


def test_an_entry_outside_a_repository_could_not_be_enforced(tmp_path):
    home = made(tmp_path)
    (home / "retired.md").write_text("- `#74` replaced by #200\n")
    status, lines = run(["check"], tmp_path)
    assert status == 1
    assert len(lines) == 1 and lines[0].startswith("retired.md could not be enforced: ")


def test_the_docs_say_check_finds_retired_references_and_leaves_them_to_a_person():
    """Amendment 1 of #128: neither the README nor `/pitcall:circuit` describes `check`
    as if it only looked at sectors and caps."""
    readme = (ROOT / "README.md").read_text()
    line = next(l for l in readme.splitlines() if "circuit.py check" in l and "#" in l)
    assert "retired reference" in line
    command = (ROOT / "commands" / "circuit.md").read_text()
    exit_1 = command[command.index("- **Exit 1**"):command.index("- **Exit 3**")]
    assert "retired.md" in exit_1 and "change no citation" in exit_1
