"""`git_paths` lists what git quotes, and nothing lists paths the old way (#34).

Git quotes a path holding a non-ASCII character, a quote, a backslash or a
control character (`core.quotePath`), and a path holding a newline splits in
two when the listing is split on newlines. A gate that filters by path first
then drops the quoted name without ever reading the file.
"""

import ast
import subprocess
from pathlib import Path

import pytest

from _git_paths import git_paths

ROOT = Path(__file__).resolve().parent.parent
SELF = "tests/test_git_paths.py"
HELPER = "tests/_git_paths.py"

NAMES = ["café.md", "a b.md", "tab\there.md", "line\nbreak.md"]

#: Git arguments that print a path list. Spelled in pieces so this file does
#: not trip its own check.
FORBIDDEN = {
    "ls" + "-files",
    "--" + "name-only",
    "--" + "name-status",
    "ls" + "-tree",
    "diff" + "-tree",
}


def _git(root, *args):
    return subprocess.run(("git", "-C", str(root), *args),
                          capture_output=True, text=True, check=True)


def _repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "t@example.com")
    _git(root, "config", "user.name", "t")
    for name in NAMES:
        (root / name).write_text("x\n")
    (root / "sub").mkdir()
    (root / "sub" / "inner.md").write_text("x\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    return root


def test_it_lists_names_git_would_quote(tmp_path):
    root = _repo(tmp_path)
    assert sorted(git_paths(root, "ls" + "-files")) == sorted(NAMES + ["sub/inner.md"])
    old = [p for p in _git(root, "ls" + "-files").stdout.split("\n") if p]
    assert sorted(old) != sorted(NAMES + ["sub/inner.md"]), (
        "git no longer quotes these names, so this test proves nothing"
    )


def test_stage_entries_carry_the_name_after_the_tab(tmp_path):
    root = _repo(tmp_path)
    staged = git_paths(root, "ls" + "-files", "--stage")
    assert len(staged) == len(NAMES) + 1
    assert sorted(e.split("\t", 1)[1] for e in staged) == sorted(NAMES + ["sub/inner.md"])


def test_a_pathspec_narrows_the_list(tmp_path):
    root = _repo(tmp_path)
    assert git_paths(root, "ls" + "-files", "sub/*") == ["sub/inner.md"]


def test_diff_and_log_list_a_quoted_name(tmp_path):
    root = _repo(tmp_path)
    (root / "café.md").write_text("changed\n")
    _git(root, "commit", "-qam", "second")
    assert git_paths(root, "diff", "--" + "name-only", "HEAD~1..HEAD") == ["café.md"]
    assert "café.md" in git_paths(root, "log", "--format=", "--" + "name-only")


def test_a_failed_listing_raises_with_stderr(tmp_path):
    with pytest.raises(AssertionError, match="not a git repository"):
        git_paths(tmp_path, "ls" + "-files")


def _tracked_tests():
    return [p for p in git_paths(ROOT, "ls" + "-files", "tests", "skills/race/tests")
            if p.endswith(".py") and p not in (HELPER, SELF)]


def _through_helper(tree):
    """ids of the constants passed straight to a `git_paths(...)` call."""
    return {id(arg) for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id == "git_paths"
            for arg in node.args}


def test_no_gate_lists_paths_without_the_helper():
    found = []
    for rel in _tracked_tests():
        blob = subprocess.run(["git", "cat-file", "-p", f":{rel}"], cwd=ROOT,
                              capture_output=True, check=True).stdout
        tree = ast.parse(blob.decode("utf-8"), filename=rel)
        allowed = _through_helper(tree)
        for node in ast.walk(tree):
            if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                    and node.value in FORBIDDEN and id(node) not in allowed):
                found.append(f"{rel}:{node.lineno}: {node.value}")
    assert not found, (
        "list paths through tests/_git_paths.py, never by splitting git's "
        "output on newlines:\n" + "\n".join(found)
    )
