"""Phase 3 — taking an integrated plan branch to a merged PR, then cleaning up.

The cases that matter are the ones where the ledger and git disagree. The
ledger is a controller's own account of what it did; git is what actually
happened. Every check here exists because trusting the first alone has a
failure mode nothing downstream would notice.
"""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

SKILL = Path(__file__).parent.parent
RACE = SKILL / "scripts" / "race"
SLUG = "2026-01-01-demo"
PLAN = f"docs/superpowers/plans/{SLUG}.md"

#: The four keys `load_config` requires of every project, plus the ones this
#: script reads. `default_branch` matches the fixture's remote branch;
#: `worktree_dir` matches the literal `.worktrees` the `run` fixture below
#: builds its own task worktrees under directly (bypassing `lap-worktree`),
#: so the two agree without either one driving the other.
CONFIG = {
    "out_lap": None,
    "validate": "true",
    "default_branch": "master",
    "required_check": "ci",
    "worktree_dir": ".worktrees",
}


def git(*args, cwd, check=True):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise AssertionError(f"git {' '.join(args)}: {r.stderr}")
    return r.stdout.strip()


def commit(cwd, msg):
    git("add", "-A", cwd=cwd)
    git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", msg, cwd=cwd)


def commit_path(cwd, rel, msg):
    """Commit ONE path. Not `add -A`, and the difference is not stylistic.

    These fixtures nest a worktree inside a checkout, so `add -A` in the outer
    one stages the inner worktree as a GITLINK — after which
    `rev-parse --show-superproject-working-tree` answers from inside the
    worktree, `worktree_root()` climbs out to the outer checkout, and the
    config is read from a directory that has none. The test then fails on a
    missing config while claiming to be about something else entirely.
    """
    git("add", "--", rel, cwd=cwd)
    git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", msg, cwd=cwd)


def race(cwd, *args, env=None):
    """Run the real script from its real place in the plugin.

    Not a copy into the fixture repo: `race` resolves its siblings
    through `$HERE`, and `project-config` resolves the config loader four
    levels up from itself. A copy flattens that layout, so the copy would pass
    while the shipped arrangement failed — the one difference a test of a
    script's own path resolution must not introduce.

    `env` is how the `finish` tests put a stubbed `gh` on PATH. Passing None
    inherits this process's environment, which is what every other test wants.
    """
    return subprocess.run(
        ["bash", str(RACE), *args],
        cwd=cwd, capture_output=True, text=True, env=env,
    )


def write_config(checkout, **overrides):
    (checkout / "pitcall.config.json").write_text(json.dumps({**CONFIG, **overrides}))


def write_ledger(plan_wt, laps_dispatched, laps_integrated, plan=PLAN, extra=""):
    ws = plan_wt / ".pitcall" / "race" / SLUG
    ws.mkdir(parents=True, exist_ok=True)
    lines = [f"# Race ledger — plan: {plan}"]
    for w in laps_dispatched:
        lines.append(f"Lap {w}: dispatched (BASE abc1234, T1 @ {SLUG}-t1 [cheapest/haiku])")
    for w in laps_integrated:
        lines.append(f"Lap {w}: integrated (merge def5678, pytest 1 passed, worktrees removed)")
    if extra:
        lines.append(extra)
    (ws / "progress.md").write_text("\n".join(lines) + "\n")
    return ws


def write_verdict(plan_wt, k=1, reviewed=None, since=None, word="CLEAN", ws_name=SLUG):
    """A full-branch review's verdict file, where the reviewer writes it.

    Defaults describe the ordinary case: review #k covered the plan branch's
    current HEAD, starting from its merge-base with origin/master. A test that
    commits after the fixture calls this again, exactly as a run must review a
    commit before it may ship it.
    """
    ws = plan_wt / ".pitcall" / "race" / ws_name
    ws.mkdir(parents=True, exist_ok=True)
    reviewed = reviewed or git("rev-parse", "HEAD", cwd=plan_wt)
    since = since or git("merge-base", "origin/master", "HEAD", cwd=plan_wt)
    p = ws / f"final-review-{k}.md"
    p.write_text(f"Reviewed: {reviewed}\nSince: {since}\nVerdict: {word}\n\n## Strengths\n")
    return p


@pytest.fixture
def run(tmp_path):
    """A main checkout, a plan worktree, and two task branches merged into it."""
    origin = tmp_path / "origin.git"
    git("init", "-q", "--bare", "-b", "master", str(origin), cwd=tmp_path)

    main = tmp_path / "main"
    git("clone", "-q", str(origin), str(main), cwd=tmp_path)
    (main / "seed.txt").write_text("seed\n")
    commit(main, "init")
    git("push", "-q", "origin", "master", cwd=main)

    plan_wt = main / ".worktrees" / "plan"
    git("worktree", "add", "-q", str(plan_wt), "-b", "planbranch", cwd=main)

    # race-workspace resolves the workspace from the plan file and refuses if it
    # is absent, so the fixture needs a real one on the plan branch.
    plan_file = plan_wt / PLAN
    plan_file.parent.mkdir(parents=True, exist_ok=True)
    plan_file.write_text("# Demo Plan\n")
    # Committed, and on the plan branch: the config is read from the checkout
    # the work is happening in, so each branch carries its own.
    write_config(plan_wt)
    commit(plan_wt, "add plan and config")

    # Two task branches, each merged into the plan branch — the state Phase 3
    # is entitled to assume when every lap reported integrated.
    for n in (1, 2):
        b = f"{SLUG}-t{n}"
        git("branch", b, "planbranch", cwd=main)
        wt = plan_wt / ".worktrees" / b
        git("worktree", "add", "-q", str(wt), b, cwd=plan_wt)
        (wt / f"t{n}.txt").write_text(f"task {n}\n")
        commit(wt, f"task {n}")
        git("merge", "-q", "--no-edit", b, cwd=plan_wt)

    write_ledger(plan_wt, [1], [1])
    write_verdict(plan_wt)
    return {"main": main, "plan_wt": plan_wt, "origin": origin}


def test_refuses_to_run_in_the_main_checkout(run):
    """The guard that makes the shared-checkout hazard unreachable, not forbidden."""
    r = race(run["main"], "check", PLAN)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "refusing to run in the main checkout" in r.stderr


def test_check_passes_when_every_lap_integrated_and_every_branch_merged(run):
    r = race(run["plan_wt"], "check", PLAN)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "verification OK" in r.stdout
    assert "laps: 1 — all integrated" in r.stdout
    assert "task branches: 2 — all merged into planbranch" in r.stdout


def test_a_dispatched_lap_with_no_integrated_line_blocks_the_finish(run):
    write_ledger(run["plan_wt"], [1, 2], [1])
    r = race(run["plan_wt"], "check", PLAN)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "lap 2 was dispatched but never integrated" in r.stderr
    # The summary must not contradict the FAIL line above it (#51).
    assert "all integrated" not in r.stdout + r.stderr
    assert "laps: 1 2 — 1 not integrated" in r.stdout


def test_a_task_branch_not_actually_merged_is_caught_despite_a_clean_ledger(run):
    """The ledger says integrated; git says otherwise. Nothing else checks this.

    An integrator that died after writing its line leaves exactly this state.
    """
    b = f"{SLUG}-t3"
    wt = run["plan_wt"] / ".worktrees" / b
    git("worktree", "add", "-q", str(wt), "-b", b, cwd=run["plan_wt"])
    (wt / "t3.txt").write_text("never merged\n")
    commit(wt, "task 3 — integrator died before merging")

    r = race(run["plan_wt"], "check", PLAN)
    assert r.returncode == 1, r.stdout + r.stderr
    assert f"{b} is NOT merged" in r.stderr
    # The summary must not contradict the FAIL line above it (#51).
    assert "all merged" not in r.stdout + r.stderr
    assert "task branches: 3 — 1 not merged into planbranch" in r.stdout


def test_a_ledger_with_no_dispatched_lap_prints_no_laps_line(run):
    write_ledger(run["plan_wt"], [], [])
    r = race(run["plan_wt"], "check", PLAN)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "ledger records no dispatched lap" in r.stderr
    assert "all integrated" not in r.stdout + r.stderr
    assert "laps:" not in r.stdout


def test_a_ledger_naming_another_plan_is_refused(run):
    write_ledger(run["plan_wt"], [1], [1], plan="docs/superpowers/plans/someone-elses.md")
    r = race(run["plan_wt"], "check", PLAN)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "another run's" in r.stderr


def test_a_blocked_entry_blocks_the_finish(run):
    write_ledger(run["plan_wt"], [1], [1], extra="Task 2: BLOCKED (fix cap hit)")
    r = race(run["plan_wt"], "check", PLAN)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "BLOCKED" in r.stderr


def test_pack_down_refuses_before_the_branch_reaches_origin_master(run):
    """Deleting a task branch whose work has not landed destroys the only copy."""
    r = race(run["plan_wt"], "pack-down", PLAN)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "not merged into origin/" in r.stderr
    assert git("branch", "--list", f"{SLUG}-t1", cwd=run["main"]) != ""


def test_pack_down_deletes_task_branches_and_workspace_once_merged(run):
    git("push", "-q", "origin", "planbranch:master", cwd=run["plan_wt"])
    ws = run["plan_wt"] / ".pitcall" / "race" / SLUG
    assert ws.exists()

    r = race(run["plan_wt"], "pack-down", PLAN)
    assert r.returncode == 0, r.stdout + r.stderr
    assert git("branch", "--list", f"{SLUG}-t1", cwd=run["main"]) == ""
    assert git("branch", "--list", f"{SLUG}-t2", cwd=run["main"]) == ""
    assert not ws.exists()
    # The plan worktree is where we are standing; it cannot remove itself.
    assert "Plan worktree not removed" in r.stdout


def test_pack_down_uses_the_config_default_branch_not_a_stale_origin_head(run):
    """`origin/HEAD` is a clone-time cache, and this is what trusting it costs.

    The shape reproduced here is a remote that renamed its default branch:
    `origin/HEAD` still names the old one — `fetch --prune` does not update it
    — while the project's real default has moved. So `origin/master` exists,
    is live, and is NOT where this work landed.

    `pack-down` gates branch DELETION on `--is-ancestor HEAD origin/$BASE`.
    Deriving BASE from `origin/HEAD` here would check against `origin/master`,
    find HEAD is not an ancestor, and refuse — the benign direction of that
    bug. The malign direction, deleting task branches whose work never reached
    the real default, is the same wrong answer with the ancestry the other way
    round, and no test can tell them apart afterwards: both come from asking
    the wrong ref. So this asserts the base is taken from the config, which is
    the property that rules out both.
    """
    write_config(run["plan_wt"], default_branch="trunk")
    commit(run["plan_wt"], "the project's default branch is trunk")
    # The work lands on trunk, the real default. master stays behind, and
    # origin/HEAD still points at it.
    git("push", "-q", "origin", "planbranch:trunk", cwd=run["plan_wt"])
    git("remote", "set-head", "origin", "master", cwd=run["main"])
    assert git("symbolic-ref", "--short", "refs/remotes/origin/HEAD",
               cwd=run["main"]) == "origin/master"

    r = race(run["plan_wt"], "pack-down", PLAN)
    assert r.returncode == 0, r.stdout + r.stderr
    assert git("branch", "--list", f"{SLUG}-t1", cwd=run["main"]) == ""
    assert git("branch", "--list", f"{SLUG}-t2", cwd=run["main"]) == ""


def test_pack_down_refuses_when_the_config_cannot_answer(run):
    """No answer is a refusal, never a default.

    A guessed base either fails loudly on the fetch or — the case that matters
    — names a real branch nobody meant, and then decides whether task branches
    are deleted. Every task branch is the only copy of its work.
    """
    git("push", "-q", "origin", "planbranch:master", cwd=run["plan_wt"])
    (run["plan_wt"] / "pitcall.config.json").unlink()

    r = race(run["plan_wt"], "pack-down", PLAN)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "pitcall.config.json" in r.stderr          # project-config's own diagnosis
    assert "Refusing rather than guessing" in r.stderr  # and why we stop here
    # Nothing was deleted on the way to refusing.
    assert git("branch", "--list", f"{SLUG}-t1", cwd=run["main"]) != ""


def test_pack_down_removes_a_worktree_under_a_configured_worktree_dir_other_than_the_default(run):
    """`pack-down` must resolve `worktree_dir` from the SAME config `lap-worktree`
    used to create it -- not assume `.worktrees`.

    Every other fixture in this file, including `run` itself, builds its task
    worktrees directly under the literal `.worktrees`, which also happens to be
    `worktree_dir`'s value in `CONFIG`. A suite that never configures anything
    else cannot tell a `pack-down` that correctly reads `worktree_dir` from a
    `pack-down` that still has `.worktrees` hardcoded: both give the same answer
    for the same fixture. This test is the one that can, by configuring a
    DIFFERENT directory and creating the worktree through the real
    `lap-worktree` script -- the same script `pack-down` has to agree with.

    Without the fix, `pack-down` looks for the worktree under the old literal,
    finds nothing there (`[ -d "$d" ]` is false), skips the removal silently,
    and deletes the branch anyway -- the worktree leaks with nothing left
    pointing at it.
    """
    LAP_WORKTREE = SKILL / "scripts" / "lap-worktree"

    write_config(run["plan_wt"], worktree_dir="wt")
    (run["plan_wt"] / ".gitignore").write_text("wt/\n")
    commit(run["plan_wt"], "worktree_dir is wt, not .worktrees")

    b = f"{SLUG}-t3"
    head = git("rev-parse", "HEAD", cwd=run["plan_wt"])
    created = subprocess.run(
        [str(LAP_WORKTREE), "create", SLUG, "3", head],
        cwd=run["plan_wt"], capture_output=True, text=True,
    )
    assert created.returncode == 0, created.stderr
    wt = Path(created.stdout.strip())
    assert wt == run["plan_wt"] / "wt" / b, "sanity: the worktree really landed under the configured dir"

    (wt / "t3.txt").write_text("task 3\n")
    commit(wt, "task 3")
    git("merge", "-q", "--no-edit", b, cwd=run["plan_wt"])
    git("push", "-q", "origin", "planbranch:master", cwd=run["plan_wt"])

    assert wt.exists(), "sanity: the worktree exists before pack-down runs"

    r = race(run["plan_wt"], "pack-down", PLAN)
    assert r.returncode == 0, r.stdout + r.stderr
    assert not wt.exists(), "the worktree under the configured worktree_dir was not removed"
    assert git("branch", "--list", b, cwd=run["main"]) == ""
    assert f"worktree removed: {b}" in r.stdout


def test_check_counts_every_task_branch(run):
    """The printed count must equal the branches actually verified.

    `printf '%s' "$list" | wc -l` counts NEWLINES, so an unterminated list reports
    n-1 — a real run showed six branches as five. The per-branch ancestry loop was
    correct throughout, which is what made it survive: only the number lied, and a
    verification tool that miscounts by one is one nobody trusts.
    """
    # The fixture ships two task branches; add a third so an off-by-one cannot
    # coincide with a plausible-looking number.
    b = f"{SLUG}-t3"
    git("branch", b, "planbranch", cwd=run["main"])

    r = race(run["plan_wt"], "check", PLAN)
    assert r.returncode == 0, r.stdout + r.stderr

    listed = git("for-each-ref", "--format=%(refname:short)",
                 f"refs/heads/{SLUG}-t*", cwd=run["main"]).splitlines()
    assert len(listed) == 3
    assert "task branches: 3" in r.stdout, r.stdout


def dropped_branch(run, n=3):
    """A sweep task that could not finish, handled the way SKILL.md says:
    worktree gone, branch renamed `<slug>-dropped-t<N>`, its commit never
    merged into the plan branch."""
    b = f"{SLUG}-dropped-t{n}"
    tree = git("rev-parse", "planbranch^{tree}", cwd=run["main"])
    sha = git("-c", "user.email=t@t", "-c", "user.name=t", "commit-tree", tree,
              "-p", "planbranch", "-m", "the attempt that could not finish", cwd=run["main"])
    git("update-ref", f"refs/heads/{b}", sha, cwd=run["main"])
    unmerged = subprocess.run(["git", "merge-base", "--is-ancestor", b, "planbranch"],
                              cwd=run["main"]).returncode
    assert unmerged == 1, "sanity: the dropped attempt is not merged into the plan branch"
    return b


def test_a_dropped_attempts_branch_does_not_block_the_finish(run):
    """The rename is what takes a dropped sweep task out of the namespace `race`
    checks for unmerged task branches. Left as `<slug>-t<N>`, it would make
    every later `race` call refuse and invite merging the dropped work."""
    dropped_branch(run)
    r = race(run["plan_wt"], "check", PLAN)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "task branches: 2" in r.stdout, r.stdout


def test_pack_down_keeps_a_dropped_attempts_branch(run):
    """It is the only copy of the attempt, and the re-routed issue names it."""
    b = dropped_branch(run)
    git("push", "-q", "origin", "planbranch:master", cwd=run["plan_wt"])
    r = race(run["plan_wt"], "pack-down", PLAN)
    assert r.returncode == 0, r.stdout + r.stderr
    assert git("branch", "--list", f"{SLUG}-t1", cwd=run["main"]) == "", "sanity: pack-down ran"
    assert git("branch", "--list", b, cwd=run["main"]) != ""


# ---------------------------------------------------------------------------
# `finish` — landing the PR on evidence rather than on attention.
#
# Every test below stubs `gh` on PATH and asserts on the STUB'S CALL LOG, not
# on the exit status alone. "It refused" and "it refused for the right reason"
# are different claims, and a test that cannot tell them apart passes when the
# code refuses for a reason nobody wanted -- a missing binary, a typo in a
# subcommand, an unrelated guard firing first.
#
# The negative cases here were written RED against a deliberately over-eager
# implementation -- one that merged whenever the check was green and never
# looked for a pit pass -- because a plain RED run proves nothing about a test
# asserting that something does NOT happen: it passes before the feature exists
# and after, for the same reason.
# ---------------------------------------------------------------------------

GH_STUB = r"""#!/usr/bin/env bash
# A stub `gh`: records every call, answers from canned files, never talks to
# GitHub. `pr merge` really pushes the plan branch to the fixture's origin, so
# the fast-forward that follows has something to do and can be asserted on
# rather than assumed.
printf '%s\n' "$*" >> "$GH_LOG"
# `noisy` builds a gh that also prints advice on stderr on every call, the way
# gh does for agents, without changing any call's exit status.
[ -f "$GH_DIR/noisy" ] && echo "gh-stub: advice printed for agents" >&2
case "$*" in
  "pr create"*)
    ;;
  "pr view "*"--json number -q .number"*)
    # `no_pr` is a create that left nothing gh can find for the branch.
    [ -f "$GH_DIR/no_pr" ] || echo 7
    ;;
  "pr view "*"--json body"*)
    [ -f "$GH_DIR/pr_body_fails" ] && { echo "gh: could not read the PR" >&2; exit 1; }
    cat "$GH_DIR/body.txt" 2>/dev/null || true
    ;;
  "pr edit "*)
    [ -f "$GH_DIR/pr_edit_fails" ] && { echo "gh: could not edit the PR" >&2; exit 1; }
    prev=""
    for a in "$@"; do
      [ "$prev" = "--body" ] && printf '%s' "$a" > "$GH_DIR/body.txt"
      prev="$a"
    done
    ;;
  "issue view "*"--json state"*)
    # An issue's state, from `issue-<n>-state` (OPEN or CLOSED). No file is a
    # refusal, which is also what a number that is no issue here gets.
    [ -f "$GH_DIR/issue-$3-state" ] || exit 1
    cat "$GH_DIR/issue-$3-state"
    ;;
  "issue view "*)
    # An issue resolves when the test created a marker file for it.
    [ -f "$GH_DIR/issue-$3" ] || exit 1
    echo "{\"number\": $3}"
    ;;
  "issue edit "*)
    # A label change, recorded in the log like every call. `issue_edit_fails`
    # builds a gh that refuses every one; `refuse_label` one that refuses only
    # an edit naming that label -- a label the project never created, say.
    if [ -f "$GH_DIR/issue_edit_fails" ]; then
      echo "gh: 'status:in-review' not found" >&2
      exit 1
    fi
    if [ -f "$GH_DIR/refuse_label" ]; then
      refused="$(cat "$GH_DIR/refuse_label")"
      # `if`, not `[ ... ] && ...`: a loop's status is its last command's, and
      # the last arg failing the test would refuse every edit.
      for a in "$@"; do
        if [ "$a" = "$refused" ]; then echo "gh: '$refused' not found" >&2; exit 1; fi
      done
    fi
    ;;
  "pr view "*"--json number"*)
    cat "$GH_DIR/pr.json"
    ;;
  "pr merge --help"*)
    # The capability probe. A gh too old to pin the head says so here, and
    # `no_match_head_flag` is how a test builds one.
    echo "Merge a pull request"
    [ -f "$GH_DIR/no_match_head_flag" ] || echo "      --match-head-commit SHA   Commit SHA that pull request head must match"
    # A future gh with longer help. The flag comes FIRST and the padding after,
    # which is what makes an early-exiting reader SIGPIPE the writer.
    # An `if`, not `[ ... ] && ...`: as the LAST command in a case branch the
    # latter's failure becomes the stub's exit status, and a `gh` that exits
    # non-zero on --help is a different test than this one.
    if [ -f "$GH_DIR/big_help" ]; then
      head -c 70000 /dev/zero | tr '\0' 'x'
      echo
    fi
    ;;
  "pr view "*"--json mergeStateStatus"*)
    # The re-read. GitHub computes mergeStateStatus lazily, so the first view
    # of a PR is the request that TRIGGERS the computation and is therefore
    # likeliest to answer UNKNOWN.
    if [ -f "$GH_DIR/mergestate_reread.json" ]; then
      cat "$GH_DIR/mergestate_reread.json"
    else
      cat "$GH_DIR/pr.json"
    fi
    ;;
  "pr view "*"--json statusCheckRollup"*)
    # Per-call answers, so a test can make a check finish mid-wait: the Nth
    # poll reads checks-N.json when it exists and the default otherwise.
    n=$(cat "$GH_DIR/rollup_n" 2>/dev/null || echo 0)
    n=$((n + 1))
    printf '%s' "$n" > "$GH_DIR/rollup_n"
    # A push landing mid-wait: from poll N on, the PR's head is a new commit.
    # The rollup answers about THAT commit, which is the trap -- a green
    # signal describing a commit no pit pass covers.
    [ -f "$GH_DIR/head-at-$n" ] && cp "$GH_DIR/head-at-$n" "$GH_DIR/current_head"
    # The base moving mid-wait: from poll N on, origin's base has a commit the
    # PR's head does not contain, while GitHub still answers CLEAN -- what a
    # repository with no up-to-date rule reports (#95).
    if [ -f "$GH_DIR/base-moves-at-$n" ]; then
      git -C "$(cat "$GH_DIR/base-moves-at-$n")" push -q origin "HEAD:$GH_BASE"
    fi
    if [ -f "$GH_DIR/checks-$n.json" ]; then
      cat "$GH_DIR/checks-$n.json"
    else
      cat "$GH_DIR/checks.json"
    fi
    ;;
  "pr merge"*)
    if [ -f "$GH_DIR/merge_refuses" ]; then
      echo "gh: pull request is not mergeable" >&2
      exit 1
    fi
    # GitHub's own behaviour, and the asymmetry is the point: WITH
    # --match-head-commit a moved head is refused server-side; WITHOUT it the
    # merge takes whatever the head is now. An unpinned merge here really does
    # land the unvalidated commit, which is what makes the guard's test honest.
    want=""; prev=""
    for a in "$@"; do
      [ "$prev" = "--match-head-commit" ] && want="$a"
      prev="$a"
    done
    now="$(cat "$GH_DIR/current_head" 2>/dev/null || echo "")"
    if [ -n "$want" ] && [ -n "$now" ] && [ "$want" != "$now" ]; then
      echo "Pull request Head branch was modified. Review and try the merge again." >&2
      exit 1
    fi
    git -C "$GH_PLAN_WT" push -q origin "HEAD:$GH_BASE"
    ;;
  *)
    echo "gh stub: unexpected call: $*" >&2
    exit 1
    ;;
esac
"""


def rollup(*checks, merge_state="CLEAN"):
    """A poll payload in the shape `gh pr view --json` returns.

    Each check is a (name, status, conclusion) triple. Real JSON rather than a
    canned verdict word: the classification of QUEUED / COMPLETED+SUCCESS /
    COMPLETED+FAILURE is our logic, so a test that fed it a pre-digested answer
    would assert nothing about the part that can be wrong.

    `merge_state` rides along because the poll reads it from the same call --
    the base can move under a branch during a thirty-minute wait, and the head
    guard cannot see that: the head has not moved.
    """
    return json.dumps({
        "statusCheckRollup": [
            {"__typename": "CheckRun", "name": n, "status": s, "conclusion": c}
            for n, s, c in checks
        ],
        "mergeStateStatus": merge_state,
    })


def pit_pass_body(sha, plan_wt):
    return {
        "sha": sha,
        "branch": "planbranch",
        "session": "session_01test",
        "worktree": str(plan_wt),
        "validate_command": "true",
        "validated_at": 1756400000.0,
    }


def write_pit_pass(run, sha, raw=None):
    """Put a pit pass where `pit lane` would have put it.

    `shared_root()/.pitcall/pit-passes/<sha>.json` — the SHARED root, so every
    worktree of the project reads one set. For this fixture that is the main
    checkout, not the plan worktree the merge runs from, which is exactly the
    arrangement that would silently pass if the merge step re-derived the path
    from its own worktree instead.
    """
    d = run["main"] / ".pitcall" / "pit-passes"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{sha}.json"
    p.write_text(raw if raw is not None
                 else json.dumps(pit_pass_body(sha, run["plan_wt"])))
    return p


@pytest.fixture
def gh(tmp_path, run):
    """A stubbed `gh` on PATH plus the environment `finish` reads."""
    d = tmp_path / "gh"
    d.mkdir()
    bindir = tmp_path / "bin"
    bindir.mkdir()
    stub = bindir / "gh"
    stub.write_text(GH_STUB)
    stub.chmod(0o755)

    head = git("rev-parse", "HEAD", cwd=run["plan_wt"])
    (d / "pr.json").write_text(json.dumps(
        {"number": 7, "state": "OPEN", "headRefOid": head,
         "mergeStateStatus": "CLEAN", "baseRefName": "master"}))
    (d / "checks.json").write_text(rollup(("ci", "COMPLETED", "SUCCESS")))
    # What the PR's head is on the server right now. A test moves it to
    # simulate a push landing mid-wait.
    (d / "current_head").write_text(head)

    return {
        "dir": d,
        "head": head,
        "log": d / "calls.log",
        "env": {
            **os.environ,
            "PATH": f"{bindir}:{os.environ['PATH']}",
            "GH_DIR": str(d),
            "GH_LOG": str(d / "calls.log"),
            "GH_PLAN_WT": str(run["plan_wt"]),
            "GH_BASE": "master",
            # One poll, then the bound is spent. No test waits on wall time.
            "WDD_CHECK_TIMEOUT": "0",
            "WDD_CHECK_POLL": "0",
        },
    }


def set_pr_head(gh, sha, merge_state="CLEAN", base="master"):
    """Point the PR at `sha` — in BOTH places the stub reads.

    `pr.json` is what `gh pr view` answers; `current_head` is what the server
    would refuse a mismatched `--match-head-commit` against. Updating only the
    first models a state GitHub cannot be in, and the stub then refuses a merge
    the test meant to allow.
    """
    (gh["dir"] / "pr.json").write_text(json.dumps(
        {"number": 7, "state": "OPEN", "headRefOid": sha,
         "mergeStateStatus": merge_state, "baseRefName": base}))
    (gh["dir"] / "current_head").write_text(sha)


def calls(gh, prefix=""):
    log = Path(gh["log"])
    lines = log.read_text().splitlines() if log.exists() else []
    return [c for c in lines if c.startswith(prefix)]


def merges(gh):
    """Actual merge attempts.

    The capability probe shares the verb (`gh pr merge --help`), so a bare
    prefix match on "pr merge" counts it as a merge — which would quietly
    invert every assertion in this file that nothing was merged.
    """
    return [c for c in calls(gh, "pr merge") if "--help" not in c]


def test_finish_lands_the_pr_and_then_fast_forwards_the_main_checkout(run, gh):
    write_pit_pass(run, gh["head"])
    before = git("rev-parse", "HEAD", cwd=run["main"])

    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr

    attempts = merges(gh)
    assert attempts, "the PR was never merged"
    # Pinned to the sha the pit pass covers. Without this the merge takes
    # whatever the head is at merge time, which is a different commit whenever
    # anything was pushed during the wait.
    assert f"--match-head-commit {gh['head']}" in attempts[0], attempts
    # The merge is the first half; the checkout going level with it is the
    # other, and it is read back rather than inferred from the absence of an
    # error.
    after = git("rev-parse", "HEAD", cwd=run["main"])
    assert after != before
    assert after == git("rev-parse", "origin/master", cwd=run["main"])
    assert after == git("rev-parse", "planbranch", cwd=run["main"])


def test_finish_refuses_without_a_pit_pass_and_never_calls_gh_pr_merge(run, gh):
    """The gate, observed in the direction where it holds.

    Checks are GREEN here, so nothing but the missing pit pass can be doing the
    refusing — and the check was never even polled, which is the ordering the
    step promises: refusing early costs nothing, refusing after a ten-minute
    wait means having waited for checks on a branch that could never merge.
    """
    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])

    assert r.returncode == 1, r.stdout + r.stderr
    assert "no pit pass" in r.stderr
    assert merges(gh) == []
    assert calls(gh, "pr view") and not [
        c for c in calls(gh) if "statusCheckRollup" in c
    ], "the pit pass must be checked BEFORE waiting on checks"


def test_finish_refuses_a_pit_pass_that_names_a_different_commit(run, gh):
    """The review-fix case: validation ran, and then another commit landed.

    A branch-scoped pit pass would permit exactly this, which is why the pit pass
    is filed under a sha. The earlier commit really was validated; the one the
    PR would merge was not, and approval does not carry forward.
    """
    validated = git("rev-parse", "HEAD~1", cwd=run["plan_wt"])
    assert validated != gh["head"]
    write_pit_pass(run, validated)

    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 1, r.stdout + r.stderr
    assert "no pit pass" in r.stderr
    assert "other commit" in r.stderr, "say WHY there is a pit pass directory but no match"
    assert merges(gh) == []


def test_a_corrupt_pit_pass_is_treated_as_absent(run, gh):
    """Unreadable must never widen into permitted.

    The file exists at the exact path, so a step that took existence alone as
    the verdict without ever opening it would merge here. Parsing is for the
    message; a body that will not parse is evidence of nothing.
    """
    write_pit_pass(run, gh["head"], raw="{this is not json")

    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 1, r.stdout + r.stderr
    assert "will not parse" in r.stderr
    assert merges(gh) == []


def test_finish_reports_not_merged_when_the_check_is_still_running(run, gh):
    write_pit_pass(run, gh["head"])
    (gh["dir"] / "checks.json").write_text(rollup(("ci", "IN_PROGRESS", None)))

    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 3, r.stdout + r.stderr
    assert "NOT MERGED" in r.stderr
    assert "still running" in r.stderr
    assert merges(gh) == []
    assert git("rev-parse", "HEAD", cwd=run["main"]) == git(
        "rev-parse", "master", cwd=run["main"])


def test_finish_refuses_when_the_required_check_is_red(run, gh):
    write_pit_pass(run, gh["head"])
    (gh["dir"] / "checks.json").write_text(rollup(("ci", "COMPLETED", "FAILURE")))

    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 1, r.stdout + r.stderr
    assert "not green" in r.stderr.lower()
    assert merges(gh) == []


def test_finish_waits_for_a_check_that_finishes_mid_wait(run, gh):
    """The bound is a bound, not a single glance.

    A step that polled once and gave up would exit 3 here, and a step that
    never polled at all would merge on the first answer. Two pending answers
    then a green one distinguishes both.
    """
    write_pit_pass(run, gh["head"])
    pending = rollup(("ci", "QUEUED", None))
    (gh["dir"] / "checks-1.json").write_text(pending)
    (gh["dir"] / "checks-2.json").write_text(pending)
    env = {**gh["env"], "WDD_CHECK_TIMEOUT": "30"}

    r = race(run["plan_wt"], "finish", PLAN, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert len([c for c in calls(gh) if "statusCheckRollup" in c]) == 3
    assert merges(gh)


def test_finish_gates_on_the_check_named_by_the_config_not_a_hardcoded_one(run, gh):
    """A hardcoded check name is a gate on someone else's project.

    The rollup here is green on `ci` — the name a plugin would most plausibly
    have baked in — and red on the one this project actually configured. A
    merge is the wrong answer, and it is the answer a hardcoded name gives.
    """
    write_config(run["plan_wt"], required_check="gate-x")
    commit_path(run["plan_wt"], "pitcall.config.json",
                "this project's required check is gate-x")
    write_verdict(run["plan_wt"])
    head = git("rev-parse", "HEAD", cwd=run["plan_wt"])
    set_pr_head(gh, head)
    write_pit_pass(run, head)
    (gh["dir"] / "checks.json").write_text(
        rollup(("ci", "COMPLETED", "SUCCESS"), ("gate-x", "COMPLETED", "FAILURE")))

    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 1, r.stdout + r.stderr
    assert "gate-x" in r.stderr
    assert merges(gh) == []


def test_a_diverged_main_checkout_is_reported_and_not_repaired(run, gh):
    """The refusal is the interesting half of `--ff-only`.

    A local commit in a checkout nobody authors in IS the bug, so repairing it
    with a merge would mint one more commit and erase the evidence of the thing
    that was supposed to be impossible. The PR merge itself is not in question
    here — it was gated on a pit pass and a green check and it stands; the sync
    is the half that failed, and the exit code has to say which.
    """
    (run["main"] / "stray.txt").write_text("committed in the shared checkout\n")
    commit_path(run["main"], "stray.txt", "a local commit nobody meant to make")
    diverged = git("rev-parse", "HEAD", cwd=run["main"])
    write_pit_pass(run, gh["head"])

    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 4, r.stdout + r.stderr

    out = r.stdout + r.stderr
    assert "would NOT fast-forward" in out
    assert "a local commit nobody meant to make" in out, "name what diverged"
    # Merged, and then left alone: no repair, no second merge commit.
    assert merges(gh)
    assert git("rev-parse", "HEAD", cwd=run["main"]) == diverged


def test_a_failing_refresh_does_not_unwind_the_merge(run, gh):
    """Best-effort means the merge stands. It has already happened."""
    write_config(run["plan_wt"], refresh_commands=["exit 3"])
    commit_path(run["plan_wt"], "pitcall.config.json",
                "this project regenerates something after a pull")
    write_verdict(run["plan_wt"])
    head = git("rev-parse", "HEAD", cwd=run["plan_wt"])
    set_pr_head(gh, head)
    write_pit_pass(run, head)

    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert "refresh FAILED" in r.stdout
    assert git("rev-parse", "HEAD", cwd=run["main"]) == git(
        "rev-parse", "origin/master", cwd=run["main"])


# ---------------------------------------------------------------------------
# Fix round 1. Three windows the first version left open, each of which the
# ordinary way of working walks straight into.
# ---------------------------------------------------------------------------


def test_a_head_that_moves_during_the_wait_is_refused_not_merged(run, gh):
    """The gate, moved a few minutes later, is still the gate.

    The head sha is read once, and the wait that follows can run for half an
    hour. `checks are running, let me push the fix now` is not an exotic
    sequence, it is the normal one — and `statusCheckRollup` then reports
    GREEN about the new commit, so every signal the step reads agrees that
    merging is fine. Only the sha disagrees.

    Closed server-side with `--match-head-commit`, not by re-reading the head
    before merging: re-reading narrows the window, and a narrower race is the
    kind nobody reproduces afterwards.
    """
    write_pit_pass(run, gh["head"])
    # The fix is pushed from ELSEWHERE — another worktree, the web UI, a
    # teammate — so this checkout's HEAD does not move. That is load-bearing
    # rather than incidental: a fix committed *here* is caught earlier and more
    # cheaply by the local-HEAD guard, and if this test let local HEAD move it
    # would exercise that guard instead and stop saying anything at all about
    # the head pin. Kept on a ref so the commit stays reachable.
    (run["plan_wt"] / "fix.txt").write_text("a review fix, never validated\n")
    commit_path(run["plan_wt"], "fix.txt", "UNVALIDATED review fix")
    moved = git("rev-parse", "HEAD", cwd=run["plan_wt"])
    git("branch", "pushed-from-elsewhere", moved, cwd=run["plan_wt"])
    git("reset", "-q", "--hard", "HEAD~1", cwd=run["plan_wt"])
    assert moved != gh["head"]
    assert git("rev-parse", "HEAD", cwd=run["plan_wt"]) == gh["head"], \
        "local HEAD must stay put, or this tests the wrong guard"

    # Pushed while the check was still running: pending, then the new head,
    # then green about it.
    (gh["dir"] / "checks-1.json").write_text(rollup(("ci", "IN_PROGRESS", None)))
    (gh["dir"] / "head-at-2").write_text(moved)
    env = {**gh["env"], "WDD_CHECK_TIMEOUT": "30"}

    r = race(run["plan_wt"], "finish", PLAN, env=env)
    assert r.returncode != 0, r.stdout + r.stderr
    # Pinned to the commit the pit pass covers, not to the one now on the PR.
    assert f"--match-head-commit {gh['head']}" in merges(gh)[0]
    # And the unvalidated commit did not land.
    landed = git("log", "--format=%H", "origin/master", cwd=run["main"])
    assert moved not in landed, "an unvalidated commit reached the base branch"


def test_a_gh_that_cannot_pin_the_head_refuses_rather_than_merging_unguarded(run, gh):
    """A silent fallback to an unguarded merge is worse than refusing to run.

    The flag landed in gh 2.96. An older binary would otherwise merge exactly
    as before — with the guard silently absent, which is the failure state
    nobody can see from the outside.
    """
    write_pit_pass(run, gh["head"])
    (gh["dir"] / "no_match_head_flag").touch()

    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 1, r.stdout + r.stderr
    assert "--match-head-commit" in r.stderr
    assert merges(gh) == []


def test_a_pit_pass_whose_body_names_another_commit_is_refused(run, gh):
    """Existence is the verdict — and a body that contradicts the path is not
    a second verdict, it is a reason to refuse.

    The check is one-directional and that is what keeps the contract intact: it
    can turn a pass into a refusal, never a refusal into a pass. What it costs
    a stray `cp` of one pit pass onto another's name is a refusal instead of a
    merge, and the realistic actor is a frustrated session, not an attacker.
    """
    other = git("rev-parse", "HEAD~1", cwd=run["plan_wt"])
    body = pit_pass_body(other, run["plan_wt"])
    write_pit_pass(run, gh["head"], raw=json.dumps(body))

    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 1, r.stdout + r.stderr
    assert "names a different commit" in r.stderr
    assert merges(gh) == []


def test_a_pit_pass_symlinked_from_another_commits_pit_pass_is_refused(run, gh):
    """`-f` follows a symlink, so the path test alone reads this as present."""
    other = git("rev-parse", "HEAD~1", cwd=run["plan_wt"])
    real = write_pit_pass(run, other)
    link = real.parent / f"{gh['head']}.json"
    link.symlink_to(real.name)

    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 1, r.stdout + r.stderr
    assert "names a different commit" in r.stderr
    assert merges(gh) == []


def test_a_pr_behind_its_base_is_refused_before_any_wait(run, gh):
    """GitHub's own BEHIND answer is refused before any wait.

    Merging a branch whose base has moved produces a merge commit combining two
    states nothing validated — the migration-number hazard this skill's own
    documentation describes. This test covers GitHub's answer; the measurement
    `finish` makes itself with git, which holds where no up-to-date rule is
    enabled, is covered by the tests after
    `test_a_base_that_moves_during_the_wait_is_refused_not_merged` (#95).
    """
    write_pit_pass(run, gh["head"])
    set_pr_head(gh, gh["head"], merge_state="BEHIND")

    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 1, r.stdout + r.stderr
    assert "behind" in r.stderr.lower()
    # The remedy is a merge of the base, never a rebase, and the new head it
    # makes needs a full-branch review before the pit lane and the merge.
    assert "never rebase" in r.stderr
    assert "full-branch review of the new head" in r.stderr
    assert merges(gh) == []
    assert not [c for c in calls(gh) if "statusCheckRollup" in c], \
        "a branch that cannot merge should not be waited on"


def test_a_base_that_moves_during_the_wait_is_refused_not_merged(run, gh):
    """The head guard cannot see this one: the head never moved.

    A thirty-minute wait is long enough for the base to move under the branch,
    and the poll already reads `mergeStateStatus` from the same call — so the
    window costs one field to close and would otherwise stay open for the whole
    wait.
    """
    write_pit_pass(run, gh["head"])
    (gh["dir"] / "checks-1.json").write_text(rollup(("ci", "IN_PROGRESS", None)))
    (gh["dir"] / "checks-2.json").write_text(
        rollup(("ci", "COMPLETED", "SUCCESS"), merge_state="BEHIND"))
    env = {**gh["env"], "WDD_CHECK_TIMEOUT": "30"}

    r = race(run["plan_wt"], "finish", PLAN, env=env)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "behind" in r.stderr.lower()
    assert merges(gh) == []


# ---------------------------------------------------------------------------
# Fix round 2. Three of these are about a value the script does not control
# steering the script, and one is about a guard that is quieter in production
# than it looks in a test.
# ---------------------------------------------------------------------------


def clone_with_a_new_base_commit(tmp_path, run):
    """A second clone holding one commit on master the plan branch lacks.

    Pushing it is left to the caller, so a test chooses WHEN origin's base
    moves: before `finish` starts, or during its wait.
    """
    other = tmp_path / "elsewhere"
    git("clone", "-q", str(run["origin"]), str(other), cwd=tmp_path)
    (other / "landed.txt").write_text("landed elsewhere\n")
    commit(other, "landed on master elsewhere")
    return other


def test_a_pr_behind_its_base_is_refused_even_when_github_says_clean(tmp_path, run, gh):
    """GitHub answers BEHIND only where the base requires up-to-date branches.

    Without that rule it answers CLEAN, and a branch missing the base lands:
    PR #92 did, one minute after PR #91, both at the same version (#95). So
    `finish` measures it itself, with git.
    """
    write_pit_pass(run, gh["head"])
    other = clone_with_a_new_base_commit(tmp_path, run)
    git("push", "-q", "origin", "master", cwd=other)

    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 1, r.stdout + r.stderr
    assert "is BEHIND master" in r.stderr
    assert "measured here with git" in r.stderr
    assert "never rebase" in r.stderr
    assert merges(gh) == []
    assert not [c for c in calls(gh) if "statusCheckRollup" in c], \
        "a branch that cannot merge should not be waited on"


def test_a_base_that_moves_during_the_wait_is_measured_before_the_merge(tmp_path, run, gh):
    """The base moves while the check runs, and GitHub never says BEHIND.

    The poll reads GitHub's answer only, so the measurement right before the
    merge call is what catches this.
    """
    write_pit_pass(run, gh["head"])
    other = clone_with_a_new_base_commit(tmp_path, run)
    (gh["dir"] / "base-moves-at-1").write_text(str(other))
    (gh["dir"] / "checks-1.json").write_text(rollup(("ci", "IN_PROGRESS", None)))
    (gh["dir"] / "checks-2.json").write_text(rollup(("ci", "COMPLETED", "SUCCESS")))
    env = {**gh["env"], "WDD_CHECK_TIMEOUT": "30"}

    r = race(run["plan_wt"], "finish", PLAN, env=env)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "is BEHIND master" in r.stderr
    assert merges(gh) == []
    # It waited first: the refusal came from the second measurement.
    assert len([c for c in calls(gh) if "statusCheckRollup" in c]) == 2


def test_an_unmeasurable_base_refuses_rather_than_merging(tmp_path, run, gh):
    """An unmeasured state is never a clean one."""
    write_pit_pass(run, gh["head"])
    git("remote", "set-url", "origin", str(tmp_path / "gone.git"), cwd=run["plan_wt"])

    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 1, r.stdout + r.stderr
    assert "could not tell whether PR #7 contains master" in r.stderr
    assert "git fetch --no-tags --quiet origin master" in r.stderr
    assert merges(gh) == []


def test_a_pit_pass_sha_made_of_newlines_refuses_diagnosably(run, gh):
    """"Non-empty by construction" was held by the VALUE, not the structure.

    `{"sha": "\n"}` printed a line that `$( )` then stripped to nothing, the
    caller's second `read` hit EOF, and `set -e` ended the run with an empty
    stderr. The refusal survived, so this was never a hole — but F2 exists
    precisely because the pit pass body is untrustworthy, and this is that body
    steering control flow.
    """
    write_pit_pass(run, gh["head"], raw=json.dumps({"sha": "\n"}))

    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 1, r.stdout + r.stderr
    assert r.stderr.strip(), "refused with no diagnosis at all"
    assert "names a different commit" in r.stderr
    assert merges(gh) == []


def test_a_merge_state_of_whitespace_does_not_end_the_run_silently(run, gh):
    """The same shape reachable through `mergeStateStatus`.

    Uninterpretable is not BEHIND and not DIRTY, so the run proceeds — the head
    pin and the check still gate it. What must not happen is the run ending
    with nothing said.
    """
    write_pit_pass(run, gh["head"])
    set_pr_head(gh, gh["head"], merge_state="\n")

    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert merges(gh)


def test_a_conflicted_pr_is_refused_immediately_not_after_the_bound(run, gh):
    """DIRTY was the common case and it was unguarded.

    Measured across 20 open PRs: 16 DIRTY to 4 BEHIND. Unguarded, a conflicting
    PR waits the full bound and then attempts a merge GitHub was always going
    to refuse — half an hour to arrive at an inaccurate message.
    """
    write_pit_pass(run, gh["head"])
    set_pr_head(gh, gh["head"], merge_state="DIRTY")

    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 1, r.stdout + r.stderr
    assert "conflict" in r.stderr.lower()
    assert "never rebase" in r.stderr
    assert "full-branch review of the new head" in r.stderr
    assert merges(gh) == []
    assert not [c for c in calls(gh) if "statusCheckRollup" in c], \
        "a PR that cannot merge should not be waited on"


def test_a_gh_whose_help_exceeds_the_pipe_buffer_probes_as_capable(run, gh):
    """`pipefail` + an early-exiting reader turns a CAPABLE gh into a refusal.

    The old probe piped `--help` into `grep -q`, which exits at the match and
    SIGPIPEs the writer once the output no longer fits the pipe buffer. Inert
    at today's 1916 bytes; a future gh with longer help would make the probe
    refuse on EVERY binary, reporting "your gh is too old" about one that is
    not. The flag is emitted before the padding, which is the ordering that
    makes an early exit possible.
    """
    write_pit_pass(run, gh["head"])
    (gh["dir"] / "big_help").touch()

    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert merges(gh)


def test_an_unknown_merge_state_is_read_again_before_the_wait(run, gh):
    """The pre-wait guard reads the request that triggers the computation.

    Measured: one batch over 20 open PRs answered UNKNOWN 20/20, and the
    identical query moments later returned 16 DIRTY and 4 BEHIND. So the first
    read is the one least likely to know, and a guard that only ever reads it
    is frequently a no-op.
    """
    write_pit_pass(run, gh["head"])
    set_pr_head(gh, gh["head"], merge_state="UNKNOWN")
    (gh["dir"] / "mergestate_reread.json").write_text(
        json.dumps({"mergeStateStatus": "BEHIND"}))
    env = {**gh["env"], "WDD_MERGE_STATE_RETRY": "0"}

    r = race(run["plan_wt"], "finish", PLAN, env=env)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "behind" in r.stderr.lower()
    assert merges(gh) == []
    assert not [c for c in calls(gh) if "statusCheckRollup" in c]


# ---------------------------------------------------------------------------
# Final round. One fail-open, and three places the step reported something
# other than what it did.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("checks,rc,expect", [
    ((("ci", "COMPLETED", "SUCCESS"), ("ci", "COMPLETED", "FAILURE")), 1, "not green"),
    ((("ci", "COMPLETED", "FAILURE"), ("ci", "COMPLETED", "SUCCESS")), 1, "not green"),
    ((("ci", "COMPLETED", "SUCCESS"), ("ci", "IN_PROGRESS", None)), 3, "still running"),
], ids=["green-then-red", "red-then-green", "green-then-running"])
def test_a_duplicated_check_name_is_judged_by_its_worst_result(
        run, gh, checks, rc, expect):
    """A verdict that depended on ARRAY ORDER, and merged on the lucky one.

    The parser took the first entry whose name matched and stopped, so a
    repository where `required_check`'s name appears twice — an external app's
    commit status colliding with a workflow job, or two workflow files each
    with a job of that name — merged over a red or still-running check
    whenever the green one happened to be listed first.

    Red-first was always correct, which is exactly why this survives casual
    testing: the configuration that fails is a naming coincidence, not a
    mistake anyone would notice making. Both orders are asserted here for that
    reason — one of them passing proves nothing about the other.
    """
    write_pit_pass(run, gh["head"])
    (gh["dir"] / "checks.json").write_text(rollup(*checks))

    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == rc, r.stdout + r.stderr
    assert expect in r.stderr.lower()
    assert merges(gh) == []


def test_a_local_head_ahead_of_the_pr_is_refused_naming_both(run, gh):
    """The verification above ran against a commit the merge will not land.

    Everything before this point — every lap integrated, every task branch an
    ancestor — is asserted against local `HEAD`. The merge lands `PR_SHA`. A
    review fix committed locally and not pushed makes those different commits,
    and the run would report MERGED, exit 0, and not contain the fix. Nothing
    unvalidated lands, because the pit pass still covers what GitHub merged —
    but the operator is told the wrong thing, and `pack-down` refuses later for
    reasons that do not obviously connect back to here.
    """
    write_pit_pass(run, gh["head"])
    (run["plan_wt"] / "unpushed.txt").write_text("committed here, never pushed\n")
    commit_path(run["plan_wt"], "unpushed.txt", "a fix that never left this checkout")
    local = git("rev-parse", "HEAD", cwd=run["plan_wt"])
    assert local != gh["head"]

    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 1, r.stdout + r.stderr
    out = r.stdout + r.stderr
    assert local in out and gh["head"] in out, "name both, or the reader cannot act"
    assert merges(gh) == []
    assert not [c for c in calls(gh) if "statusCheckRollup" in c]


def test_a_pr_retargeted_to_another_base_is_refused(run, gh):
    """The base is read from the config; the PR carries its own.

    Retargeting happens on GitHub, where nothing in this checkout can see it.
    The merge would land in one branch while step 5 fast-forwarded the main
    checkout to another and printed `merged into <the config's base>` — a
    sentence that is simply false, about the branch a human is most likely to
    trust it on.
    """
    write_pit_pass(run, gh["head"])
    set_pr_head(gh, gh["head"], base="release-2")

    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 1, r.stdout + r.stderr
    assert "release-2" in r.stderr and "master" in r.stderr
    assert merges(gh) == []


# ---------------------------------------------------------------------------
# The sweep (#49): stop markers read as lines, one sweep pass, a verdict chain
# that covers the commit being shipped, and the PR's sweep section.
# ---------------------------------------------------------------------------


def test_blocked_in_prose_does_not_block_the_finish(run):
    """#10: a ledger that describes a gate reporting BLOCKED is still clean."""
    write_ledger(run["plan_wt"], [1], [1], extra="\n".join([
        "| T2 x T4 | ... | T4 Step 1 is a hard gate that reports BLOCKED rather than proceeding |",
        "Ruling: the driver should report BLOCKED rather than working around it — x — y",
    ]))
    r = race(run["plan_wt"], "check", PLAN)
    assert r.returncode == 0, r.stdout + r.stderr


def test_a_resolved_stop_marker_does_not_block_the_finish(run):
    write_ledger(run["plan_wt"], [1], [1], extra="\n".join([
        "Task 2: BLOCKED (fix cap hit)",
        f"Task 2: complete (commits a..b, review clean, branch {SLUG}-t2)",
    ]))
    r = race(run["plan_wt"], "check", PLAN)
    assert r.returncode == 0, r.stdout + r.stderr


def test_a_lap_after_the_sweep_range_blocks_the_finish(run):
    write_ledger(run["plan_wt"], [1, 2], [1, 2], extra="Sweep plan: laps 1-1")
    r = race(run["plan_wt"], "check", PLAN)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "after the sweep range" in r.stderr


def test_check_refuses_without_a_full_branch_review(run):
    (run["plan_wt"] / ".pitcall" / "race" / SLUG / "final-review-1.md").unlink()
    r = race(run["plan_wt"], "check", PLAN)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "rule 1" in r.stderr


def test_check_refuses_a_commit_the_last_review_did_not_see(run):
    (run["plan_wt"] / "late.txt").write_text("changed after the review\n")
    commit_path(run["plan_wt"], "late.txt", "a change after the last review")
    r = race(run["plan_wt"], "check", PLAN)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "rule 3" in r.stderr


def test_check_refuses_a_must_fix_verdict(run):
    write_verdict(run["plan_wt"], word="MUST-FIX")
    r = race(run["plan_wt"], "check", PLAN)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "rule 2" in r.stderr


def test_pack_down_does_not_ask_for_a_verdict(run):
    """`pack-down` runs after the merge; review coverage was settled before it."""
    (run["plan_wt"] / ".pitcall" / "race" / SLUG / "final-review-1.md").unlink()
    r = race(run["plan_wt"], "pack-down", PLAN)
    assert "rule 1" not in r.stderr, r.stdout + r.stderr


def test_finish_refuses_a_pr_head_the_last_review_did_not_see(run, gh):
    """The pit pass covers the PR head, the review does not: still refused."""
    write_verdict(run["plan_wt"], reviewed=git("rev-parse", "HEAD~1", cwd=run["plan_wt"]),
                  since=git("merge-base", "origin/master", "HEAD", cwd=run["plan_wt"]))
    write_pit_pass(run, gh["head"])
    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 1, r.stdout + r.stderr
    assert "rule 3" in r.stderr
    assert merges(gh) == []


SWEEP_LEDGER = "\n".join([
    "Fixed: anchor the stop markers — closes #10",
    "Seen: #42 — race:285",
    "Filed: #51 — pit lane exits 0",
    "Note: quoting edge — low value",
])


def test_grid_appends_the_sweep_section(run, gh):
    write_ledger(run["plan_wt"], [1], [1], extra=SWEEP_LEDGER)
    (gh["dir"] / "issue-10").write_text("")
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    body = (gh["dir"] / "body.txt").read_text()
    assert "## Sweep" in body
    assert "**Sweep:** 1 fixed (closes #10) · 1 filed (#51) · 1 seen again (#42) · 1 noted" in body
    assert body.count("Closes #10") == 1


def test_grid_leaves_out_a_close_that_does_not_resolve(run, gh):
    write_ledger(run["plan_wt"], [1], [1], extra=SWEEP_LEDGER)
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert "does not resolve" in r.stdout
    assert "Closes #10" not in (gh["dir"] / "body.txt").read_text()


def test_a_second_grid_does_not_repeat_the_sweep_section(run, gh):
    write_ledger(run["plan_wt"], [1], [1], extra=SWEEP_LEDGER)
    (gh["dir"] / "issue-10").write_text("")
    race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert (gh["dir"] / "body.txt").read_text().count("## Sweep") == 1


def test_grid_without_sweep_lines_adds_no_section(run, gh):
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert not (gh["dir"] / "body.txt").exists()


def fail_ledger_step(gh, step, status=7):
    """Make ONE `race-ledger` subcommand exit non-zero, and nothing else.

    No ledger content can do this: `race` reads the same ledger with `stops`
    and `sweep-guard` while verifying, so input that breaks the sweep-section
    reader breaks verification first and `grid` never reaches the PR.
    `race-ledger` runs under `#!/usr/bin/env python3`, so a `python3` first on
    PATH intercepts exactly the call named and hands every other one on.
    """
    real = shutil.which("python3")
    shim = Path(gh["env"]["PATH"].split(":")[0]) / "python3"
    shim.write_text(
        "#!/usr/bin/env bash\n"
        f'case " $* " in *"/race-ledger {step} "*)\n'
        f'  echo "race-ledger: injected failure" >&2; exit {status} ;;\n'
        "esac\n"
        f'exec "{real}" "$@"\n'
    )
    shim.chmod(0o755)


def test_grid_says_so_when_the_sweep_section_cannot_be_built(run, gh):
    """Soft, but spoken: a reader that failed must not look like one with nothing to say."""
    write_ledger(run["plan_wt"], [1], [1], extra=SWEEP_LEDGER)
    (gh["dir"] / "issue-10").write_text("")
    fail_ledger_step(gh, "sweep-section")
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert "'race-ledger sweep-section' exited 7" in r.stdout, r.stdout
    assert not (gh["dir"] / "body.txt").exists()


def test_grid_writes_no_unconfirmed_close_when_the_closes_cannot_be_listed(run, gh):
    """Every `Closes #N` is confirmed to resolve before it is written. With the
    list unreadable none can be, so no section is written -- not one that closes
    #10 unchecked."""
    write_ledger(run["plan_wt"], [1], [1], extra=SWEEP_LEDGER)
    fail_ledger_step(gh, "closes")
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert "'race-ledger closes' exited 7" in r.stdout, r.stdout
    assert not (gh["dir"] / "body.txt").exists()


def test_grid_refuses_a_commit_no_review_covered(run, gh):
    (run["plan_wt"] / "late.txt").write_text("changed after the review\n")
    commit_path(run["plan_wt"], "late.txt", "a change after the last review")
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 1, r.stdout + r.stderr
    assert "rule 3" in r.stderr
    assert not calls(gh, "pr create"), "nothing is pushed or opened for an unreviewed commit"


# ---------------------------------------------------------------------------
# A direct change (#56): brainstorming's direct ending finishes with
# `race <cmd> --direct` -- no plan, no ledger, no laps, no task branches. The
# verdict chain, the pit pass and the merge are the race's own.
# ---------------------------------------------------------------------------


def direct(run):
    """The run fixture turned into a direct change: no ledger, and a CLEAN
    review of HEAD in the direct workspace. Call it again after any commit."""
    shutil.rmtree(run["plan_wt"] / ".pitcall" / "race" / SLUG, ignore_errors=True)
    branch = git("rev-parse", "--abbrev-ref", "HEAD", cwd=run["plan_wt"])
    name = "direct-" + branch.replace("/", "-")
    write_verdict(run["plan_wt"], ws_name=name)
    return run["plan_wt"] / ".pitcall" / "race" / name


def test_check_direct_passes_with_a_clean_review_and_no_ledger(run):
    direct(run)
    r = race(run["plan_wt"], "check", "--direct")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "race check: direct change on branch 'planbranch'" in r.stdout
    assert "  direct change: no laps, no task branches" in r.stdout


def test_check_direct_refuses_without_a_review(run):
    (direct(run) / "final-review-1.md").unlink()
    r = race(run["plan_wt"], "check", "--direct")
    assert r.returncode == 1, r.stdout + r.stderr
    assert "rule 1" in r.stderr


def test_check_direct_refuses_a_commit_the_last_review_did_not_see(run):
    direct(run)
    (run["plan_wt"] / "late.txt").write_text("changed after the review\n")
    commit_path(run["plan_wt"], "late.txt", "a change after the last review")
    r = race(run["plan_wt"], "check", "--direct")
    assert r.returncode == 1, r.stdout + r.stderr
    assert "rule 3" in r.stderr


def test_check_direct_refuses_in_a_worktree_that_holds_a_ledger(run):
    """A run that dispatched a lap cannot skip the lap checks by switching flags."""
    direct(run)
    ledger = write_ledger(run["plan_wt"], [1], [1]) / "progress.md"
    r = race(run["plan_wt"], "check", "--direct")
    assert r.returncode == 1, r.stdout + r.stderr
    assert (f"this worktree holds a race ledger ({ledger}) — a planned run "
            "finishes with its plan file, never with --direct") in r.stderr


def test_grid_direct_links_and_relabels_with_no_sweep_and_no_ledger(run, gh):
    cut_for_issue(run, gh)
    direct(run)
    fail_ledger_step(gh, "closes")
    r = race(run["plan_wt"], "grid", "--direct", env=gh["env"])
    out = r.stdout + r.stderr
    assert r.returncode == 0, out
    assert (gh["dir"] / "body.txt").read_text().endswith("Closes #20")
    assert label_edits(gh) == ["issue edit 20 --add-label status:in-review",
                               "issue edit 20 --remove-label status:ongoing"]
    assert "## Sweep" not in out and "## Sweep" not in (gh["dir"] / "body.txt").read_text()
    assert "the sweep section was not added" not in out
    assert "'race-ledger closes' exited" not in out
    assert "'race finish --direct'" in r.stdout


def test_grid_direct_reports_an_unchosen_closing_keyword(run, gh):
    cut_for_issue(run, gh)
    commit_message(run, gh, "explain the parser\n\nthe old note said Closes #77 here")
    direct(run)
    fail_ledger_step(gh, "closes")
    r = race(run["plan_wt"], "grid", "--direct", env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert "closing keyword for #77" in r.stdout, r.stdout
    assert "'race-ledger closes' exited" not in r.stdout + r.stderr


def test_finish_direct_merges_with_a_pit_pass(run, gh):
    direct(run)
    write_pit_pass(run, gh["head"])
    r = race(run["plan_wt"], "finish", "--direct", env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert merges(gh), "the PR was never merged"
    assert "race pack-down --direct" in r.stdout


def test_finish_direct_refuses_without_a_pit_pass(run, gh):
    direct(run)
    r = race(run["plan_wt"], "finish", "--direct", env=gh["env"])
    assert r.returncode == 1, r.stdout + r.stderr
    assert "no pit pass" in r.stderr
    assert merges(gh) == []


def test_pack_down_direct_removes_the_workspace_only(run):
    ws = direct(run)
    git("push", "-q", "origin", "planbranch:master", cwd=run["plan_wt"])
    r = race(run["plan_wt"], "pack-down", "--direct")
    assert r.returncode == 0, r.stdout + r.stderr
    assert not ws.exists()
    assert git("branch", "--list", f"{SLUG}-t1", cwd=run["main"]) != ""
    assert git("branch", "--list", f"{SLUG}-t2", cwd=run["main"]) != ""
    assert "git worktree remove --force" in r.stdout


# ---------------------------------------------------------------------------
# The claim label follows the PR (#20, #46). `enter` puts `ongoing` on; `grid`
# swaps it for `in_review` once the PR closes the issue; `finish` takes both off
# once that PR has landed. Only ever the issue the BRANCH names, and only the
# two labels this workflow applies -- `blocked` belongs to whoever set it.
# ---------------------------------------------------------------------------

LABELS = {"ongoing": "status:ongoing", "in_review": "status:in-review",
          "blocked": "status:blocked"}


def name_the_claim_labels(run, gh, branch=None, **overrides):
    """Commit a config naming the claim labels; optionally rename the branch.

    The fixture's config has neither `branch_prefix` nor `status_labels`, so
    every earlier test exercises the fail-soft path by accident. These tests
    choose it on purpose or not at all. The config is committed, so the head
    is reviewed again -- `grid` refuses a commit no review covered -- and the
    PR is pointed at the new head.
    """
    cfg = {"branch_prefix": "feat/", "status_labels": LABELS, **overrides}
    write_config(run["plan_wt"], **cfg)
    commit_path(run["plan_wt"], "pitcall.config.json", "this project names its claim labels")
    if branch:
        git("branch", "-m", branch, cwd=run["plan_wt"])
    write_verdict(run["plan_wt"])
    head = git("rev-parse", "HEAD", cwd=run["plan_wt"])
    set_pr_head(gh, head)
    return head


def cut_for_issue(run, gh, n=20, **overrides):
    """The plan branch where `enter` cuts it, `feat/<n>-demo`, with #<n> resolving."""
    head = name_the_claim_labels(run, gh, branch=f"feat/{n}-demo", **overrides)
    (gh["dir"] / f"issue-{n}").write_text("")
    return head


def label_edits(gh):
    return calls(gh, "issue edit")


def test_grid_swaps_the_claim_label_for_in_review(run, gh):
    cut_for_issue(run, gh)
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    # One call per label, `in_review` first: a refusal of one never takes the
    # other down with it, and `ongoing` only comes off once `in_review` is on.
    assert label_edits(gh) == ["issue edit 20 --add-label status:in-review",
                               "issue edit 20 --remove-label status:ongoing"]
    # After the link, never before: the label says the PR closes the issue.
    log = calls(gh)
    assert log.index(calls(gh, "pr edit")[0]) < log.index(label_edits(gh)[0]), log
    assert "status:blocked" not in "\n".join(log)


def test_grid_does_not_relabel_when_the_pr_could_not_be_linked(run, gh):
    """A body edit that failed leaves the PR closing nothing, and the label with it."""
    cut_for_issue(run, gh)
    (gh["dir"] / "pr_edit_fails").write_text("")
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert label_edits(gh) == []
    assert "no claim label changed" in r.stdout, r.stdout


def test_grid_does_not_relabel_on_a_branch_that_names_no_issue(run, gh):
    """Labels configured, prefix configured -- only the branch name is missing."""
    name_the_claim_labels(run, gh)
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert label_edits(gh) == []
    assert "no claim label changed" in r.stdout, r.stdout


def test_grid_does_not_relabel_an_issue_that_does_not_resolve_here(run, gh):
    cut_for_issue(run, gh)
    (gh["dir"] / "issue-20").unlink()
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert label_edits(gh) == []
    assert "does not resolve" in r.stdout, r.stdout


def test_grid_leaves_the_label_alone_without_an_in_review_label(run, gh):
    """Never a guessed name: the project names its labels or nothing is applied."""
    cut_for_issue(run, gh, status_labels={"ongoing": "status:ongoing"})
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert label_edits(gh) == []
    assert "status_labels.in_review is not configured" in r.stdout, r.stdout


def test_grid_adds_in_review_alone_without_an_ongoing_label(run, gh):
    cut_for_issue(run, gh, status_labels={"in_review": "status:in-review"})
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert label_edits(gh) == ["issue edit 20 --add-label status:in-review"]


def test_a_relabel_gh_refuses_still_grids_and_keeps_the_claim(run, gh):
    """`in_review` would not go on, so `ongoing` stays: the issue is still claimed."""
    cut_for_issue(run, gh)
    (gh["dir"] / "issue_edit_fails").write_text("")
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert label_edits(gh) == ["issue edit 20 --add-label status:in-review"]
    assert "could not put status:in-review on #20" in r.stdout, r.stdout
    assert "status:ongoing left as it is" in r.stdout, r.stdout
    assert "not found" in r.stderr, "gh's own diagnosis reaches the operator"


def test_an_ongoing_label_gh_will_not_remove_is_reported(run, gh):
    cut_for_issue(run, gh)
    (gh["dir"] / "refuse_label").write_text("status:ongoing")
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert len(label_edits(gh)) == 2
    assert "status:ongoing could not be removed" in r.stdout, r.stdout


def test_grid_says_so_when_no_pr_can_be_found(run, gh):
    """Nothing to link means nothing to relabel -- and the reason is the PR, not the branch."""
    cut_for_issue(run, gh)
    (gh["dir"] / "no_pr").write_text("")
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert "no PR found for 'feat/20-demo'" in r.stdout, r.stdout
    assert "closes no issue" not in r.stdout, "said once, by the step that knows why"
    assert calls(gh, "pr edit") == [] and label_edits(gh) == []


def test_one_label_named_for_both_states_stays_on_at_grid(run, gh):
    """A project with a single 'in progress' label names it twice. Adding it is
    a no-op; removing it afterwards would leave a claimed issue unlabelled."""
    cut_for_issue(run, gh, status_labels={"ongoing": "status:wip", "in_review": "status:wip"})
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert label_edits(gh) == ["issue edit 20 --add-label status:wip"]


def test_an_unreadable_pr_body_is_never_overwritten(run, gh):
    """A failed read is not an empty body. Writing back 'nothing + one line'
    would replace the PR's whole body -- the commit summary, and a closing
    keyword an earlier step already reported added."""
    cut_for_issue(run, gh)
    write_ledger(run["plan_wt"], [1], [1], extra=SWEEP_LEDGER)
    (gh["dir"] / "issue-10").write_text("")
    (gh["dir"] / "pr_body_fails").write_text("")
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert calls(gh, "pr edit") == []
    assert "could not read the PR body; add 'Closes #20' before merging." in r.stdout, r.stdout
    assert "the sweep section was not added: the PR body could not be read." in r.stdout, r.stdout
    assert label_edits(gh) == []


def test_closes_20_in_the_body_does_not_close_2(run, gh):
    """`Closes #20` contains `Closes #2` as a substring and closes nothing of #2's.

    Read as a substring, grid would report #2 already closed, leave the PR not
    closing it, and then relabel #2 as if it did.
    """
    cut_for_issue(run, gh, n=2)
    (gh["dir"] / "body.txt").write_text("Closes #20")
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert (gh["dir"] / "body.txt").read_text().endswith("\n\nCloses #2"), r.stdout
    assert label_edits(gh) == ["issue edit 2 --add-label status:in-review",
                               "issue edit 2 --remove-label status:ongoing"]


def test_a_keyword_inside_a_word_does_not_close_the_issue(run, gh):
    """`encloses #20` ends in `closes #20` and closes nothing."""
    cut_for_issue(run, gh)
    (gh["dir"] / "body.txt").write_text("this encloses #20 in a box")
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert (gh["dir"] / "body.txt").read_text().endswith("\n\nCloses #20"), r.stdout


def test_another_closing_keyword_already_closes_the_issue(run, gh):
    """GitHub closes on any of its keywords, in any case; so does this read."""
    cut_for_issue(run, gh)
    (gh["dir"] / "body.txt").write_text("- fix the thing\n\nfixes: #20")
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert "already closes #20" in r.stdout, r.stdout
    assert calls(gh, "pr edit") == []
    assert len(label_edits(gh)) == 2


def merged_for_issue(run, gh, body="Closes #20", **overrides):
    """A numbered branch ready to merge: pit pass filed, PR body as given."""
    head = cut_for_issue(run, gh, **overrides)
    write_pit_pass(run, head)
    (gh["dir"] / "body.txt").write_text(body)
    return head


def test_finish_clears_the_claim_labels_from_the_issue_it_closed(run, gh):
    merged_for_issue(run, gh)
    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert label_edits(gh) == ["issue edit 20 --remove-label status:ongoing",
                               "issue edit 20 --remove-label status:in-review"]
    # After the merge, never before: until then the work is still in review.
    log = calls(gh)
    assert log.index(merges(gh)[0]) < log.index(label_edits(gh)[0]), log
    assert "status:blocked" not in "\n".join(log)


def test_finish_on_a_branch_that_names_no_issue_merges_and_says_so(run, gh):
    head = name_the_claim_labels(run, gh)
    write_pit_pass(run, head)
    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert merges(gh)
    assert label_edits(gh) == []
    assert "no issue number in 'planbranch'" in r.stdout, r.stdout


def test_finish_leaves_the_label_on_an_issue_the_pr_does_not_close(run, gh):
    """The issue stays open, so its claim is still the truth about it."""
    merged_for_issue(run, gh, body="Refs #20")
    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert label_edits(gh) == []
    assert "does not close #20" in r.stdout, r.stdout


def test_finish_says_so_when_the_pr_body_cannot_be_read(run, gh):
    """Unread is not 'does not close': say which one happened."""
    merged_for_issue(run, gh)
    (gh["dir"] / "pr_body_fails").write_text("")
    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert label_edits(gh) == []
    assert "could not read PR #7's body" in r.stdout, r.stdout


def test_finish_without_claim_labels_configured_clears_nothing(run, gh):
    merged_for_issue(run, gh, status_labels={"blocked": "status:blocked"})
    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert label_edits(gh) == []
    assert "not configured" in r.stdout, r.stdout


def test_finish_clears_only_the_claim_label_that_is_configured(run, gh):
    merged_for_issue(run, gh, status_labels={"ongoing": "status:ongoing"})
    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert label_edits(gh) == ["issue edit 20 --remove-label status:ongoing"]


def test_one_label_named_for_both_states_is_cleared_once_at_finish(run, gh):
    merged_for_issue(run, gh, status_labels={"ongoing": "status:wip", "in_review": "status:wip"})
    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert label_edits(gh) == ["issue edit 20 --remove-label status:wip"]


def test_one_label_gh_refuses_does_not_keep_the_other_on(run, gh):
    """Removing `ongoing` must not depend on `in_review` existing, or the
    other way round -- one refusal would bring #46's stale label back."""
    merged_for_issue(run, gh)
    (gh["dir"] / "refuse_label").write_text("status:in-review")
    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert len(label_edits(gh)) == 2
    assert "cleared status:ongoing from #20" in r.stdout, r.stdout
    assert "could not clear status:in-review from #20" in r.stdout, r.stdout


def test_a_label_clear_gh_refuses_does_not_unwind_the_merge(run, gh):
    merged_for_issue(run, gh)
    (gh["dir"] / "issue_edit_fails").write_text("")
    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert "could not clear status:ongoing from #20" in r.stdout, r.stdout
    assert "could not clear status:in-review from #20" in r.stdout, r.stdout
    assert git("rev-parse", "HEAD", cwd=run["main"]) == git(
        "rev-parse", "origin/master", cwd=run["main"])


def test_the_label_is_cleared_even_when_the_main_checkout_will_not_fast_forward(run, gh):
    """Exit 4 is about the sync. The merge stands, and so does what follows it."""
    (run["main"] / "stray.txt").write_text("committed in the shared checkout\n")
    commit_path(run["main"], "stray.txt", "a local commit nobody meant to make")
    merged_for_issue(run, gh)
    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 4, r.stdout + r.stderr
    assert label_edits(gh) == ["issue edit 20 --remove-label status:ongoing",
                               "issue edit 20 --remove-label status:in-review"]


def test_every_script_named_in_the_skill_exists():
    """A `scripts/<name>` in the prose must resolve to a file that ships.

    Nothing else checks this. `tests/test_plugin_closure.py` catches a dangling
    `pitcall:<skill>` and a dangling `../` path, and a script reference is
    neither — so renaming a script and missing one mention in SKILL.md leaves a
    controller running a command that does not exist, with every gate green.
    That is not hypothetical: this script was renamed once and its name is
    spelled many times across the skill's markdown.

    **A reference carries its own anchor, and there are two.** A bare
    `scripts/<name>` is relative to this skill's directory, as the Phase 1
    validate step says. A `${CLAUDE_PLUGIN_ROOT}/scripts/<name>` is the plugin
    root — that is where `pit.py` lives, because the pit lane belongs to the plugin
    rather than to this skill. Resolving both against the skill would report a
    shipped script as missing, which reads as a broken citation and invites
    "fixing" a correct path; resolving both against the plugin root would let a
    renamed skill script pass. So each is checked where it actually claims to
    be, and a bare `scripts/pit.py` still fails — it names the wrong place.
    """

    plugin_root = SKILL.parent.parent

    referenced = set()
    for doc in sorted(SKILL.glob("*.md")):
        for anchor, name in re.findall(
            r"(\$\{CLAUDE_PLUGIN_ROOT\}/)?scripts/([a-z0-9][a-z0-9_-]*(?:\.py)?)",
            doc.read_text(),
        ):
            referenced.add((doc.name, name, plugin_root if anchor else SKILL))

    assert referenced, "no script references found - the scan did not run"
    missing = sorted(
        (doc, name) for doc, name, root in referenced
        if not (root / "scripts" / name).is_file()
    )
    assert not missing, f"named in the skill's prose but not shipped: {missing}"


def test_the_retired_script_name_is_gone():
    """The finish script's pre-0.12 name must not come back, under either skill directory.

    A stray copy left behind would be found first by anyone following an older
    document, and would keep working — which is exactly why nothing would
    report the duplication.
    """
    retired = "w" + "dd-finish"
    for skill in (SKILL, SKILL.parent / ("wa" + "ve-driven-development")):
        assert not (skill / "scripts" / retired).exists()


def test_finish_takes_evidence_from_the_pit_passes_directory_only(run, gh):
    d = run["main"] / ".pitcall" / ("rec" + "eipts")
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{gh['head']}.json").write_text(json.dumps(pit_pass_body(gh["head"], run["plan_wt"])))
    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 1, r.stdout + r.stderr
    assert "no pit pass" in r.stderr
    assert merges(gh) == []


def test_check_refuses_a_ledger_in_the_old_spelling(run):
    ledger = run["plan_wt"] / ".pitcall" / "race" / SLUG / "progress.md"
    ledger.write_text(re.sub(r"^Lap (\d+):", "Wa" + r"ve \1:", ledger.read_text(), flags=re.M))
    r = race(run["plan_wt"], "check", PLAN)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "ledger records no dispatched lap" in r.stderr


NOISE = "gh-stub: advice printed for agents"


def test_grid_does_not_show_what_a_succeeding_gh_printed_on_stderr(run, gh):
    cut_for_issue(run, gh)
    (gh["dir"] / "noisy").write_text("")
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert NOISE not in r.stdout, r.stdout
    assert NOISE not in r.stderr, r.stderr


def test_finish_does_not_show_what_a_succeeding_gh_printed_on_stderr(run, gh):
    merged_for_issue(run, gh)
    (gh["dir"] / "noisy").write_text("")
    r = race(run["plan_wt"], "finish", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert merges(gh), "the PR was never merged"
    assert NOISE not in r.stdout, r.stdout
    assert NOISE not in r.stderr, r.stderr


def test_grid_shows_a_failing_gh_calls_stderr(run, gh):
    cut_for_issue(run, gh)
    (gh["dir"] / "noisy").write_text("")
    (gh["dir"] / "issue_edit_fails").write_text("")
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert NOISE in r.stderr, r.stderr
    assert "not found" in r.stderr, r.stderr


# ---------------------------------------------------------------------------
# Closing keywords nobody chose (#45). `--fill` lifts commit prose into the PR
# body, so a message that only mentions "Closes #12" closes #12 on merge.
# `grid` reports every keyword it did not add; it strips nothing.
# ---------------------------------------------------------------------------

NOT_ADDED = "not added by this race"


def commit_message(run, gh, msg):
    """A commit on the plan branch carrying `msg`, reviewed so `grid` ships it."""
    (run["plan_wt"] / "notes.txt").write_text(msg)
    commit_path(run["plan_wt"], "notes.txt", msg)
    write_verdict(run["plan_wt"])
    set_pr_head(gh, git("rev-parse", "HEAD", cwd=run["plan_wt"]))


def report_lines(r):
    return [l.strip() for l in r.stdout.splitlines() if NOT_ADDED in l]


def test_grid_reports_a_closing_keyword_from_commit_prose(run, gh):
    cut_for_issue(run, gh)
    commit_message(run, gh, "explain the parser\n\nthe old note said Closes #12 here")
    (gh["dir"] / "issue-12-state").write_text("OPEN")
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert calls(gh, "pr create"), "a message that discusses a keyword still ships"
    assert report_lines(r) == [
        "closing keyword for #12 in a commit message -- not added by this race; "
        "merging closes #12 (open now)."], r.stdout
    assert "Compare each with the spec before 'race finish' (SKILL.md, Phase 3)." in r.stdout


def test_grid_does_not_report_its_own_closing_keyword(run, gh):
    cut_for_issue(run, gh)
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert (gh["dir"] / "body.txt").read_text().endswith("Closes #20")
    assert report_lines(r) == [], r.stdout
    assert "Compare each with the spec" not in r.stdout


def test_grid_reports_a_closing_keyword_already_in_the_pr_body(run, gh):
    cut_for_issue(run, gh)
    (gh["dir"] / "body.txt").write_text("Fixes #7")
    (gh["dir"] / "issue-7-state").write_text("CLOSED")
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert report_lines(r) == [
        "closing keyword for #7 in the PR body -- not added by this race; "
        "merging closes #7 (already closed)."], r.stdout


def test_grid_reports_a_keyword_in_both_places_once(run, gh):
    cut_for_issue(run, gh)
    commit_message(run, gh, "resolves #9 by accident")
    (gh["dir"] / "body.txt").write_text("resolves #9 by accident")
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert report_lines(r) == [
        "closing keyword for #9 in the PR body and a commit message -- not added by "
        "this race; merging closes #9 (state unknown)."], r.stdout


def test_grid_does_not_report_what_the_sweep_closes(run, gh):
    write_ledger(run["plan_wt"], [1], [1], extra=SWEEP_LEDGER)
    (gh["dir"] / "issue-10").write_text("")
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Closes #10" in (gh["dir"] / "body.txt").read_text()
    assert report_lines(r) == [], r.stdout


def test_closes_200_reports_200_only(run, gh):
    cut_for_issue(run, gh)
    commit_message(run, gh, "Closes #200")
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    lines = report_lines(r)
    assert len(lines) == 1 and lines[0].startswith("closing keyword for #200 in"), r.stdout


def test_encloses_is_not_a_keyword(run, gh):
    cut_for_issue(run, gh)
    commit_message(run, gh, "this encloses #12 in a box")
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert report_lines(r) == [], r.stdout


def test_reports_come_in_ascending_order(run, gh):
    cut_for_issue(run, gh)
    commit_message(run, gh, "fixes #31 and closes #4")
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert [l.split()[3] for l in report_lines(r)] == ["#4", "#31"], r.stdout


@pytest.mark.parametrize("answer,state", [("OPEN", "open now"),
                                          ("CLOSED", "already closed"),
                                          (None, "state unknown")])
def test_the_report_names_the_issues_state(run, gh, answer, state):
    cut_for_issue(run, gh)
    commit_message(run, gh, "Closes #12")
    if answer:
        (gh["dir"] / "issue-12-state").write_text(answer)
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert report_lines(r) == [
        "closing keyword for #12 in a commit message -- not added by this race; "
        f"merging closes #12 ({state})."], r.stdout


def test_an_unreadable_pr_body_still_reports_the_commits(run, gh):
    cut_for_issue(run, gh)
    commit_message(run, gh, "Closes #12")
    (gh["dir"] / "pr_body_fails").write_text("")
    r = race(run["plan_wt"], "grid", PLAN, env=gh["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert calls(gh, "pr edit") == []
    assert [l.split(" -- ")[0] for l in report_lines(r)] == [
        "closing keyword for #12 in a commit message"], r.stdout
