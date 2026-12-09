#!/usr/bin/env python3
"""Workspace loader and MCP result builders for the manager-ai server.

`core/mcp/server.py` imports the `mcp` package at module load and creates
directories at import time, and the documented test command
(`uv run --with pytest --with pyyaml pytest core/scripts/tests/`) installs
neither. Every rule a test has to reach therefore lives here, and the server
keeps only its tool declarations, its dispatch chain, and one-line branches.

Two sections, one import direction (server → builders → filesystem):

- Filesystem: `Workspace` names the four directories; `parse_frontmatter`
  classifies a file into one of the reasons below; `load_tasks`/`load_projects`
  return `(rows, unreadable)`; `plan_prune`/`apply_prune` take `now` so the
  date-suffixed collision name is testable.
- Builders: `tool_<name>(ws, args)` returns the exact result dict the server
  hands back, so the result-shape invariants are proven without an MCP runtime.

Two invariants the builders enforce:

- A file that exists but cannot be used is never reported as absent. Every
  result that reads `tasks/` or `projects/` carries `unreadable`, a list of
  `{path, reason}` with `reason` from the closed set `no-frontmatter`,
  `unterminated`, `unparseable`, `io-error`, `missing`, `alias-expansion` (YAML
  aliases whose sharing adds more than `MAX_EXPANDED_NODES` nodes). `reason` is a token and
  `path` is workspace-relative, so no fragment of a private file can ride into
  a result the owner may paste elsewhere. `unreadable` ignores the tool's
  filters and never counts toward `count`.
- Every row says whether its body was clipped (`body_truncated`), and the two
  list results state the cut (`body_limit`).
- A value or an input that cannot be used is never counted as if it were a
  clean one (gsd-core, "a zero that cannot be mistaken for a clean answer").
  Every result that counts or filters rows by a frontmatter field carries
  `unusable`, a list of `{path, field, reason}` with `reason` from
  `missing`, `not-in-vocabulary`, `not-a-number`; the rows stay where they
  were counted before, so the shape is additive. A filter value outside the
  field's vocabulary is echoed under `unknown_filter_values`, so an empty
  list reads as "no such value", not "nothing matches".
- An archived project carries a machine-readable outcome (gsd-core#6675):
  `outcome_kind` (`built`, `dropped` or `merged`), `outcome_ref` (the project,
  task or artifact it points at) and `outcome` (one line). Every project row
  carries the three keys, an empty string when the file does not set one; a
  value the file sets is passed through with its type and text unchanged, and
  `outcome_one_line` carries `outcome` as one line of text.
- A count never raises on a value it cannot use: a list, a map or a date where
  a scalar belongs is left out of the count and listed under `unusable`, and
  a number that is not finite (or an integer too large for a float) is never
  summed.
- Every result goes out as strict JSON (`to_json`, the server's serializer):
  a `.nan` or `.inf` a file sets is null on the wire, never a bare `NaN`.

Self-test home: core/scripts/tests/test_workspace.py.
"""
from __future__ import annotations

import json
import logging
import math
import os
import re
import shutil
import tempfile
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Optional

import yaml

logger = logging.getLogger(__name__)

BODY_LIMIT = 500
EXCLUDED_FILENAMES = frozenset({"README.md", ".gitkeep"})
PRUNE_BASIS = "mtime"

# The closed reason set (KTD5). The read-error reason is `io-error`, never
# `unreadable`, so the list name and a reason value can never collide.
REASON_OK = "ok"
REASON_NO_FRONTMATTER = "no-frontmatter"
REASON_UNTERMINATED = "unterminated"
REASON_UNPARSEABLE = "unparseable"
REASON_IO_ERROR = "io-error"
REASON_MISSING = "missing"
REASON_ALIAS_EXPANSION = "alias-expansion"
UNREADABLE_REASONS = frozenset({
    REASON_NO_FRONTMATTER, REASON_UNTERMINATED, REASON_UNPARSEABLE,
    REASON_IO_ERROR, REASON_MISSING, REASON_ALIAS_EXPANSION,
})
# Frontmatter is a few dozen keys; 100,000 nodes added by alias sharing leaves
# room for any real file and stops an alias chain whose expansion every reader
# of the row would walk.
MAX_EXPANDED_NODES = 100_000
SKIP_VANISHED = "vanished"
SKIP_COLLISION = "collision"
SKIP_UNREADABLE = "unreadable"
SKIP_REASONS = frozenset({SKIP_VANISHED, SKIP_COLLISION, SKIP_UNREADABLE})

PIPELINE_STAGES = ["idea", "evaluating", "ready", "active", "paused", "archived"]

# The closed vocabularies the counts are keyed on (docs/app-AGENTS.md task and
# project templates; validate.py checks 5 and 6 hold the same sets).
PRIORITIES = ("P0", "P1", "P2", "P3")
TASK_STATUSES = ("n", "s", "b", "d", "r")
CATEGORIES = ("technical", "outreach", "research", "writing", "content",
              "admin", "personal", "other")
OUTCOME_KINDS = ("built", "dropped", "merged")
OUTCOME_FIELDS = ("outcome_kind", "outcome_ref", "outcome")

UNUSABLE_MISSING = "missing"
UNUSABLE_VOCABULARY = "not-in-vocabulary"
UNUSABLE_NUMBER = "not-a-number"
UNUSABLE_REASONS = frozenset({UNUSABLE_MISSING, UNUSABLE_VOCABULARY, UNUSABLE_NUMBER})

# field → (vocabulary or None for a number, required)
TASK_FIELDS = {
    "priority": (PRIORITIES, True),
    "status": (TASK_STATUSES, True),
    "category": (CATEGORIES, False),
    "estimated_time": (None, False),
}
PROJECT_FIELDS = {
    "project_status": (tuple(PIPELINE_STAGES), True),
    "priority": (PRIORITIES, False),
    "category": (CATEGORIES, False),
    "outcome_kind": (OUTCOME_KINDS, False),
}
TASK_FILTERS = {"category": CATEGORIES, "priority": PRIORITIES, "status": TASK_STATUSES}
PROJECT_FILTERS = {"project_status": tuple(PIPELINE_STAGES), "priority": PRIORITIES,
                   "category": CATEGORIES}

PROJECT_ARTIFACTS = [
    ("idea", "idea.md"),
    ("prd", "prd.md"),
    ("lean_canvas", "lean-canvas.md"),
    ("gtm_plan", "gtm-plan.md"),
    ("pre_mortem", "pre-mortem.md"),
    ("user_stories", "user-stories.md"),
]

KNOWLEDGE_ARTIFACTS = [
    ("validation_brief", "knowledge/research/projects/{project}.md"),
    ("competitor_analysis", "knowledge/research/projects/{project}-competitors.md"),
]

DEDUP_CONFIG = {
    "similarity_threshold": 0.6,
    "check_categories": True,
}


# ─── Filesystem section ─────────────────────────────────────────────

@dataclass(frozen=True)
class Workspace:
    """The four directories every reader needs, resolved once."""
    base: Path
    tasks: Path
    projects: Path
    archive: Path

    @classmethod
    def from_base(cls, path: Any) -> "Workspace":
        base = Path(path)
        tasks = base / "tasks"
        return cls(base=base, tasks=tasks, projects=base / "projects", archive=tasks / "archive")


@dataclass(frozen=True)
class Parsed:
    """One file's frontmatter, body, and why it could not be used."""
    meta: dict
    body: str
    reason: str


def _rel(ws: Workspace, path: Path) -> str:
    """Workspace-relative POSIX path — the two merged results need it to
    disambiguate a task from a project."""
    try:
        return path.relative_to(ws.base).as_posix()
    except ValueError:
        return path.name


def parse_frontmatter(text: str) -> Parsed:
    """Classify markdown into (meta, body, reason) per the reason table.

    A fence is a *line* equal to `---`, never the substring: a `---` inside a
    YAML scalar or in the body no longer cuts the file. Trade-off accepted
    here and not upstream: `tasks/*.md` and `idea.md` carry frontmatter by
    contract, so a missing closing fence is reported without a heuristic that
    tries to tell prose from frontmatter.
    """
    if text.startswith("﻿"):
        text = text[1:]
    lines = text.split("\n")
    if not lines or lines[0].rstrip("\r") != "---":
        return Parsed({}, text, REASON_NO_FRONTMATTER)
    close = next((i for i in range(1, len(lines)) if lines[i].rstrip("\r") == "---"), None)
    if close is None:
        return Parsed({}, text, REASON_UNTERMINATED)
    body = "\n".join(lines[close + 1:])
    try:
        meta = yaml.safe_load("\n".join(lines[1:close]))
    except Exception:
        # The exception text can quote the offending line, so it never travels.
        return Parsed({}, text, REASON_UNPARSEABLE)
    if meta is None:
        return Parsed({}, body, REASON_OK)
    if not isinstance(meta, dict):
        return Parsed({}, text, REASON_UNPARSEABLE)
    sizes = _expanded_size(meta)
    if sizes is None:
        return Parsed({}, text, REASON_UNPARSEABLE)
    # Only the nodes sharing adds count: a long alias-free list is a row, and
    # so is one beside a small alias.
    expanded, distinct = sizes
    if expanded - distinct > MAX_EXPANDED_NODES:
        return Parsed({}, text, REASON_ALIAS_EXPANSION)
    return Parsed(meta, body, REASON_OK)


def _expanded_size(value: Any) -> tuple[int, int] | None:
    """(expanded, distinct): how many nodes `value` holds once every YAML
    alias is expanded (each map, list, tuple and scalar value counts one),
    and how many it holds with each shared container counted once; None when
    an alias makes a container hold itself (`x: &a [*a]`), which no
    serializer can walk. `!!pairs` and `!!omap` build lists of tuples, so a
    tuple is a container too.
    An iterative depth-first walk: a container on the active path seen again
    is a cycle, and one already finished adds its remembered size instead of
    being walked again, so a chain of aliases that doubles per level costs
    one visit per container."""
    def children(node: Any):
        return iter(node.values() if isinstance(node, dict) else node)

    if not isinstance(value, _CONTAINERS):
        return 1, 1
    on_path, sizes, distinct = {id(value)}, {}, 1
    stack = [[value, children(value), 1]]
    while stack:
        frame = stack[-1]
        child = next(frame[1], _DONE)
        if child is _DONE:
            stack.pop()
            on_path.discard(id(frame[0]))
            sizes[id(frame[0])] = frame[2]
            if stack:
                stack[-1][2] += frame[2]
        elif not isinstance(child, _CONTAINERS):
            frame[2] += 1
            distinct += 1
        elif id(child) in sizes:
            frame[2] += sizes[id(child)]
        elif id(child) in on_path:
            return None
        else:
            on_path.add(id(child))
            distinct += 1
            stack.append([child, children(child), 1])
    return frame[2], distinct


_DONE = object()
_CONTAINERS = (dict, list, tuple)


def read_markdown(path: Path) -> Parsed:
    """Read a file as UTF-8 (BOM tolerated) and parse it."""
    try:
        raw = path.read_bytes()
    except OSError:
        return Parsed({}, "", REASON_IO_ERROR)
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return Parsed({}, "", REASON_IO_ERROR)
    return parse_frontmatter(text)


def _row(meta: dict, body: str, body_limit: int, key: str, value: str) -> dict:
    row = dict(meta)
    row[key] = value
    body = body or ""
    row["body_content"] = body[:body_limit]
    row["body_truncated"] = len(body) > body_limit
    return row


def load_tasks(ws: Workspace, body_limit: int = BODY_LIMIT) -> tuple[list[dict], list[dict]]:
    """Return (rows, unreadable) for `tasks/*.md`. Rows are gated on the
    reason, never on truthiness, so a file whose frontmatter is an empty
    mapping is a row with only its filename and body."""
    rows: list[dict] = []
    unreadable: list[dict] = []
    if not ws.tasks.is_dir():
        return rows, unreadable
    for task_file in sorted(ws.tasks.glob("*.md")):
        if task_file.name in EXCLUDED_FILENAMES:
            continue
        parsed = read_markdown(task_file)
        if parsed.reason != REASON_OK:
            unreadable.append({"path": _rel(ws, task_file), "reason": parsed.reason})
            continue
        rows.append(_row(parsed.meta, parsed.body, body_limit, "filename", task_file.name))
    return rows, unreadable


def load_projects(ws: Workspace, body_limit: int = BODY_LIMIT) -> tuple[list[dict], list[dict]]:
    """Return (rows, unreadable) for `projects/*/idea.md`. A non-dot folder
    without an `idea.md` is reported `missing`, not ignored."""
    rows: list[dict] = []
    unreadable: list[dict] = []
    if not ws.projects.is_dir():
        return rows, unreadable
    for folder in sorted(ws.projects.iterdir()):
        if not folder.is_dir() or folder.name.startswith("."):
            continue
        idea_file = folder / "idea.md"
        if not idea_file.is_file():
            unreadable.append({"path": _rel(ws, idea_file), "reason": REASON_MISSING})
            continue
        parsed = read_markdown(idea_file)
        if parsed.reason != REASON_OK:
            unreadable.append({"path": _rel(ws, idea_file), "reason": parsed.reason})
            continue
        rows.append(_row(parsed.meta, parsed.body, body_limit, "folder_name", folder.name))
    return rows, unreadable


def update_frontmatter(filepath: Path, updates: dict) -> bool:
    """Merge `updates` into a file's frontmatter and rewrite it.

    Refuses a file whose frontmatter did not parse: rewriting it would replace
    a corrupt-but-recoverable file with the update alone. Returns False and
    logs instead.
    """
    parsed = read_markdown(filepath)
    if parsed.reason != REASON_OK:
        logger.error("Refusing to rewrite %s: frontmatter %s", filepath.name, parsed.reason)
        return False
    meta = dict(parsed.meta)
    meta.update(updates)
    # Write a private temp file beside the real target, then os.replace: a
    # crash or a full disk mid-write leaves the old file whole instead of a
    # truncated one. A symlinked task file is updated at its target, so the
    # link survives. The temp name (`.<name>.*.pmos-tmp`) is gitignored, and a
    # temp file is never left behind on failure.
    target = Path(os.path.realpath(filepath))
    tmp = None
    try:
        yaml_str = yaml.dump(meta, default_flow_style=False, sort_keys=False)
        fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.",
                                        suffix=".pmos-tmp", dir=target.parent)
        tmp = Path(tmp_name)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(f"---\n{yaml_str}---\n{parsed.body}")
        os.chmod(tmp, target.stat().st_mode & 0o7777)
        os.replace(tmp, target)
    except Exception as exc:
        logger.error("Error updating %s: %s", filepath.name, exc)
        if tmp is not None:
            tmp.unlink(missing_ok=True)
        return False
    return True


def _iso(value: Any) -> Any:
    return value.isoformat() if isinstance(value, (datetime, date)) else value


def _dated_name(filename: str, when: datetime) -> str:
    name = Path(filename)
    return f"{name.stem}_{when.strftime('%Y-%m-%d')}{name.suffix}"


def plan_prune(ws: Workspace, days: int, now: datetime) -> dict:
    """What `prune_completed_tasks` would move, and why it could not read the rest.

    Built on `load_tasks`, so the `unreadable` list is identical to the one
    `list_tasks` returns — a corrupt done task is never silently left behind.
    Only candidate rows are stat-ed. The cutoff is measured on file mtime, not
    on any completion date in the frontmatter.
    """
    rows, unreadable = load_tasks(ws)
    cutoff = now - timedelta(days=days)
    would: list[dict] = []
    for row in rows:
        if row.get("status") != "d":
            continue
        task_file = ws.tasks / row["filename"]
        try:
            mtime = datetime.fromtimestamp(task_file.stat().st_mtime)
        except OSError:
            continue  # gone between the read and the stat; nothing to move
        if mtime >= cutoff:
            continue
        dest_name = row["filename"]
        if (ws.archive / dest_name).exists():
            dest_name = _dated_name(dest_name, now)
        would.append({
            "filename": row["filename"],
            "mtime_date": mtime.date().isoformat(),
            "created_date": _iso(row.get("created_date")),
            "due_date": _iso(row.get("due_date")),
            "status": row.get("status"),
            "destination": _rel(ws, ws.archive / dest_name),
        })
    return {
        "days": days,
        "basis": PRUNE_BASIS,
        "cutoff": cutoff.isoformat(timespec="seconds"),
        "would_archive": would,
        "unreadable": unreadable,
    }


def apply_prune(ws: Workspace, plan: dict, now: datetime) -> dict:
    """Move exactly what the plan listed. Never overwrites: when both the
    plain and the dated destination exist the file stays where it is and is
    reported as `collision`."""
    candidates = plan.get("would_archive", [])
    archived: list[str] = []
    skipped: list[dict] = []
    if candidates:
        ws.archive.mkdir(parents=True, exist_ok=True)
    for row in candidates:
        source = ws.tasks / row["filename"]
        if not source.is_file():
            skipped.append({"path": _rel(ws, source), "reason": SKIP_VANISHED})
            continue
        dest = ws.archive / row["filename"]
        if dest.exists():
            dest = ws.archive / _dated_name(row["filename"], now)
            if dest.exists():
                skipped.append({"path": _rel(ws, source), "reason": SKIP_COLLISION})
                continue
        try:
            shutil.move(str(source), str(dest))
        except FileNotFoundError:  # vanished between the check above and the move
            skipped.append({"path": _rel(ws, source), "reason": SKIP_VANISHED})
            continue
        except OSError:
            skipped.append({"path": _rel(ws, source), "reason": SKIP_UNREADABLE})
            continue
        archived.append(row["filename"])
    return {
        "success": True,
        "dry_run": False,
        "days": plan.get("days"),
        "basis": plan.get("basis", PRUNE_BASIS),
        "cutoff": plan.get("cutoff"),
        "archived_count": len(archived),
        "archived_files": archived,
        "skipped": skipped,
        "unreadable": plan.get("unreadable", []),
        "message": (
            f"Archived {len(archived)} done task(s) older than {plan.get('days')} days "
            f"to tasks/archive/; {len(skipped)} skipped."
        ),
    }


def project_artifact_status(ws: Workspace, project_name: str) -> dict:
    """Which pipeline artifacts exist for a project (no frontmatter is read)."""
    project_dir = ws.projects / project_name
    result = {key: (project_dir / filename).exists() for key, filename in PROJECT_ARTIFACTS}
    for key, path_template in KNOWLEDGE_ARTIFACTS:
        result[key] = (ws.base / path_template.format(project=project_name)).exists()
    return result


def determine_next_skill(artifacts: dict) -> Optional[str]:
    """The next required skill given artifact state.

    Pipeline sequence: validate → lean-canvas → gtm-plan → pre-mortem →
    user-stories. `/competitive-analysis` is optional and not a gate.
    """
    if not artifacts.get("idea"):
        return None
    if not artifacts.get("validation_brief"):
        return "/validate-project"
    if not artifacts.get("lean_canvas"):
        return "/lean-canvas"
    if not artifacts.get("gtm_plan"):
        return "/gtm-plan"
    if not artifacts.get("pre_mortem"):
        return "/pre-mortem"
    if not artifacts.get("user_stories"):
        return "/user-stories"
    return None  # Pipeline complete


# ─── Dedup helpers ──────────────────────────────────────────────────

def calculate_similarity(text1: str, text2: str) -> float:
    """Similarity between two strings (0-1 score)"""
    return SequenceMatcher(None, text1.lower(), text2.lower()).ratio()


def extract_keywords(text: str) -> set:
    """Meaningful keywords from text"""
    stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to',
                  'for', 'with', 'from', 'up', 'out', 'is', 'it', 'of', 'my'}
    words = re.findall(r'\b\w+\b', text.lower())
    return {w for w in words if w not in stop_words and len(w) > 2}


def find_similar_items(item: str, existing: list, title_key: str = 'title',
                       source_label: str = 'tasks/', config: dict = DEDUP_CONFIG) -> list:
    """Find items similar to the given text"""
    similar = []
    item_keywords = extract_keywords(item)

    for entry in existing:
        if entry.get('status') == 'd':
            continue
        title = entry.get(title_key, '')
        if not isinstance(title, str):
            # A blank (`title:`) or structured title compares as its text
            # instead of failing the whole call.
            title = _one_line(title)
        title_similarity = calculate_similarity(item, title)
        task_keywords = extract_keywords(title)
        if item_keywords and task_keywords:
            keyword_overlap = len(item_keywords & task_keywords) / len(item_keywords | task_keywords)
        else:
            keyword_overlap = 0

        similarity_score = (title_similarity * 0.7) + (keyword_overlap * 0.3)

        if similarity_score >= config['similarity_threshold']:
            similar.append({
                'title': title,
                'source': source_label,
                'filename': entry.get('filename', entry.get('folder_name', '')),
                'category': entry.get('category', ''),
                'status': entry.get('status', entry.get('project_status', '')),
                'similarity_score': round(similarity_score, 2)
            })

    similar.sort(key=lambda x: x['similarity_score'], reverse=True)
    return similar[:3]


def is_ambiguous(item: str) -> bool:
    """Whether an item is too vague to create from"""
    vague_patterns = [
        r'^(fix|update|improve|check|review|look at|work on)\s+(the|a|an)?\s*\w+$',
        r'^\w+\s+(stuff|thing|issue|problem)$',
        r'^(follow up|reach out|contact|email)$',
        r'^(investigate|research|explore)\s*\w{0,20}$',
    ]
    item_lower = item.lower().strip()
    if len(item_lower.split()) <= 2:
        return True
    for pattern in vague_patterns:
        if re.match(pattern, item_lower):
            return True
    return False


def generate_clarification_questions(item: str) -> list:
    """Clarification questions for an ambiguous item"""
    questions = []
    item_lower = item.lower()
    if any(w in item_lower for w in ['fix', 'bug', 'error', 'issue']):
        questions.append("Which specific bug or error? Can you provide more details?")
    if any(w in item_lower for w in ['update', 'improve', 'refactor']):
        questions.append("What specific aspects need updating/improvement?")
    if any(w in item_lower for w in ['email', 'contact', 'reach out', 'follow up']):
        questions.append("Who should be contacted and what's the purpose?")
    if any(w in item_lower for w in ['research', 'investigate', 'explore']):
        questions.append("What specific questions need to be answered?")
    if not questions:
        questions.append("Can you provide more specific details about what needs to be done?")
    return questions


# ─── Builder section ────────────────────────────────────────────────

def consent_given(value: Any) -> bool:
    """True only for the JSON boolean `true`. A host that flattens the flag to
    the string "true" or to 1 has not carried consent, so nothing moves."""
    return value is True


def _echo_confirm(value: Any) -> Any:
    """What the tool received for `confirm`, JSON-safe, so a caller can see
    why it got a preview instead of retrying forever."""
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return value[:20]
    return type(value).__name__


def validate_days(value: Any) -> tuple[Optional[int], Optional[dict]]:
    """Return (days, None) or (None, preview-shaped error) — a bad `days`
    never becomes a transport error and never reaches the filesystem."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None, {
            "dry_run": True,
            "error": "invalid-days",
            "days": None,
            "basis": PRUNE_BASIS,
            "cutoff": None,
            "confirm_received": None,
            "would_archive": [],
            "unreadable": [],
            "message": ("`days` must be a non-negative JSON integer (30, not \"30\"). "
                        "Nothing was read and nothing moved."),
        }
    return value, None


def _is_number(value: Any) -> bool:
    """A finite int or float. `.nan` and `.inf` parse as floats but would
    poison a sum and serialize as invalid JSON; an integer too large for a
    float (a 311-digit estimate) would raise OverflowError in any sum that
    meets a float, so it is not a number either."""
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _non_finite(value: Any) -> bool:
    return isinstance(value, float) and not math.isfinite(value)


def _is_blank(value: Any) -> bool:
    return value is None or value == ""


# A JSON object key must be a string, number, boolean or null, and a Counter
# key must be hashable: a list, a map or a date in a counted field is left
# out of the count (unusable_values lists it).
_COUNTABLE = (str, int, float, bool, type(None))


def tally(rows: list[dict], field: str, default: Any) -> dict:
    """Count `rows` by `field` (`default` when the key is absent), skipping
    values that cannot be a JSON key: a list, a map, a date, and a float that
    is not finite (`.nan` would be a fresh key per row, written `NaN`). Keys
    are their JSON text, so `1` and `"1"` (or `true` and `"true"`) are one
    count, as a parser would read them, never two duplicate keys."""
    return dict(Counter(v if isinstance(v, str) else json.dumps(v)
                        for v in (r.get(field, default) for r in rows)
                        if isinstance(v, _COUNTABLE) and not _non_finite(v)))


def json_safe(value: Any) -> Any:
    """The value as strict JSON can carry it: a float that is not finite
    becomes null (`NaN` and `Infinity` are not JSON), a date or datetime its
    ISO text, a map key that JSON cannot use its text, a tuple or set a list,
    and any other non-JSON scalar (bytes from `!!binary`) its text. Applied at
    the response boundary, so the builders still see the raw value and name
    it under `unusable`."""
    if isinstance(value, dict):
        return {_json_key(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [json_safe(v) for v in value]
    if _non_finite(value):
        return None
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, (str, int, float, bool, type(None))):
        return value
    return str(value)


def _json_key(key: Any) -> Any:
    if isinstance(key, (str, int, bool, type(None))) or (
            isinstance(key, float) and math.isfinite(key)):
        return key
    if isinstance(key, (datetime, date)):
        return key.isoformat()
    return str(key)


def to_json(result: Any) -> str:
    """Serialize a builder's result the way the MCP server sends it: strict
    JSON (`allow_nan=False`), two-space indent."""
    return json.dumps(json_safe(result), indent=2, allow_nan=False)


def _row_path(row: dict, kind: str) -> str:
    """The file a row came from. `kind` is which loader built the rows; the
    loader's key (`filename` or `folder_name`) overrides any frontmatter key
    of that name, so a file can never move its own diagnostic path."""
    if kind == "tasks":
        return f"tasks/{row['filename']}"
    return f"projects/{row['folder_name']}/idea.md"


def unusable_values(rows: list[dict], fields: dict, kind: str) -> list[dict]:
    """`{path, field, reason}` for every value a count would otherwise file
    under a default or a bucket nobody reads. Tokens only: the value itself
    never travels, like `unreadable`. `kind` is "tasks" or "projects"."""
    out = []
    for row in rows:
        for field, (vocab, required) in fields.items():
            if field not in row or _is_blank(row[field]):
                if required:
                    out.append({"path": _row_path(row, kind), "field": field,
                                "reason": UNUSABLE_MISSING})
                continue
            value = row[field]
            if vocab is None:
                ok = _is_number(value)
                reason = UNUSABLE_NUMBER
            else:
                ok = isinstance(value, str) and value in vocab
                reason = UNUSABLE_VOCABULARY
            if not ok:
                out.append({"path": _row_path(row, kind), "field": field, "reason": reason})
    return out


def apply_filters(rows: list[dict], args: dict, filters: dict) -> tuple[list[dict], dict]:
    """Filter rows by comma-separated argument values and name every value
    outside the field's vocabulary. Only an absent key, null or "" means no
    filter. Any other value that is not a string (including [], 0, false and
    {}) matches nothing and is named by its type; a string with no value
    between its commas (" , ") matches nothing and is named `<empty>`."""
    unknown: dict[str, list[str]] = {}
    for key, vocab in filters.items():
        raw = args.get(key)
        if raw is None or raw == "":
            continue
        if not isinstance(raw, str):
            unknown[key] = [f"<not a string: {type(raw).__name__}>"]
            rows = []
            continue
        wanted = [v.strip() for v in raw.split(',') if v.strip()]
        if not wanted:
            unknown[key] = ["<empty>"]
            rows = []
            continue
        bad = [v for v in wanted if v not in vocab]
        if bad:
            unknown[key] = bad
        rows = [r for r in rows if r.get(key) in wanted]
    return rows, unknown


def _one_line(value: Any) -> str:
    if value is None:
        return ""
    return " ".join(re.sub(r"[\x00-\x1f\x7f]", " ", str(value)).split())


def with_outcome(row: dict) -> dict:
    """Every outcome key present, so a reader can test `outcome_kind` without
    guessing at absence. Additive only: a key the file does not set becomes
    "" (so does a blank one, which YAML reads as null), a key it sets keeps
    its type and text, and the one-line form of `outcome` rides under its own
    key, `outcome_one_line`, unless the file sets that key itself."""
    out = dict(row)
    for field in OUTCOME_FIELDS:
        if out.get(field) is None:  # absent, or a blank `outcome_kind:`
            out[field] = ""
    if out.get("outcome_one_line") is None:  # a value the file sets is kept
        out["outcome_one_line"] = _one_line(row.get("outcome"))
    return out


def _asks_for_done(status_filter: Any) -> bool:
    """A status filter that names `d` asks for done tasks, so it includes
    them without `include_done` (a filter of `d` alone would otherwise always
    return nothing)."""
    return isinstance(status_filter, str) and "d" in (
        v.strip() for v in status_filter.split(","))


def tool_list_tasks(ws: Workspace, args: dict) -> dict:
    tasks, unreadable = load_tasks(ws)
    unusable = unusable_values(tasks, TASK_FIELDS, "tasks")
    if not (args.get('include_done', False) or _asks_for_done(args.get('status'))):
        tasks = [t for t in tasks if t.get('status') != 'd']
    tasks, unknown = apply_filters(tasks, args, TASK_FILTERS)
    return {
        "tasks": tasks,
        "count": len(tasks),
        "body_limit": BODY_LIMIT,
        "unreadable": unreadable,
        "unusable": unusable,
        "unknown_filter_values": unknown,
        "filters_applied": args,
    }


def tool_get_task_summary(ws: Workspace, args: dict) -> dict:
    tasks, unreadable = load_tasks(ws)
    active = [t for t in tasks if t.get('status') != 'd']

    # A non-numeric or non-finite estimate is listed under `unusable` and adds
    # nothing, instead of failing the whole call; a missing or blank one keeps
    # its 30 minutes.
    def minutes(t: dict) -> Any:
        value = t.get('estimated_time')
        return 30 if _is_blank(value) else value

    time_by_priority = {}
    for p in ['P0', 'P1', 'P2', 'P3']:
        try:
            mins = sum(minutes(t) for t in active
                       if t.get('priority') == p and _is_number(minutes(t)))
            hours = round(mins / 60, 1)
        except OverflowError:  # integers each in float range, summed past it
            mins = hours = None
        if _non_finite(mins):  # floats each finite, summed to inf
            mins = hours = None
        time_by_priority[p] = {"total_minutes": mins, "total_hours": hours}

    return {
        "total_tasks": len(tasks),
        "active_tasks": len(active),
        "by_priority": tally(active, 'priority', 'P2'),
        "by_category": tally(active, 'category', 'other'),
        "by_status": tally(tasks, 'status', 'n'),
        "time_by_priority": time_by_priority,
        "unreadable": unreadable,
        "unusable": unusable_values(tasks, TASK_FIELDS, "tasks"),
    }


def tool_check_priority_limits(ws: Workspace, args: dict) -> dict:
    rows, unreadable = load_tasks(ws)
    tasks = [t for t in rows if t.get('status') != 'd']
    by_priority = tally(tasks, 'priority', 'P2')
    thresholds = {'P0': 3, 'P1': 7}
    alerts = []
    uncertain = []
    for p, limit in thresholds.items():
        count = by_priority.get(p, 0)
        if count > limit:
            alert = f"{p} has {count} tasks (limit: {limit})"
            alerts.append(alert)
            # A task counts as open unless its status is exactly `d`. When
            # the tasks whose status is missing or outside the vocabulary
            # (`done`) could bring the count to the limit, the alert rests on
            # them: resolve those statuses before acting on it.
            invalid = sum(1 for t in tasks if t.get('priority', 'P2') == p
                          and t.get('status') not in TASK_STATUSES)
            if invalid and count - invalid <= limit:
                uncertain.append({"alert": alert, "priority": p, "count": count,
                                  "limit": limit, "invalid_status": invalid})
    return {
        "priority_counts": by_priority,
        "alerts": alerts,
        "alerts_uncertain": uncertain,
        "balanced": len(alerts) == 0,
        "unreadable": unreadable,
        # A task counts as open unless its status is exactly `d`, so a status
        # outside the vocabulary (`done`) is named here: it may be inflating
        # a count that raised an alert.
        "unusable": unusable_values(tasks, {"priority": TASK_FIELDS["priority"],
                                            "status": TASK_FIELDS["status"]}, "tasks"),
    }


def tool_prune_completed_tasks(ws: Workspace, args: dict) -> dict:
    """Preview by default; move only on the JSON boolean `confirm: true`.

    Two gates: the declared schema rejects a non-boolean `confirm` before the
    handler runs, and `consent_given` rejects it again here for direct callers
    and for any runtime with schema validation off.
    """
    confirm = args.get('confirm')
    days, error = validate_days(args.get('days', 30))
    if error is not None:
        error["confirm_received"] = _echo_confirm(confirm)
        return error
    now = datetime.now()
    plan = plan_prune(ws, days, now)
    if consent_given(confirm):
        result = apply_prune(ws, plan, now)
        result["confirm_received"] = True
        return result
    why = "absent" if confirm is None else "not the JSON boolean true"
    return {
        "dry_run": True,
        "days": days,
        "basis": PRUNE_BASIS,
        "cutoff": plan["cutoff"],
        "confirm_received": _echo_confirm(confirm),
        "would_archive": plan["would_archive"],
        "unreadable": plan["unreadable"],
        "message": (
            f"Preview only — nothing moved, and tasks/archive/ was not created: `confirm` was {why}. "
            f"{len(plan['would_archive'])} done task(s) older than {days} days (measured on file "
            "modification time) would move. Show this list to the owner and call again with "
            "confirm: true only after they say yes."
        ),
    }


def tool_list_projects(ws: Workspace, args: dict) -> dict:
    projects, unreadable = load_projects(ws)
    unusable = unusable_values(projects, PROJECT_FIELDS, "projects")
    projects, unknown = apply_filters(projects, args, PROJECT_FILTERS)
    return {
        "projects": [with_outcome(p) for p in projects],
        "count": len(projects),
        "body_limit": BODY_LIMIT,
        "unreadable": unreadable,
        "unusable": unusable,
        "unknown_filter_values": unknown,
        "filters_applied": args,
    }


def tool_get_pipeline_status(ws: Workspace, args: dict) -> dict:
    projects, unreadable = load_projects(ws)
    by_stage = tally(projects, 'project_status', 'idea')
    ordered = {stage: by_stage.get(stage, 0) for stage in PIPELINE_STAGES}
    # Archived projects by how they ended; "unrecorded" for one archived
    # before the outcome fields existed or without them.
    outcomes = Counter(_one_line(p.get('outcome_kind')) or "unrecorded"
                       for p in projects if p.get('project_status') == 'archived')
    return {
        "pipeline": ordered,
        "total": len(projects),
        "active_pipeline": sum(ordered.get(s, 0) for s in ['evaluating', 'ready', 'active']),
        "archived_by_outcome": dict(outcomes),
        "unreadable": unreadable,
        # An `outcome_kind` outside the vocabulary is still counted under its
        # own text in `archived_by_outcome`, and named here.
        "unusable": unusable_values(projects, {
            "project_status": PROJECT_FIELDS["project_status"],
            "outcome_kind": PROJECT_FIELDS["outcome_kind"]}, "projects"),
    }


def tool_get_project_summary(ws: Workspace, args: dict) -> dict:
    projects, unreadable = load_projects(ws)
    by_status = tally(projects, 'project_status', 'idea')
    by_category = tally(projects, 'category', 'other')
    by_priority = tally(projects, 'priority', 'P2')

    artifact_counts = Counter()
    for p in projects:
        folder = p.get('folder_name', '')
        if folder:
            for key, exists in project_artifact_status(ws, folder).items():
                if exists:
                    artifact_counts[key] += 1

    return {
        "total": len(projects),
        "by_status": by_status,
        "by_category": by_category,
        "by_priority": by_priority,
        "artifact_coverage": dict(artifact_counts),
        "unreadable": unreadable,
        "unusable": unusable_values(projects, PROJECT_FIELDS, "projects"),
    }


def tool_get_system_status(ws: Workspace, args: dict) -> dict:
    all_tasks, task_unreadable = load_tasks(ws)
    active_tasks = [t for t in all_tasks if t.get('status') != 'd']
    all_projects, project_unreadable = load_projects(ws)

    priority_counts = tally([t for t in active_tasks if 'priority' in t], 'priority', None)
    task_status_counts = tally([t for t in active_tasks if 'status' in t], 'status', None)
    project_status_counts = tally(all_projects, 'project_status', 'idea')

    backlog_items = 0
    backlog_file = ws.base / 'BACKLOG.md'
    if backlog_file.exists():
        content = backlog_file.read_text(encoding='utf-8', errors='replace').strip()
        if content and content != 'all done!':
            backlog_items = len([l for l in content.split('\n') if l.strip().startswith('-')])

    hour = datetime.now().hour
    time_insights = []
    if 9 <= hour < 12:
        time_insights.append("Morning — ideal for outreach and communication tasks")
    elif 14 <= hour < 17:
        time_insights.append("Afternoon — good for deep work (building, writing, analysis)")
    elif hour >= 17:
        time_insights.append("End of day — quick admin tasks or planning tomorrow")

    return {
        "tasks": {"total": len(all_tasks), "active": len(active_tasks),
                  "by_priority": priority_counts, "by_status": task_status_counts},
        "projects": {"total": len(all_projects), "by_status": project_status_counts},
        "backlog_items": backlog_items,
        "time_insights": time_insights,
        "unreadable": task_unreadable + project_unreadable,
        "unusable": (unusable_values(all_tasks, TASK_FIELDS, "tasks")
                     + unusable_values(all_projects, PROJECT_FIELDS, "projects")),
        "timestamp": datetime.now().isoformat(),
    }


def tool_process_backlog_with_dedup(ws: Workspace, args: dict) -> dict:
    existing_tasks, task_unreadable = load_tasks(ws)
    existing_projects, project_unreadable = load_projects(ws)
    unreadable = task_unreadable + project_unreadable

    items = args.get('items', [])
    if not isinstance(items, list):
        # A bare string would otherwise be walked character by character.
        return {"error": "`items` must be a list of strings", "unreadable": unreadable}
    if not items:
        return {"error": "No items provided to process", "unreadable": unreadable}
    skipped_items = [i for i, item in enumerate(items) if not isinstance(item, str)]
    items = [item for item in items if isinstance(item, str)]

    result = {
        "new_tasks": [],
        "potential_duplicates": [],
        "needs_clarification": [],
        "unreadable": unreadable,
        "skipped_items": skipped_items,
        "summary": {},
    }

    for item in items:
        # Check against BOTH tasks and projects
        similar_tasks = find_similar_items(item, existing_tasks, 'title', 'tasks/')
        similar_projects = find_similar_items(item, existing_projects, 'title', 'projects/')
        all_similar = sorted(similar_tasks + similar_projects,
                             key=lambda x: x['similarity_score'], reverse=True)[:3]

        if all_similar:
            result["potential_duplicates"].append({
                "item": item,
                "similar": all_similar,
                "recommended_action": "merge" if all_similar[0]['similarity_score'] > 0.8 else "review"
            })
        elif is_ambiguous(item):
            result["needs_clarification"].append({
                "item": item,
                "questions": generate_clarification_questions(item),
            })
        else:
            result["new_tasks"].append({
                "item": item,
                "ready_to_create": True
            })

    result["summary"] = {
        "total_items": len(items),
        "new_tasks": len(result["new_tasks"]),
        "duplicates_found": len(result["potential_duplicates"]),
        "needs_clarification": len(result["needs_clarification"]),
    }
    return result
