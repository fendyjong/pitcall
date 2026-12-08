"""Mechanical validation of a plan.

Every rule here reads a declared field. None interprets prose — that is the
property that makes validation a gate rather than a second opinion.
"""

import json
import subprocess
from pathlib import Path

from conftest import run_script

# The loader's required keys, as test_project_config.py's `_config` writes them.
REQUIRED = {
    "out_lap": None,
    "validate": "true",
    "default_branch": "main",
    "required_check": "ci",
}


def _plan(tmp_path: Path, body: str, git: bool = True) -> Path:
    """The plan file, in a git checkout: `qualifying` reads that checkout's config."""
    if git and not (tmp_path / ".git").exists():
        subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    p = tmp_path / "plan.md"
    p.write_text(body)
    return p


def _config(tmp_path: Path, **extra) -> None:
    d = tmp_path / ".pitcall"
    d.mkdir(exist_ok=True)
    (d / "config.json").write_text(json.dumps({**REQUIRED, **extra}))


VALID = """\
# A Plan

## Laps

| Lap | Tasks | Rationale |
|---|---|---|
| 1 | 1, 2 | disjoint, no deps |
| 2 | 3 | depends on 1 |

### Task 1: First

**Files:**
- Create: `app/one.py`

**Interfaces:**
- Depends: none
- Model: cheapest
- Produces: `one()`

### Task 2: Second

**Files:**
- Create: `app/two.py`

**Interfaces:**
- Depends: none
- Model: cheapest
- Produces: `two()`

### Task 3: Third

**Files:**
- Modify: `app/one.py`

**Interfaces:**
- Depends: 1
- Model: cheapest
- Produces: nothing
"""


def test_a_compliant_plan_passes(tmp_path):
    r = run_script("qualifying", str(_plan(tmp_path, VALID)), cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    assert "3 tasks" in r.stdout
    assert "2 laps" in r.stdout


def test_overlapping_files_in_one_lap_fail(tmp_path):
    """The whole point: Tasks 1 and 2 would collide at the lap merge."""
    body = VALID.replace("- Create: `app/two.py`", "- Modify: `app/one.py`")
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 1
    assert "lap 1" in r.stderr
    assert "app/one.py" in r.stderr
    assert "Task 1" in r.stderr and "Task 2" in r.stderr


def test_dependency_inside_the_same_lap_fails(tmp_path):
    body = VALID.replace("| 1 | 1, 2 |", "| 1 | 1, 2, 3 |").replace("| 2 | 3 | depends on 1 |\n", "")
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 1
    assert "Task 3" in r.stderr
    assert "same lap" in r.stderr or "earlier lap" in r.stderr


def test_dependency_on_a_later_lap_fails(tmp_path):
    body = VALID.replace("- Depends: 1\n- Produces: nothing", "- Depends: 2\n- Produces: nothing")
    body = body.replace("| 1 | 1, 2 |", "| 1 | 1, 3 |").replace("| 2 | 3 |", "| 2 | 2 |")
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 1
    assert "earlier lap" in r.stderr


def test_task_in_no_lap_fails(tmp_path):
    body = VALID.replace("| 1 | 1, 2 |", "| 1 | 1 |")
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 1
    assert "Task 2 is in no lap" in r.stderr


def test_task_in_two_laps_fails(tmp_path):
    body = VALID.replace("| 2 | 3 | depends on 1 |", "| 2 | 1, 3 | depends on 1 |")
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 1
    assert "Task 1" in r.stderr
    assert "lap 1 and lap 2" in r.stderr


def test_lap_naming_a_nonexistent_task_fails(tmp_path):
    body = VALID.replace("| 2 | 3 | depends on 1 |", "| 2 | 3, 9 | depends on 1 |")
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 1
    assert "Task 9" in r.stderr


def test_depends_on_a_nonexistent_task_fails(tmp_path):
    body = VALID.replace("- Depends: 1\n", "- Depends: 9\n")
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 1
    assert "Task 9" in r.stderr


def test_missing_depends_line_fails(tmp_path):
    body = VALID.replace(
        "- Depends: none\n- Model: cheapest\n- Produces: `two()`",
        "- Model: cheapest\n- Produces: `two()`",
    )
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 1
    assert "Task 2" in r.stderr
    assert "Depends" in r.stderr


def test_dependency_cycle_fails(tmp_path):
    body = VALID.replace(
        "- Depends: none\n- Model: cheapest\n- Produces: `one()`",
        "- Depends: 3\n- Model: cheapest\n- Produces: `one()`",
    )
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 1
    assert "cycle" in r.stderr


def test_missing_model_line_fails(tmp_path):
    """Tier is assigned at planning time, so its absence must stop the plan.

    A lap is dispatched in one message, and the Agent tool's `model` is
    optional — omitting it silently inherits the session's own, usually most
    expensive, tier and leaves no trace anywhere. Undeclared is the failure
    this rule exists to make loud.
    """
    body = VALID.replace("- Depends: none\n- Model: cheapest\n- Produces: `two()`",
                         "- Depends: none\n- Produces: `two()`")
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 1
    assert "Task 2" in r.stderr
    assert "Model" in r.stderr


def test_unknown_model_tier_fails_and_names_the_valid_tiers(tmp_path):
    """A typo'd tier must not read as a deliberate choice.

    The message lists the vocabulary because the planner who typo'd it is the
    one reading the failure.
    """
    body = VALID.replace("- Model: cheapest\n- Produces: `two()`",
                         "- Model: gpt-9-turbo\n- Produces: `two()`")
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 1
    assert "gpt-9-turbo" in r.stderr
    assert "cheapest, standard, most-capable" in r.stderr


def test_model_tier_is_case_insensitive(tmp_path):
    """`Model: Standard` is the same choice as `standard`.

    Plans are hand-written prose; rejecting a capitalised tier would be a
    formatting gate wearing a correctness gate's clothes.
    """
    body = VALID.replace("- Model: cheapest\n- Produces: `two()`",
                         "- Model: Most-Capable\n- Produces: `two()`")
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 0, r.stderr


def test_task_declaring_no_files_fails(tmp_path):
    body = VALID.replace("**Files:**\n- Create: `app/two.py`\n\n", "**Files:**\n- (none)\n\n")
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 1
    assert "Task 2" in r.stderr
    assert "no files" in r.stderr


def _two_migrations(first: str, second: str) -> str:
    """VALID with Task 1 creating `first` and Task 3 (lap 2) creating `second`."""
    return VALID.replace("- Create: `app/one.py`", f"- Create: `{first}`").replace(
        "- Modify: `app/one.py`", f"- Create: `{second}`"
    )


HOMES = ["db/migrations", "services/billing/db/migrations"]


def test_duplicate_migration_number_in_one_home_fails(tmp_path):
    """Different paths, same number, different laps — rule 4 cannot see this."""
    body = _two_migrations("db/migrations/0042_a.sql", "db/migrations/0042_b.sql")
    plan = _plan(tmp_path, body)
    _config(tmp_path, migration_homes=HOMES)
    r = run_script("qualifying", str(plan), cwd=tmp_path)
    assert r.returncode == 1
    assert "0042" in r.stderr
    assert "db/migrations" in r.stderr


def test_same_migration_number_in_different_homes_passes(tmp_path):
    """Separate migration homes are separate databases. 0042 in each is correct."""
    body = _two_migrations(
        "db/migrations/0042_a.sql", "services/billing/db/migrations/0042_b.sql"
    )
    plan = _plan(tmp_path, body)
    _config(tmp_path, migration_homes=HOMES)
    r = run_script("qualifying", str(plan), cwd=tmp_path)
    assert r.returncode == 0, r.stderr


DUP = _two_migrations("db/migrations/0042_a.sql", "db/migrations/0042_b.sql")


def test_no_config_file_means_no_migration_check(tmp_path):
    r = run_script("qualifying", str(_plan(tmp_path, DUP)), cwd=tmp_path)
    assert r.returncode == 0, r.stderr


def test_migration_homes_absent_means_no_migration_check(tmp_path):
    plan = _plan(tmp_path, DUP)
    _config(tmp_path)
    r = run_script("qualifying", str(plan), cwd=tmp_path)
    assert r.returncode == 0, r.stderr


def test_migration_homes_empty_means_no_migration_check(tmp_path):
    plan = _plan(tmp_path, DUP)
    _config(tmp_path, migration_homes=[])
    r = run_script("qualifying", str(plan), cwd=tmp_path)
    assert r.returncode == 0, r.stderr


def test_a_home_with_a_trailing_slash_is_the_same_home(tmp_path):
    plan = _plan(tmp_path, DUP)
    _config(tmp_path, migration_homes=["db/migrations/"])
    r = run_script("qualifying", str(plan), cwd=tmp_path)
    assert r.returncode == 1
    assert "0042" in r.stderr


DATED = _two_migrations(
    "db/migrations/2026_12_02_000047_a.php", "db/migrations/2026_12_02_000010_b.php"
)
DATED_PATTERN = r"\d{4}_\d{2}_\d{2}_\d{6}"


def test_without_a_pattern_a_date_prefix_reads_as_the_leading_digits(tmp_path):
    """The reported case: unset, the number is `2026`, and the message names the key."""
    plan = _plan(tmp_path, DATED)
    _config(tmp_path, migration_homes=["db/migrations"])
    r = run_script("qualifying", str(plan), cwd=tmp_path)
    assert r.returncode == 1
    assert "2026" in r.stderr
    assert "migration_number_pattern" in r.stderr


def test_a_pattern_reads_the_whole_prefix_as_the_number(tmp_path):
    plan = _plan(tmp_path, DATED)
    _config(tmp_path, migration_homes=["db/migrations"], migration_number_pattern=DATED_PATTERN)
    r = run_script("qualifying", str(plan), cwd=tmp_path)
    assert r.returncode == 0, r.stderr


def test_a_pattern_still_catches_a_shared_whole_prefix(tmp_path):
    body = _two_migrations(
        "db/migrations/2026_12_02_000047_a.php", "db/migrations/2026_12_02_000047_b.php"
    )
    plan = _plan(tmp_path, body)
    _config(tmp_path, migration_homes=["db/migrations"], migration_number_pattern=DATED_PATTERN)
    r = run_script("qualifying", str(plan), cwd=tmp_path)
    assert r.returncode == 1
    assert "2026_12_02_000047" in r.stderr


def test_a_file_the_pattern_does_not_match_is_skipped(tmp_path):
    body = _two_migrations("db/migrations/README.md", "db/migrations/README.md")
    plan = _plan(tmp_path, body)
    _config(tmp_path, migration_homes=["db/migrations"])
    r = run_script("qualifying", str(plan), cwd=tmp_path)
    assert r.returncode == 0, r.stderr


def _bad_pattern(tmp_path, pattern):
    plan = _plan(tmp_path, DUP)
    _config(tmp_path, migration_homes=["db/migrations"], migration_number_pattern=pattern)
    return run_script("qualifying", str(plan), cwd=tmp_path)


def test_a_pattern_that_does_not_compile_exits_2(tmp_path):
    r = _bad_pattern(tmp_path, "(")
    assert r.returncode == 2
    assert "migration_number_pattern" in r.stderr


def test_an_empty_pattern_exits_2(tmp_path):
    r = _bad_pattern(tmp_path, "")
    assert r.returncode == 2
    assert "migration_number_pattern" in r.stderr


def test_a_non_string_pattern_exits_2(tmp_path):
    r = _bad_pattern(tmp_path, 7)
    assert r.returncode == 2
    assert "migration_number_pattern" in r.stderr


def test_migration_homes_as_a_string_exits_2(tmp_path):
    plan = _plan(tmp_path, DUP)
    _config(tmp_path, migration_homes="db/migrations")
    r = run_script("qualifying", str(plan), cwd=tmp_path)
    assert r.returncode == 2
    assert "migration_homes" in r.stderr


def test_migration_homes_holding_a_non_string_exits_2(tmp_path):
    plan = _plan(tmp_path, DUP)
    _config(tmp_path, migration_homes=[1])
    r = run_script("qualifying", str(plan), cwd=tmp_path)
    assert r.returncode == 2
    assert "migration_homes" in r.stderr


def test_a_file_in_a_subfolder_of_a_home_is_not_checked(tmp_path):
    body = _two_migrations("db/migrations/old/0042_a.sql", "db/migrations/old/0042_b.sql")
    plan = _plan(tmp_path, body)
    _config(tmp_path, migration_homes=["db/migrations"])
    r = run_script("qualifying", str(plan), cwd=tmp_path)
    assert r.returncode == 0, r.stderr


def test_a_config_that_is_not_json_exits_2(tmp_path):
    plan = _plan(tmp_path, DUP)
    (tmp_path / ".pitcall").mkdir()
    (tmp_path / ".pitcall" / "config.json").write_text("{not json")
    r = run_script("qualifying", str(plan), cwd=tmp_path)
    assert r.returncode == 2


def test_outside_a_git_checkout_exits_2(tmp_path):
    r = run_script("qualifying", str(_plan(tmp_path, VALID, git=False)), cwd=tmp_path)
    assert r.returncode == 2


def test_submodule_bump_collision_is_caught_by_path_disjointness(tmp_path):
    """`Bump:` is a path, so it needs no rule of its own."""
    body = VALID.replace("- Create: `app/one.py`", "- Bump: `libs/shared`").replace(
        "- Create: `app/two.py`", "- Bump: `libs/shared`"
    )
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 1
    assert "libs/shared" in r.stderr


def test_delete_counts_as_ownership(tmp_path):
    """A task deleting a file another task modifies is a collision."""
    body = VALID.replace("- Create: `app/two.py`", "- Delete: `app/one.py`")
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 1
    assert "app/one.py" in r.stderr


def test_trailing_slash_alias_is_caught_as_a_collision(tmp_path):
    """`libs/shared` and `libs/shared/` name the same tree.

    Raw string comparison lets both spellings validate as disjoint and then
    collide for real at the lap merge.
    """
    body = VALID.replace("- Create: `app/one.py`", "- Bump: `libs/shared`").replace(
        "- Create: `app/two.py`", "- Bump: `libs/shared/`"
    )
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 1
    assert "lap 1" in r.stderr
    assert "libs/shared" in r.stderr
    assert "Task 1" in r.stderr and "Task 2" in r.stderr


def test_leading_dot_slash_alias_is_caught_as_a_collision(tmp_path):
    """`./services/billing/app/checkout.py` and `services/billing/app/checkout.py` name the same file."""
    body = VALID.replace(
        "- Create: `app/one.py`", "- Modify: `services/billing/app/checkout.py`"
    ).replace("- Create: `app/two.py`", "- Modify: `./services/billing/app/checkout.py`")
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 1
    assert "lap 1" in r.stderr
    assert "services/billing/app/checkout.py" in r.stderr


def test_unbackticked_path_shaped_token_produces_a_warning(tmp_path):
    """A path mentioned without backticks is invisible to disjointness checking.

    The plan still validates -- a warning is not a failure -- but the gap must
    be surfaced rather than silently dropped: a validator that says "valid"
    while a real shared path sits unchecked in plain text makes the tool look
    broken. Task 2 keeps its own backticked file so Rule 6 does not also fire
    and mask the point of this test.
    """
    body = VALID.replace(
        "- Create: `app/two.py`",
        "- Create: `app/two.py`\n- Modify: app/one.py",
    )
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    assert "warning" in r.stderr
    assert "Task 2" in r.stderr
    assert "app/one.py" in r.stderr


def test_bare_filename_with_no_extension_produces_a_warning(tmp_path):
    """`Makefile` has neither `/` nor an extension, so looks_like_path() drops it.

    Restricted to the token immediately after the bullet's label: this must
    not fire on a symbol name quoted later in the line, which real plans do
    constantly (e.g. `` - Modify: `services/x.py` (`SomeClass`) ``).
    """
    body = VALID.replace("- Create: `app/two.py`", "- Create: `Makefile`")
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 1  # Task 2 now declares no checkable files (Rule 6)
    assert "warning" in r.stderr
    assert "Task 2" in r.stderr
    assert "Makefile" in r.stderr


def test_plan_without_a_laps_table_fails(tmp_path):
    body = VALID.split("### Task 1")[1]
    r = run_script("qualifying", str(_plan(tmp_path, "### Task 1" + body)), cwd=tmp_path)
    assert r.returncode == 1
    assert "no ## Laps table" in r.stderr


def test_every_breach_is_reported_not_just_the_first(tmp_path):
    """A planner fixing one error at a time round-trips for every mistake."""
    body = VALID.replace("- Create: `app/two.py`", "- Modify: `app/one.py`").replace(
        "- Depends: 1\n", "- Depends: 9\n"
    )
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 1
    assert "app/one.py" in r.stderr
    assert "Task 9" in r.stderr


def test_summary_mode_still_works(tmp_path):
    """qualifying is a separate command; the plan-tasks summary is unchanged."""
    r = run_script("plan-tasks", str(_plan(tmp_path, VALID)), cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    assert "## Task 1: First" in r.stdout
    assert "# File overlaps" in r.stdout


def test_validate_on_a_missing_file_exits_2(tmp_path):
    r = run_script("qualifying", str(tmp_path / "nope.md"), cwd=tmp_path)
    assert r.returncode == 2


def test_a_nested_fence_inside_the_laps_section_is_not_parsed(tmp_path):
    """The lap table must be read with the same fence tracking as tasks are.

    A naive toggle desynchronises on a fenced example containing a fence and
    then reads illustrative table rows as real lap membership — inventing a
    lap entry for a task that does not exist and rejecting a valid plan.
    """
    body = VALID.replace(
        "| 2 | 3 | depends on 1 |",
        "| 2 | 3 | depends on 1 |\n\nAn illustrative example:\n\n"
        "````markdown\n```\n| 2 | 9 |\n```\n````\n",
    )
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 0, r.stderr


def test_a_lap_row_with_no_tasks_fails(tmp_path):
    body = VALID.replace("| 2 | 3 | depends on 1 |", "| 2 | 3 | depends on 1 |\n| 3 |  | vestigial |")
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 1
    assert "lap 3 declares no tasks" in r.stderr


def test_a_duplicate_lap_row_fails(tmp_path):
    """Two rows labelled the same lap silently merge, which hides a typo."""
    body = VALID.replace("| 2 | 3 | depends on 1 |", "| 1 | 3 | typo, meant lap 2 |")
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 1
    assert "more than one row" in r.stderr


# --- Rule 8: the sweep is one pass, after every spec lap ----------------------

SWEEP = """
## Sweep

### Task 4: Sweep item

**Files:**
- Modify: `app/two.py`

**Interfaces:**
- Depends: none
- Model: cheapest
- Produces: nothing
"""


def _with_sweep(row_for_task_4: str) -> str:
    """VALID plus one sweep task, placed by the given lap-table row edit."""
    return VALID.replace("| 2 | 3 | depends on 1 |", row_for_task_4) + SWEEP


def test_a_sweep_task_after_every_spec_lap_passes(tmp_path):
    body = _with_sweep("| 2 | 3 | depends on 1 |\n| 3 | 4 | sweep |")
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 0, r.stderr


def test_a_sweep_task_in_a_spec_lap_fails(tmp_path):
    """Lap 2 is already dispatched and integrated by the time the sweep is planned."""
    body = _with_sweep("| 2 | 3, 4 | depends on 1 |")
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 1
    assert "Rule 8" in r.stderr
    assert "Task 4" in r.stderr


def test_a_second_sweep_section_fails(tmp_path):
    body = _with_sweep("| 2 | 3 | depends on 1 |\n| 3 | 4 | sweep |") + "\n## Sweep\n"
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 1
    assert "one sweep pass" in r.stderr


def test_a_sweep_heading_inside_a_fence_is_not_a_sweep(tmp_path):
    """The negative control: a plan quoting the heading in an example has no sweep."""
    body = VALID + "\n```markdown\n## Sweep\n## Sweep\n```\n"
    r = run_script("qualifying", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 0, r.stderr


def test_the_sweep_heading_ends_the_previous_tasks_metadata(tmp_path):
    """Lines under `## Sweep`, before the first sweep task, are nobody's.

    Without the heading closing Task 3's region, the stray Files block below
    would be read as Task 3's and `app/stray.py` would join its declared set.
    """
    body = VALID + "\n## Sweep\n\n**Files:**\n- Create: `app/stray.py`\n"
    r = run_script("plan-tasks", str(_plan(tmp_path, body)), cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    assert "app/stray.py" not in r.stdout


def test_a_plan_whose_only_table_has_the_old_heading_is_refused(tmp_path):
    old = "Wa" + "ve"
    plan = VALID.replace("## Laps", "## " + old + "s").replace("| Lap |", "| " + old + " |")
    r = run_script("qualifying", str(_plan(tmp_path, plan)), cwd=tmp_path)
    assert r.returncode == 1
    assert "no ## Laps table" in r.stderr
    assert "deprecated" not in r.stderr


def test_a_plan_with_two_lap_tables_is_refused(tmp_path):
    twice = VALID + "\n## Laps\n\n| Lap | Tasks | Rationale |\n|---|---|---|\n| 1 | 1, 2, 3 | all |\n"
    r = run_script("qualifying", str(_plan(tmp_path, twice)), cwd=tmp_path)
    assert r.returncode == 1
    assert "2 lap tables" in r.stderr


def test_plan_tasks_takes_no_flag(tmp_path):
    r = run_script("plan-tasks", "--" + "validate", str(_plan(tmp_path, VALID)), cwd=tmp_path)
    assert (r.returncode, r.stderr) == (2, "usage: plan-tasks PLAN_FILE\n")


def test_a_laps_table_prints_no_notice(tmp_path):
    r = run_script("qualifying", str(_plan(tmp_path, VALID)), cwd=tmp_path)
    assert (r.returncode, r.stderr) == (0, "")


def test_qualifying_without_a_plan_prints_its_usage(tmp_path):
    r = run_script("qualifying", cwd=tmp_path)
    assert (r.returncode, r.stderr) == (2, "usage: qualifying PLAN_FILE\n")
