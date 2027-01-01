#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Measure which skill a plain request reaches.

Each request in core/evals/routing/cases.yaml goes to Claude Code a few times,
in a throwaway copy of the product with a made-up workspace. The first skill
the session calls is the outcome, and the session ends there, so no skill runs.

Usage:
    uv run core/scripts/routing_eval.py run     [--model M] [--runs 3] [--cap 300]
                                                [--jobs 3] [--timeout 180]
                                                [--case ID ...] [--log FILE]
    uv run core/scripts/routing_eval.py report  [--model M] [--log FILE]
                                                [--out FILE.md] [--json FILE.json]

`run` spends model usage: one session per request and run, up to --cap lines in
the log. It needs `claude` (signed in) and `uv`. The log (default
logs/routing-eval.jsonl, ignored by git) is the budget and the memory: a second
`run` with the same log starts only what is missing for the current model, skills
and requests. `report` reads the log and starts nothing.

Exit 0: every request has its runs. Exit 1: some are missing (the cap, a limit,
errors, or a session that was not a plain PM OS session). Exit 2: a usage error.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
from collections import Counter, defaultdict, deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timezone
from pathlib import Path

import yaml

from workspace import read_markdown

_env_root = os.environ.get("PERSONAL_OS_ROOT", "").strip()
ROOT = Path(_env_root).resolve() if _env_root else Path(__file__).resolve().parents[2]
EVALS = "core/evals/routing"

MODEL = "claude-sonnet-5-6"
RUNS = 3
CAP = 300
MAX_TURNS = 4
# So many errors in a row mean the next session fails too.
ERRORS_IN_A_ROW = 5
SERVER = "manager-ai"
GIT_TIMEOUT = 60
# A cold cache downloads the MCP server's dependencies.
UV_TIMEOUT = 300

# What a user's clone holds, minus what would change the measurement (hooks and
# settings, the maintenance ledger, every file that knows the expected answers) and
# minus the user's own files: of the personal folders only the templates are named.
STAGED = (".claude/agents/", ".claude/commands/", ".claude/skills/", "core/", "docs/", "examples/",
          "knowledge/README.md", "knowledge/people/_template.md", "library/README.md",
          "projects/README.md", "tasks/README.md", ".gitignore", "CONTRIBUTING.md",
          "GOALS.example.md", "LICENSE", "README.md", "SECURITY.md", "package.json", "setup.sh")
NOT_STAGED = ("core/evals/", "core/scripts/tests/", "core/scripts/routing_eval.py", "docs/ledger/",
              "docs/app-AGENTS.md", "docs/app-CLAUDE.md")
# What decides the routing; a change here makes earlier runs stale.
DECIDES = (".claude/", "AGENTS.md", "CLAUDE.md", "core/mcp/", "core/scripts/workspace.py")

SIGN_IN = ("CLAUDE_CONFIG_DIR", "CLAUDE_CODE_OAUTH_TOKEN")
SWITCHES = {"CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "CLAUDE_CODE_DISABLE_ARTIFACT": "1",
            "ENABLE_CLAUDEAI_MCP_SERVERS": "false", "DISABLE_AUTOUPDATER": "1"}
# Set by a parent session or a user's install; each would change what a session sees.
DROPPED = ("MCP_CONNECTION_NONBLOCKING", "MANAGER_AI_BASE_DIR")
# Claude Code's own skills. A user may have one of the same name, and the list
# shows a name only. A name missing here stops the batch, it never hides a leak.
BUNDLED = {"batch", "claude-api", "claude-approvals", "code-review", "dataviz", "debug", "deep-research",
           "design-sync", "doctor", "eval-builder", "fewer-permission-prompts", "loop", "plugin-authoring",
           "run", "run-skill-generator", "schedule", "simplify", "update-config", "verify",
           "workflow-authoring"}
# Error categories that the next session would meet too.
STOPPING = {"authentication_failed", "oauth_org_not_allowed", "account_on_hold", "billing_error",
            "rate_limit", "model_not_found", "cloud_credential_error"}
OVER_BUDGET = "Skill listing over budget"


class UsageError(Exception):
    """The command cannot start; the message says what to change."""


# ── the cases ──────────────────────────────────────────────────────────────

def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower())


def skill_descriptions(root: Path) -> dict[str, str]:
    return {p.parent.name: read_markdown(p).meta["description"]
            for p in sorted(root.glob(".claude/skills/*/SKILL.md"))}


def giveaways(prompt: str, skill: str, description: str) -> list[str]:
    """Why this request would prove only that a description matches itself."""
    said = f" {' '.join(words(prompt))} "
    if f" {' '.join(words(skill))} " in said:
        return ["names its skill"]
    phrases = []
    for quoted in re.findall(r'"([^"]+)"', description):
        # "is X worth building": the parts around the placeholder count.
        parts = [" ".join(words(p)) for p in re.split(r"\b[XY]\b", quoted)]
        phrases += [p for p in parts if p and (len(parts) == 1 or " " in p)]
    told = words(description)
    phrases += [" ".join(told[i:i + 4]) for i in range(len(told) - 3)]
    return next(([f'repeats "{p}"'] for p in phrases if f" {p} " in said), [])


def case_problems(cases: list[dict], descriptions: dict[str, str]) -> list[str]:
    problems, seen = [], set()
    for case in cases:
        name = case["id"]
        if name in seen:
            problems.append(f"{name}: the id is used twice")
        seen.add(name)
        skills = [case["expect"], *case.get("accept", []), case.get("rival", "none")]
        problems += [f"{name}: no skill named {s}" for s in skills if s != "none" and s not in descriptions]
        if case["expect"] in descriptions:
            problems += [f"{name}: the request {why}"
                         for why in giveaways(case["prompt"], case["expect"], descriptions[case["expect"]])]
    return problems


def load_cases(root: Path) -> dict:
    data = yaml.safe_load((root / EVALS / "cases.yaml").read_text(encoding="utf-8"))
    problems = case_problems(data["cases"], skill_descriptions(root))
    if problems:
        raise UsageError("cases.yaml needs a fix first:\n  " + "\n  ".join(problems))
    return data


# ── the stage ──────────────────────────────────────────────────────────────

def stage_files(root: Path) -> dict[str, bytes]:
    """The product as a user's clone holds it, plus the made-up workspace.

    Only files git tracks are read, and STAGED names none that a user fills in,
    so a contributor's own goals, tasks and notes never reach a session."""
    listed = tool_output(["git", "ls-files", "-z"], root, GIT_TIMEOUT)
    files = {rel: (root / rel).read_bytes() for rel in listed.split("\0")
             if rel.startswith(STAGED) and not rel.startswith(NOT_STAGED) and (root / rel).is_file()}
    unknown = [s for s in skill_descriptions(root) if f".claude/skills/{s}/SKILL.md" not in files]
    if unknown:
        raise UsageError(f"git does not track the skill {', '.join(unknown)}; `git add` it first")
    for name in ("AGENTS.md", "CLAUDE.md"):
        # The maintainer's tree keeps the published manuals under docs/.
        published = root / "docs" / f"app-{name}"
        files[name] = (published if published.is_file() else root / name).read_bytes()
    workspace = yaml.safe_load((root / EVALS / "workspace.yaml").read_text(encoding="utf-8"))["files"]
    outside = [rel for rel in workspace if Path(rel).is_absolute() or ".." in Path(rel).parts]
    if outside:
        raise UsageError(f"workspace.yaml may only name files inside the workspace, not {', '.join(outside)}")
    files.update({rel: text.encode("utf-8") for rel, text in workspace.items()})
    return files


def tool_output(command: list[str], cwd: Path, seconds: int) -> str:
    """Run a helper command, without the GIT_* variables a hook sets: they would
    point git at the parent's repository instead of `cwd`."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    shown = f"`{' '.join(command)}`"
    try:
        return subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True,
                              timeout=seconds, check=True).stdout
    except subprocess.TimeoutExpired:
        raise UsageError(f"{shown} did not finish within {seconds} s; run it again, or check why "
                         f"{command[0]} hangs") from None
    except (OSError, subprocess.SubprocessError) as exc:
        raise UsageError(f"{shown} failed: {(getattr(exc, 'stderr', None) or str(exc)).strip()}") from exc


def case_digests(root: Path, cases: list[dict], files: dict[str, bytes]) -> dict[str, str]:
    shared = hashlib.sha256((root / EVALS / "workspace.yaml").read_bytes())
    for rel in sorted(files):
        if rel.startswith(DECIDES):
            shared.update(rel.encode() + b"\0" + files[rel] + b"\0")
    return {c["id"]: hashlib.sha256(shared.digest() + json.dumps(c, sort_keys=True).encode()).hexdigest()[:16]
            for c in cases}


def build_stage(files: dict[str, bytes], into: Path) -> tuple[Path, Path]:
    """Write the stage and the MCP config; return both paths."""
    stage = into / "pm-operating-system"
    for rel, data in files.items():
        path = stage / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    config = into / "mcp.json"
    config.write_text(json.dumps({"mcpServers": {SERVER: {
        "command": "uv", "args": ["--directory", "./core/mcp", "run", "server.py"],
        "env": {"MANAGER_AI_BASE_DIR": str(stage)}}}}), encoding="utf-8")
    # A repository of its own, like a clone: Claude Code stops looking for project
    # files at its root. The server's environment is built once, not per session.
    git = ["git", "-c", "user.name=stage", "-c", "user.email=stage@localhost", "-c", "commit.gpgsign=false",
           "-c", "core.hooksPath=/dev/null"]
    for command, seconds in ((["git", "init", "-q"], GIT_TIMEOUT), (["git", "add", "-A"], GIT_TIMEOUT),
                             ([*git, "commit", "-qm", "PM Operating System"], GIT_TIMEOUT),
                             (["uv", "--directory", "core/mcp", "sync", "--frozen", "--quiet"], UV_TIMEOUT)):
        tool_output(command, stage, seconds)
    return stage, config


# ── one session ────────────────────────────────────────────────────────────

def own_names() -> set[str]:
    """Skills and commands of the user's own configuration, which a measured
    session must not see."""
    config = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    return {p.name for p in config.glob("skills/*")} | {p.stem for p in config.glob("commands/**/*.md")}


def isolation_problem(init: dict, skills: set[str], own: set[str]) -> str | None:
    listed = set(init.get("skills", []))
    servers = {s["name"]: s.get("status") for s in init.get("mcp_servers", [])}
    found = {
        "PM OS skills missing": skills - listed,
        # Claude Code lists its own parts as plugins with the path "builtin".
        "plugins loaded": {p["name"] for p in init.get("plugins", []) if p.get("path") != "builtin"},
        "plugin skills listed": {s for s in listed if ":" in s},
        "skills of the user's own configuration listed": (listed & own) - skills - BUNDLED,
        "other MCP servers loaded": set(servers) - {SERVER},
        f"{SERVER} server not connected": {SERVER} - {n for n, status in servers.items() if status == "connected"},
    }
    return "; ".join(f"{what}: {', '.join(sorted(names))}" for what, names in found.items() if names) or None


def read_session(lines, skills: set[str], own: set[str]) -> dict:
    """The outcome of one `stream-json` session: what the first skill call was.

    Stops reading at the decision, so a live session can be ended there. Nothing
    counts as an answer before the start event has passed the isolation check,
    or after an event that arrived damaged."""
    got = {"outcome": "error", "stop": False, "detail": "the session ended without a result",
           "version": None, "others": [], "turns": 0, "tokens": 0}
    usage: dict[str, int] = {}
    opened = failure = None
    isolated = False

    def end(outcome: str, detail: str | None = None, stop: bool = False) -> dict:
        return {**got, "outcome": outcome, "detail": detail, "stop": stop,
                "turns": len(usage), "tokens": sum(usage.values())}

    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            if line.lstrip().startswith("{"):
                return end("error", "Claude Code sent a damaged event")
            continue
        kind = event.get("type")
        if kind == "system" and event.get("subtype") == "init":
            got["version"] = event.get("claude_code_version")
            problem = isolation_problem(event, skills, own)
            if problem:
                return end("error", f"not a plain PM OS session: {problem}", stop=True)
            isolated = True
            # Only now: the report prints these names, and a rejected session may hold private ones.
            got["others"] = sorted(set(event.get("skills", [])) - skills)
        elif kind == "system" and event.get("subtype") == "api_retry":
            failure = event.get("error")
        elif kind == "assistant":
            failure = event.get("error")
            message = event["message"]
            spent = message.get("usage", {})
            usage[message["id"]] = sum(spent.get(k) or 0 for k in (
                "input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"))
            for block in message["content"]:
                if block.get("type") != "tool_use":
                    continue
                if not isolated:
                    return end("error", "the session started without its start event")
                given = block.get("input", {})
                if block["name"] == "Skill":
                    name = str(given.get("skill", "")).lstrip("/")
                    return end(f"skill:{name}" if name in skills else f"other:{name}")
                if block["name"] in ("Agent", "Task"):
                    return end(f"agent:{given.get('subagent_type', 'general-purpose')}")
                if block["name"] in ("Read", "Bash") and opened is None:
                    seen = re.search(r"skills/([\w-]+)/SKILL\.md", json.dumps(given))
                    opened = seen and seen.group(1)
        elif kind == "result":
            if event.get("is_error") and (failure or event.get("subtype") != "error_max_turns"):
                failure = failure or event.get("subtype")
                break
            if not isolated:
                break
            return end(f"opened:{opened}" if opened else "none")
    if failure:
        return end("error", f"Claude Code reported {failure}", stop=failure in STOPPING)
    return end("error", got["detail"])


def session_env() -> dict[str, str]:
    kept = {k: v for k, v in os.environ.items()
            if (not k.startswith("CLAUDE") or k in SIGN_IN) and k not in DROPPED}
    return {**kept, **SWITCHES}


class Sessions:
    """The live sessions of a batch. Each leads its own process group, so ending
    one ends what it started; after `end_all` none can start."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.live: set[subprocess.Popen] = set()
        self.closed = False

    def start(self, command: list[str], **options) -> subprocess.Popen:
        with self.lock:
            if self.closed:
                raise InterruptedError("the batch is ending")
            proc = subprocess.Popen(command, start_new_session=True, **options)
            self.live.add(proc)
            return proc

    def end(self, proc: subprocess.Popen) -> None:
        signal_group(proc, signal.SIGTERM)
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass
        signal_group(proc, signal.SIGKILL)
        proc.wait(timeout=10)
        proc.stdout.close()
        with self.lock:
            self.live.discard(proc)

    def end_all(self) -> None:
        with self.lock:
            self.closed = True
            for proc in self.live:
                signal_group(proc, signal.SIGKILL)


def signal_group(proc: subprocess.Popen, sent: signal.Signals) -> None:
    try:
        os.killpg(proc.pid, sent)
    except (ProcessLookupError, PermissionError):
        pass  # the group is gone (macOS reports a finished one as not permitted)


def run_session(prompt: str, model: str, stage: Path, config: Path, skills: set[str], own: set[str],
                timeout: float, sessions: Sessions) -> dict:
    with tempfile.TemporaryDirectory(prefix="pm-os-routing-log-") as tmp:
        debug, errors = Path(tmp) / "debug.txt", Path(tmp) / "stderr.txt"
        with errors.open("w") as stderr:
            proc = sessions.start(
                ["claude", "-p", "--output-format", "stream-json", "--verbose", "--model", model,
                 "--max-turns", str(MAX_TURNS), "--permission-mode", "dontAsk", "--setting-sources", "project",
                 "--strict-mcp-config", "--mcp-config", str(config), "--no-session-persistence",
                 "--debug-file", str(debug)],
                cwd=stage, env=session_env(), text=True, encoding="utf-8", errors="replace",
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr)
        late = threading.Event()
        timer = threading.Timer(timeout, lambda: (late.set(), signal_group(proc, signal.SIGKILL)))
        timer.start()
        try:
            try:
                proc.stdin.write(prompt)
                proc.stdin.close()
            except BrokenPipeError:
                pass  # it ended before reading; its error output says why
            got = read_session(proc.stdout, skills, own)
        finally:
            timer.cancel()
            sessions.end(proc)
        if late.is_set() and not got["stop"]:
            got.update(outcome="error", detail=f"no answer within {timeout:g} s")
        elif got["outcome"] == "error" and got["version"] is None:
            said = errors.read_text(encoding="utf-8", errors="replace").strip()
            got["detail"] = said.splitlines()[-1][:300] if said else got["detail"]
        # None: nothing to read, so nothing is known.
        logged = debug.read_text(encoding="utf-8", errors="replace") if debug.is_file() else ""
        got["over_budget"] = OVER_BUDGET in logged if logged else None
        return got


# ── the log ────────────────────────────────────────────────────────────────

def read_log(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.tmp{os.getpid()}")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def write_log(path: Path, log: list[dict]) -> None:
    write_atomic(path, "".join(json.dumps(line) + "\n" for line in log))


def current(log: list[dict], model: str, digests: dict[str, str]) -> list[dict]:
    """The lines measured with this model, these skills and this request text."""
    return [x for x in log if x["model"] == model and digests.get(x["case"]) == x["digest"]]


def is_valid(line: dict) -> bool:
    return line["outcome"] not in (None, "error")


def missing(cases: list[dict], runs: int, lines: list[dict]) -> list[tuple[int, dict]]:
    """The runs without a valid outcome: every request once before any request
    twice, so a stopped batch is even."""
    done = {(x["case"], x["run"]) for x in lines if is_valid(x)}
    return [(n, c) for n in range(1, runs + 1) for c in cases if (c["id"], n) not in done]


# ── run ────────────────────────────────────────────────────────────────────

def plural(n: int) -> str:
    return f"{n} run" if n == 1 else f"{n} runs"


def cmd_run(args) -> int:
    for tool in ("claude", "uv"):
        if not shutil.which(tool):
            raise UsageError(f"`{tool}` is not on PATH")
    cases = load_cases(ROOT)["cases"]
    if args.case:
        unknown = set(args.case) - {c["id"] for c in cases}
        if unknown:
            raise UsageError(f"no request with the id {', '.join(sorted(unknown))}")
        cases = [c for c in cases if c["id"] in args.case]
    files = stage_files(ROOT)
    digests = case_digests(ROOT, cases, files)
    skills = set(skill_descriptions(ROOT))  # stage_files has checked that all of them are staged
    own = own_names()

    args.log.parent.mkdir(parents=True, exist_ok=True)
    with open(f"{args.log}.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise UsageError(f"another run is using {args.log}") from None
        log = read_log(args.log)
        todo = deque(missing(cases, args.runs, current(log, args.model, digests)))
        stopped = None
        if todo and len(log) < args.cap:
            with tempfile.TemporaryDirectory(prefix="pm-os-routing-") as tmp:
                stage, config = build_stage(files, Path(tmp))
                stopped = run_batch(args, todo, log, digests,
                                    lambda prompt, sessions: run_session(prompt, args.model, stage, config, skills,
                                                                         own, args.timeout, sessions))
    left = len(missing(cases, args.runs, current(log, args.model, digests)))
    print(f"{len(log)} of {args.cap} runs spent in {args.log}")
    if not left:
        return 0
    if stopped:
        why = f"stopped: {stopped}"
    elif len(log) >= args.cap:
        why = f"the cap of {args.cap} is reached; raise --cap or start a new --log"
    else:
        why = "errors; the log has the details"
    print(f"{plural(left)} left to do ({why}). The same command continues.")
    return 1


def run_batch(args, todo: deque, log: list[dict], digests: dict[str, str], session) -> str | None:
    """Work through `todo` while the cap allows; return why it stopped early."""
    stopped, retried, active, sessions, in_a_row = None, set(), {}, Sessions(), 0
    pool = ThreadPoolExecutor(max_workers=args.jobs)
    try:
        while active or (todo and not stopped and len(log) < args.cap):
            while todo and not stopped and len(log) < args.cap and len(active) < args.jobs:
                n, case = todo.popleft()
                # On disk before the session starts: a run that dies is still spent.
                line = {"case": case["id"], "run": n, "model": args.model, "digest": digests[case["id"]],
                        "started": datetime.now(timezone.utc).isoformat(timespec="seconds"), "outcome": None}
                log.append(line)
                write_log(args.log, log)
                active[pool.submit(session, case["prompt"], sessions)] = (n, case, line)
            for future in wait(active, return_when=FIRST_COMPLETED).done:
                n, case, line = active.pop(future)
                got = future.result()
                stop = got.pop("stop")
                line.update(got)
                write_log(args.log, log)
                print(f"{len(log):>4}  {case['id']:<26} {got['outcome']}"
                      + (f"  ({got['detail']})" if got["detail"] else ""), flush=True)
                in_a_row = in_a_row + 1 if got["outcome"] == "error" else 0
                if stop:
                    stopped = stopped or got["detail"]
                elif in_a_row >= ERRORS_IN_A_ROW:
                    stopped = stopped or f"{in_a_row} errors in a row, the last: {got['detail']}"
                elif got["outcome"] == "error" and (n, case["id"]) not in retried:
                    retried.add((n, case["id"]))
                    todo.append((n, case))
    finally:
        sessions.end_all()
        pool.shutdown(wait=True, cancel_futures=True)
    return stopped


# ── report ─────────────────────────────────────────────────────────────────

def outcomes_by_case(runs: list[dict]) -> dict[str, list[str]]:
    """The valid outcomes of each request, one per run number."""
    grouped = defaultdict(dict)
    for line in runs:
        if is_valid(line):
            grouped[line["case"]][line["run"]] = line["outcome"]
    return {case: list(got.values()) for case, got in grouped.items()}


def missed(case: dict, outcome: str) -> bool:
    if case["expect"] == "none":
        return outcome.startswith("skill:")
    return outcome not in {f"skill:{s}" for s in (case["expect"], *case.get("accept", []))}


def score(cases: list[dict], runs: list[dict], skills: list[str]) -> dict:
    """Count the valid runs against the expected answers. Errors count nowhere
    but in `errors`."""
    by_case = outcomes_by_case(runs)
    rows = {s: {"reached": 0, "valid": 0, "unasked": 0, "instead": Counter()} for s in skills}
    quiet = asked_for_none = 0
    pairs = defaultdict(list)
    for case in cases:
        for outcome in by_case.get(case["id"], []):
            kind, _, name = outcome.partition(":")
            wrong = missed(case, outcome)
            if case["expect"] == "none":
                asked_for_none += 1
                quiet += not wrong
            else:
                row = rows[case["expect"]]
                row["valid"] += 1
                row["reached"] += not wrong
                if wrong:
                    row["instead"][outcome] += 1
            if wrong and kind == "skill":
                rows[name]["unasked"] += 1
                if case["expect"] != "none":
                    pairs[case["expect"], name].append(case["id"])
    return {
        "reached": (sum(r["reached"] for r in rows.values()), sum(r["valid"] for r in rows.values())),
        "quiet": (quiet, asked_for_none),
        "skills": {s: {**r, "instead": dict(r["instead"].most_common())} for s, r in rows.items()},
        # A pair seen in a single run may be chance.
        "pairs": sorted(((want, got, len(ids), sorted(set(ids))) for (want, got), ids in pairs.items()
                         if len(ids) >= 2), key=lambda p: (-p[2], p[0], p[1])),
        "errors": sum(not is_valid(x) for x in runs),
        "unmeasured": [c["id"] for c in cases if c["id"] not in by_case],
    }


def share(part: int, whole: int) -> str:
    """Rounded down, so that one miss never reads as 100%."""
    return f"{1000 * part // whole / 10:g}%" if whole else "-"


def tally(outcomes: dict[str, int]) -> str:
    """{'skill:prd': 2, 'none': 1} -> 'prd 2, no skill 1'."""
    names = {"none": "no skill"}
    return ", ".join(f"{names.get(o, o.removeprefix('skill:'))} {n}" for o, n in outcomes.items())


def table(head: str, rows: list[str]) -> list[str]:
    return [head, "|" + "---|" * (head.count("|") - 1), *rows, ""]


def skill_rows(rows: dict[str, dict]) -> list[str]:
    return [f"| {s} | " + (f"{r['reached']} of {r['valid']}" if r["valid"] else "not measured")
            + f" | {share(r['reached'], r['valid'])} | {r['unasked']} | {tally(r['instead'])} |"
            for s, r in rows.items()]


def render(data: dict, runs: list[dict], spent: int, model: str, skills: list[str]) -> str:
    cases, got, by_case = data["cases"], score(data["cases"], runs, skills), outcomes_by_case(runs)
    worst = dict(sorted(got["skills"].items(), key=lambda kv: (
        kv[1]["reached"] / kv[1]["valid"] if kv[1]["valid"] else 2, -kv[1]["unasked"], kv[0])))
    days = sorted({x["started"][:10] for x in runs})
    versions = sorted({x["version"] for x in runs if x.get("version")})
    answered = [x for x in runs if is_valid(x)]
    others = sorted({s for x in answered for s in x["others"]})
    last_turn = sum(x["turns"] >= MAX_TURNS and not x["outcome"].startswith("skill:") for x in answered)
    head = "| Skill | Reached | Share | Started unasked | Went instead to |"
    out = [
        "# Skill routing", "",
        f"- Model: {model}",
        f"- Claude Code: {', '.join(versions)}",
        f"- Measured: {' to '.join(dict.fromkeys((days[0], days[-1]))) if days else 'nothing yet'} (UTC)",
        f"- Requests: {len(cases)}, runs in this report: {len(runs)}, runs spent in the log: {spent}",
        f"- Tokens: {sum(x.get('tokens') or 0 for x in runs):,}, cached input included",
        "",
        "## Result", "",
        f"- Requests for a skill reached it in {got['reached'][0]} of {got['reached'][1]} runs "
        f"({share(*got['reached'])}).",
        f"- Requests that need no skill started no PM OS skill in {got['quiet'][0]} of {got['quiet'][1]} runs "
        f"({share(*got['quiet'])}).",
        f"- Errors: {got['errors']}. They count in no score.",
    ]
    if got["unmeasured"]:
        out.append(f"- Not measured: {', '.join(got['unmeasured'])}.")
    most = max(map(len, by_case.values()), default=0)
    short = [f"{c} ({len(o)})" for c, o in sorted(by_case.items()) if len(o) < most]
    if short:
        out.append(f"- Fewer than {most} valid runs: {', '.join(short)}.")
    out += ["", "## The typed-only candidates", "",
            *table(head, skill_rows({s: got["skills"][s] for s in data["candidates"]})),
            "## Every skill, worst first", "", *table(head, skill_rows(worst)),
            "\"Started unasked\" counts runs in which the skill started for a request that should have reached "
            "another skill or none.", "",
            "## Confused pairs", ""]
    out += table("| Should reach | Reached | Runs | Requests |", [
        f"| {want} | {reached} | {n} | {', '.join(ids)} |" for want, reached, n, ids in got["pairs"]
    ]) if got["pairs"] else ["No pair in two or more runs.", ""]
    misses = []
    for case in cases:
        outcomes = Counter(by_case.get(case["id"], []))
        if any(missed(case, o) for o in outcomes):
            prompt = case["prompt"].replace("|", "\\|")
            misses.append(f"| {case['id']} | {prompt} | {tally(dict(outcomes.most_common()))} |")
    out += ["## Requests that missed at least once", "",
            *(table("| Request | Text | Outcomes |", misses) if misses else ["None.", ""]),
            "## How to read this", "",
            "- The requests avoid skill names and the trigger phrases quoted in the descriptions, by design. "
            "The scores cover indirect wording. A typed `/name` or a quoted phrase is not tested.",
            "- A few runs per request are a small sample: read the counts, not the last percent. Scores from "
            "different models are not comparable.",
            f"- Each request is the first message of a fresh session in a made-up workspace. The first skill called "
            f"within {MAX_TURNS} turns counts; {last_turn} runs used all {MAX_TURNS} turns without a PM OS skill, and a longer session might "
            "still have called one. `agent:` means it started a subagent first, `opened:` that it read a skill's file without "
            "calling the skill, `other:` that it called a skill or command outside the PM OS skills.",
            "- The Granola server is left out, because it needs a personal sign-in.",
            f"- {cut_note([x['over_budget'] for x in answered])}",
            f"- Listed beside the PM OS skills: {', '.join(others) or 'nothing'}.", ""]
    return "\n".join(out)


def cut_note(seen: list[bool | None]) -> str:
    """What the debug logs say about descriptions cut from the skill list."""
    if None in seen:
        return f"Whether the skill list was cut could not be checked in {seen.count(None)} of {len(seen)} runs."
    if any(seen):
        return (f"Claude Code logged that the skill list was over its size budget in {seen.count(True)} of "
                f"{len(seen)} runs, so some descriptions were cut. Which ones depends on the skills this machine has used.")
    return "Claude Code logged no cut in the skill list."


def cmd_report(args) -> int:
    data = load_cases(ROOT)
    log = read_log(args.log)
    runs = current(log, args.model, case_digests(ROOT, data["cases"], stage_files(ROOT)))
    text = render(data, runs, len(log), args.model, sorted(skill_descriptions(ROOT)))
    if args.out:
        write_atomic(args.out, text)
    else:
        print(text)
    if args.json:
        keep = ("case", "run", "outcome", "turns", "tokens")
        rows = ",\n".join("    " + json.dumps({k: x.get(k) for k in keep}) for x in runs)
        write_atomic(args.json, f'{{\n  "model": {json.dumps(args.model)},\n  "spent": {len(log)},\n'
                                f'  "runs": [\n{rows}\n  ]\n}}\n')
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Measure which skill a plain request reaches.")
    sub = ap.add_subparsers(dest="command", required=True)
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--model", default=MODEL)
    shared.add_argument("--log", type=Path, default=ROOT / "logs" / "routing-eval.jsonl")
    run = sub.add_parser("run", parents=[shared], help="start the missing sessions; spends model usage")
    run.add_argument("--runs", type=int, default=RUNS, help="runs per request")
    run.add_argument("--cap", type=int, default=CAP, help="most runs the log may hold, errors included")
    run.add_argument("--jobs", type=int, default=3, help="sessions at a time")
    run.add_argument("--timeout", type=float, default=180, help="seconds per session")
    run.add_argument("--case", action="append", metavar="ID", help="only this request; repeatable")
    report = sub.add_parser("report", parents=[shared], help="read the log; starts nothing")
    report.add_argument("--out", type=Path, help="write the report here instead of printing it")
    report.add_argument("--json", type=Path, help="also write the outcome of every run here")
    args = ap.parse_args()
    # End like Ctrl-C does, so that no session keeps running.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        return cmd_run(args) if args.command == "run" else cmd_report(args)
    except UsageError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
