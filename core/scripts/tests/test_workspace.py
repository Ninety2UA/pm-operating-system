"""Tests for the import-light workspace loader (core/scripts/workspace.py).

These never import the `mcp` package: the loader and the nine result builders
live outside `core/mcp/server.py` precisely so the documented test command
(`uv run --with pytest --with pyyaml pytest`) can reach them (KTD4).
"""
import os
import shutil
from datetime import datetime, timedelta
from pathlib import Path

import pytest

import workspace as ws


VALID_TASK = "---\ntitle: Valid\nstatus: n\npriority: P1\ncategory: technical\n---\nBody text\n"
VALID_PROJECT = "---\ntitle: Valid\nproject_status: idea\npriority: P1\ncategory: technical\n---\nScope\n"


def _mkws(tmp_path):
    (tmp_path / "tasks").mkdir()
    (tmp_path / "projects").mkdir()
    return ws.Workspace.from_base(tmp_path)


def _task(w, name, text, days_old=None, base=None):
    p = w.tasks / name
    if isinstance(text, bytes):
        p.write_bytes(text)
    else:
        p.write_text(text, encoding="utf-8")
    if days_old is not None:
        # `base` is the clock the test then prunes against; a test with a fixed
        # `now` must age its files from that same clock, not the real one.
        stamp = ((base or datetime.now()) - timedelta(days=days_old)).timestamp()
        os.utime(p, (stamp, stamp))
    return p


def _project(w, name, text=None):
    d = w.projects / name
    d.mkdir(parents=True)
    if text is not None:
        (d / "idea.md").write_text(text, encoding="utf-8")
    return d


def _snapshot(root):
    """Every path under root with its bytes and mtime — a byte-identical proof."""
    out = {}
    for p in sorted(Path(root).rglob("*")):
        rel = p.relative_to(root).as_posix()
        out[rel] = ("dir", None) if p.is_dir() else ("file", p.read_bytes(), p.stat().st_mtime_ns)
    return out


# ─── parse_frontmatter: the reason table ────────────────────────────

def test_parse_frontmatter_classifies_each_input_shape():
    assert ws.parse_frontmatter(VALID_TASK).reason == "ok"
    assert ws.parse_frontmatter(VALID_TASK).meta["title"] == "Valid"
    assert ws.parse_frontmatter(VALID_TASK).body == "Body text\n"
    assert ws.parse_frontmatter("# just prose\n").reason == "no-frontmatter"
    assert ws.parse_frontmatter("---\ntitle: x\nbody with no closing fence\n").reason == "unterminated"
    assert ws.parse_frontmatter("---\n- a\n- b\n---\nbody\n").reason == "unparseable"
    assert ws.parse_frontmatter("---\ntitle: [unclosed\n---\nbody\n").reason == "unparseable"


def test_parse_frontmatter_keeps_empty_mapping_as_a_row():
    parsed = ws.parse_frontmatter("---\n---\nbody\n")
    assert parsed.reason == "ok"
    assert parsed.meta == {}


def test_parse_frontmatter_fence_is_a_whole_line_not_a_substring():
    # A `---` inside a YAML scalar and a `---` line in the body must not cut.
    parsed = ws.parse_frontmatter('---\ntitle: "a --- b"\n---\n# T\n\n---\n\nmore\n')
    assert parsed.reason == "ok"
    assert parsed.meta["title"] == "a --- b"
    assert parsed.body == "# T\n\n---\n\nmore\n"


def test_parse_frontmatter_tolerates_a_byte_order_mark():
    parsed = ws.parse_frontmatter("﻿" + VALID_TASK)
    assert parsed.reason == "ok"
    assert parsed.meta["title"] == "Valid"


# ─── load_tasks / load_projects ─────────────────────────────────────

def test_load_tasks_returns_rows_plus_a_reason_for_every_unreadable_file(tmp_path):
    w = _mkws(tmp_path)
    _task(w, "valid.md", VALID_TASK)
    _task(w, "list-fm.md", "---\n- a\n- b\n---\nbody\n")
    _task(w, "unterminated.md", "---\ntitle: x\nstill going\n")
    _task(w, "no-fence.md", "# prose only\n")
    _task(w, "bad-bytes.md", b"---\ntitle: caf\xe9\n---\nbody\n")
    _task(w, "empty-fm.md", "---\n---\nbody\n")
    _task(w, "bom.md", "﻿" + VALID_TASK)
    _task(w, "body-fence.md", "---\ntitle: T\n---\nintro\n---\ntail\n")
    _task(w, "README.md", "# readme\n")
    (w.tasks / ".gitkeep").write_text("", encoding="utf-8")

    rows, unreadable = ws.load_tasks(w)

    assert sorted(r["filename"] for r in rows) == ["body-fence.md", "bom.md", "empty-fm.md", "valid.md"]
    assert sorted((u["path"], u["reason"]) for u in unreadable) == [
        ("tasks/bad-bytes.md", "io-error"),
        ("tasks/list-fm.md", "unparseable"),
        ("tasks/no-fence.md", "no-frontmatter"),
        ("tasks/unterminated.md", "unterminated"),
    ]
    empty = next(r for r in rows if r["filename"] == "empty-fm.md")
    assert set(empty) == {"filename", "body_content", "body_truncated"}
    body_fence = next(r for r in rows if r["filename"] == "body-fence.md")
    assert body_fence["body_content"] == "intro\n---\ntail\n"


def test_load_tasks_reason_never_carries_file_content(tmp_path):
    w = _mkws(tmp_path)
    _task(w, "leaky.md", "---\ntitle: [SECRET-TOKEN-VALUE\n---\nbody\n")
    rows, unreadable = ws.load_tasks(w)
    assert rows == []
    assert unreadable == [{"path": "tasks/leaky.md", "reason": "unparseable"}]
    assert "SECRET-TOKEN-VALUE" not in repr(unreadable)


def test_load_projects_reports_a_folder_without_idea_md_as_missing(tmp_path):
    w = _mkws(tmp_path)
    _project(w, "good", VALID_PROJECT)
    _project(w, "broken", "---\n- a\n---\nbody\n")
    _project(w, "empty-folder")
    _project(w, ".hidden", VALID_PROJECT)
    (w.projects / "README.md").write_text("# projects\n", encoding="utf-8")

    rows, unreadable = ws.load_projects(w)

    assert [r["folder_name"] for r in rows] == ["good"]
    assert sorted((u["path"], u["reason"]) for u in unreadable) == [
        ("projects/broken/idea.md", "unparseable"),
        ("projects/empty-folder/idea.md", "missing"),
    ]


def test_body_truncation_flag_marks_only_bodies_over_the_limit(tmp_path):
    w = _mkws(tmp_path)
    for n in (499, 500, 501):
        _task(w, f"b{n}.md", "---\ntitle: T\n---\n" + ("x" * n))
    rows = {r["filename"]: r for r in ws.load_tasks(w)[0]}
    assert rows["b499.md"]["body_truncated"] is False
    assert rows["b500.md"]["body_truncated"] is False
    assert rows["b501.md"]["body_truncated"] is True
    assert all(len(r["body_content"]) <= 500 for r in rows.values())


# ─── consent and argument gates ─────────────────────────────────────

@pytest.mark.parametrize("value", ["true", "True", 1, 0, None, [], {}, "yes"])
def test_consent_given_is_false_for_everything_but_the_json_boolean(value):
    assert ws.consent_given(value) is False


def test_consent_given_is_true_only_for_boolean_true():
    assert ws.consent_given(True) is True
    assert ws.consent_given(False) is False


@pytest.mark.parametrize("value", ["30", -1, None, 3.5, True])
def test_validate_days_refuses_a_non_integer_with_a_preview_shaped_error(value):
    days, error = ws.validate_days(value)
    assert days is None
    assert error["dry_run"] is True
    assert error["would_archive"] == []
    assert error["error"] == "invalid-days"


def test_validate_days_accepts_a_non_negative_integer():
    assert ws.validate_days(30) == (30, None)
    assert ws.validate_days(0) == (0, None)


# ─── prune: plan ────────────────────────────────────────────────────

def test_plan_prune_lists_only_done_tasks_older_than_the_cutoff(tmp_path):
    w = _mkws(tmp_path)
    _task(w, "done-old.md", "---\ntitle: Old\nstatus: d\ncreated_date: 2026-01-02\n---\nb\n", days_old=60)
    _task(w, "done-new.md", "---\ntitle: New\nstatus: d\n---\nb\n", days_old=1)
    _task(w, "open-old.md", "---\ntitle: Open\nstatus: n\n---\nb\n", days_old=60)
    _task(w, "broken-done.md", "---\n- status: d\n---\nb\n", days_old=60)

    now = datetime.now()
    plan = ws.plan_prune(w, 30, now)

    assert [r["filename"] for r in plan["would_archive"]] == ["done-old.md"]
    row = plan["would_archive"][0]
    assert row["mtime_date"] == (now - timedelta(days=60)).date().isoformat()
    assert row["destination"] == "tasks/archive/done-old.md"
    assert row["created_date"] == "2026-01-02"
    assert row["status"] == "d"
    assert plan["basis"] == "mtime"
    assert plan["unreadable"] == [{"path": "tasks/broken-done.md", "reason": "unparseable"}]


def test_plan_prune_suffixes_a_destination_that_already_exists(tmp_path):
    w = _mkws(tmp_path)
    _task(w, "done-old.md", "---\ntitle: Old\nstatus: d\n---\nb\n", days_old=60, base=datetime(2026, 9, 12, 10, 0, 0))
    w.archive.mkdir(parents=True)
    (w.archive / "done-old.md").write_text("older copy\n", encoding="utf-8")

    now = datetime(2026, 9, 12, 10, 0, 0)
    plan = ws.plan_prune(w, 30, now)
    assert plan["would_archive"][0]["destination"] == "tasks/archive/done-old_2026-09-12.md"


# ─── prune: apply ───────────────────────────────────────────────────

def test_apply_prune_moves_exactly_the_planned_files(tmp_path):
    w = _mkws(tmp_path)
    _task(w, "done-old.md", "---\ntitle: Old\nstatus: d\n---\nb\n", days_old=60)
    _task(w, "open-old.md", "---\ntitle: Open\nstatus: n\n---\nb\n", days_old=60)

    now = datetime.now()
    result = ws.apply_prune(w, ws.plan_prune(w, 30, now), now)

    assert result["archived_files"] == ["done-old.md"]
    assert result["skipped"] == []
    assert not (w.tasks / "done-old.md").exists()
    assert (w.archive / "done-old.md").exists()
    assert (w.tasks / "open-old.md").exists()


def test_apply_prune_reports_a_file_that_vanished_between_plan_and_apply(tmp_path):
    w = _mkws(tmp_path)
    _task(w, "done-old.md", "---\ntitle: Old\nstatus: d\n---\nb\n", days_old=60)
    now = datetime.now()
    plan = ws.plan_prune(w, 30, now)
    (w.tasks / "done-old.md").unlink()

    result = ws.apply_prune(w, plan, now)
    assert result["archived_files"] == []
    assert result["skipped"] == [{"path": "tasks/done-old.md", "reason": "vanished"}]


def test_apply_prune_uses_the_dated_name_when_the_plain_destination_exists(tmp_path):
    w = _mkws(tmp_path)
    _task(w, "done-old.md", "---\ntitle: Old\nstatus: d\n---\nnew\n", days_old=60, base=datetime(2026, 9, 12, 10, 0, 0))
    w.archive.mkdir(parents=True)
    (w.archive / "done-old.md").write_text("older copy\n", encoding="utf-8")

    now = datetime(2026, 9, 12, 10, 0, 0)
    result = ws.apply_prune(w, ws.plan_prune(w, 30, now), now)

    assert result["archived_files"] == ["done-old.md"]
    assert (w.archive / "done-old.md").read_text(encoding="utf-8") == "older copy\n"
    assert (w.archive / "done-old_2026-09-12.md").read_text(encoding="utf-8").endswith("new\n")


def test_apply_prune_never_overwrites_when_both_destinations_exist(tmp_path):
    w = _mkws(tmp_path)
    _task(w, "done-old.md", "---\ntitle: Old\nstatus: d\n---\nnew\n", days_old=60, base=datetime(2026, 9, 12, 10, 0, 0))
    w.archive.mkdir(parents=True)
    (w.archive / "done-old.md").write_text("older copy\n", encoding="utf-8")
    (w.archive / "done-old_2026-09-12.md").write_text("dated copy\n", encoding="utf-8")

    now = datetime(2026, 9, 12, 10, 0, 0)
    before = _snapshot(tmp_path)
    result = ws.apply_prune(w, ws.plan_prune(w, 30, now), now)

    assert result["archived_files"] == []
    assert result["skipped"] == [{"path": "tasks/done-old.md", "reason": "collision"}]
    assert _snapshot(tmp_path) == before


# ─── prune builder: the consent gate ────────────────────────────────

def test_prune_builder_previews_and_leaves_the_tree_byte_identical(tmp_path):
    w = _mkws(tmp_path)
    _task(w, "done-old.md", "---\ntitle: Old\nstatus: d\n---\nb\n", days_old=60)
    before = _snapshot(tmp_path)

    result = ws.tool_prune_completed_tasks(w, {"days": 30})

    assert result["dry_run"] is True
    assert [r["filename"] for r in result["would_archive"]] == ["done-old.md"]
    assert result["basis"] == "mtime"
    assert result["cutoff"]
    assert result["confirm_received"] is None
    assert "archived_count" not in result
    assert not w.archive.exists()
    assert _snapshot(tmp_path) == before


@pytest.mark.parametrize("confirm", ["true", 1, None, False])
def test_prune_builder_previews_for_any_confirm_that_is_not_boolean_true(tmp_path, confirm):
    w = _mkws(tmp_path)
    _task(w, "done-old.md", "---\ntitle: Old\nstatus: d\n---\nb\n", days_old=60)
    args = {"days": 30} if confirm is None else {"days": 30, "confirm": confirm}

    result = ws.tool_prune_completed_tasks(w, args)

    assert result["dry_run"] is True
    assert result["confirm_received"] == (confirm if confirm is not None else None)
    assert (w.tasks / "done-old.md").exists()
    assert not w.archive.exists()


def test_prune_builder_moves_only_on_the_json_boolean_true(tmp_path):
    w = _mkws(tmp_path)
    _task(w, "done-old.md", "---\ntitle: Old\nstatus: d\n---\nb\n", days_old=60)

    result = ws.tool_prune_completed_tasks(w, {"days": 30, "confirm": True})

    assert result["dry_run"] is False
    assert result["archived_files"] == ["done-old.md"]
    assert result["confirm_received"] is True
    assert (w.archive / "done-old.md").exists()


def test_prune_builder_refuses_a_bad_days_value_without_touching_the_tree(tmp_path):
    w = _mkws(tmp_path)
    _task(w, "done-old.md", "---\ntitle: Old\nstatus: d\n---\nb\n", days_old=60)
    before = _snapshot(tmp_path)

    result = ws.tool_prune_completed_tasks(w, {"days": "30", "confirm": True})

    assert result["error"] == "invalid-days"
    assert result["dry_run"] is True
    assert _snapshot(tmp_path) == before


# ─── result-shape invariants across the nine builders ───────────────

READS_TASKS = ["list_tasks", "get_task_summary", "check_priority_limits",
               "prune_completed_tasks", "get_system_status", "process_backlog_with_dedup"]
READS_PROJECTS = ["list_projects", "get_pipeline_status", "get_project_summary",
                  "get_system_status", "process_backlog_with_dedup"]
BUILDER_ARGS = {"process_backlog_with_dedup": {"items": ["a brand new unrelated thing"]}}


def _parity_ws(tmp_path):
    w = _mkws(tmp_path)
    _task(w, "valid.md", VALID_TASK)
    _task(w, "broken.md", "---\n- a\n- b\n---\nbody\n")
    _project(w, "good", VALID_PROJECT)
    _project(w, "broken", "---\n- a\n- b\n---\nbody\n")
    return w


@pytest.mark.parametrize("tool", sorted(set(READS_TASKS) | set(READS_PROJECTS)))
def test_every_builder_reports_what_it_could_not_read(tmp_path, tool):
    w = _parity_ws(tmp_path)
    result = getattr(ws, f"tool_{tool}")(w, BUILDER_ARGS.get(tool, {}))

    expected = []
    if tool in READS_TASKS:
        expected.append({"path": "tasks/broken.md", "reason": "unparseable"})
    if tool in READS_PROJECTS:
        expected.append({"path": "projects/broken/idea.md", "reason": "unparseable"})
    assert sorted(result["unreadable"], key=lambda u: u["path"]) == sorted(expected, key=lambda u: u["path"])


def test_the_two_summary_tools_carry_the_same_unreadable_list_as_the_list_tools(tmp_path):
    w = _parity_ws(tmp_path)
    assert ws.tool_get_task_summary(w, {})["unreadable"] == ws.tool_list_tasks(w, {})["unreadable"]
    assert ws.tool_get_project_summary(w, {})["unreadable"] == ws.tool_list_projects(w, {})["unreadable"]


def test_unreadable_ignores_the_tools_filters_and_is_excluded_from_count(tmp_path):
    w = _parity_ws(tmp_path)
    result = ws.tool_list_tasks(w, {"priority": "P3"})
    assert result["count"] == 0
    assert result["tasks"] == []
    assert result["unreadable"] == [{"path": "tasks/broken.md", "reason": "unparseable"}]


def test_the_two_list_results_state_the_body_limit(tmp_path):
    w = _parity_ws(tmp_path)
    assert ws.tool_list_tasks(w, {})["body_limit"] == 500
    assert ws.tool_list_projects(w, {})["body_limit"] == 500
    assert ws.tool_list_tasks(w, {})["tasks"][0]["body_truncated"] is False


def test_valid_rows_survive_beside_the_broken_ones(tmp_path):
    w = _parity_ws(tmp_path)
    assert [t["filename"] for t in ws.tool_list_tasks(w, {})["tasks"]] == ["valid.md"]
    assert [p["folder_name"] for p in ws.tool_list_projects(w, {})["projects"]] == ["good"]
    assert ws.tool_get_pipeline_status(w, {})["pipeline"]["idea"] == 1


# ─── the frontmatter updater refuses corrupt files ──────────────────

def test_update_frontmatter_refuses_a_file_whose_frontmatter_did_not_parse(tmp_path):
    w = _mkws(tmp_path)
    path = _task(w, "broken.md", "---\n- a\n- b\n---\nbody\n")
    before = path.read_bytes()

    assert ws.update_frontmatter(path, {"status": "d"}) is False
    assert path.read_bytes() == before


def test_update_frontmatter_writes_when_the_frontmatter_parsed(tmp_path):
    w = _mkws(tmp_path)
    path = _task(w, "valid.md", VALID_TASK)

    assert ws.update_frontmatter(path, {"status": "d"}) is True
    assert ws.parse_frontmatter(path.read_text(encoding="utf-8")).meta["status"] == "d"


def test_reason_tokens_come_from_the_closed_sets(tmp_path):
    """The reason vocabulary is a contract consumers switch on (KTD5, KTD6):
    every `unreadable` reason the loader emits and every `skipped` reason the
    prune apply emits must be a member of the exported closed set."""
    w = _mkws(tmp_path)
    _task(w, "bad.md", "---\n- a list, not a mapping\n---\nb\n")
    _task(w, "done-old.md", "---\ntitle: Old\nstatus: d\n---\nb\n", days_old=60)
    _, unreadable = ws.load_tasks(w)
    assert unreadable and {e["reason"] for e in unreadable} <= ws.UNREADABLE_REASONS
    now = datetime.now()
    plan = ws.plan_prune(w, 30, now)
    (w.tasks / "done-old.md").unlink()
    result = ws.apply_prune(w, plan, now)
    assert result["skipped"] and {e["reason"] for e in result["skipped"]} <= ws.SKIP_REASONS


def test_update_frontmatter_leaves_the_old_file_whole_when_the_write_fails(tmp_path, monkeypatch):
    f = tmp_path / "task.md"
    f.write_text("---\ntitle: T\nstatus: n\n---\nbody\n", encoding="utf-8")
    def boom(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(ws.os, "replace", boom)
    assert ws.update_frontmatter(f, {"status": "d"}) is False
    assert f.read_text(encoding="utf-8") == "---\ntitle: T\nstatus: n\n---\nbody\n"
    assert [p.name for p in tmp_path.iterdir()] == ["task.md"]


def test_update_frontmatter_writes_the_update(tmp_path):
    f = tmp_path / "task.md"
    f.write_text("---\ntitle: T\nstatus: n\n---\nbody\n", encoding="utf-8")
    assert ws.update_frontmatter(f, {"status": "d"}) is True
    assert "status: d" in f.read_text(encoding="utf-8")
    assert [p.name for p in tmp_path.iterdir()] == ["task.md"]


def test_update_frontmatter_keeps_a_symlinked_task_a_link(tmp_path):
    real = tmp_path / "elsewhere.md"
    real.write_text("---\ntitle: T\nstatus: n\n---\nbody\n", encoding="utf-8")
    link = tmp_path / "task.md"
    link.symlink_to(real)
    assert ws.update_frontmatter(link, {"status": "d"}) is True
    assert link.is_symlink()
    assert "status: d" in real.read_text(encoding="utf-8")


def test_update_frontmatter_twice_in_one_process_leaves_no_temp(tmp_path):
    f = tmp_path / "task.md"
    f.write_text("---\ntitle: T\nstatus: n\n---\nbody\n", encoding="utf-8")
    assert ws.update_frontmatter(f, {"status": "s"}) is True
    assert ws.update_frontmatter(f, {"status": "d"}) is True
    assert [p.name for p in tmp_path.iterdir()] == ["task.md"]


# ─── a zero that cannot be mistaken for a clean answer (gsd-core) ───

COUNTS_TASK_FIELDS = ["list_tasks", "get_task_summary", "check_priority_limits", "get_system_status"]
COUNTS_PROJECT_FIELDS = ["list_projects", "get_pipeline_status", "get_project_summary",
                         "get_system_status"]


def _unusable_ws(tmp_path):
    w = _mkws(tmp_path)
    _task(w, "valid.md", VALID_TASK)
    _task(w, "odd.md", "---\ntitle: Odd\nstatus: n\npriority: high\nestimated_time: 30m\n---\nb\n")
    _project(w, "good", VALID_PROJECT)
    _project(w, "odd", "---\ntitle: Odd\nproject_status: Active\n---\nb\n")
    return w


@pytest.mark.parametrize("tool", sorted(set(COUNTS_TASK_FIELDS) | set(COUNTS_PROJECT_FIELDS)))
def test_every_counting_builder_lists_values_it_could_not_use(tmp_path, tool):
    w = _unusable_ws(tmp_path)
    result = getattr(ws, f"tool_{tool}")(w, {})
    paths = {u["path"] for u in result["unusable"]}
    if tool in COUNTS_TASK_FIELDS:
        assert "tasks/odd.md" in paths and "tasks/valid.md" not in paths
    if tool in COUNTS_PROJECT_FIELDS:
        assert "projects/odd/idea.md" in paths and "projects/good/idea.md" not in paths
    assert {u["reason"] for u in result["unusable"]} <= ws.UNUSABLE_REASONS


def test_unusable_names_field_and_reason_never_the_value(tmp_path):
    w = _unusable_ws(tmp_path)
    summary = ws.tool_get_task_summary(w, {})
    assert summary["unusable"] == [
        {"path": "tasks/odd.md", "field": "priority", "reason": "not-in-vocabulary"},
        {"path": "tasks/odd.md", "field": "estimated_time", "reason": "not-a-number"},
    ]
    assert "high" not in str(summary["unusable"]) and "30m" not in str(summary["unusable"])


def test_a_non_numeric_estimate_no_longer_fails_the_summary(tmp_path):
    """Before: `sum` raised TypeError on "30m" and the whole call failed. Both
    tasks are P1, so the bad estimate is inside the summed set: the total
    is the valid task's 45 and the "30m" task adds nothing."""
    w = _mkws(tmp_path)
    _task(w, "a.md", "---\ntitle: A\nstatus: n\npriority: P1\nestimated_time: 45\n---\nb\n")
    _task(w, "b.md", "---\ntitle: B\nstatus: n\npriority: P1\nestimated_time: 30m\n---\nb\n")
    summary = ws.tool_get_task_summary(w, {})
    assert summary["time_by_priority"]["P1"] == {"total_minutes": 45, "total_hours": 0.8}
    assert summary["by_priority"] == {"P1": 2}
    assert summary["unusable"] == [
        {"path": "tasks/b.md", "field": "estimated_time", "reason": "not-a-number"}]


def test_a_blank_estimate_keeps_the_default_and_a_non_finite_one_is_unusable(tmp_path):
    """A blank `estimated_time:` is missing, so it adds the 30-minute default;
    `.nan` and `.inf` add nothing, are named, and the result is valid JSON."""
    import json
    w = _mkws(tmp_path)
    _task(w, "a.md", "---\ntitle: A\nstatus: n\npriority: P1\nestimated_time:\n---\nb\n")
    _task(w, "b.md", "---\ntitle: B\nstatus: n\npriority: P2\nestimated_time: .nan\n---\nb\n")
    _task(w, "c.md", "---\ntitle: C\nstatus: n\npriority: P2\nestimated_time: .inf\n---\nb\n")
    _task(w, "d.md", "---\ntitle: D\nstatus: n\npriority: P2\nestimated_time: 15\n---\nb\n")
    summary = ws.tool_get_task_summary(w, {})
    assert summary["time_by_priority"]["P1"]["total_minutes"] == 30
    assert summary["time_by_priority"]["P2"]["total_minutes"] == 15
    assert summary["unusable"] == [
        {"path": "tasks/b.md", "field": "estimated_time", "reason": "not-a-number"},
        {"path": "tasks/c.md", "field": "estimated_time", "reason": "not-a-number"}]
    json.dumps(summary, allow_nan=False)


UNCOUNTABLE = {
    "list": "[P1]",
    "placeholder": "[P0|P1|P2|P3]",
    "map": "{a: 1}",
    "date": "2026-01-01",
}


@pytest.mark.parametrize("shape", sorted(UNCOUNTABLE))
@pytest.mark.parametrize("tool", ["get_task_summary", "check_priority_limits", "get_system_status"])
def test_a_task_value_that_cannot_be_counted_is_unusable_not_a_crash(tmp_path, tool, shape):
    """A list, map or date where a scalar belongs used to raise TypeError in
    Counter (or at JSON serialization, for a date key). It is now left out of
    the count and named; the valid row is still counted."""
    import json
    w = _mkws(tmp_path)
    _task(w, "valid.md", VALID_TASK)
    _task(w, "odd.md", f"---\ntitle: Odd\nstatus: n\npriority: {UNCOUNTABLE[shape]}\n---\nb\n")
    result = getattr(ws, f"tool_{tool}")(w, {})
    json.dumps(result)
    counts = {"get_task_summary": lambda r: r["by_priority"],
              "check_priority_limits": lambda r: r["priority_counts"],
              "get_system_status": lambda r: r["tasks"]["by_priority"]}[tool](result)
    assert counts == {"P1": 1}
    assert {"path": "tasks/odd.md", "field": "priority", "reason": "not-in-vocabulary"} \
        in result["unusable"]


@pytest.mark.parametrize("tool", ["get_pipeline_status", "get_project_summary", "get_system_status"])
def test_a_project_status_that_cannot_be_counted_is_unusable_not_a_crash(tmp_path, tool):
    import json
    w = _mkws(tmp_path)
    _project(w, "good", VALID_PROJECT)
    _project(w, "odd", "---\ntitle: Odd\nproject_status: [idea]\n---\nb\n")
    result = getattr(ws, f"tool_{tool}")(w, {})
    json.dumps(result)
    assert {"path": "projects/odd/idea.md", "field": "project_status",
            "reason": "not-in-vocabulary"} in result["unusable"]


def test_a_status_outside_the_vocabulary_is_named_by_the_priority_limit_check(tmp_path):
    """`status: done` is not `d`, so the task counts as open and can raise a
    P0 alert; the check now names the status it could not use."""
    w = _mkws(tmp_path)
    for i in range(4):
        _task(w, f"t{i}.md", f"---\ntitle: T{i}\nstatus: done\npriority: P0\n---\nb\n")
    result = ws.tool_check_priority_limits(w, {})
    assert result["alerts"] == ["P0 has 4 tasks (limit: 3)"]
    assert result["unusable"] == [
        {"path": f"tasks/t{i}.md", "field": "status", "reason": "not-in-vocabulary"}
        for i in range(4)]


def test_backlog_dedup_survives_a_blank_or_structured_title(tmp_path):
    w = _mkws(tmp_path)
    _task(w, "blank.md", "---\ntitle:\nstatus: n\npriority: P1\n---\nb\n")
    _task(w, "listed.md", "---\ntitle: [write the launch post]\nstatus: n\npriority: P1\n---\nb\n")
    result = ws.tool_process_backlog_with_dedup(w, {"items": ["write the launch post today"]})
    assert result["summary"]["total_items"] == 1


def test_pipeline_total_and_stage_counts_disagree_only_with_a_reason(tmp_path):
    w = _unusable_ws(tmp_path)
    result = ws.tool_get_pipeline_status(w, {})
    assert result["total"] == 2 and sum(result["pipeline"].values()) == 1
    assert result["unusable"] == [{"path": "projects/odd/idea.md", "field": "project_status",
                                   "reason": "not-in-vocabulary"}]


def test_a_filter_value_outside_the_vocabulary_is_named(tmp_path):
    w = _unusable_ws(tmp_path)
    result = ws.tool_list_tasks(w, {"priority": "p1, P1"})
    assert result["count"] == 1
    assert result["unknown_filter_values"] == {"priority": ["p1"]}
    assert ws.tool_list_tasks(w, {"priority": "P1"})["unknown_filter_values"] == {}
    assert ws.tool_list_projects(w, {"project_status": "live"})["unknown_filter_values"] == \
        {"project_status": ["live"]}


def test_a_filter_that_is_not_a_string_matches_nothing_and_says_why(tmp_path):
    w = _unusable_ws(tmp_path)
    result = ws.tool_list_tasks(w, {"priority": ["P1"]})
    assert result["count"] == 0
    assert result["unknown_filter_values"] == {"priority": ["<not a string: list>"]}


@pytest.mark.parametrize("value, named", [
    ([], "<not a string: list>"), (0, "<not a string: int>"),
    (False, "<not a string: bool>"), ({}, "<not a string: dict>"),
    (" , ", "<empty>"), ("   ", "<empty>"),
])
def test_a_falsy_or_empty_filter_is_not_read_as_no_filter(tmp_path, value, named):
    """Only an absent key, null or "" means no filter."""
    w = _unusable_ws(tmp_path)
    result = ws.tool_list_tasks(w, {"priority": value})
    assert result["count"] == 0
    assert result["unknown_filter_values"] == {"priority": [named]}


@pytest.mark.parametrize("value", [None, ""])
def test_null_or_empty_string_is_no_filter(tmp_path, value):
    w = _unusable_ws(tmp_path)
    result = ws.tool_list_tasks(w, {"priority": value})
    assert result["count"] == 2 and result["unknown_filter_values"] == {}


def test_backlog_items_must_be_a_list_of_strings(tmp_path):
    w = _unusable_ws(tmp_path)
    # A bare string used to be walked one character at a time.
    assert ws.tool_process_backlog_with_dedup(w, {"items": "write the launch post"})["error"] == \
        "`items` must be a list of strings"
    result = ws.tool_process_backlog_with_dedup(w, {"items": ["a brand new unrelated thing", 7]})
    assert result["skipped_items"] == [1] and result["summary"]["total_items"] == 1


# ─── archived projects carry a machine-readable outcome (gsd-core#6675) ───

ARCHIVED = ("---\ntitle: Old\nproject_status: archived\noutcome_kind: merged\n"
            "outcome_ref: good\noutcome: \"folded into\\ngood\"\n---\nb\n")


def test_every_project_row_carries_the_three_outcome_fields(tmp_path):
    w = _mkws(tmp_path)
    _project(w, "good", VALID_PROJECT)
    _project(w, "old", ARCHIVED)
    rows = {p["folder_name"]: p for p in ws.tool_list_projects(w, {})["projects"]}
    assert {k: rows["old"][k] for k in ws.OUTCOME_FIELDS} == {
        "outcome_kind": "merged", "outcome_ref": "good", "outcome": "folded into\ngood"}
    assert rows["old"]["outcome_one_line"] == "folded into good"
    assert {k: rows["good"][k] for k in ws.OUTCOME_FIELDS} == {
        "outcome_kind": "", "outcome_ref": "", "outcome": ""}
    assert rows["good"]["outcome_one_line"] == ""
    # Every pre-existing key is still there: the change is additive.
    assert {"title", "project_status", "folder_name", "body_content", "body_truncated"} <= set(rows["good"])


def test_pipeline_status_counts_archived_projects_by_outcome(tmp_path):
    w = _mkws(tmp_path)
    _project(w, "old", ARCHIVED)
    _project(w, "older", "---\ntitle: Older\nproject_status: archived\n---\nb\n")
    result = ws.tool_get_pipeline_status(w, {})
    assert result["archived_by_outcome"] == {"merged": 1, "unrecorded": 1}
    assert result["pipeline"]["archived"] == 2


def test_an_outcome_the_file_sets_keeps_its_type_and_text(tmp_path):
    """list_projects never rewrites a frontmatter value: a list stays a list,
    a multi-line string keeps its line breaks, a number stays a number."""
    w = _mkws(tmp_path)
    _project(w, "a", "---\ntitle: A\nproject_status: archived\noutcome: [shipped v1, shipped v2]\n"
                     "outcome_ref: 42\n---\nb\n")
    _project(w, "b", "---\ntitle: B\nproject_status: archived\noutcome: |\n  line one\n  line two\n---\nb\n")
    rows = {p["folder_name"]: p for p in ws.tool_list_projects(w, {})["projects"]}
    assert rows["a"]["outcome"] == ["shipped v1", "shipped v2"]
    assert rows["a"]["outcome_ref"] == 42
    assert rows["b"]["outcome"] == "line one\nline two"
    assert rows["b"]["outcome_one_line"] == "line one line two"


def test_pipeline_status_names_an_outcome_kind_outside_the_vocabulary(tmp_path):
    """`shipped` is still counted under its own text, and now named."""
    w = _mkws(tmp_path)
    _project(w, "old", ARCHIVED.replace("merged", "shipped"))
    result = ws.tool_get_pipeline_status(w, {})
    assert result["archived_by_outcome"] == {"shipped": 1}
    assert result["unusable"] == [
        {"path": "projects/old/idea.md", "field": "outcome_kind", "reason": "not-in-vocabulary"}]


def test_an_unknown_outcome_kind_is_unusable(tmp_path):
    w = _mkws(tmp_path)
    _project(w, "old", ARCHIVED.replace("merged", "shipped"))
    assert ws.tool_list_projects(w, {})["unusable"] == [
        {"path": "projects/old/idea.md", "field": "outcome_kind", "reason": "not-in-vocabulary"}]


# ─── Strict JSON, outcome keys, priority alerts, done filter (RW-2026-12-07-63 to -65) ───

def _strict_loads(text):
    """A strict JSON reader: `NaN`, `Infinity` and `-Infinity` are refused,
    as every non-Python JSON parser refuses them."""
    import json

    def refuse(token):
        raise ValueError(f"non-JSON constant {token}")
    return json.loads(text, parse_constant=refuse)


NON_FINITE_TASKS = {
    "nan_priority.md": "---\ntitle: A\nstatus: n\npriority: .nan\n---\nb\n",
    "inf_status.md": "---\ntitle: B\nstatus: .inf\npriority: P1\n---\nb\n",
    "nan_estimate.md": "---\ntitle: C\nstatus: n\npriority: P1\nestimated_time: .nan\n---\nb\n",
    "huge_estimate.md": "---\ntitle: D\nstatus: n\npriority: P1\nestimated_time: " + "9" * 311 + "\n---\nb\n",
    "nested.md": "---\ntitle: E\nstatus: n\npriority: P1\nextra: {a: .inf, b: [.nan]}\n---\nb\n",
    "valid.md": VALID_TASK,
}
NON_FINITE_PROJECTS = {
    "inf": "---\ntitle: P\nproject_status: .inf\npriority: .nan\ncategory: technical\n---\nb\n",
    "good": VALID_PROJECT,
}


def _non_finite_ws(tmp_path):
    w = _mkws(tmp_path)
    for name, text in NON_FINITE_TASKS.items():
        _task(w, name, text)
    for name, text in NON_FINITE_PROJECTS.items():
        _project(w, name, text)
    return w


@pytest.mark.parametrize("tool", sorted(set(READS_TASKS) | set(READS_PROJECTS)))
def test_every_serialized_result_is_strict_json_with_non_finite_values(tmp_path, tool):
    """`.nan`, `.inf` and a 311-digit integer used to raise or to reach the
    wire as bare `NaN` / `Infinity`. `to_json` is the server's serializer."""
    w = _non_finite_ws(tmp_path)
    result = getattr(ws, f"tool_{tool}")(w, BUILDER_ARGS.get(tool, {}))
    data = _strict_loads(ws.to_json(result))
    assert isinstance(data, dict)


def test_a_non_finite_value_is_neither_a_count_key_nor_a_number(tmp_path):
    w = _non_finite_ws(tmp_path)
    summary = ws.tool_get_task_summary(w, {})
    assert summary["by_priority"] == {"P1": 5}
    assert summary["by_status"] == {"n": 5}
    # 30 (valid, default) + 30 (inf_status, default) + 30 (nested, default):
    # the .nan and the 311-digit estimates add nothing and are named.
    assert summary["time_by_priority"]["P1"]["total_minutes"] == 90
    assert {"path": "tasks/huge_estimate.md", "field": "estimated_time",
            "reason": "not-a-number"} in summary["unusable"]
    assert {"path": "tasks/nan_estimate.md", "field": "estimated_time",
            "reason": "not-a-number"} in summary["unusable"]
    projects = ws.tool_get_project_summary(w, {})
    assert projects["by_status"] == {"idea": 1}
    assert projects["by_priority"] == {"P1": 1}


def test_list_tasks_serializes_a_non_finite_row_value_as_null(tmp_path):
    w = _non_finite_ws(tmp_path)
    rows = {r["filename"]: r for r in
            _strict_loads(ws.to_json(ws.tool_list_tasks(w, {})))["tasks"]}
    assert rows["nan_estimate.md"]["estimated_time"] is None
    assert rows["nested.md"]["extra"] == {"a": None, "b": [None]}
    assert rows["huge_estimate.md"]["estimated_time"] == int("9" * 311)


def test_to_json_keeps_dates_and_makes_every_key_a_string():
    from datetime import date
    data = _strict_loads(ws.to_json({"d": date(2026, 1, 2), "t": datetime(2026, 1, 2, 9, 30),
                                     "m": {date(2026, 1, 3): 1, float("inf"): 2}}))
    assert data == {"d": "2026-01-02", "t": "2026-01-02T09:30:00",
                    "m": {"2026-01-03": 1, "inf": 2}}


def test_a_project_that_sets_its_own_outcome_one_line_keeps_it(tmp_path):
    """An existing key is preserved; a blank `outcome_kind:` is unset."""
    w = _mkws(tmp_path)
    _project(w, "own", "---\ntitle: Own\nproject_status: archived\noutcome: \"a\\nb\"\n"
                       "outcome_one_line: custom\noutcome_kind:\n---\nb\n")
    row = ws.tool_list_projects(w, {})["projects"][0]
    assert row["outcome_one_line"] == "custom"
    assert row["outcome"] == "a\nb"
    assert row["outcome_kind"] == ""


def test_a_null_outcome_one_line_is_filled_from_outcome(tmp_path):
    w = _mkws(tmp_path)
    _project(w, "own", "---\ntitle: Own\nproject_status: archived\noutcome: \"a\\nb\"\n"
                       "outcome_one_line:\noutcome_ref:\n---\nb\n")
    row = ws.tool_list_projects(w, {})["projects"][0]
    assert row["outcome_one_line"] == "a b"
    assert row["outcome_ref"] == ""


def test_an_alert_that_invalid_statuses_could_clear_is_marked_uncertain(tmp_path):
    """Four `status: done` P0 tasks still raise the legacy alert, and the
    result says the alert rests on statuses it could not read."""
    w = _mkws(tmp_path)
    for i in range(4):
        _task(w, f"t{i}.md", f"---\ntitle: T{i}\nstatus: done\npriority: P0\n---\nb\n")
    result = ws.tool_check_priority_limits(w, {})
    assert result["alerts"] == ["P0 has 4 tasks (limit: 3)"]
    assert result["alerts_uncertain"] == [
        {"alert": "P0 has 4 tasks (limit: 3)", "priority": "P0", "count": 4,
         "limit": 3, "invalid_status": 4}]


def test_an_alert_that_holds_without_the_invalid_statuses_is_certain(tmp_path):
    w = _mkws(tmp_path)
    for i in range(4):
        _task(w, f"t{i}.md", f"---\ntitle: T{i}\nstatus: n\npriority: P0\n---\nb\n")
    _task(w, "odd.md", "---\ntitle: Odd\nstatus: done\npriority: P0\n---\nb\n")
    result = ws.tool_check_priority_limits(w, {})
    assert result["alerts"] == ["P0 has 5 tasks (limit: 3)"]
    assert result["alerts_uncertain"] == []


def test_a_missing_status_also_makes_an_alert_uncertain(tmp_path):
    w = _mkws(tmp_path)
    for i in range(3):
        _task(w, f"t{i}.md", f"---\ntitle: T{i}\nstatus: n\npriority: P0\n---\nb\n")
    _task(w, "odd.md", "---\ntitle: Odd\npriority: P0\n---\nb\n")
    result = ws.tool_check_priority_limits(w, {})
    assert [u["invalid_status"] for u in result["alerts_uncertain"]] == [1]


@pytest.mark.parametrize("status", ["d", "n,d", " d "])
def test_a_status_filter_naming_done_includes_done_tasks(tmp_path, status):
    """Status `d` without include_done used to return count 0."""
    w = _mkws(tmp_path)
    _task(w, "done.md", "---\ntitle: Done\nstatus: d\npriority: P1\n---\nb\n")
    _task(w, "open.md", VALID_TASK)
    result = ws.tool_list_tasks(w, {"status": status})
    assert "done.md" in [t["filename"] for t in result["tasks"]]
    assert result["unknown_filter_values"] == {}


def test_without_a_done_status_filter_done_tasks_stay_hidden(tmp_path):
    w = _mkws(tmp_path)
    _task(w, "done.md", "---\ntitle: Done\nstatus: d\npriority: P1\n---\nb\n")
    _task(w, "open.md", VALID_TASK)
    assert [t["filename"] for t in ws.tool_list_tasks(w, {"status": "n"})["tasks"]] == ["open.md"]
    assert [t["filename"] for t in ws.tool_list_tasks(w, {})["tasks"]] == ["open.md"]


def test_estimates_that_sum_past_the_float_range_do_not_fail_the_summary(tmp_path):
    """Each integer fits a float, so each is a number; their sum does not, and
    adding the float estimate to it would raise OverflowError."""
    w = _mkws(tmp_path)
    big = str(10 ** 308)
    _task(w, "a.md", f"---\ntitle: A\nstatus: n\npriority: P1\nestimated_time: {big}\n---\nb\n")
    _task(w, "b.md", f"---\ntitle: B\nstatus: n\npriority: P1\nestimated_time: {big}\n---\nb\n")
    _task(w, "c.md", "---\ntitle: C\nstatus: n\npriority: P1\nestimated_time: 1.5\n---\nb\n")
    summary = ws.tool_get_task_summary(w, {})
    assert summary["time_by_priority"]["P1"] == {"total_minutes": None, "total_hours": None}
    _strict_loads(ws.to_json(summary))


# ─── The server's dependency ranges stay on the mcp 1.x API (RW-2026-12-07-66) ───

def _mcp_requirements():
    import tomllib
    from packaging.requirements import Requirement
    from conftest import REPO_ROOT
    with open(REPO_ROOT / "core/mcp/pyproject.toml", "rb") as fh:
        deps = tomllib.load(fh)["project"]["dependencies"]
    lines = (REPO_ROOT / "core/requirements.txt").read_text(encoding="utf-8").splitlines()
    reqs = [Requirement(d) for d in deps] + [Requirement(l) for l in lines if l.strip()]
    return [r for r in reqs if r.name == "mcp"]


def test_every_declared_mcp_range_admits_1x_and_refuses_2x():
    """Under mcp 2.x `import server` fails (`Server` has no `list_tools`), so
    no install path may resolve it: the pyproject the server runs from and
    the requirements file both cap the major version."""
    reqs = _mcp_requirements()
    assert len(reqs) == 2
    for req in reqs:
        assert req.specifier.contains("1.26.0"), str(req)
        assert not req.specifier.contains("2.0.0"), str(req)
        assert not req.specifier.contains("2.3.0"), str(req)


def test_the_mcp_lock_matches_its_pyproject():
    import shutil
    import subprocess
    from conftest import REPO_ROOT
    uv = shutil.which("uv")
    if uv is None:
        pytest.skip("uv is not on PATH (the documented test command runs under uv)")
    proc = subprocess.run([uv, "lock", "--check", "--offline"], cwd=REPO_ROOT / "core/mcp",
                          capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-1500:]


# ─── MCP results stay readable (RW-2026-12-07-73) ───

def test_a_project_filename_key_never_moves_its_diagnostic_path(tmp_path):
    """The path comes from where the loader found the file, not from a
    `filename:` (or `folder_name:`) key in its frontmatter."""
    w = _mkws(tmp_path)
    _project(w, "alpha", "---\ntitle: A\nfilename: demo.md\nproject_status: bogus\n"
                         "priority: P1\ncategory: technical\n---\nb\n")
    _task(w, "t.md", "---\ntitle: T\nfolder_name: x\nstatus: bogus\npriority: P1\n---\nb\n")
    paths = {u["path"] for u in ws.tool_list_projects(w, {})["unusable"]}
    assert paths == {"projects/alpha/idea.md"}
    paths = {u["path"] for u in ws.tool_list_tasks(w, {})["unusable"]}
    assert paths == {"tasks/t.md"}


def test_float_estimates_that_sum_to_infinity_are_not_a_total(tmp_path):
    """Two finite 1.0e+308 estimates sum to inf without OverflowError;
    the total is None, as for the integer overflow."""
    w = _mkws(tmp_path)
    for n in ("a", "b"):
        _task(w, f"{n}.md", f"---\ntitle: {n}\nstatus: n\npriority: P1\nestimated_time: 1.0e+308\n---\nb\n")
    summary = ws.tool_get_task_summary(w, {})
    assert summary["time_by_priority"]["P1"] == {"total_minutes": None, "total_hours": None}
    _strict_loads(ws.to_json(summary))


def test_a_self_referencing_alias_is_unreadable_and_the_rest_still_return(tmp_path):
    """`x: &a [*a]` builds a list that contains itself; the file is
    listed `unparseable` and every builder still answers."""
    w = _mkws(tmp_path)
    _task(w, "loop.md", "---\ntitle: L\nstatus: n\npriority: P1\nx: &a [*a]\n---\nb\n")
    _task(w, "ok.md", VALID_TASK)
    _project(w, "loop", "---\ntitle: P\nproject_status: idea\ny: &b {k: *b}\n---\nb\n")
    result = ws.tool_list_tasks(w, {})
    assert [t["filename"] for t in result["tasks"]] == ["ok.md"]
    assert result["unreadable"] == [{"path": "tasks/loop.md", "reason": "unparseable"}]
    _strict_loads(ws.to_json(result))
    projects = ws.tool_list_projects(w, {})
    assert projects["unreadable"] == [{"path": "projects/loop/idea.md", "reason": "unparseable"}]
    _strict_loads(ws.to_json(ws.tool_get_task_summary(w, {})))


def test_a_shared_alias_without_a_cycle_is_still_a_row(tmp_path):
    w = _mkws(tmp_path)
    _task(w, "shared.md", "---\ntitle: S\nstatus: n\npriority: P1\na: &x [1]\nb: *x\n---\nb\n")
    result = ws.tool_list_tasks(w, {})
    assert [t["filename"] for t in result["tasks"]] == ["shared.md"]
    assert _strict_loads(ws.to_json(result))["tasks"][0]["b"] == [1]


def _doubling_chain(levels: int) -> str:
    """`a0: &a0 [1]`, then each level an alias list of two of the one before."""
    return "".join([f"a0: &a0 [1]\n"] + [f"a{i}: &a{i} [*a{i - 1}, *a{i - 1}]\n"
                                         for i in range(1, levels + 1)])


def test_a_shared_alias_is_walked_once_per_container():
    """The walk visits each container once, so a chain of aliases that
    doubles per level costs as many visits as it has levels, and it still
    counts the size the chain expands to."""
    visits = [0]

    class Counting(list):
        def __iter__(self):
            visits[0] += 1
            return super().__iter__()

    node = Counting([1])
    for _ in range(16):
        node = Counting([node, node])
    # 2**16 leaves, 2**17 - 1 lists, plus the top map; distinct: the top
    # map, 17 lists and the one leaf
    assert ws._expanded_size({"top": node}) == (2 ** 16 + 2 ** 17 - 1 + 1, 19)
    assert visits[0] == 17


def test_a_cycle_has_no_expanded_size():
    loop: list = []
    loop.append(loop)
    assert ws._expanded_size({"x": loop}) is None


def test_an_alias_bomb_is_unreadable_and_the_rest_still_return(tmp_path):
    """22 doubling levels expand to millions of nodes, which every reader of
    the row would walk: the file is unreadable with a reason that names
    alias expansion, a cycle under the same aliases is still `unparseable`,
    and the check stays fast."""
    import time
    w = _mkws(tmp_path)
    head = "---\ntitle: D\nstatus: n\npriority: P1\n" + _doubling_chain(22)
    _task(w, "deep.md", head + "---\nb\n")
    _task(w, "loop.md", head + "z: &z [*a22, [*a21, *z]]\n---\nb\n")
    _task(w, "ok.md", VALID_TASK)
    started = time.monotonic()
    result = ws.tool_list_tasks(w, {})
    assert time.monotonic() - started < 2.0
    assert [t["filename"] for t in result["tasks"]] == ["ok.md"]
    assert result["unreadable"] == [
        {"path": "tasks/deep.md", "reason": "alias-expansion"},
        {"path": "tasks/loop.md", "reason": "unparseable"}]
    assert ws.tool_get_task_summary(w, {})["total_tasks"] == 1
    _strict_loads(ws.to_json(result))


def test_size_without_sharing_is_a_row_and_sharing_past_the_limit_is_not(tmp_path, monkeypatch):
    """With the limit at 50: a flat list of 60 scalars and no alias is an
    ordinary row; a 30-item list reached three times through one alias
    expands to 97 nodes from 35 distinct ones, so it is `alias-expansion`."""
    monkeypatch.setattr(ws, "MAX_EXPANDED_NODES", 50)
    w = _mkws(tmp_path)
    head = "---\ntitle: T\nstatus: n\npriority: P1\n"
    _task(w, "flat.md", head + "x: [" + ", ".join(map(str, range(60))) + "]\n---\nb\n")
    _task(w, "shared.md", head + "a: &a [" + ", ".join(map(str, range(30)))
          + "]\nb: *a\nc: *a\n---\nb\n")
    result = ws.tool_list_tasks(w, {})
    assert [t["filename"] for t in result["tasks"]] == ["flat.md"]
    assert result["unreadable"] == [{"path": "tasks/shared.md", "reason": "alias-expansion"}]


def test_pairs_and_omap_values_are_walked_like_lists(tmp_path):
    """`!!pairs` and `!!omap` build lists of tuples: 22 doubling levels of
    pairs are `alias-expansion` and stay fast, and an omap that holds
    itself is `unparseable`, never a RecursionError."""
    import time
    w = _mkws(tmp_path)
    head = "---\ntitle: D\nstatus: n\npriority: P1\n"
    chain = "".join(["p0: &p0 !!pairs [{k: 1}]\n"] + [
        f"p{i}: &p{i} !!pairs [{{k: *p{i - 1}}}, {{l: *p{i - 1}}}]\n" for i in range(1, 23)])
    _task(w, "pairs.md", head + chain + "---\nb\n")
    _task(w, "omap.md", head + "o: &o !!omap [{k: *o}]\n---\nb\n")
    _task(w, "ok.md", VALID_TASK)
    started = time.monotonic()
    result = ws.tool_list_tasks(w, {})
    assert time.monotonic() - started < 2.0
    assert [t["filename"] for t in result["tasks"]] == ["ok.md"]
    assert result["unreadable"] == [
        {"path": "tasks/omap.md", "reason": "unparseable"},
        {"path": "tasks/pairs.md", "reason": "alias-expansion"}]
    _strict_loads(ws.to_json(result))


def test_a_file_with_shared_aliases_under_the_limit_is_a_row(tmp_path):
    """Ten doubling levels expand to about three thousand nodes, far under
    the limit: the file is an ordinary row."""
    w = _mkws(tmp_path)
    _task(w, "shared.md", "---\ntitle: S\nstatus: n\npriority: P1\n"
                          + _doubling_chain(10) + "---\nb\n")
    result = ws.tool_list_tasks(w, {})
    assert [t["filename"] for t in result["tasks"]] == ["shared.md"]
    assert result["unreadable"] == []


def test_tally_keys_that_serialize_alike_are_one_count(tmp_path):
    """`priority: 1` and `priority: "1"` are both the JSON key "1"; a
    parser would keep one of two duplicate keys, so they are counted as one."""
    w = _mkws(tmp_path)
    _task(w, "a.md", "---\ntitle: A\nstatus: n\npriority: 1\n---\nb\n")
    _task(w, "b.md", "---\ntitle: B\nstatus: n\npriority: \"1\"\n---\nb\n")
    _task(w, "c.md", "---\ntitle: C\nstatus: n\npriority: true\n---\nb\n")
    wire = ws.to_json(ws.tool_get_task_summary(w, {}))
    assert wire.count('"1":') == 1
    assert _strict_loads(wire)["by_priority"] == {"1": 2, "true": 1}


def test_a_long_list_beside_one_small_alias_is_a_row(tmp_path, monkeypatch):
    """With the limit at 50: 60 scalars and a one-item list shared once
    expand to 69 nodes from 67 distinct ones. Sharing adds two nodes, far
    under the limit, so the file is a row; only the expansion an alias
    causes counts against the limit."""
    monkeypatch.setattr(ws, "MAX_EXPANDED_NODES", 50)
    w = _mkws(tmp_path)
    _task(w, "mixed.md", "---\ntitle: T\nstatus: n\npriority: P1\nx: ["
          + ", ".join(map(str, range(60))) + "]\na: &a [1]\nb: *a\n---\nb\n")
    result = ws.tool_list_tasks(w, {})
    assert [t["filename"] for t in result["tasks"]] == ["mixed.md"]
    assert result["unreadable"] == []
