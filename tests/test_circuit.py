"""The circuit: found from the config, and kept readable by `check`."""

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
@pytest.mark.parametrize("verb", ["where", "init", "check"])
def test_a_project_without_the_key_exits_3_and_writes_nothing(tmp_path, cfg, verb):
    """How a caller skips the step in a project with no circuit: nothing happens."""
    status, lines = run([verb], tmp_path, cfg)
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
