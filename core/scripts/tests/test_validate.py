"""Validator characterization: the sequential script stays green on the real
repo, and the harness itself is visible to git (regression against the
global test_*.py gitignore trap). Fixture-driven tests for individual check
helpers land alongside the checks themselves (U9/U14, test-first).
"""
import subprocess
import sys

from conftest import REPO_ROOT


def test_validator_green_on_real_repo():
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "core/scripts/validate.py")],
        capture_output=True, text=True, cwd=REPO_ROOT, timeout=300,
    )
    assert proc.returncode == 0, f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
    assert "ALL CHECKS PASS" in proc.stdout


def test_harness_is_visible_to_git():
    """core/scripts/tests/ must escape the global test_*.py ignore rule —
    without the U6 negation this whole suite would be invisible to git."""
    proc = subprocess.run(
        ["git", "check-ignore", "core/scripts/tests/test_validate.py"],
        capture_output=True, text=True, cwd=REPO_ROOT,
    )
    assert proc.returncode == 1, (
        "test files are gitignored — the U6 negation rule is missing or broken"
    )


def test_tool_count_messages_name_the_list_that_holds_the_tools(tmp_path):
    """The expected manager-ai tool list lives in validate.py
    (DOCUMENTED_MCP_TOOLS), not in AGENTS.md; check 14's messages say so."""
    import os
    from conftest import copy_tracked_repo
    root = copy_tracked_repo(tmp_path / "repo")
    server = root / "core/mcp/server.py"
    server.write_text(server.read_text(encoding="utf-8")
                      + '\n# types.Tool(name="extra_tool")\n', encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "core/scripts/validate.py")],
        capture_output=True, text=True, cwd=root, timeout=300,
        env={**os.environ, "PERSONAL_OS_ROOT": str(root)},
    )
    out = proc.stdout
    assert "server.py registers 12 tools; validate.py's DOCUMENTED_MCP_TOOLS list holds 11" in out, out[-3000:]
    assert "server.py registers 'extra_tool', which validate.py's DOCUMENTED_MCP_TOOLS list lacks" in out
    assert "AGENTS.md documents" not in out and "not in AGENTS.md list" not in out


def test_a_list_or_map_frontmatter_value_is_reported_not_a_crash(tmp_path):
    """The old placeholder `category: [see categories]` (a YAML list) or a
    map raised `TypeError: unhashable type` in checks 5 and 6 and aborted the
    whole default run. Each is now a named project-fm / task-fm failure, and
    the run reaches its summary."""
    import os
    from conftest import copy_tracked_repo
    root = copy_tracked_repo(tmp_path / "repo")
    (root / "projects" / "listy").mkdir(parents=True)
    (root / "projects" / "listy" / "idea.md").write_text(
        "---\ntitle: Listy\nproject_status: [idea]\ncategory: [see categories]\n"
        "priority: {p: 1}\n---\nb\n", encoding="utf-8")
    (root / "projects" / "empty").mkdir()
    (root / "projects" / "empty" / "idea.md").write_text("---\n---\nb\n", encoding="utf-8")
    (root / "tasks").mkdir(exist_ok=True)
    (root / "tasks" / "listy.md").write_text(
        "---\ntitle: Listy\nstatus: [n]\npriority: [P1]\n---\nb\n", encoding="utf-8")
    (root / "tasks" / "scalar.md").write_text("---\njust a line\n---\nb\n", encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "core/scripts/validate.py")],
        capture_output=True, text=True, cwd=root, timeout=300,
        env={**os.environ, "PERSONAL_OS_ROOT": str(root)},
    )
    out = proc.stdout
    assert "Traceback" not in proc.stderr, proc.stderr[-2000:]
    assert "TOTAL:" in out, out[-2000:]
    for msg in ("projects/listy/idea.md: invalid status '['idea']'",
                "projects/listy/idea.md: invalid category '['see categories']'",
                "projects/listy/idea.md: invalid priority '{'p': 1}'",
                "projects/empty/idea.md: frontmatter is not a map",
                "tasks/listy.md: invalid status",
                "tasks/listy.md: invalid priority",
                "tasks/scalar.md: frontmatter is not a map"):
        assert msg in out, (msg, out[-3000:])


def _run_validator(root, env_extra=None):
    import os
    env = {**os.environ, "PERSONAL_OS_ROOT": str(root), **(env_extra or {})}
    return subprocess.run([sys.executable, str(REPO_ROOT / "core/scripts/validate.py")],
                          capture_output=True, text=True, cwd=root, timeout=300, env=env)


def test_check_7_reads_command_bullets_only_in_the_registry_sections(tmp_path):
    """A `/command` bullet in prose (outside ## Commands, ## Skills and
    ## Agents) is not a registry entry; one inside ## Commands still is."""
    from conftest import copy_tracked_repo
    root = copy_tracked_repo(tmp_path / "repo")
    claude = root / "CLAUDE.md"
    text = claude.read_text(encoding="utf-8")
    assert text.count("## Commands\n") == 1
    text = text.replace("## Commands\n", "## Commands\n- `/ghost-inside` listed\n")
    claude.write_text(text + "\n## Examples\n\n- `/ghost-outside` in prose\n", encoding="utf-8")
    out = _run_validator(root).stdout
    assert "lists /ghost-inside" in out, out[-3000:]
    assert "ghost-outside" not in out, out[-3000:]


def test_a_missing_uv_is_a_named_check_27_failure_not_a_crash(tmp_path):
    """With no `uv` on PATH the import probe fails by name and the run
    still reaches its summary."""
    import os
    import shutil
    from conftest import copy_tracked_repo
    root = copy_tracked_repo(tmp_path / "repo")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for d in os.environ.get("PATH", "").split(os.pathsep):
        if not os.path.isdir(d):
            continue
        for name in os.listdir(d):
            src = os.path.join(d, name)
            if name in ("uv", "uvx") or (bin_dir / name).exists() or not os.access(src, os.X_OK):
                continue
            (bin_dir / name).symlink_to(src)
    assert shutil.which("uv", path=str(bin_dir)) is None
    proc = _run_validator(root, {"PATH": str(bin_dir)})
    assert "Traceback" not in proc.stderr, proc.stderr[-2000:]
    assert "TOTAL:" in proc.stdout
    assert "core/mcp/server.py import not attempted: `uv` is not on PATH" in proc.stdout


def test_an_ungranted_tool_is_a_tool_grant_warning_and_fails_nothing(tmp_path):
    """Two runs over one copy differ only in whether the agent's `tools:`
    grants WebFetch, which its body names. Both edit the agent, so any
    adapter drift is the same in each. The run without the grant lists the
    mention under `[tool-grant]` among the warnings, and its failures and
    exit code match the run with the grant line for line."""
    from conftest import copy_tracked_repo
    root = copy_tracked_repo(tmp_path / "repo")
    agent = root / ".claude/agents/system-health.md"
    original = agent.read_text(encoding="utf-8")
    grant = '\ntools: ["Read", '
    assert original.count(grant) == 1 and "WebFetch" not in original
    body = original + "\nFetch the status page with WebFetch.\n"
    line = body.splitlines().index("Fetch the status page with WebFetch.") + 1

    def run(text):
        agent.write_text(text, encoding="utf-8")
        proc = _run_validator(root)
        assert "Traceback" not in proc.stderr, proc.stderr[-2000:]
        out = proc.stdout
        # The pass line carries the warning count, which the extra warning
        # changes; only its presence is compared.
        fail_lines = [ln.split(" (")[0] if ln.startswith("✓ ALL CHECKS PASS") else ln
                      for ln in out.splitlines()
                      if ln.startswith(("=== ", "  • ", "TOTAL:", "✓ ALL CHECKS PASS"))]
        return proc.returncode, out, fail_lines

    granted_rc, granted_out, granted_fails = run(body.replace(grant, grant + '"WebFetch", '))
    rc, out, fails = run(body)
    message = (f".claude/agents/system-health.md:{line}: names WebFetch, which `tools:` "
               f"does not grant; grant it, or reword if the mention is a prohibition")
    warned = out.split("── Warnings (non-blocking) ──", 1)[1].split("\n=== ", 1)[0]
    assert f"  [tool-grant] (1)\n    · {message}\n" in warned, out[-4000:]
    assert message not in granted_out
    assert (rc, fails) == (granted_rc, granted_fails), out[-4000:]


def test_a_link_target_whose_anchors_cannot_be_read_is_an_md_link_warning(tmp_path):
    """Frontmatter nested 3,000 levels deep hides a target's anchors. The
    run names the target once among the `[md-link]` warnings and fails no
    link into it, since none was checked."""
    from conftest import copy_tracked_repo
    root = copy_tracked_repo(tmp_path / "repo")
    (root / "deep-probe.md").write_text(
        "---\nk: " + "[" * 3000 + "]" * 3000 + "\n---\n# Real\n", encoding="utf-8")
    (root / "probe-links.md").write_text(
        "[n](deep-probe.md#nope) [m](deep-probe.md#more)\n", encoding="utf-8")
    for args in (["init", "-q"], ["add", "-A"]):
        subprocess.run(["git", *args], cwd=root, capture_output=True, timeout=120, check=True)
    out = _run_validator(root).stdout
    message = ("deep-probe.md: its anchors could not be read (RecursionError), "
               "so no `#fragment` link into it was checked")
    warned = out.split("── Warnings (non-blocking) ──", 1)[1].split("\n=== ", 1)[0]
    assert f"  [md-link] (1)\n    · {message}\n" in warned, out[-4000:]
    assert "probe-links.md" not in out and "=== md-link" not in out, out[-4000:]
