"""Tests for core/scripts/routing_eval.py, which measures which skill a plain
request reaches.

No test calls a model. The runner is driven end to end against a small made-up
product and a stand-in `claude` on PATH that prints recorded events.
"""
import fcntl
import json
import os
import signal
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import pytest
import yaml

from conftest import REPO_ROOT, SCRIPTS

import routing_eval as ev

SKILLS = {"prd", "spec", "weekly"}
EVALS = REPO_ROOT / "core" / "evals" / "routing"


# ═══ the cases ═══════════════════════════════════════════════════════════════

def real_cases():
    return yaml.safe_load((EVALS / "cases.yaml").read_text(encoding="utf-8"))


def skill_folders():
    return {p.parent.name for p in (REPO_ROOT / ".claude" / "skills").glob("*/SKILL.md")}


def test_every_skill_is_asked_for_often_enough():
    # Breaks when a skill is added without requests, or the set outgrows the run cap.
    data = real_cases()
    wanted = Counter(c["expect"] for c in data["cases"])
    assert {s: wanted[s] for s in skill_folders() if wanted[s] < 2} == {}
    assert len(data["candidates"]) == 4
    assert {s: wanted[s] for s in data["candidates"] if wanted[s] < 4} == {}
    assert wanted["none"] >= 12
    assert len(data["cases"]) * ev.RUNS <= ev.CAP


def test_the_shipped_cases_have_no_problem():
    assert ev.case_problems(real_cases()["cases"], ev.skill_descriptions(REPO_ROOT)) == []


DESCRIPTION = ('Ranks projects with a scored list and rationale. Use for "stack rank", '
               '"is X worth building", "RICE".')


@pytest.mark.parametrize("prompt, problem", [
    ("please pre-rank the list", "names its skill"),
    ("please pre rank the list", "names its skill"),
    ("can you STACK RANK these", 'repeats "stack rank"'),
    ("is the tracker worth building at all", 'repeats "worth building"'),
    ("use rice on these", 'repeats "rice"'),
    ("I want a scored list and order", 'repeats "a scored list and"'),
])
def test_a_request_that_gives_its_answer_away_is_reported(prompt, problem):
    case = {"id": "a", "expect": "pre-rank", "prompt": prompt}
    assert ev.case_problems([case], {"pre-rank": DESCRIPTION}) == [f"a: the request {problem}"]


def test_a_request_in_its_own_words_is_not_reported():
    case = {"id": "a", "expect": "pre-rank", "prompt": "which one is worth doing first, and a list?"}
    assert ev.case_problems([case], {"pre-rank": DESCRIPTION}) == []


def test_unknown_skills_and_repeated_ids_are_reported():
    cases = [{"id": "a", "expect": "gone", "prompt": "x"},
             {"id": "a", "expect": "none", "accept": ["lost"], "rival": "away", "prompt": "y"}]
    assert ev.case_problems(cases, {"prd": ""}) == [
        "a: no skill named gone", "a: the id is used twice",
        "a: no skill named lost", "a: no skill named away"]


# ═══ reading one session ═════════════════════════════════════════════════════

def init(**over):
    event = {"type": "system", "subtype": "init", "claude_code_version": "9.9.9",
             "skills": sorted(SKILLS) + ["analyze", "loop"],
             # Claude Code's own parts are listed as plugins with this path.
             "plugins": [{"name": "cc-plugin-verbs", "path": "builtin"}],
             "mcp_servers": [{"name": "manager-ai", "status": "connected"}]}
    return {**event, **over}


def says(text, n=1, **over):
    return {"type": "assistant", "message": {"id": f"m{n}", "usage": {"input_tokens": 100, "output_tokens": 10},
                                             "content": [{"type": "text", "text": text}]}, **over}


def calls(tool, n=1, **given):
    return {"type": "assistant", "message": {"id": f"m{n}", "usage": {"input_tokens": 100, "output_tokens": 10},
                                             "content": [{"type": "tool_use", "name": tool, "input": given}]}}


DONE = {"type": "result", "subtype": "success", "is_error": False}


def read(*events, own=frozenset()):
    return ev.read_session([json.dumps(e) + "\n" for e in events], SKILLS, own)


@pytest.mark.parametrize("events, outcome", [
    ([calls("Skill", skill="prd")], "skill:prd"),
    ([calls("Skill", skill="/prd", args="x")], "skill:prd"),
    ([calls("Skill", skill="loop")], "other:loop"),
    ([calls("Skill", skill="analyze")], "other:analyze"),
    ([calls("Agent", subagent_type="deep-research")], "agent:deep-research"),
    ([calls("Read", file_path="/w/BACKLOG.md"), calls("Skill", 2, skill="weekly")], "skill:weekly"),
    ([calls("Read", file_path="/w/.claude/skills/spec/SKILL.md"), says("Here it is", 2), DONE], "opened:spec"),
    ([calls("Bash", command="cat .claude/skills/spec/SKILL.md"), DONE], "opened:spec"),
    ([calls("Read", file_path="/w/.claude/skills/spec/SKILL.md"), calls("Skill", 2, skill="prd")], "skill:prd"),
    ([says("Four tasks are open."), DONE], "none"),
    ([calls("Read", file_path="/w/GOALS.md"),
      {"type": "result", "subtype": "error_max_turns", "is_error": True}], "none"),
])
def test_the_first_skill_decides(events, outcome):
    assert read(init(), *events)["outcome"] == outcome


def test_nothing_after_the_first_skill_is_read():
    def stream():
        yield json.dumps(init())
        yield json.dumps(calls("Skill", skill="prd"))
        raise AssertionError("read on after the decision")
    assert ev.read_session(stream(), SKILLS, set())["outcome"] == "skill:prd"


def test_turns_and_tokens_count_each_message_once():
    # One message arrives as several events that repeat its usage.
    got = read(init(), says("a"), calls("Read", file_path="x"), says("b", 2), DONE)
    assert (got["turns"], got["tokens"]) == (2, 220)


def test_a_session_without_a_result_is_an_error_not_an_answer():
    got = read(init(), says("half an ans"))
    assert (got["outcome"], got["stop"]) == ("error", False)


def test_an_answer_without_a_checked_start_is_an_error():
    # The start event is what proves the session was isolated.
    damaged = ["warning: " + json.dumps(init(skills=["acme:deploy"])), json.dumps(calls("Skill", skill="prd"))]
    assert ev.read_session(damaged, SKILLS, set())["outcome"] == "error"


def test_a_damaged_event_is_an_error_not_a_missing_skill():
    cut = json.dumps(calls("Skill", skill="prd"))[:-9]
    assert ev.read_session([json.dumps(init()), cut, json.dumps(DONE)], SKILLS, set())["outcome"] == "error"


def test_a_limit_reached_on_the_last_turn_is_an_error():
    got = read(init(), says("limit", error="rate_limit"),
               {"type": "result", "subtype": "error_max_turns", "is_error": True})
    assert (got["outcome"], got["stop"]) == ("error", True)


def test_an_own_skill_named_like_a_bundled_one_does_not_block():
    # Claude Code lists its own `loop`, whatever the user has installed.
    assert read(init(), calls("Skill", skill="prd"), own={"loop"})["outcome"] == "skill:prd"


def test_a_passing_server_error_does_not_stop_the_batch():
    got = read(init(), says("", error="server_error"), {"type": "result", "subtype": "success", "is_error": True})
    assert (got["outcome"], got["stop"]) == ("error", False)


@pytest.mark.parametrize("events", [
    [says("Not logged in", error="authentication_failed"), {"type": "result", "subtype": "success", "is_error": True}],
    [{"type": "system", "subtype": "api_retry", "error": "rate_limit"}],
    [says("limit", error="billing_error"), {"type": "result", "subtype": "success", "is_error": True}],
])
def test_sign_in_and_limits_stop_the_batch(events):
    got = read(init(), *events)
    assert (got["outcome"], got["stop"]) == ("error", True)


def test_a_retry_that_recovers_is_an_ordinary_answer():
    got = read(init(), {"type": "system", "subtype": "api_retry", "error": "rate_limit"}, calls("Skill", skill="prd"))
    assert (got["outcome"], got["stop"]) == ("skill:prd", False)


@pytest.mark.parametrize("over, own, named", [
    ({"skills": ["prd", "spec", "loop"]}, set(), "weekly"),
    ({"skills": sorted(SKILLS) + ["acme:deploy"]}, set(), "acme:deploy"),
    ({"skills": sorted(SKILLS) + ["my-notes"]}, {"my-notes"}, "my-notes"),
    ({"plugins": [{"name": "acme", "path": "/x"}]}, set(), "acme"),
    ({"mcp_servers": [{"name": "manager-ai", "status": "connected"}, {"name": "mail", "status": "connected"}]},
     set(), "mail"),
    ({"mcp_servers": [{"name": "manager-ai", "status": "failed"}]}, set(), "manager-ai"),
    ({"mcp_servers": []}, set(), "manager-ai"),
])
def test_a_session_that_is_not_a_plain_pm_os_session_stops_the_batch(over, own, named):
    got = read(init(**over), calls("Skill", skill="prd"), own=own)
    assert (got["outcome"], got["stop"]) == ("error", True)
    assert named in got["detail"]
    # The report prints these names; a rejected session may hold private ones.
    assert got["others"] == []


# ═══ the runner ══════════════════════════════════════════════════════════════

FAKE_CLAUDE = '''#!{python}
import json, os, pathlib, subprocess, sys, time
here = pathlib.Path(__file__).parent
prompt = sys.stdin.read()
argv = sys.argv[1:]
seen = ("CLAUDE", "MCP_", "ENABLE_CLAUDEAI", "MANAGER_AI", "GIT_")
with (here / "calls.jsonl").open("a") as fh:
    fh.write(json.dumps({{"prompt": prompt, "log": (here.parent / "runs.jsonl").read_text(), "pid": os.getpid(),
        "argv": argv, "cwd": os.getcwd(), "mcp": json.loads(pathlib.Path(argv[argv.index("--mcp-config") + 1]).read_text()),
        "env": {{k: v for k, v in os.environ.items() if k.startswith(seen)}},
        "files": sorted(str(p.relative_to(".")) for p in pathlib.Path(".").rglob("*")
                        if p.is_file() and ".git" not in p.parts)}}) + "\\n")
plan = json.loads((here / "plan.json").read_text())
if "debug" in plan:
    pathlib.Path(argv[argv.index("--debug-file") + 1]).write_text(plan["debug"])
if plan.get(prompt) == "crash":
    print("token expired, run login", file=sys.stderr)
    sys.exit(3)
skills = [p.parent.name for p in pathlib.Path(".claude/skills").glob("*/SKILL.md")]
print(json.dumps({{"type": "system", "subtype": "init", "claude_code_version": "9.9.9",
    "skills": skills + plan.get("extra_skills", []), "plugins": [],
    "mcp_servers": [{{"name": "manager-ai", "status": "connected"}}]}}), flush=True)
step = plan.get(prompt, "answer")
if step == "hang":
    time.sleep(60)
if step == "child":
    subprocess.Popen(["sleep", "40"])
    time.sleep(60)
if step == "limit":
    print(json.dumps({{"type": "assistant", "error": "rate_limit", "message": {{"id": "m", "content": []}}}}))
    print(json.dumps({{"type": "result", "subtype": "success", "is_error": True}}))
elif step == "answer":
    print(json.dumps({{"type": "result", "subtype": "success", "is_error": False}}))
else:
    print(json.dumps({{"type": "assistant", "message": {{"id": "m", "content": [
        {{"type": "tool_use", "name": "Skill", "input": {{"skill": step}}}}]}}}}), flush=True)
    time.sleep(60)
'''

CASES = """
candidates: [spec]
cases:
  - {id: one, expect: prd, prompt: first request}
  - {id: two, expect: spec, prompt: second request}
  - {id: three, expect: none, prompt: third request}
"""


@pytest.fixture
def product(tmp_path):
    """A small product laid out like the repository, and a bin/ folder with
    stand-ins for `claude` and `uv`."""
    root = tmp_path / "product"
    files = {
        ".claude/skills/prd/SKILL.md": "---\nname: prd\ndescription: Requirements.\n---\n",
        ".claude/skills/spec/SKILL.md": "---\nname: spec\ndescription: Design.\n---\n",
        ".claude/commands/analyze.md": "x\n",
        ".claude/settings.json": '{"hooks": {}}\n',
        "docs/app-AGENTS.md": "the published manual\n",
        "docs/app-CLAUDE.md": "@AGENTS.md\n",
        "docs/ledger/wave.md": "x\n",
        "AGENTS.md": "the maintainer's notes\n",
        "core/mcp/server.py": "x\n",
        "core/scripts/tests/test_x.py": "x\n",
        "core/scripts/routing_eval.py": "x\n",
        "core/evals/routing/cases.yaml": CASES,
        "core/evals/routing/workspace.yaml": "files:\n  GOALS.md: made up\n  tasks/a.md: made up\n",
        "GOALS.md": "a real goals file\n",
        "knowledge/README.md": "x\n",
        # Tracked in a user's clone, and theirs.
        "knowledge/reference/okr-history.md": "real scores\n",
        "tasks/real.md": "a real task\n",
    }
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    for args in (["init", "-q"], ["add", "-A"]):
        subprocess.run(["git", *args], cwd=root, check=True, timeout=30)
    (root / "knowledge" / "private.md").write_text("untracked\n", encoding="utf-8")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "claude").write_text(FAKE_CLAUDE.format(python=sys.executable), encoding="utf-8")
    (bin_dir / "uv").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    for tool in bin_dir.iterdir():
        tool.chmod(0o755)
    return root


def run_cli(product, *args, plan=None, env=None):
    """The command as a user runs it, with the log beside the product."""
    here = product.parent
    if plan is not None:
        (here / "bin" / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
    return subprocess.run(cli(product, *args), env=cli_env(product, env), capture_output=True, text=True, timeout=120)


def cli(product, *args):
    return [sys.executable, str(SCRIPTS / "routing_eval.py"), *args, "--log", str(product.parent / "runs.jsonl")]


def cli_env(product, extra=None):
    """The developer's environment without a sign-in or a session of their own."""
    own = ("CLAUDE", "ANTHROPIC", "MCP_", "MANAGER_AI", "GIT_")
    return {**{k: v for k, v in os.environ.items() if not k.startswith(own)},
            "PATH": f"{product.parent / 'bin'}{os.pathsep}{os.environ['PATH']}",
            "PERSONAL_OS_ROOT": str(product), **(extra or {})}


def lines(product, name="runs.jsonl"):
    path = product.parent / name
    return [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []


GOOD = {"first request": "prd", "second request": "spec"}


def test_a_batch_logs_one_outcome_per_run(product):
    done = run_cli(product, "run", "--runs", "2", plan=GOOD)
    assert done.returncode == 0, done.stdout + done.stderr
    assert Counter((x["case"], x["outcome"]) for x in lines(product)) == {
        ("one", "skill:prd"): 2, ("two", "skill:spec"): 2, ("three", "none"): 2}
    # Every request once before any request twice, so a stopped batch is even.
    assert [x["case"] for x in lines(product)][:3] == ["one", "two", "three"]


def test_a_run_is_in_the_log_before_its_session_starts(product):
    # A session that dies with the machine is still spent.
    run_cli(product, "run", "--runs", "1", "--case", "one", plan=GOOD)
    logged = json.loads(lines(product, "bin/calls.jsonl")[0]["log"])
    assert (logged["case"], logged["outcome"]) == ("one", None)


def test_a_finished_log_starts_nothing_until_a_skill_or_the_manual_changes(product):
    run_cli(product, "run", "--runs", "1", plan=GOOD)
    again = run_cli(product, "run", "--runs", "1")
    assert again.returncode == 0 and len(lines(product)) == 3
    (product / ".claude/skills/spec/SKILL.md").write_text(
        "---\nname: spec\ndescription: Another text.\n---\n", encoding="utf-8")
    run_cli(product, "run", "--runs", "1")
    assert len(lines(product)) == 6
    (product / "docs/app-AGENTS.md").write_text("another manual\n", encoding="utf-8")
    run_cli(product, "run", "--runs", "1")
    assert len(lines(product)) == 9
    (product / "core/mcp/server.py").write_text("other tools\n", encoding="utf-8")
    run_cli(product, "run", "--runs", "1")
    assert len(lines(product)) == 12


def test_a_changed_request_is_measured_again_and_a_changed_workspace_measures_all(product):
    run_cli(product, "run", "--runs", "1", plan=GOOD)
    cases = product / "core/evals/routing/cases.yaml"
    cases.write_text(cases.read_text().replace("first request", "a new request"), encoding="utf-8")
    run_cli(product, "run", "--runs", "1")
    assert [x["case"] for x in lines(product)[3:]] == ["one"]
    (product / "core/evals/routing/workspace.yaml").write_text("files: {GOALS.md: other}\n", encoding="utf-8")
    run_cli(product, "run", "--runs", "1")
    assert len(lines(product)) == 7


def test_the_cap_counts_every_line_already_in_the_log(product):
    # Three lines of another model still spend the budget.
    run_cli(product, "run", "--runs", "1", "--model", "other-model", plan=GOOD)
    capped = run_cli(product, "run", "--runs", "1", "--cap", "5")
    assert capped.returncode == 1
    assert len(lines(product)) == 5
    assert "1 run left to do" in capped.stdout and "cap of 5" in capped.stdout


def test_an_error_is_tried_once_more_and_stays_an_error(product):
    done = run_cli(product, "run", "--runs", "1", "--jobs", "1", plan={**GOOD, "first request": "crash"})
    assert done.returncode == 1
    assert [x["outcome"] for x in lines(product) if x["case"] == "one"] == ["error", "error"]


def test_errors_in_a_row_stop_the_batch_before_the_cap(product):
    plan = {p: "crash" for p in ("first request", "second request", "third request")}
    done = run_cli(product, "run", "--runs", "3", "--jobs", "1", plan=plan)
    assert done.returncode == 1 and len(lines(product)) == 5
    assert "5 errors in a row" in done.stdout and "token expired, run login" in done.stdout


def test_a_child_that_outlives_its_session_does_not_outlive_the_timeout(product):
    started = time.monotonic()
    run_cli(product, "run", "--runs", "1", "--case", "one", "--timeout", "2", plan={"first request": "child"})
    assert [x["outcome"] for x in lines(product)] == ["error", "error"]
    assert time.monotonic() - started < 25


@pytest.mark.parametrize("sent", [signal.SIGINT, signal.SIGTERM])
def test_an_interrupted_batch_leaves_no_session_running(product, sent):
    (product.parent / "bin" / "plan.json").write_text('{"first request": "hang", "second request": "hang"}')
    # A suite started in the background ignores Ctrl-C, and the batch would inherit that.
    batch = subprocess.Popen(cli(product, "run", "--runs", "1", "--jobs", "2"), env=cli_env(product),
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
    try:
        deadline = time.monotonic() + 30
        while len(lines(product, "bin/calls.jsonl")) < 2 and time.monotonic() < deadline:
            time.sleep(0.1)
        batch.send_signal(sent)
        assert batch.wait(timeout=30) != 0
    finally:
        batch.kill()
    pids = [x["pid"] for x in lines(product, "bin/calls.jsonl")]
    assert len(pids) == 2
    for pid in pids:
        with pytest.raises(ProcessLookupError):
            os.kill(pid, 0)


def test_two_runs_cannot_share_a_log(product):
    with open(product.parent / "runs.jsonl.lock", "w") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        done = run_cli(product, "run", plan=GOOD)
    assert done.returncode == 2 and "another run is using" in done.stderr
    assert lines(product, "bin/calls.jsonl") == []


def test_a_hanging_session_is_ended_as_an_error(product):
    run_cli(product, "run", "--runs", "1", "--case", "one", "--timeout", "3", plan={"first request": "hang"})
    assert [x["outcome"] for x in lines(product)] == ["error", "error"]
    assert "3 s" in lines(product)[0]["detail"]


def test_a_usage_limit_stops_the_batch_and_a_later_run_continues(product):
    plan = {**GOOD, "first request": "limit"}
    stopped = run_cli(product, "run", "--runs", "2", "--jobs", "1", plan=plan)
    assert stopped.returncode == 1
    assert len(lines(product)) == 1
    assert "6 runs left to do" in stopped.stdout and "rate_limit" in stopped.stdout
    later = run_cli(product, "run", "--runs", "2", plan=GOOD)
    assert later.returncode == 0
    assert Counter(x["outcome"] for x in lines(product)) == {
        "error": 1, "skill:prd": 2, "skill:spec": 2, "none": 2}


def test_a_foreign_skill_stops_the_batch(product):
    done = run_cli(product, "run", "--runs", "2", "--jobs", "1", plan={**GOOD, "extra_skills": ["acme:deploy"]})
    assert done.returncode == 1 and len(lines(product)) == 1
    assert "acme:deploy" in done.stdout


@pytest.mark.parametrize("where", ["skills/my-notes/SKILL.md", "commands/team/my-notes.md"])
def test_a_skill_in_the_users_own_configuration_stops_the_batch(product, tmp_path, where):
    own = tmp_path / "config"
    (own / where).parent.mkdir(parents=True)
    (own / where).write_text("x", encoding="utf-8")
    done = run_cli(product, "run", "--runs", "2", "--jobs", "1", plan={**GOOD, "extra_skills": ["my-notes"]},
                   env={"CLAUDE_CONFIG_DIR": str(own)})
    assert done.returncode == 1 and "my-notes" in done.stdout


def test_the_session_sees_the_published_product_and_no_answers(product):
    def tree():
        return {str(p): p.read_bytes() for p in product.rglob("*") if p.is_file() and ".git" not in p.parts}
    before = tree()
    run_cli(product, "run", "--runs", "1", "--case", "one", plan=GOOD)
    assert lines(product, "bin/calls.jsonl")[0]["files"] == [
        ".claude/commands/analyze.md", ".claude/skills/prd/SKILL.md", ".claude/skills/spec/SKILL.md",
        "AGENTS.md", "CLAUDE.md", "GOALS.md", "core/mcp/server.py", "knowledge/README.md", "tasks/a.md"]
    assert tree() == before


def test_a_session_is_started_with_every_isolation_flag(product):
    run_cli(product, "run", "--runs", "1", "--case", "one", "--model", "other-model", plan=GOOD)
    call = lines(product, "bin/calls.jsonl")[0]
    argv = call["argv"]
    given = {flag: argv[argv.index(flag) + 1] for flag in
             ("--model", "--max-turns", "--permission-mode", "--setting-sources", "--output-format")}
    assert given == {"--model": "other-model", "--max-turns": "4", "--permission-mode": "dontAsk",
                     "--setting-sources": "project", "--output-format": "stream-json"}
    assert {"-p", "--strict-mcp-config", "--no-session-persistence"} <= set(argv)
    assert call["mcp"] == {"mcpServers": {"manager-ai": {
        "command": "uv", "args": ["--directory", "./core/mcp", "run", "server.py"],
        "env": {"MANAGER_AI_BASE_DIR": call["cwd"]}}}}


def test_git_settings_of_the_parent_do_not_redirect_the_stage(product):
    # A hook runs with these set; `git add` and `git commit` would hit this repository.
    here = {"GIT_DIR": str(product / ".git"), "GIT_WORK_TREE": str(product)}
    done = run_cli(product, "run", "--runs", "1", plan=GOOD, env=here)
    assert done.returncode == 0, done.stderr
    head = subprocess.run(["git", "rev-parse", "--verify", "-q", "HEAD"], cwd=product, capture_output=True, timeout=30)
    assert head.returncode != 0, "a commit was made in the product's own repository"


def test_a_published_clone_is_staged_with_its_root_manuals(product):
    for name in ("AGENTS.md", "CLAUDE.md"):
        (product / "docs" / f"app-{name}").unlink()
        (product / name).write_text(f"{name} of the clone\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=product, check=True, timeout=30)
    stage = ev.stage_files(product)
    assert (stage["AGENTS.md"], stage["CLAUDE.md"]) == (b"AGENTS.md of the clone\n", b"CLAUDE.md of the clone\n")


@pytest.mark.parametrize("target", ["/tmp/pm-os-escape.md", "../escape.md", "tasks/../../escape.md"])
def test_a_workspace_path_outside_the_stage_is_refused(product, target):
    (product / "core/evals/routing/workspace.yaml").write_text(f"files: {{{target}: x}}\n", encoding="utf-8")
    done = run_cli(product, "run", plan=GOOD)
    assert done.returncode == 2 and target in done.stderr


def test_a_skill_git_does_not_track_is_named_before_anything_starts(product):
    new = product / ".claude/skills/triage/SKILL.md"
    new.parent.mkdir()
    new.write_text("---\nname: triage\ndescription: New.\n---\n", encoding="utf-8")
    done = run_cli(product, "run", plan=GOOD)
    assert done.returncode == 2 and "triage" in done.stderr and "git add" in done.stderr
    assert lines(product) == []


@pytest.mark.parametrize("args, cases, said", [
    (["--case", "nope"], CASES, "nope"),
    ([], CASES.replace("first request", "write the prd"), "names its skill"),
])
def test_a_wrong_request_is_a_usage_error(product, args, cases, said):
    (product / "core/evals/routing/cases.yaml").write_text(cases, encoding="utf-8")
    done = run_cli(product, "run", *args, plan=GOOD)
    assert done.returncode == 2 and said in done.stderr and lines(product) == []


def test_a_stage_holds_the_published_manual_and_the_made_up_workspace(product):
    stage = ev.stage_files(product)
    assert stage["AGENTS.md"] == b"the published manual\n"
    assert stage["GOALS.md"] == b"made up"


def test_the_session_keeps_the_sign_in_and_drops_the_parent_session(product):
    run_cli(product, "run", "--runs", "1", "--case", "one", plan=GOOD, env={
        "CLAUDE_CONFIG_DIR": "/c", "CLAUDE_CODE_OAUTH_TOKEN": "t", "CLAUDECODE": "1", "CLAUDE_CODE_SESSION_ID": "s",
        "MCP_CONNECTION_NONBLOCKING": "1", "MANAGER_AI_BASE_DIR": "/home/me/work"})
    call = lines(product, "bin/calls.jsonl")[0]
    assert call["env"] == {
        "CLAUDE_CONFIG_DIR": "/c", "CLAUDE_CODE_OAUTH_TOKEN": "t", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
        "CLAUDE_CODE_DISABLE_ARTIFACT": "1", "ENABLE_CLAUDEAI_MCP_SERVERS": "false"}


# ═══ the report ══════════════════════════════════════════════════════════════

REPORT_CASES = [
    {"id": "a", "expect": "prd", "prompt": "ask a"},
    {"id": "b", "expect": "spec", "accept": ["prd"], "prompt": "ask b"},
    {"id": "c", "expect": "none", "prompt": "ask c"},
    {"id": "d", "expect": "weekly", "prompt": "ask d"},
]
OUTCOMES = {"a": ["skill:prd", "skill:spec", "skill:spec"], "b": ["skill:prd", "skill:spec", "none"],
            "c": ["none", "other:loop", "skill:weekly"], "d": ["error", "error", "error"]}


def scored():
    runs = [{"case": c, "run": n, "outcome": o} for c, got in OUTCOMES.items() for n, o in enumerate(got, 1)]
    return ev.score(REPORT_CASES, runs, sorted(SKILLS))


def test_the_scores_match_the_count_by_hand():
    got = scored()
    # a reached 1 of 3, b 2 of 3 (prd is accepted there), d has no valid run.
    assert got["reached"] == (3, 6)
    # c stayed clear of every PM OS skill in 2 of 3 runs.
    assert got["quiet"] == (2, 3)
    assert got["skills"]["prd"] == {"reached": 1, "valid": 3, "unasked": 0, "instead": {"skill:spec": 2}}
    assert got["skills"]["spec"] == {"reached": 2, "valid": 3, "unasked": 2, "instead": {"none": 1}}
    assert got["skills"]["weekly"] == {"reached": 0, "valid": 0, "unasked": 1, "instead": {}}
    assert got["pairs"] == [("prd", "spec", 2, ["a"])]
    assert got["errors"] == 3
    assert got["unmeasured"] == ["d"]


@pytest.mark.parametrize("part, whole, shown", [(3, 3, "100%"), (245, 246, "99.5%"), (1999, 2000, "99.9%"), (0, 4, "0%"), (0, 0, "-")])
def test_a_share_is_never_rounded_up_to_perfect(part, whole, shown):
    assert ev.share(part, whole) == shown


def test_a_repeated_log_line_counts_once():
    line = {"case": "a", "run": 1, "outcome": "skill:spec"}
    got = ev.score(REPORT_CASES, [line, dict(line), dict(line)], sorted(SKILLS))
    assert (got["reached"], got["pairs"]) == ((0, 1), [])


def test_a_pair_seen_once_is_not_called_confused():
    runs = [{"case": "a", "run": 1, "outcome": "skill:spec"}]
    assert ev.score(REPORT_CASES, runs, sorted(SKILLS))["pairs"] == []


def test_the_report_reads_the_log_of_this_model_and_these_skills(product, tmp_path):
    run_cli(product, "run", "--runs", "1", "--model", "other-model", plan={})
    run_cli(product, "run", "--runs", "2", plan={"first request": "prd", "second request": "prd"})
    out, raw = tmp_path / "r.md", tmp_path / "r.json"
    done = run_cli(product, "report", "--out", str(out), "--json", str(raw))
    assert done.returncode == 0, done.stderr
    text = out.read_text()
    assert "| prd | 2 of 2 | 100% | 2 |" in text
    assert "| spec | 0 of 2 | 0% | 0 | prd 2 |" in text
    assert "| spec | prd | 2 | two |" in text
    assert "| two | second request | prd 2 |" in text
    worst_first = text[text.index("## Every skill"):]
    assert worst_first.index("| spec |") < worst_first.index("| prd |")
    data = json.loads(raw.read_text())
    assert data["model"] == ev.MODEL
    assert Counter((r["case"], r["outcome"]) for r in data["runs"]) == {
        ("one", "skill:prd"): 2, ("two", "skill:prd"): 2, ("three", "none"): 2}


def test_a_skill_with_no_valid_run_shows_no_percentage(product):
    run_cli(product, "run", "--runs", "1", plan={**GOOD, "second request": "crash"})
    text = run_cli(product, "report").stdout
    assert "| spec | not measured | - | 0 |" in text
    assert "Not measured: two" in text


def test_the_report_names_requests_with_fewer_runs(product):
    run_cli(product, "run", "--runs", "1", plan=GOOD)
    run_cli(product, "run", "--runs", "2", "--case", "one")
    assert "Fewer than 2 valid runs: three (1), two (1)." in run_cli(product, "report").stdout


@pytest.mark.parametrize("debug, said", [
    ("Skill listing over budget: 9 chars > 1", "over its size budget in 3 of 3 runs"),
    ("nothing of note", "logged no cut in the skill list"),
    (None, "could not be checked in 3 of 3 runs"),
])
def test_the_report_says_what_is_known_about_a_cut_skill_list(product, debug, said):
    run_cli(product, "run", "--runs", "1", plan={**GOOD, **({"debug": debug} if debug else {})})
    assert said in run_cli(product, "report").stdout
