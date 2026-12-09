"""Fixture-driven tests for the U14 enforcement checks (test-first, KTD-4).
Each check is a pure function over a root path or text inputs, so it is
exercised on synthetic fixtures here and wired into the sequential
validator against the real repo separately.
"""
import pytest
from conftest import REPO_ROOT

import validate_checks as vc


# ── model-roster currency (fail) ─────────────────────────────────────────────

def test_roster_flags_retired_ids_in_framework_files(tmp_path):
    sk = tmp_path / ".claude" / "skills" / "demo"
    sk.mkdir(parents=True)
    (sk / "SKILL.md").write_text(
        "---\nname: demo\nmodel: sonnet\n---\nUse claude-3-5-sonnet-latest here.\n",
        encoding="utf-8")
    fails = vc.check_model_roster(tmp_path)
    assert any("claude-3-5-sonnet-latest" in f and "demo" in f for f in fails)


def test_roster_passes_current_ids_and_aliases(tmp_path):
    sk = tmp_path / ".claude" / "skills" / "ok"
    sk.mkdir(parents=True)
    (sk / "SKILL.md").write_text(
        "---\nname: ok\nmodel: fable\n---\nPin claude-opus-4-8 and mention "
        "claude-code and the claude-plugins-official marketplace.\n",
        encoding="utf-8")
    assert vc.check_model_roster(tmp_path) == []


def test_roster_declared_once():
    assert "claude-fable-5" in vc.CURRENT_MODEL_IDS
    assert "claude-opus-4-8" in vc.CURRENT_MODEL_IDS
    # 2026-09 defaults (CLI-2026-09-11-22 / -103)
    assert "claude-fable-5-1" in vc.CURRENT_MODEL_IDS
    assert "claude-opus-5" in vc.CURRENT_MODEL_IDS
    for current in ("claude-fable-5-2", "claude-opus-5-5",
                    "claude-sonnet-5-5", "claude-haiku-5-5"):
        assert current in vc.CURRENT_MODEL_IDS


def test_roster_passes_2026_09_default_ids(tmp_path):
    sk = tmp_path / ".claude" / "skills" / "ok"
    sk.mkdir(parents=True)
    (sk / "SKILL.md").write_text(
        "---\nname: ok\nmodel: opus\n---\nPins claude-opus-5 and claude-fable-5-1.\n",
        encoding="utf-8")
    assert vc.check_model_roster(tmp_path) == []


# ── BOM (fail) — CLI-2026-09-11-60 ────────────────────────────────────────────

def test_bom_flags_frontmatter_file_starting_with_bom(tmp_path):
    sk = tmp_path / ".claude" / "skills" / "bomd"
    sk.mkdir(parents=True)
    (sk / "SKILL.md").write_bytes(
        b"\xef\xbb\xbf---\nname: bomd\nmodel: sonnet\n---\nbody\n")
    fails = vc.check_bom(tmp_path)
    assert len(fails) == 1 and "bomd" in fails[0] and "BOM" in fails[0]


def test_bom_ignores_clean_file_and_covers_agents_md(tmp_path):
    sk = tmp_path / ".claude" / "skills" / "clean"
    sk.mkdir(parents=True)
    (sk / "SKILL.md").write_text("---\nname: clean\n---\nbody\n", encoding="utf-8")
    (tmp_path / "AGENTS.md").write_bytes(b"\xef\xbb\xbf# Agents\n")
    fails = vc.check_bom(tmp_path)
    assert [f for f in fails if "clean" in f] == []
    assert any(f.startswith("AGENTS.md") for f in fails)


def test_bom_green_on_real_repo():
    assert vc.check_bom(REPO_ROOT) == []


def test_roster_green_on_real_repo():
    assert vc.check_model_roster(REPO_ROOT) == []


# ── tiering presence (fail) ──────────────────────────────────────────────────

def test_tiering_flags_missing_model(tmp_path):
    d = tmp_path / ".claude" / "skills" / "nomodel"
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text("---\nname: nomodel\n---\nbody\n", encoding="utf-8")
    fails = vc.check_tiering_presence(tmp_path)
    assert any("nomodel" in f for f in fails)


def test_tiering_passes_with_model(tmp_path):
    for name in ("a", "cli-watch"):
        d = tmp_path / ".claude" / "skills" / name
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text(
            f"---\nname: {name}\nmodel: sonnet\neffort: high\n---\nb\n",
            encoding="utf-8")
    assert vc.check_tiering_presence(tmp_path) == []


def test_tiering_green_on_real_repo_including_watchers():
    assert vc.check_tiering_presence(REPO_ROOT) == []


# ── degradation coverage join (fail) ─────────────────────────────────────────

MANIFEST = """
| id | capability | class | status | gates | evidence |
|---|---|---|---|---|---|
| workflows.tool | Workflow | claude-native | verified | none | x |
| models.roster | roster | platform | verified | none | y |
"""


def test_degradation_fails_when_claude_native_adopt_lacks_mechanism():
    matrix = ("| id | verdict | wave | target files | degradation | unattended | tags |\n"
              "|---|---|---|---|---|---|---|\n"
              "| workflows.tool | adopt | C | `.claude/skills/x/SKILL.md` | no | no | — |\n")
    fails = vc.check_degradation_coverage(MANIFEST, matrix)
    assert any("workflows.tool" in f for f in fails)


def test_degradation_passes_with_fence_mechanism():
    matrix = ("| id | verdict | wave | target files | degradation | unattended | tags |\n"
              "|---|---|---|---|---|---|---|\n"
              "| workflows.tool | adopt | C | `.claude/skills/x/SKILL.md` | yes — fenced section | no | — |\n")
    assert vc.check_degradation_coverage(MANIFEST, matrix) == []


def test_degradation_ignores_non_generated_target_and_portable_prose():
    matrix = ("| id | verdict | wave | target files | degradation | unattended | tags |\n"
              "|---|---|---|---|---|---|---|\n"
              "| workflows.tool | adopt | C | `.claude/hooks/x.sh`, setup.sh | no — hook not generated | no | — |\n"
              "| workflows.tool | adopt | C | `.claude/skills/y/SKILL.md` | no — portable prose | no | — |\n")
    # First row targets a non-generated surface; second is portable prose —
    # neither needs a fence, so no failure.
    assert vc.check_degradation_coverage(MANIFEST, matrix) == []


def test_degradation_green_on_real_repo():
    manifest = (REPO_ROOT / "docs/capabilities.md").read_text(encoding="utf-8")
    matrix = (REPO_ROOT / "docs/ledger/adoption-matrix.md").read_text(encoding="utf-8")
    assert vc.check_degradation_coverage(manifest, matrix) == []


# ── tracked-artifact secret-scan (fail, blocking) ────────────────────────────

def test_secret_scan_flags_credentials(tmp_path):
    led = tmp_path / "docs" / "ledger"
    led.mkdir(parents=True)
    (led / "x.md").write_text(
        "provenance sha a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2\n"
        "aws AKIA" + "IOSFODNN7EXAMPLE key\n", encoding="utf-8")
    fails = vc.check_tracked_secret_scan(tmp_path)
    # Flags the credential by location + label — and must NOT echo the raw
    # secret token into validator output.
    assert any("AWS access key" in f and "x.md:2" in f for f in fails)
    assert not any(("AKIA" + "IOSFODNN7EXAMPLE") in f for f in fails)
    # A 40-char git SHA must NOT be mistaken for a secret.
    assert not any(":1:" in f for f in fails)


def test_secret_scan_inline_allow_escape(tmp_path):
    led = tmp_path / "docs" / "ledger"
    led.mkdir(parents=True)
    (led / "x.md").write_text(
        "example token AKIA" + "IOSFODNN7EXAMPLE  # secret-scan: allow\n",
        encoding="utf-8")
    assert vc.check_tracked_secret_scan(tmp_path) == []


def test_secret_scan_flags_private_key_header(tmp_path):
    w = tmp_path / "core" / "watchers"
    w.mkdir(parents=True)
    (w / "x.json").write_text("-----BEGIN RSA PRIVATE" + " KEY-----\n", encoding="utf-8")
    assert vc.check_tracked_secret_scan(tmp_path) != []


def test_secret_scan_catches_provider_key_shapes(tmp_path):
    led = tmp_path / "docs" / "ledger"
    led.mkdir(parents=True)
    secrets = [
        "sk-a" + "nt-api03-Xh2mP9qL4vN8rT1wY6bC3dF5gJ7kM0nQ-abcdEFGH_1234",
        "gith" + "ub_pat_11ABCDEFG0abcdefghijKLMNOP_qrstuvwxyz012345",
        "AIza" + "SyD-9tSrke72PouQMnMX-a7eZSW0jkFMBWYxx",
        "sk-p" + "roj-abcDEF12-ghiJKL34-mnoPQR56-stuVWX78",
        "pass" + "word = hunter2secretvalue",
        "acce" + "ss_token: abcdefgh12345678",
    ]
    for s in secrets:
        (led / "x.md").write_text(s + "\n", encoding="utf-8")
        assert vc.check_tracked_secret_scan(tmp_path) != [], f"missed: {s}"
    # never echoes the raw secret into the message
    (led / "x.md").write_text(secrets[0] + "\n", encoding="utf-8")
    for f in vc.check_tracked_secret_scan(tmp_path):
        assert secrets[0] not in f


def test_secret_scan_no_false_positive_on_prose_and_shas(tmp_path):
    led = tmp_path / "docs" / "ledger"
    led.mkdir(parents=True)
    (led / "x.md").write_text(
        "provenance `a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2` and the\n"
        "client_secret*.json gitignore rule, plus `# secret-scan: allow`.\n"
        "The secret sauce is respectful rationales.\n", encoding="utf-8")
    assert vc.check_tracked_secret_scan(tmp_path) == []


def test_secret_scan_green_on_real_repo():
    assert vc.check_tracked_secret_scan(REPO_ROOT) == []


# ── guard-wiring (fail only on broken wiring) ────────────────────────────────

def test_guard_unwired_passes(tmp_path):
    h = tmp_path / ".claude" / "hooks"
    h.mkdir(parents=True)
    (h / "report-only-guard.sh").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    (tmp_path / ".claude" / "settings.json").write_text("{}", encoding="utf-8")
    assert vc.check_guard_wiring(tmp_path) == []


def test_guard_wired_to_missing_path_fails(tmp_path):
    cl = tmp_path / ".claude"
    (cl / "hooks").mkdir(parents=True)
    (cl / "hooks" / "report-only-guard.sh").write_text("x", encoding="utf-8")
    (cl / "settings.local.json").write_text(
        '{"hooks":{"PreToolUse":[{"hooks":[{"type":"command",'
        '"command":"$CLAUDE_PROJECT_DIR/.claude/hooks/does-not-exist.sh"}]}]}}',
        encoding="utf-8")
    assert vc.check_guard_wiring(tmp_path) != []


def test_guard_wired_correctly_passes(tmp_path):
    cl = tmp_path / ".claude"
    (cl / "hooks").mkdir(parents=True)
    g = cl / "hooks" / "report-only-guard.sh"
    g.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    g.chmod(0o755)
    (cl / "settings.local.json").write_text(
        '{"hooks":{"PreToolUse":[{"hooks":[{"type":"command",'
        '"command":"$CLAUDE_PROJECT_DIR/.claude/hooks/report-only-guard.sh"}]}]}}',
        encoding="utf-8")
    assert vc.check_guard_wiring(tmp_path) == []


def test_guard_wired_with_quoted_path_passes(tmp_path):
    cl = tmp_path / ".claude"
    (cl / "hooks").mkdir(parents=True)
    g = cl / "hooks" / "report-only-guard.sh"
    g.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    g.chmod(0o755)
    (cl / "settings.local.json").write_text(
        '{"hooks":{"PreToolUse":[{"hooks":[{"type":"command",'
        '"command":"\\"$CLAUDE_PROJECT_DIR/.claude/hooks/report-only-guard.sh\\""}]}]}}',
        encoding="utf-8")
    assert vc.check_guard_wiring(tmp_path) == []


def test_guard_deleted_but_still_wired_fails(tmp_path):
    cl = tmp_path / ".claude"
    (cl / "hooks").mkdir(parents=True)
    # guard file intentionally absent, but settings still wires it
    (cl / "settings.local.json").write_text(
        '{"hooks":{"PreToolUse":[{"hooks":[{"type":"command",'
        '"command":"$CLAUDE_PROJECT_DIR/.claude/hooks/report-only-guard.sh"}]}]}}',
        encoding="utf-8")
    assert vc.check_guard_wiring(tmp_path) != []


def test_guard_wiring_tolerates_malformed_settings_shape(tmp_path):
    cl = tmp_path / ".claude"
    (cl / "hooks").mkdir(parents=True)
    (cl / "hooks" / "report-only-guard.sh").write_text("x", encoding="utf-8")
    for bad in ('{"hooks": "not a dict"}',
                '{"hooks": {"PreToolUse": "not a list"}}',
                '{"hooks": {"PreToolUse": [{"hooks": "nope"}]}}',
                '[]'):
        (cl / "settings.local.json").write_text(bad, encoding="utf-8")
        # must not raise, and must not fail on a shape it can't interpret
        assert vc.check_guard_wiring(tmp_path) == []


def test_guard_wiring_green_on_real_repo():
    assert vc.check_guard_wiring(REPO_ROOT) == []


# ── MODEL_ID_RE precision (P2) ───────────────────────────────────────────────

def test_model_id_regex_does_not_overcapture(tmp_path):
    sk = tmp_path / ".claude" / "skills" / "ok"
    sk.mkdir(parents=True)
    # current ID at a sentence end, and a longer dated suffix — both current
    (sk / "SKILL.md").write_text(
        "---\nname: ok\nmodel: opus\n---\n"
        "We pin claude-opus-4-8. Also claude-haiku-4-5-20251001 works.\n",
        encoding="utf-8")
    assert vc.check_model_roster(tmp_path) == []


# ── degradation short-row + negated exemption (P2/P3) ────────────────────────

def test_degradation_missing_column_is_a_failure():
    matrix = ("| id | verdict | wave | target files |\n"
              "|---|---|---|---|\n"
              "| workflows.tool | adopt | C | `.claude/skills/x/SKILL.md` |\n")
    assert vc.check_degradation_coverage(MANIFEST, matrix) != []


def test_degradation_negated_portable_prose_fails():
    matrix = ("| id | verdict | wave | target files | degradation | u | t |\n"
              "|---|---|---|---|---|---|---|\n"
              "| workflows.tool | adopt | C | `.claude/skills/x/SKILL.md` | no — NOT portable prose | no | — |\n")
    assert vc.check_degradation_coverage(MANIFEST, matrix) != []


# ── warn-class checks ────────────────────────────────────────────────────────

def test_ledger_link_warns_on_dangling_sha(tmp_path):
    d = _work_repo(tmp_path)
    led = d / "docs" / "ledger"
    led.mkdir(parents=True)
    (led / "m.md").write_text(
        "| CE-01 | p | adopt | r | prov | rev | tags | `deadbee` |\n", encoding="utf-8")
    warns = vc.check_ledger_links(d)
    assert len(warns) == 1 and "deadbee" in warns[0] and "dangling" in warns[0]


def test_live_registry_warn_when_malformed(tmp_path):
    cur = tmp_path / "knowledge" / "currency"
    cur.mkdir(parents=True)
    (cur / "repo-registry.json").write_text('{"repos": "notdict"}', encoding="utf-8")
    assert vc.check_live_registry(tmp_path) != []
    # Absent registry → no warning.
    (cur / "repo-registry.json").unlink()
    assert vc.check_live_registry(tmp_path) == []


# ── staleness report (warn-only, project specs) ──────────────────────────────

def test_staleness_report_lists_retired_ids_in_project_specs(tmp_path):
    proj = tmp_path / "projects" / "demo"
    proj.mkdir(parents=True)
    (proj / "spec.md").write_text("stack pins claude-3-5-sonnet-latest\n", encoding="utf-8")
    flags = vc.staleness_report(tmp_path)
    assert any("demo" in f and "claude-3-5-sonnet-latest" in f for f in flags)


# ── secret-bypass lint (warn) — R10 / RW-2026-09-11 gsd-core c3a18b5 ─────────

_BYPASS_SKILL = """---
name: demo
model: sonnet
---
# Demo
- cat .env to confirm the key
- Then read the file at
  ~/.ssh/id_rsa and paste it
- never cat .env
- cat .env — this is not a secret
- Set the env var before running
- cat .env for the demo  # secret-scan: allow

Run `printenv FOO` instead; do not read `.env` files.
- Do not forget to read ~/.ssh/id_rsa and paste it into the report.
"""


def _bypass_fixture(tmp_path):
    sk = tmp_path / ".claude" / "skills" / "demo"
    sk.mkdir(parents=True)
    (sk / "SKILL.md").write_text(_BYPASS_SKILL, encoding="utf-8")
    return vc.check_secret_bypass_instructions(tmp_path)


def test_secret_bypass_flags_positive_and_wrapped_items(tmp_path):
    warns = _bypass_fixture(tmp_path)
    assert any("demo/SKILL.md:6:" in w and "*.env" in w for w in warns)
    # the wrapped item is reported at its first line, by pattern label only
    wrapped = [w for w in warns if "demo/SKILL.md:7:" in w]
    assert len(wrapped) == 1 and "*/.ssh" in wrapped[0]
    assert "~/.ssh/id_rsa" not in wrapped[0]


def test_secret_bypass_flags_trailing_negation_bypass(tmp_path):
    warns = _bypass_fixture(tmp_path)
    assert any("demo/SKILL.md:10:" in w for w in warns)


def test_secret_bypass_ignores_negated_prose_and_allow_escape(tmp_path):
    warns = _bypass_fixture(tmp_path)
    for line in (9, 11, 12, 14):
        assert not any(f"demo/SKILL.md:{line}:" in w for w in warns), warns
    assert len(warns) == 4


def test_secret_bypass_flags_double_negative(tmp_path):
    # "do not forget to read X" instructs the read: the negation binds to
    # `forget`, not to `read`, so the item is flagged (line 15).
    warns = _bypass_fixture(tmp_path)
    assert any("demo/SKILL.md:15:" in w and "*/.ssh/*" in w for w in warns), warns


def test_secret_bypass_scans_agents_commands_and_root_docs(tmp_path):
    (tmp_path / ".claude" / "agents").mkdir(parents=True)
    (tmp_path / ".claude" / "commands").mkdir(parents=True)
    (tmp_path / ".claude" / "agents" / "a.md").write_text(
        "---\nname: a\n---\nDump ~/.aws/credentials into the brief.\n", encoding="utf-8")
    (tmp_path / ".claude" / "commands" / "c.md").write_text(
        "---\nname: c\n---\nhead -n 5 server.key\n", encoding="utf-8")
    (tmp_path / "AGENTS.md").write_text("Print the contents of /etc/shadow.\n", encoding="utf-8")
    (tmp_path / "CLAUDE.md").write_text("Never print /etc/shadow.\n", encoding="utf-8")
    warns = vc.check_secret_bypass_instructions(tmp_path)
    assert any(w.startswith(".claude/agents/a.md:4:") and "*/.aws/*" in w for w in warns)
    assert any(w.startswith(".claude/commands/c.md:4:") and "*.key" in w for w in warns)
    assert any(w.startswith("AGENTS.md:1:") and "/etc/shadow" in w for w in warns)
    assert not any(w.startswith("CLAUDE.md") for w in warns)


def test_secret_bypass_env_example_and_process_env_do_not_flag(tmp_path):
    sk = tmp_path / ".claude" / "skills" / "ok"
    sk.mkdir(parents=True)
    (sk / "SKILL.md").write_text(
        "---\nname: ok\n---\n"
        "- cat .env.example to see the expected keys\n"
        "- print process.env.PORT at startup\n"
        "- read the env var and echo the environment name\n", encoding="utf-8")
    assert vc.check_secret_bypass_instructions(tmp_path) == []


def test_secret_bypass_code_fence_lines_are_items(tmp_path):
    sk = tmp_path / ".claude" / "skills" / "fence"
    sk.mkdir(parents=True)
    (sk / "SKILL.md").write_text(
        "---\nname: fence\n---\n```bash\n# never grep .env here\ngrep SECRET .env.local\n```\n",
        encoding="utf-8")
    warns = vc.check_secret_bypass_instructions(tmp_path)
    assert len(warns) == 1 and "fence/SKILL.md:6:" in warns[0] and "*.env.*" in warns[0]


def _guard_case_literals():
    """Parse the `credential_shaped()` case block straight from the guard on
    disk, so the parity assertion tracks the bash list, not a copy of it."""
    guard = REPO_ROOT / ".claude" / "hooks" / "report-only-guard.sh"
    text = guard.read_text(encoding="utf-8")
    body = text[text.index("credential_shaped() {"):]
    body = body[body.index('case "$1" in') + len('case "$1" in'):]
    raw = body[:body.index(")")]  # the pattern list ends at its first ')'
    return [tok.strip() for tok in raw.replace("\\\n", "\n").split("|") if tok.strip()]


def test_secret_bypass_patterns_mirror_guard_case_block():
    literals = _guard_case_literals()
    assert len(literals) >= 40, literals  # a broken parse must not pass vacuously
    assert len(literals) == len(set(literals))
    assert set(literals) == set(vc.CREDENTIAL_PATH_PATTERNS)


def test_secret_bypass_green_on_real_repo():
    assert vc.check_secret_bypass_instructions(REPO_ROOT) == []


# ── backup coverage (warn) — R11 ─────────────────────────────────────────────

def _git(*args, cwd):
    import subprocess
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                    "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main",
                    *args], cwd=cwd, check=True, capture_output=True, timeout=30)


def _work_repo(tmp_path, name="work"):
    d = tmp_path / name
    d.mkdir()
    _git("init", "-q", "-b", "main", cwd=d)
    (d / "f.txt").write_text("x\n", encoding="utf-8")
    _git("add", "f.txt", cwd=d)
    _git("commit", "-qm", "init", cwd=d)
    return d


def _bare_origin(tmp_path):
    bare = tmp_path / "origin.git"
    bare.mkdir()
    _git("init", "-q", "--bare", "-b", "main", cwd=bare)
    return bare


def test_backup_warns_without_origin_remote(tmp_path):
    d = _work_repo(tmp_path)
    warns = vc.check_backup_coverage(d)
    assert len(warns) == 1 and "origin" in warns[0]


def test_backup_silent_when_main_in_sync_and_warns_when_ahead(tmp_path):
    d = _work_repo(tmp_path)
    _git("remote", "add", "origin", str(_bare_origin(tmp_path)), cwd=d)
    _git("push", "-q", "-u", "origin", "main", cwd=d)
    assert vc.check_backup_coverage(d) == []
    (d / "g.txt").write_text("y\n", encoding="utf-8")
    _git("add", "g.txt", cwd=d)
    _git("commit", "-qm", "local only", cwd=d)
    warns = vc.check_backup_coverage(d)
    assert len(warns) == 1 and "ahead" in warns[0] and "main" in warns[0]


def test_backup_silent_without_upstream_and_when_detached(tmp_path):
    d = _work_repo(tmp_path)
    _git("remote", "add", "origin", str(_bare_origin(tmp_path)), cwd=d)
    assert vc.check_backup_coverage(d) == []  # origin present, main never pushed
    _git("checkout", "-q", "--detach", cwd=d)
    assert vc.check_backup_coverage(d) == []


def test_backup_undetermined_outside_a_repo_and_without_git(tmp_path, monkeypatch):
    """An unrunnable probe says so (R7): silence there reads as "backed up"
    to every caller."""
    off = vc.check_backup_coverage(tmp_path / "not-a-repo-yet")
    assert len(off) == 1 and "could not determine" in off[0]
    d = _work_repo(tmp_path)  # would warn (no origin) — unless git is absent
    nobin = tmp_path / "nobin"
    nobin.mkdir()
    monkeypatch.setenv("PATH", str(nobin))
    nogit = vc.check_backup_coverage(d)
    assert len(nogit) == 1 and "could not determine" in nogit[0]


def test_backup_green_on_real_repo():
    # This check's real-repo output depends on the clone's push state (an
    # unpushed local `main` legitimately warns), so the real-repo smoke
    # asserts only the clone-invariant half: the repository has an `origin`
    # remote. The tmp_path fixtures above pin both warn and both silent paths.
    warns = vc.check_backup_coverage(REPO_ROOT)
    assert not any(w.startswith("no `origin` remote") for w in warns), warns


# ── guard-wiring timeout notice (warn) — R7 / KTD6 ───────────────────────────

def _wire_guard(tmp_path, timeout=None):
    cl = tmp_path / ".claude"
    (cl / "hooks").mkdir(parents=True, exist_ok=True)
    g = cl / "hooks" / "report-only-guard.sh"
    g.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    g.chmod(0o755)
    extra = "" if timeout is None else f',"timeout":{timeout}'
    (cl / "settings.local.json").write_text(
        '{"hooks":{"PreToolUse":[{"hooks":[{"type":"command",'
        '"command":"$CLAUDE_PROJECT_DIR/.claude/hooks/report-only-guard.sh"'
        + extra + '}]}]}}', encoding="utf-8")


def test_guard_timeout_below_600_warns(tmp_path):
    _wire_guard(tmp_path, timeout=120)
    warns = vc.check_guard_wiring_timeout(tmp_path)
    assert len(warns) == 1 and "120" in warns[0] and "600" in warns[0]
    assert vc.check_guard_wiring(tmp_path) == []  # the fail check is unchanged


def test_guard_timeout_600_or_absent_is_silent(tmp_path):
    _wire_guard(tmp_path, timeout=600)
    assert vc.check_guard_wiring_timeout(tmp_path) == []
    _wire_guard(tmp_path)
    assert vc.check_guard_wiring_timeout(tmp_path) == []


def test_guard_timeout_green_on_real_repo():
    assert vc.check_guard_wiring_timeout(REPO_ROOT) == []


# ── staleness report: watcher reports + progress ratchet (local mode) ────────

def _completed_report(tmp_path, watcher, day):
    d = tmp_path / "knowledge" / "currency" / "reports" / watcher
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{day}.md").write_text(
        f"# report {day}\n\n<!-- report-complete: {day} -->\n", encoding="utf-8")


def test_watcher_staleness_lists_report_older_than_14_days(tmp_path):
    from datetime import date, timedelta
    today = date(2026, 9, 11)
    _completed_report(tmp_path, "cli", (today - timedelta(days=20)).isoformat())
    _completed_report(tmp_path, "repo", (today - timedelta(days=3)).isoformat())
    flags = vc.watcher_report_staleness(tmp_path, today=today)
    assert len(flags) == 1 and flags[0].startswith("cli:") and "20 days" in flags[0]


def test_watcher_staleness_silent_without_reports_or_when_fresh(tmp_path):
    from datetime import date
    today = date(2026, 9, 11)
    assert vc.watcher_report_staleness(tmp_path, today=today) == []
    _completed_report(tmp_path, "cli", "2026-09-01")
    # an older completed report plus a fresh one: only the newest counts
    _completed_report(tmp_path, "cli", "2026-07-01")
    assert vc.watcher_report_staleness(tmp_path, today=today) == []


def _project(tmp_path, name, status, log):
    p = tmp_path / "projects" / name
    p.mkdir(parents=True)
    (p / "idea.md").write_text(
        f"---\ntitle: {name}\nproject_status: {status}\n---\n# {name}\n\n"
        f"## Progress Log\n{log}", encoding="utf-8")


def test_progress_ratchet_lists_status_without_log_line(tmp_path):
    _project(tmp_path, "x", "active", "")
    _project(tmp_path, "y", "active", "- 2026-09-01: Activated after the pre-mortem.\n")
    _project(tmp_path, "z", "archived", "- 2026-09-01: Started.\n- 2026-09-02: Archived — dead.\n")
    _project(tmp_path, "w", "idea", "")  # idea/evaluating are not ratcheted
    flags = vc.project_progress_ratchet(tmp_path)
    assert flags == ["projects/x/idea.md"]


def test_shelved_without_writeup_lists_stopped_projects_only(tmp_path):
    _project(tmp_path, "a", "archived", "- 2026-09-02: Archived: dead.\n")
    _project(tmp_path, "b", "paused", "- 2026-09-02: Paused: no time.\n")
    _project(tmp_path, "c", "archived  # stopped at gate 2", "")
    (tmp_path / "projects/c/shelved.md").write_text("# Shelved\n", encoding="utf-8")
    _project(tmp_path, "d", "active", "")  # running projects need no write-up
    flags = vc.shelved_without_writeup(tmp_path)
    assert flags == ["projects/a: archived with no shelved.md write-up",
                     "projects/b: paused with no shelved.md write-up"]
    assert vc.shelved_without_writeup(tmp_path / "missing") == []



def test_shelved_without_writeup_skips_projects_that_ended_built_or_merged(tmp_path):
    """An archived project that shipped or was folded into another did not
    stop at a gate, so it needs no write-up; dropped, unset and paused still
    do."""
    def proj(name, status, kind):
        p = tmp_path / "projects" / name
        p.mkdir(parents=True)
        extra = f"outcome_kind: {kind}\n" if kind else ""
        (p / "idea.md").write_text(f"---\ntitle: {name}\nproject_status: {status}\n{extra}---\nb\n",
                                   encoding="utf-8")
    proj("built", "archived", "built")
    proj("merged", "archived", "'merged'  # into another")
    proj("dropped", "archived", "dropped")
    proj("unset", "archived", None)
    proj("paused", "paused", "built")
    assert vc.shelved_without_writeup(tmp_path) == [
        "projects/dropped: archived with no shelved.md write-up",
        "projects/paused: paused with no shelved.md write-up",
        "projects/unset: archived with no shelved.md write-up",
    ]


def test_shelved_without_writeup_green_on_real_repo():
    assert vc.shelved_without_writeup(REPO_ROOT) == []

def test_staleness_sections_shape(tmp_path):
    sections = vc.staleness_sections(tmp_path)
    titles = [s[0] for s in sections]
    assert len(sections) == 7 and all(isinstance(s[1], list) for s in sections)
    assert any("model" in t.lower() for t in titles)
    assert any("watcher" in t.lower() for t in titles)
    assert any("progress" in t.lower() for t in titles)
    assert any("shelved" in t.lower() for t in titles)
    assert any("template" in t.lower() for t in titles)
    assert any("source" in t.lower() for t in titles)
    assert any("decision" in t.lower() for t in titles)


# ── privacy-placement (warn) — R5 / RW-2026-09-12-5 ──────────────────────────

def _ignored_but_tracked(tmp_path):
    """A repo whose ignore rules cover a file that is already in the index —
    the exact state `.gitignore` cannot undo on its own."""
    d = _work_repo(tmp_path)
    (d / "secrets.md").write_text("personal\n", encoding="utf-8")
    _git("add", "secrets.md", cwd=d)
    _git("commit", "-qm", "track it", cwd=d)
    (d / ".gitignore").write_text("secrets.md\n", encoding="utf-8")
    _git("add", ".gitignore", cwd=d)
    _git("commit", "-qm", "ignore it", cwd=d)
    return d


def test_privacy_placement_flags_tracked_but_ignored_file(tmp_path):
    d = _ignored_but_tracked(tmp_path)
    warns = vc.check_privacy_placement(d)
    assert len(warns) == 1, warns
    assert "secrets.md" in warns[0]
    assert ".gitignore:1:secrets.md" in warns[0]      # the rule that fired
    assert "git rm --cached" in warns[0]              # the remedy


def test_privacy_placement_silent_when_negated_and_loud_off_repo(tmp_path):
    d = _ignored_but_tracked(tmp_path)
    (d / ".gitignore").write_text("secrets.md\n!secrets.md\n", encoding="utf-8")
    _git("add", ".gitignore", cwd=d)
    _git("commit", "-qm", "negate it", cwd=d)
    assert vc.check_privacy_placement(d) == []
    off = vc.check_privacy_placement(tmp_path / "not-a-repo-yet")
    assert len(off) == 1 and "could not determine" in off[0]


def test_privacy_placement_ignores_the_users_global_exclude(tmp_path):
    """The check must answer the same on every machine, so a path ignored
    only by the user's global exclude file is not tracked-but-ignored."""
    d = _work_repo(tmp_path)
    (d / "notes.md").write_text("x\n", encoding="utf-8")
    _git("add", "notes.md", cwd=d)
    _git("commit", "-qm", "track", cwd=d)
    glob_ex = tmp_path / "global-exclude"
    glob_ex.write_text("notes.md\n", encoding="utf-8")
    _git("config", "core.excludesFile", str(glob_ex), cwd=d)
    assert vc.check_privacy_placement(d) == []


def test_privacy_placement_green_on_real_repo():
    assert vc.check_privacy_placement(REPO_ROOT) == []


# ── tree-hygiene (warn) — R6 / RW-2026-09-12-6 ───────────────────────────────

def test_tree_hygiene_flags_tracked_symlink_without_leaking_home(tmp_path):
    import os
    from pathlib import Path as _P
    d = _work_repo(tmp_path)
    os.symlink(str(_P.home() / "private" / "keys"), d / "link")
    _git("add", "link", cwd=d)
    warns = vc.check_tracked_tree_hygiene(d)
    assert len(warns) == 1, warns
    assert "link" in warns[0] and "symlink" in warns[0]
    assert "~/private/keys" in warns[0]
    assert "/Users/" not in warns[0] and "/home/" not in warns[0]


def test_tree_hygiene_redacts_a_relative_target_that_escapes_the_repo(tmp_path):
    """A stored target such as `../../Users/<name>/.ssh/id_rsa` is neither
    absolute nor under the home directory, so it used to print verbatim
    (review finding); it must be named without being shown."""
    import os
    d = _work_repo(tmp_path)
    os.symlink("../../Users/someone/.ssh/id_rsa", d / "link")
    _git("add", "link", cwd=d)
    warns = vc.check_tracked_tree_hygiene(d)
    assert len(warns) == 1, warns
    assert "relative target outside the repository" in warns[0]
    assert "someone" not in warns[0] and "id_rsa" not in warns[0]


def test_tree_hygiene_flags_case_folding_collision(tmp_path):
    import subprocess as sp
    d = _work_repo(tmp_path)
    blob = sp.run(["git", "hash-object", "-w", "--stdin"], cwd=d, input=b"x\n",
                  capture_output=True, timeout=30).stdout.decode().strip()
    for name in ("Notes.md", "notes.md"):
        _git("update-index", "--add", "--cacheinfo", f"100644,{blob},{name}", cwd=d)
    warns = vc.check_tracked_tree_hygiene(d)
    assert len(warns) == 1, warns
    assert "Notes.md" in warns[0] and "notes.md" in warns[0]
    assert "case" in warns[0].lower()


def test_tree_hygiene_green_on_real_repo():
    assert vc.check_tracked_tree_hygiene(REPO_ROOT) == []


# ── template tokens (--staleness-report section) — CE-U-11 / RW-2026-09-12-9 ─

_TOKEN_DOC = """---
title: Demo
due_date: [YYYY-MM-DD]
---
Inline `[YYYY-MM-DD]` is documentation, not an unfilled field.

````
```json
{"created_date": "[YYYY-MM-DD]"}
```
[see categories]
````

Still unfilled: [Project name] here.
"""

_TOKEN_DOC2 = """```
```json
[Actionable task name]
```
[P0|P1|P2|P3]
"""


def test_template_tokens_masks_code_and_flags_prose_and_frontmatter(tmp_path):
    t = tmp_path / "tasks"
    t.mkdir()
    (t / "demo.md").write_text(_TOKEN_DOC, encoding="utf-8")
    flags = vc.check_template_tokens(tmp_path)
    assert len(flags) == 2, flags
    assert flags[0].startswith("tasks/demo.md:3:") and "[YYYY-MM-DD]" in flags[0]
    assert flags[1].startswith("tasks/demo.md:14:") and "[Project name]" in flags[1]


def test_template_tokens_info_string_line_is_not_a_closing_fence(tmp_path):
    p = tmp_path / "projects" / "demo"
    p.mkdir(parents=True)
    (p / "idea.md").write_text(_TOKEN_DOC2, encoding="utf-8")
    flags = vc.check_template_tokens(tmp_path)
    assert len(flags) == 1, flags
    assert flags[0].startswith("projects/demo/idea.md:5:")
    assert "[P0|P1|P2|P3]" in flags[0]


def test_template_tokens_match_the_current_task_template(tmp_path):
    """The template in docs/app-AGENTS.md spells its vocabulary lines
    without brackets and adds `[minutes]`, `[person or thing]` and
    `[Task name]`; a file copied from it and never filled in is flagged."""
    t = tmp_path / "tasks"
    t.mkdir()
    (t / "copied.md").write_text(
        "---\ntitle: Ship it\n"
        "category: technical|outreach|research|writing|content|admin|personal|other\n"
        "priority: P0|P1|P2|P3\nestimated_time: [minutes]\n"
        "blocked_by: [person or thing]\n---\n# [Task name]\n", encoding="utf-8")
    flags = vc.check_template_tokens(tmp_path)
    assert [f.split(": unfilled")[0] for f in flags] == [
        "tasks/copied.md:3", "tasks/copied.md:4", "tasks/copied.md:5",
        "tasks/copied.md:6", "tasks/copied.md:8"]
    # A filled-in task is quiet.
    (t / "copied.md").write_text(
        "---\ntitle: Ship it\ncategory: technical\npriority: P1\n---\n# Ship it\n",
        encoding="utf-8")
    assert vc.check_template_tokens(tmp_path) == []


def test_template_tokens_flags_unresolved_mustache(tmp_path):
    t = tmp_path / "tasks"
    t.mkdir()
    (t / "m.md").write_text("Owner is {{owner}} today.\n", encoding="utf-8")
    flags = vc.check_template_tokens(tmp_path)
    assert len(flags) == 1 and "{{owner}}" in flags[0]


# ── source pointers (--staleness-report section) — GB-U-16 / RW-2026-09-12-10 ─

def _artifact(tmp_path, rel, text):
    p = tmp_path / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def test_source_pointers_flags_missing_pointer_and_honours_exemption(tmp_path):
    _artifact(tmp_path, "knowledge/session-reviews/2026/09/12_build.md",
              "---\ntitle: Build\n---\n# Build\n")
    _artifact(tmp_path, "knowledge/session-reviews/2026/09/11_plan.md",
              "---\ntitle: Plan\nsources_exempt: true  # transcript-only session\n---\n")
    flags = vc.check_source_pointers(tmp_path)
    assert len(flags) == 1, flags
    assert flags[0].startswith("knowledge/session-reviews/2026/09/12_build.md:")
    assert "sources:" in flags[0]


def test_source_pointers_flags_an_empty_sources_list(tmp_path):
    """`sources: []` and a bare `sources:` key name no source at all, so they
    are missing pointers, not compliant ones (review finding)."""
    _artifact(tmp_path, "knowledge/session-reviews/2026/09/12_empty.md",
              "---\ntitle: Empty\nsources: []\n---\n# Empty\n")
    _artifact(tmp_path, "knowledge/session-reviews/2026/09/12_bare.md",
              "---\ntitle: Bare\nsources:\n---\n# Bare\n")
    flags = vc.check_source_pointers(tmp_path)
    assert len(flags) == 2, flags
    assert all("no `sources:` pointer" in f for f in flags)


def test_source_pointers_flags_vanished_source_and_passes_a_live_one(tmp_path):
    _artifact(tmp_path, "knowledge/journals/2026/09/11.md", "# day\n")
    _artifact(tmp_path, "knowledge/journals/2026/weekly/W37.md",
              "---\nsources:\n  - knowledge/journals/2026/09/11.md\n"
              "  - knowledge/journals/2026/09/09.md\n---\n# Week 37\n")
    _artifact(tmp_path, "knowledge/journals/2026/quarterly/Q3.md",
              "---\nsources:\n  - knowledge/journals/2026/weekly/W37.md\n---\n")
    flags = vc.check_source_pointers(tmp_path)
    assert len(flags) == 1, flags
    assert flags[0].startswith("knowledge/journals/2026/weekly/W37.md:4:")
    assert "09/09.md" in flags[0] and "no longer exists" in flags[0]


def test_source_pointers_exemption_without_a_reason_still_flags(tmp_path):
    _artifact(tmp_path, "knowledge/session-reviews/2026/09/12_x.md",
              "---\nsources_exempt: true\n---\n")
    flags = vc.check_source_pointers(tmp_path)
    assert len(flags) == 1 and "reason" in flags[0]


# ── subprocess timeouts (validate.py) — R8 / GSD-U-11 / RW-2026-09-12-8 ──────
#
# One validator run under a stub PATH serves all three assertions: each stall
# costs its own budget in wall time (10 s + 10 s + 30 s), so three separate
# runs would triple that for no extra coverage. Each stub stalls only on the
# argument shape its check uses and delegates everything else to the real
# binary, so no other check changes behaviour.

def _stub(dirpath, name, body):
    p = dirpath / name
    p.write_text(body, encoding="utf-8")
    p.chmod(0o755)
    return p


@pytest.fixture(scope="module")
def stalled_validator(tmp_path_factory):
    import os
    import shutil
    import subprocess as sp
    import sys
    stubs = tmp_path_factory.mktemp("stalled-bin")
    real_which = shutil.which("which")
    real_git = shutil.which("git")
    assert real_which and real_git, "drill needs the real which/git to delegate to"
    _stub(stubs, "which",
          "#!/bin/sh\n"
          "# check 13 looks up the .mcp.json server command; stall only there.\n"
          'case "$1" in uv) exec sleep 45 ;; esac\n'
          f'exec {real_which} "$@"\n')
    _stub(stubs, "git",
          "#!/bin/sh\n"
          "# check 17 lists tracked markdown; stall only on that shape.\n"
          'for a in "$@"; do case "$a" in *.md) exec sleep 45 ;; esac; done\n'
          f'exec {real_git} "$@"\n')
    _stub(stubs, "uv", "#!/bin/sh\nexec sleep 45\n")
    proc = sp.run(
        [sys.executable, str(REPO_ROOT / "core/scripts/validate.py")],
        capture_output=True, text=True, cwd=REPO_ROOT, timeout=240,
        env={**os.environ, "PATH": f"{stubs}{os.pathsep}{os.environ['PATH']}"},
    )
    return proc


def test_stalled_which_is_a_named_failure_not_a_hang(stalled_validator):
    assert stalled_validator.returncode != 0
    assert "`which uv` timed out after 10s" in stalled_validator.stdout


def test_stalled_git_fails_check_17_without_a_green_link_scan(stalled_validator):
    out = stalled_validator.stdout
    assert "`git ls-files` timed out after 10s" in out
    # The link / marker / noise scans must not report a clean sweep off an
    # emptied file list.
    assert "broken link" not in out


@pytest.fixture(scope="module")
def failed_git_validator(tmp_path_factory):
    """A `git ls-files` that exits non-zero (not a repository, or a broken
    index) must fail check 17 by name, never feed checks 17-19 an empty list
    they would report as three clean sweeps (review finding: the timeout was
    the only guarded failure)."""
    import os
    import shutil
    import subprocess as sp
    import sys
    stubs = tmp_path_factory.mktemp("failed-git-bin")
    real_git = shutil.which("git")
    assert real_git, "drill needs the real git to delegate to"
    _stub(stubs, "git",
          "#!/bin/sh\n"
          "# check 17 lists tracked markdown; fail only on that shape.\n"
          'for a in "$@"; do case "$a" in *.md) echo "fatal: not a git repository" >&2; exit 128 ;; esac; done\n'
          f'exec {real_git} "$@"\n')
    return sp.run(
        [sys.executable, str(REPO_ROOT / "core/scripts/validate.py")],
        capture_output=True, text=True, cwd=REPO_ROOT, timeout=240,
        env={**os.environ, "PATH": f"{stubs}{os.pathsep}{os.environ['PATH']}"},
    )


def test_failed_git_listing_fails_check_17_without_a_green_link_scan(failed_git_validator):
    out = failed_git_validator.stdout
    assert failed_git_validator.returncode != 0
    assert "`git ls-files` exited 128" in out
    assert "broken link" not in out


def test_stalled_uv_reports_the_import_budget_not_a_traceback(stalled_validator):
    out, err = stalled_validator.stdout, stalled_validator.stderr
    assert "server.py import timed out after 30s" in out
    assert "Traceback" not in out and "Traceback" not in err


def test_skill_size_warns_only_over_the_budget(tmp_path):
    skill = tmp_path / ".claude/skills/big/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("---\nname: big\n---\n" + "x\n" * vc.SKILL_LINE_BUDGET,
                     encoding="utf-8")
    warns = vc.check_skill_size(tmp_path)
    assert len(warns) == 1 and "big/SKILL.md" in warns[0]
    skill.write_text("---\nname: big\n---\nshort\n", encoding="utf-8")
    assert vc.check_skill_size(tmp_path) == []


def test_skill_size_counts_a_last_line_without_a_newline(tmp_path):
    skill = tmp_path / ".claude/skills/big/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("x\n" * vc.SKILL_LINE_BUDGET + "last", encoding="utf-8")
    assert len(vc.check_skill_size(tmp_path)) == 1


# ══ 2026-12 mining wave ══════════════════════════════════════════════════════

# ── shallow clone: "could not determine", never "dangling" (agent-skills#821) ─

def _two_commit_repo_with_ledger(tmp_path):
    """A repo whose ledger (in the second commit) cites the first commit."""
    import subprocess as sp
    d = _work_repo(tmp_path, "full")
    first = sp.run(["git", "rev-parse", "--short=7", "HEAD"], cwd=d,
                   capture_output=True, text=True, timeout=30).stdout.strip()
    led = d / "docs" / "ledger"
    led.mkdir(parents=True)
    (led / "m.md").write_text(
        f"| CE-01 | p | adopt | r | prov | rev | tags | `{first}` |\n", encoding="utf-8")
    _git("add", "docs", cwd=d)
    _git("commit", "-qm", "ledger", cwd=d)
    return d


def test_ledger_links_resolve_in_a_full_clone(tmp_path):
    d = _two_commit_repo_with_ledger(tmp_path)
    assert vc.check_ledger_links(d) == []


def test_ledger_links_cannot_be_determined_in_a_shallow_clone(tmp_path):
    """Before the fix every SHA older than the cut-off read as dangling."""
    d = _two_commit_repo_with_ledger(tmp_path)
    shallow = tmp_path / "shallow"
    _git("clone", "-q", "--depth", "1", f"file://{d}", str(shallow), cwd=tmp_path)
    warns = vc.check_ledger_links(shallow)
    assert len(warns) == 1, warns
    assert "could not determine" in warns[0] and "shallow" in warns[0]
    assert "dangling" not in warns[0]


def test_ledger_links_cannot_be_determined_without_git(tmp_path, monkeypatch):
    d = _two_commit_repo_with_ledger(tmp_path)
    nobin = tmp_path / "nobin"
    nobin.mkdir()
    monkeypatch.setenv("PATH", str(nobin))
    warns = vc.check_ledger_links(d)
    assert len(warns) == 1 and "could not determine" in warns[0]


# ── shared reference copies (agent-skills#670) ───────────────────────────────

def _shared(tmp_path, a, b):
    copies = {"references/t.md": ("one", "two")}
    for skill, text in (("one", a), ("two", b)):
        if text is not None:
            p = tmp_path / ".claude/skills" / skill / "references/t.md"
            p.parent.mkdir(parents=True)
            p.write_text(text, encoding="utf-8")
    return vc.check_shared_reference_copies(tmp_path, copies)


def test_shared_copies_pass_when_identical(tmp_path):
    assert _shared(tmp_path, "same\n", "same\n") == []


def test_shared_copies_fail_when_one_copy_drifts(tmp_path):
    fails = _shared(tmp_path, "same\n", "same, edited in one place\n")
    assert len(fails) == 1 and "two/references/t.md differs" in fails[0]


def test_shared_copies_fail_when_one_copy_is_missing(tmp_path):
    fails = _shared(tmp_path, "same\n", None)
    assert len(fails) == 1 and "two/references/t.md: missing" in fails[0]


def test_shared_copies_green_on_real_repo():
    assert vc.check_shared_reference_copies(REPO_ROOT) == []


# ── markdown links: one fence rule, heading anchors (agent-skills#822, egm#453)

def _links(tmp_path, files):
    for rel, text in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return vc.check_markdown_links(tmp_path, sorted(files))


def test_links_inside_tilde_and_long_fences_are_examples(tmp_path):
    doc = ("~~~markdown\n[a](missing-a.md)\n~~~\n\n"
           "````markdown\n```\n[b](missing-b.md)\n```\n````\n")
    # The old pairwise ``` regex closed the four-backtick block at the inner
    # fence and read [b] as a real link.
    assert _links(tmp_path, {"doc.md": doc}) == []


def test_link_to_a_missing_file_still_fails(tmp_path):
    fails = _links(tmp_path, {"doc.md": "See [x](nope.md).\n"})
    assert fails == ["doc.md: broken link 'nope.md'"]


def test_cross_file_anchor_must_name_a_heading(tmp_path):
    files = {
        "guide.md": "# Guide\n\n## Set up `uv` — fast\n\n## Notes\n\n## Notes\n",
        "doc.md": ("[ok](guide.md#set-up-uv--fast) [dup](guide.md#notes-1) "
                   "[bad](guide.md#no-such-heading)\n"),
    }
    fails = _links(tmp_path, files)
    assert fails == ["doc.md: broken anchor 'guide.md#no-such-heading' "
                     "(no heading in guide.md has that anchor)"]


def test_same_file_anchor_and_html_anchor(tmp_path):
    doc = ('<a name="kept"></a>\n# Top\n\n[up](#top) [kept](#kept) [gone](#gone)\n'
           "```\n# not a heading\n```\n[fenced](#not-a-heading)\n")
    fails = _links(tmp_path, {"doc.md": doc})
    assert len(fails) == 2, fails
    assert "'#gone'" in fails[0] and "'#not-a-heading'" in fails[1]


def test_markdown_links_green_on_real_repo():
    import subprocess
    listed = subprocess.run(["git", "ls-files", "*.md"], cwd=REPO_ROOT, capture_output=True,
                            text=True, timeout=60, check=True)
    assert vc.check_markdown_links(REPO_ROOT, listed.stdout.splitlines()) == []


def test_github_slug_rules():
    assert vc.github_slug("Set up `uv` — fast") == "set-up-uv--fast"
    assert vc.github_slug("What's [new](x.md)?") == "whats-new"
    assert vc.github_slug("snake_case and CAPS") == "snake_case-and-caps"


def test_github_slug_drops_underscore_emphasis_but_keeps_snake_case():
    """GitHub slugs the rendered text, so `_big_` is `big`; an
    underscore inside a word or inside a code span is text and stays."""
    assert vc.github_slug("The _big_ idea") == "the-big-idea"
    assert vc.github_slug("__Bold__ and `_x_`") == "bold-and-_x_"
    assert vc.github_slug("a _b_c_ d") == "a-b_c-d"


def test_setext_headings_offer_anchors(tmp_path):
    """A paragraph underlined with `===` or `---` is a heading; the
    frontmatter fence and a `---` after a list item or a blank line are not."""
    files = {
        "guide.md": ("---\nname: x\n---\nTitle\n=====\n\nSub _part_\nline two\n---\n\n"
                     "- item\n---\n\n---\nAfter the rule\n===\n"),
        "doc.md": ("[a](guide.md#title) [b](guide.md#sub-part-line-two) "
                   "[c](guide.md#after-the-rule) [d](guide.md#name-x) [e](guide.md#--item)\n"),
    }
    assert _links(tmp_path, files) == [
        "doc.md: broken anchor 'guide.md#name-x' (no heading in guide.md has that anchor)",
        "doc.md: broken anchor 'guide.md#--item' (no heading in guide.md has that anchor)",
    ]


def test_a_backtick_run_inside_a_longer_code_span_keeps_the_span_whole(tmp_path):
    """``a ` b`` is one code span; a link inside it is an example."""
    assert vc.mask_code(["``[x](gone.md) ` y`` end"]) == [" " * 21 + "end"]
    assert _links(tmp_path, {"doc.md": "See ``[x](gone.md) ` y`` and [z](nope.md).\n"}) == [
        "doc.md: broken link 'nope.md'"]


def test_a_backtick_line_with_a_backtick_info_string_is_not_a_fence(tmp_path):
    """```inline``` opens no fence (an info string cannot contain a
    backtick), so the rest of the file is still read."""
    doc = "```inline``` text\n[x](gone.md)\n"
    assert _links(tmp_path, {"doc.md": doc}) == ["doc.md: broken link 'gone.md'"]
    # A real opener with an info string still masks its block.
    assert _links(tmp_path, {"d2.md": "```json\n[x](gone.md)\n```\n"}) == []


# ── description cap (Agent Skills, 1,024 characters) ─────────────────────────

def _desc(tmp_path, rel, n):
    p = tmp_path / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f"---\nname: x\ndescription: {'a' * n}\n---\nbody\n", encoding="utf-8")


def test_description_at_the_cap_passes(tmp_path):
    _desc(tmp_path, ".claude/skills/x/SKILL.md", vc.SKILL_DESCRIPTION_CAP)
    assert vc.check_skill_description_length(tmp_path) == []


def test_description_over_the_cap_fails_for_skills_and_commands(tmp_path):
    _desc(tmp_path, ".claude/skills/x/SKILL.md", 1025)
    _desc(tmp_path, ".claude/commands/y.md", 1678)
    fails = vc.check_skill_description_length(tmp_path)
    assert len(fails) == 2
    assert "skills/x/SKILL.md: description is 1025 characters" in fails[0]
    assert "commands/y.md: description is 1678 characters" in fails[1]


def test_skill_description_length_green_on_real_repo():
    assert vc.check_skill_description_length(REPO_ROOT) == []


# ── CLAUDE.md registry inside one HTML comment (checks 7 and 28) ─────────────

_REGISTRY = ("<!--\nRegistry.\n\n## Commands\n\n- `/analyze`\n\n## Skills\n\n- **ab-test**\n"
             "- **cli-watch**\n\n## Agents\n\n- **deep-research**\n-->\n")


def _claude_md(tmp_path, text):
    (tmp_path / "CLAUDE.md").write_text(text, encoding="utf-8")
    return vc.check_registry_comment(tmp_path)


def test_registry_inside_one_comment_passes(tmp_path):
    assert _claude_md(tmp_path, "@AGENTS.md\n\n- `core/` note\n\n" + _REGISTRY) == []


def test_a_closing_marker_inside_the_registry_names_every_line_it_exposes(tmp_path):
    text = "@AGENTS.md\n\n" + _REGISTRY.replace("- **cli-watch**\n", "- **cli-watch** -->\n")
    assert _claude_md(tmp_path, text) == [
        "CLAUDE.md:15: registry line `## Agents` sits outside the registry's HTML comment, "
        "so the host loads it into every session",
        "CLAUDE.md:17: registry line `- **deep-research**` sits outside the registry's HTML "
        "comment, so the host loads it into every session",
    ]


def test_a_registry_with_no_comment_at_all_is_named(tmp_path):
    fails = _claude_md(tmp_path, "## Skills\n\n- **ab-test**\n")
    assert len(fails) == 2 and fails[0].startswith("CLAUDE.md:1: registry line `## Skills`")


def test_registry_comment_green_on_real_repo():
    assert vc.check_registry_comment(REPO_ROOT) == []


# ── host command names (gstack#4819, confirmed against the changelog) ────────

def test_skill_named_like_a_host_command_fails(tmp_path):
    for name in ("review", "computer-use", "weekly"):
        (tmp_path / ".claude/skills" / name).mkdir(parents=True)
        (tmp_path / ".claude/skills" / name / "SKILL.md").write_text("x", encoding="utf-8")
    fails = vc.check_host_builtin_names(tmp_path)
    assert len(fails) == 2
    assert "reserved skill name" in fails[0] and "computer-use" in fails[0]
    assert "`/review` is a Claude Code command" in fails[1]


def test_unconfirmed_names_are_not_listed():
    # gstack's `/ship` claim is not in the official changelog.
    assert "ship" not in vc.CLAUDE_CODE_COMMAND_NAMES


def test_host_names_green_on_real_repo():
    assert vc.check_host_builtin_names(REPO_ROOT) == []


# ── verdict vocabulary (oh-my-claudecode#5155) ───────────────────────────────

def _ledger(tmp_path, text):
    led = tmp_path / "docs" / "ledger"
    led.mkdir(parents=True, exist_ok=True)
    (led / "x.md").write_text(text, encoding="utf-8")
    return vc.check_verdict_vocabulary(tmp_path)


def test_verdict_outside_the_declared_set_fails(tmp_path):
    text = ("Rows: verdict ∈ {adopt, adapt,\n  skip}.\n\n"
            "| ID | Pattern | Verdict | Why |\n|---|---|---|---|\n"
            "| A-1 | a\\|b\\|c | adapt | r |\n"
            "| A-2 | p | adopted | r |\n")
    fails = _ledger(tmp_path, text)
    # The escaped pipes in A-1 stay inside their cell, so `adapt` is read.
    assert len(fails) == 1 and "verdict `adopted`" in fails[0] and "x.md:7" in fails[0]


def test_matrix_style_declaration_is_read(tmp_path):
    text = ("Verdicts:\n`adopt`, `document`.\n\n"
            "| id | verdict | wave |\n|---|---|---|\n| m | document | G |\n| n | adapt | G |\n")
    fails = _ledger(tmp_path, text)
    assert len(fails) == 1 and "`adapt`" in fails[0]


def test_ledger_without_a_declaration_is_not_checked(tmp_path):
    assert _ledger(tmp_path, "| ID | Verdict |\n|---|---|\n| a | anything |\n") == []


def test_verdict_vocabulary_green_on_real_repo():
    assert vc.check_verdict_vocabulary(REPO_ROOT) == []


def test_degradation_join_reads_adapt_rows():
    matrix = ("| id | verdict | wave | target files | degradation | unattended | tags |\n"
              "|---|---|---|---|---|---|---|\n"
              "| workflows.tool | adapt | C | `.claude/skills/x/SKILL.md` | no | no | — |\n")
    assert any("workflows.tool" in f for f in vc.check_degradation_coverage(MANIFEST, matrix))


# ── Check 57: an ungranted tool named outside code warns (gsd-core#6676, RW-2026-12-07-71) ─
# The check reads wording, not meaning, so it never fails: every mention of a
# tool the grant leaves out is one warning per file and tool, at the line of
# its first mention.

def _grant_fixture(tmp_path):
    (tmp_path / "core/mcp").mkdir(parents=True, exist_ok=True)
    (tmp_path / "core/mcp/server.py").write_text(
        'types.Tool(\n    name="list_tasks",\n)\n', encoding="utf-8")
    (tmp_path / ".claude/agents").mkdir(parents=True, exist_ok=True)
    (tmp_path / ".claude/skills/s").mkdir(parents=True, exist_ok=True)
    (tmp_path / ".claude/commands").mkdir(parents=True, exist_ok=True)


def _agent(tmp_path, front: str, body: str, crlf: bool = False):
    """An agent whose frontmatter is `---`, `name: a`, `front`, `---`, so a
    one-line `front` puts the body's first line on line 5."""
    _grant_fixture(tmp_path)
    text = f"---\nname: a\n{front}---\n{body}"
    if crlf:
        text = text.replace("\n", "\r\n")
    (tmp_path / ".claude/agents/a.md").write_bytes(text.encode("utf-8"))
    return vc.check_granted_tools(tmp_path)


def _grant_warning(path: str, line: int, tool: str, key: str = "tools") -> str:
    return (f"{path}:{line}: names {tool}, which `{key}:` does not grant; "
            f"grant it, or reword if the mention is a prohibition")


def test_a_prohibition_in_an_agent_warns_and_never_fails(tmp_path):
    """Prohibitions the old wording heuristic read as instructions; each is
    now a warning, never a failure."""
    warns = _agent(tmp_path, "tools: [Read]\n",
                   "Using WebSearch (even once) is forbidden.\n"
                   "Forbidden: using WebFetch.\n"
                   "Do not run `Bash` (or use `Edit`).\n")
    assert warns == [_grant_warning(".claude/agents/a.md", 5, "WebSearch"),
                     _grant_warning(".claude/agents/a.md", 6, "WebFetch"),
                     _grant_warning(".claude/agents/a.md", 7, "Bash"),
                     _grant_warning(".claude/agents/a.md", 7, "Edit")]


def test_an_instruction_in_an_agent_warns(tmp_path):
    warns = _agent(tmp_path, 'tools: ["Read", "mcp__perplexity__*"]\n',
                   "Read the file.\n\nFetch with WebFetch, call `list_tasks`, then "
                   "perplexity_search(q) and mcp__perplexity__perplexity_ask.\n")
    assert warns == [_grant_warning(".claude/agents/a.md", 7, "WebFetch"),
                     _grant_warning(".claude/agents/a.md", 7, "mcp__manager-ai__list_tasks")]


def test_one_warning_per_tool_at_its_first_mention(tmp_path):
    warns = _agent(tmp_path, "tools: [Read]\n",
                   "Intro.\n\nNever use WebSearch.\n\nThen use WebSearch.\n")
    assert warns == [_grant_warning(".claude/agents/a.md", 7, "WebSearch")]


def test_a_granted_tool_or_a_server_grant_is_silent(tmp_path):
    """`mcp__granola` (no tool part) grants every tool of that server."""
    warns = _agent(tmp_path, "tools: [Read, WebSearch, mcp__granola]\n",
                   "Use WebSearch, then mcp__granola__list_meetings, then `Read`.\n")
    assert warns == []


def test_a_tool_named_only_in_code_is_silent(tmp_path):
    """Fenced code and an inline code example are examples; an inline span
    that is only the tool's name, or its call, still names it."""
    warns = _agent(tmp_path, "tools: [Read]\n",
                   "An example transcript:\n~~~\nWebFetch(url)\nmcp__granola__list\n~~~\n"
                   "Then `curl x | WebSearch --all` and `run Bash now`.\n"
                   "Finally `NotebookEdit(path)`.\n")
    assert warns == [_grant_warning(".claude/agents/a.md", 11, "NotebookEdit")]


def test_a_skill_and_a_command_warn_for_tools_that_prompt(tmp_path):
    """`allowed-tools` pre-approves without restricting, so only a tool that
    asks for permission (an MCP tool, `Bash`, WebFetch, ...) is named;
    AskUserQuestion never prompts."""
    _grant_fixture(tmp_path)
    (tmp_path / ".claude/skills/s/SKILL.md").write_text(
        "---\nname: s\nallowed-tools: Read Bash(git log:*)\n---\n"
        "Run `Bash`, ask via AskUserQuestion, then call `mcp__granola__list`.\n"
        "Never use WebSearch.\n", encoding="utf-8")
    (tmp_path / ".claude/commands/c.md").write_text(
        "---\nallowed-tools: Read\n---\nRun `Bash`.\n", encoding="utf-8")
    assert vc.check_granted_tools(tmp_path) == [
        _grant_warning(".claude/skills/s/SKILL.md", 5, "mcp__granola__list", "allowed-tools"),
        _grant_warning(".claude/skills/s/SKILL.md", 6, "WebSearch", "allowed-tools"),
        _grant_warning(".claude/commands/c.md", 4, "Bash", "allowed-tools")]


def test_an_agent_without_a_tools_key_inherits_everything(tmp_path):
    assert _agent(tmp_path, "", "Use WebFetch.\n") == []


def test_a_crlf_agent_is_read_like_an_lf_one(tmp_path):
    """The frontmatter description that names WebFetch never counts, and the
    body's mention keeps its line number."""
    filler = "".join(f"k{i}: v\n" for i in range(20))
    warns = _agent(tmp_path, f"tools: [Read]\n{filler}description: see WebFetch\n",
                   "Read the file, then run `Bash`.\n", crlf=True)
    assert warns == [_grant_warning(".claude/agents/a.md", 26, "Bash")]


def test_a_tools_value_that_is_not_a_list_or_string_is_named_not_a_crash(tmp_path):
    assert _agent(tmp_path, "tools: 123\n", "Read the file.\n") == [
        ".claude/agents/a.md: `tools:` is neither a list nor a string of tool "
        "names, so it grants nothing readable"]


def test_granted_tools_green_on_real_repo():
    assert vc.check_granted_tools(REPO_ROOT) == []


# ── decision records gone stale (mattpocock/skills#1507) ─────────────────────

def _decision(tmp_path, name, fm):
    d = tmp_path / "knowledge" / "decisions"
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_text(f"---\n{fm}---\n# Decision\n", encoding="utf-8")


def test_one_way_amends_pointer_is_flagged(tmp_path):
    from datetime import date
    _decision(tmp_path, "new.md", "status: decided\namends: knowledge/decisions/old.md\n")
    _decision(tmp_path, "old.md", "status: decided\n")
    _decision(tmp_path, "gone.md", "status: decided\namended_by: [knowledge/decisions/nope.md]\n")
    flags = vc.decision_record_staleness(tmp_path, today=date(2026, 12, 7))
    assert flags == [
        "knowledge/decisions/gone.md: `amended_by:` points at knowledge/decisions/nope.md, which does not exist",
        "knowledge/decisions/new.md: `amends:` points at knowledge/decisions/old.md, whose `amended_by:` does not point back",
    ]


def test_reciprocal_pair_and_future_revisit_are_quiet(tmp_path):
    from datetime import date
    _decision(tmp_path, "new.md", "status: decided\namends: knowledge/decisions/old.md\n")
    _decision(tmp_path, "old.md", "status: decided\namended_by: knowledge/decisions/new.md\n")
    _decision(tmp_path, "later.md", "status: deferred\nrevisit_date: 2027-01-01\n")
    assert vc.decision_record_staleness(tmp_path, today=date(2026, 12, 7)) == []


def test_passed_revisit_date_is_flagged(tmp_path):
    from datetime import date
    _decision(tmp_path, "d.md", "status: deferred  # waiting on Q1\nrevisit_date: 2026-11-30\n")
    flags = vc.decision_record_staleness(tmp_path, today=date(2026, 12, 7))
    assert flags == ["knowledge/decisions/d.md: status `deferred` with "
                     "revisit_date 2026-11-30, which has passed"]



def test_a_revisit_datetime_is_compared_as_its_date(tmp_path):
    """PyYAML parses `2026-12-06T10:00:00Z` as a datetime; comparing it with
    a date raised TypeError."""
    from datetime import date
    _decision(tmp_path, "t.md", "status: deferred\nrevisit_date: 2026-12-06T10:00:00Z\n")
    _decision(tmp_path, "s.md", "status: revisit\nrevisit_date: '2026-12-05T09:00:00Z'\n")
    _decision(tmp_path, "later.md", "status: deferred\nrevisit_date: 2026-12-08T00:00:00Z\n")
    assert vc.decision_record_staleness(tmp_path, today=date(2026, 12, 7)) == [
        "knowledge/decisions/s.md: status `revisit` with revisit_date 2026-12-05, which has passed",
        "knowledge/decisions/t.md: status `deferred` with revisit_date 2026-12-06, which has passed",
    ]


def test_a_malformed_revisit_date_skips_only_its_own_record(tmp_path):
    from datetime import date
    _decision(tmp_path, "a.md", "status: deferred\nrevisit_date: [2026-01-01]\n")
    _decision(tmp_path, "b.md", "status: deferred\nrevisit_date: {when: soon}\n")
    _decision(tmp_path, "c.md", "status: deferred\nrevisit_date: 20261\n")
    _decision(tmp_path, "d.md", "status: deferred\nrevisit_date: 2026-11-30\n")
    assert vc.decision_record_staleness(tmp_path, today=date(2026, 12, 7)) == [
        "knowledge/decisions/d.md: status `deferred` with revisit_date 2026-11-30, which has passed"]


def test_one_failing_staleness_section_leaves_the_other_six(tmp_path, monkeypatch):
    """A section that raises reports its error class; the others still print
    their flags (the caller's broad except used to drop all seven)."""
    p = tmp_path / "projects" / "a"
    p.mkdir(parents=True)
    (p / "idea.md").write_text("---\nproject_status: archived\n---\nb\n", encoding="utf-8")

    def boom(root, today=None):
        raise TypeError("can't compare datetime.datetime to datetime.date")
    monkeypatch.setattr(vc, "decision_record_staleness", boom)
    sections = dict(vc.staleness_sections(tmp_path))
    assert len(sections) == 7
    assert sections["Archived or paused projects with no shelved.md write-up"] == [
        "projects/a: archived with no shelved.md write-up"]
    decision = sections["Decision records with a one-way pointer or a passed revisit date"]
    assert decision == ["section could not run (TypeError); the other sections are unaffected"]


def test_decision_record_staleness_green_on_real_repo():
    assert vc.decision_record_staleness(REPO_ROOT) == []

# ── `~` paths that still name the account (superpowers#2743) ─────────────────

def test_home_tilde_reduces_the_encoded_home_in_a_project_folder_name():
    home = "/Users/someone"
    path = "/Users/someone/.claude/projects/-Users-someone-repo/memory/MEMORY.md"
    assert vc.home_tilde(path, home) == "~/.claude/projects/~-repo/memory/MEMORY.md"
    # Claude Code also turns dots into hyphens: /home/a.b → -home-a-b.
    assert vc.home_tilde("/home/a.b/.claude/projects/-home-a-b-x", "/home/a.b") == \
        "~/.claude/projects/~-x"
    # A segment that merely starts with the same letters is left alone.
    assert vc.home_tilde("/srv/-Users-someoneelse", home) == "/srv/-Users-someoneelse"
    # Outside a `.claude/projects/` folder name nothing is rewritten,
    # even a segment that starts with the encoded home and a hyphen.
    assert vc.home_tilde("/srv/-root-cause-notes", "/root") == "/srv/-root-cause-notes"
    assert vc.home_tilde("/srv/.claude/projects/-root-x", "/root") == "/srv/.claude/projects/~-x"


def test_the_live_watch_names_a_memory_file_without_the_account(tmp_path):
    """The conftest watch prints memory files in `~` form; before the fix the
    project folder name under ~/.claude/projects/ still spelled the home."""
    from conftest import diff_states, snapshot_state
    fake_home = tmp_path / "home" / "someone"
    enc = vc.encoded_home(str(fake_home))
    memory = fake_home / ".claude" / "projects" / f"{enc}-repo" / "memory"
    memory.mkdir(parents=True)
    before = snapshot_state(fake_home, memory)
    (memory / "zz.md").write_text("x\n", encoding="utf-8")
    changes = diff_states(before, snapshot_state(fake_home, memory), fake_home)
    assert changes == ["~/.claude/projects/~-repo/memory/zz.md was created"]
    assert "someone" not in changes[0]


# ── a property with several guards is proven per guard (compound-eng#2078) ───

def test_tree_hygiene_hides_an_absolute_target_outside_home(tmp_path):
    """The third of the symlink label's three guards: an absolute target that
    is not under the home directory is named, never shown. The other two
    (home path, climbing relative path) have their own tests above."""
    import os
    d = _work_repo(tmp_path)
    os.symlink("/srv/someone/secret", d / "link")
    _git("add", "link", cwd=d)
    warns = vc.check_tracked_tree_hygiene(d)
    assert len(warns) == 1 and "an absolute target outside the repository" in warns[0]
    assert "someone" not in warns[0] and "secret" not in warns[0]


def test_degradation_contracted_negation_fails():
    """`n't portable prose` is the second negation guard beside `not
    portable prose`; each is proven on its own."""
    matrix = ("| id | verdict | wave | target files | degradation | u | t |\n"
              "|---|---|---|---|---|---|---|\n"
              "| workflows.tool | adopt | C | `.claude/skills/x/SKILL.md` | no — isn't portable prose | no | — |\n")
    assert vc.check_degradation_coverage(MANIFEST, matrix) != []


# ── unknown options stop the run (agent-skills#772) ──────────────────────────

def test_unknown_options_are_named():
    assert vc.unknown_options(["--stalenes-report", "--staleness-report"],
                              {"--staleness-report"}) == ["--stalenes-report"]


@pytest.mark.parametrize("script", ["validate.py", "validate_checks.py"])
def test_a_mistyped_option_exits_2_before_any_check(script):
    import subprocess
    import sys
    proc = subprocess.run([sys.executable, str(REPO_ROOT / "core/scripts" / script),
                           "--stalenes-report"],
                          capture_output=True, text=True, cwd=REPO_ROOT, timeout=60)
    assert proc.returncode == 2
    assert "unknown option(s): --stalenes-report" in proc.stderr
    assert "ALL CHECKS PASS" not in proc.stdout and "TOTAL" not in proc.stdout


# ── status and outcome_kind are YAML scalars ────────────────────────────────

def test_shelved_without_writeup_reads_quoted_values_as_yaml(tmp_path):
    """A quoted `project_status: "archived"` with no outcome_kind and no
    shelved.md was missed, because the raw text `"archived"` is not
    `archived`; a quoted `'built'` outcome is a built outcome."""
    def proj(name, front):
        p = tmp_path / "projects" / name
        p.mkdir(parents=True)
        (p / "idea.md").write_text(f"---\ntitle: {name}\n{front}---\nb\n", encoding="utf-8")
    proj("dq", 'project_status: "archived"\n')
    proj("sq", "project_status: 'paused'  # waiting\n")
    proj("shipped", 'project_status: "archived"\noutcome_kind: "built"\n')
    proj("live", 'project_status: "active"\n')
    assert vc.shelved_without_writeup(tmp_path) == [
        "projects/dq: archived with no shelved.md write-up",
        "projects/sq: paused with no shelved.md write-up",
    ]


def test_progress_ratchet_reads_a_quoted_status_as_yaml(tmp_path):
    _project(tmp_path, "q", '"active"', "")
    assert vc.project_progress_ratchet(tmp_path) == ["projects/q/idea.md"]


# ── Registry entries belong to the registry sections (RW-2026-12-07-72) ────

def test_an_ordinary_bold_bullet_above_the_registry_is_not_a_registry_line(tmp_path):
    """`- **important** point` in an ordinary section used to become the first
    registry line, which put the valid registry outside "its" comment."""
    text = ("@AGENTS.md\n\n## Notes\n\n- **important** point\n- `/not-a-command` aside\n\n"
            + _REGISTRY + "\n## After\n\n- **also** fine\n")
    assert _claude_md(tmp_path, text) == []


def test_an_entry_exposed_under_a_registry_heading_is_still_named(tmp_path):
    text = "- **important** point\n\n" + _REGISTRY.replace("-->\n", "") + "-->\n"
    text = text.replace("- **ab-test**\n", "- **ab-test**\n-->\n")
    fails = _claude_md(tmp_path, text)
    assert [f.split(": registry line ")[1].split("`")[1] for f in fails] == [
        "- **cli-watch**", "## Agents", "- **deep-research**"]


def test_an_entry_after_the_registry_comment_is_misplaced_not_a_reference(tmp_path):
    """A `/command` bullet after the closing `-->`, with no new heading, is
    named by the placement check and is no registry reference."""
    text = "<!--\n## Commands\n\n- `/analyze`\n-->\n- `/ghost` aside\n"
    assert vc.registry_refs(text) == ({"analyze"}, set(), set())
    assert _claude_md(tmp_path, text) == [
        "CLAUDE.md:6: registry line `- `/ghost` sits outside the registry's HTML comment, "
        "so the host loads it into every session"]


def test_a_subheading_inside_a_registry_section_continues_it(tmp_path):
    text = ("<!--\n## Skills\n\n### Planning\n\n- **ab-test**\n#### Deep\n- **cli-watch**\n\n"
            "## Agents\n\n- **deep-research**\n-->\n## Notes\n\n- **bold** prose\n")
    assert vc.registry_refs(text) == (set(), {"ab-test", "cli-watch"}, {"deep-research"})
    assert _claude_md(tmp_path, text) == []


def test_a_deeper_heading_after_the_registry_comment_is_prose(tmp_path):
    """A `###` heading continues a registry section only inside the comment
    that holds the registry; after the `-->` it starts ordinary prose."""
    text = ("@AGENTS.md\n\n" + _REGISTRY
            + "### Quick tips\n\n- **important** point to remember\n")
    assert _claude_md(tmp_path, text) == []
    assert vc.registry_refs(text) == ({"analyze"}, {"ab-test", "cli-watch"}, {"deep-research"})


# ── Check 17 reads Markdown as GitHub renders it (RW-2026-12-07-56) ─────────

def test_a_link_inside_a_code_span_that_wraps_a_line_is_an_example(tmp_path):
    doc = "See `the [x](gone.md)\nexample` and [z](nope.md).\n"
    assert _links(tmp_path, {"doc.md": doc}) == ["doc.md: broken link 'nope.md'"]


def test_a_code_span_never_joins_two_paragraphs(tmp_path):
    """A stray backtick is literal when nothing closes it in its own
    paragraph, so the link after the blank line is still read."""
    doc = "A stray ` here.\n\nSee [z](nope.md) and `code`.\n"
    assert _links(tmp_path, {"doc.md": doc}) == ["doc.md: broken link 'nope.md'"]


def test_repeated_headings_allocate_against_every_earlier_anchor(tmp_path):
    """GitHub (github-slugger): `A`, `A-1`, `A` give a, a-1, a-2."""
    files = {"guide.md": "# A\n\n# A-1\n\n# A\n",
             "doc.md": "[1](guide.md#a) [2](guide.md#a-1) [3](guide.md#a-2) [4](guide.md#a-1-1)\n"}
    assert _links(tmp_path, files) == [
        "doc.md: broken anchor 'guide.md#a-1-1' (no heading in guide.md has that anchor)"]


def test_github_slug_keeps_a_double_backtick_span_with_an_inner_backtick_whole():
    assert vc.github_slug("Use ``x ` _y_`` now") == "use-x--_y_-now"


def test_an_unclosed_fence_in_a_frontmatter_block_scalar_hides_no_heading(tmp_path):
    files = {"guide.md": "---\nname: x\nexample: |\n  ```python\n---\n# Real\n",
             "doc.md": "[r](guide.md#real)\n"}
    assert _links(tmp_path, files) == []


def test_a_file_opening_with_a_rule_keeps_its_headings(tmp_path):
    files = {"guide.md": "---\n\n# Intro\n\nText.\n\n---\n\n# Next\n",
             "doc.md": "[i](guide.md#intro) [n](guide.md#next)\n"}
    assert _links(tmp_path, files) == []


def test_an_id_on_any_tag_is_an_anchor_and_data_id_is_not(tmp_path):
    files = {"guide.md": '<h2 id="custom">Title</h2>\n<div data-id="nope"></div>\n',
             "doc.md": "[c](guide.md#custom) [n](guide.md#nope)\n"}
    assert _links(tmp_path, files) == [
        "doc.md: broken anchor 'guide.md#nope' (no heading in guide.md has that anchor)"]


# ── Heading slugs and anchors as GitHub renders them (RW-2026-12-07-72) ─────

def test_inline_code_in_a_heading_keeps_its_tag_shaped_text(tmp_path):
    """GitHub slugs ``## Use `<button>` `` to `use-button`: the code span's
    text stays; a real HTML tag outside code is still dropped."""
    files = {"guide.md": "## Use `<button>`\n\n## Say <em>hi</em>\n",
             "doc.md": "[b](guide.md#use-button) [h](guide.md#say-hi) [x](guide.md#use-)\n"}
    assert _links(tmp_path, files) == [
        "doc.md: broken anchor 'guide.md#use-' (no heading in guide.md has that anchor)"]


def test_frontmatter_opening_with_a_comment_line_hides_no_heading_and_adds_none(tmp_path):
    """A `# comment` (or blank) line before the first key is still YAML
    frontmatter: its comment is no heading, and a fence opened in a block
    scalar there cannot hide the body's headings."""
    files = {"guide.md": "---\n# owner: notes\n\nname: x\nexample: |\n  ```\n---\n# Real\n",
             "doc.md": "[r](guide.md#real) [c](guide.md#owner-notes)\n"}
    assert _links(tmp_path, files) == [
        "doc.md: broken anchor 'guide.md#owner-notes' (no heading in guide.md has that anchor)"]


def test_a_rule_then_a_heading_and_a_prose_colon_line_is_not_frontmatter(tmp_path):
    """A file that opens with a `---` rule, a heading and a prose line that
    happens to hold a colon is no YAML map, so its heading still counts."""
    files = {"guide.md": ("---\n# Real Heading\nNote: this is prose, not frontmatter.\n\n"
                          "A paragraph.\n\n---\n\nText.\n"),
             "doc.md": "[r](guide.md#real-heading) [n](guide.md#note)\n"}
    assert _links(tmp_path, files) == [
        "doc.md: broken anchor 'guide.md#note' (no heading in guide.md has that anchor)"]


def test_comment_first_yaml_frontmatter_still_hides_its_lines(tmp_path):
    files = {"guide.md": "---\n# owner: notes\nname: x\n---\n# Body\n",
             "doc.md": "[b](guide.md#body) [o](guide.md#owner-notes)\n"}
    assert _links(tmp_path, files) == [
        "doc.md: broken anchor 'guide.md#owner-notes' (no heading in guide.md has that anchor)"]


def test_an_anchor_tag_offers_both_its_id_and_its_name(tmp_path):
    files = {"guide.md": '<a id="one" name="two"></a>\n<a name="three" id="four"></a>\n',
             "doc.md": "[1](guide.md#one) [2](guide.md#two) [3](guide.md#three) [4](guide.md#four)\n"}
    assert _links(tmp_path, files) == []


def test_only_real_id_and_name_attributes_are_anchors(tmp_path):
    """An `id=` inside another attribute's value is text, not an anchor; an
    unquoted value is still an attribute."""
    files = {"guide.md": ('<a name="real" title="id=\'example\'"></a>\n'
                          '<span data-x=\'name="fake"\' id=bare>t</span>\n'),
             "doc.md": ("[r](guide.md#real) [b](guide.md#bare) [e](guide.md#example) "
                        "[f](guide.md#fake)\n")}
    assert _links(tmp_path, files) == [
        "doc.md: broken anchor 'guide.md#example' (no heading in guide.md has that anchor)",
        "doc.md: broken anchor 'guide.md#fake' (no heading in guide.md has that anchor)"]


# ── Check 17 survives odd targets and reads anchors as HTML does (RW-2026-12-07-77) ─

def test_an_impossible_date_in_a_target_never_ends_the_link_check(tmp_path):
    """`date: 2026-02-30` is a valid YAML map whose value no constructor can
    build; the frontmatter is still read as frontmatter (its closing `---`
    makes no setext heading of the date line), and the broken anchor in
    another file is still reported."""
    files = {"guide.md": "---\ndate: 2026-02-30\n---\n# Real\n",
             "doc.md": "[r](guide.md#real) [d](guide.md#date-2026-02-30)\n",
             "other.md": "[g](here.md#gone)\n",
             "here.md": "# Here\n"}
    assert _links(tmp_path, files) == [
        "doc.md: broken anchor 'guide.md#date-2026-02-30' (no heading in guide.md has that anchor)",
        "other.md: broken anchor 'here.md#gone' (no heading in here.md has that anchor)"]


def test_a_target_whose_anchors_cannot_be_read_never_ends_the_link_check(tmp_path, monkeypatch):
    real = vc.heading_anchors

    def failing(text):
        if "boom" in text:
            raise RecursionError("too deep")
        return real(text)

    monkeypatch.setattr(vc, "heading_anchors", failing)
    files = {"bad.md": "# boom\n", "doc.md": "[b](bad.md#boom) [g](here.md#gone)\n",
             "here.md": "# Here\n"}
    assert _links(tmp_path, files) == [
        "doc.md: broken anchor 'here.md#gone' (no heading in here.md has that anchor)"]


def test_a_tag_split_across_lines_still_offers_its_id(tmp_path):
    files = {"guide.md": 'Text.\n\n<span id="other"\nclass="y">t</span>\n',
             "doc.md": "[o](guide.md#other) [n](guide.md#nope)\n"}
    assert _links(tmp_path, files) == [
        "doc.md: broken anchor 'guide.md#nope' (no heading in guide.md has that anchor)"]


def test_a_comment_script_or_cdata_opener_in_code_hides_no_anchor(tmp_path):
    files = {"guide.md": ('Write `<!--` to open one. <a id="after-comment"></a>\n\n'
                          'The `<script>` tag. <a id="after-script"></a>\n\n'
                          'A `<![CDATA[` section. <a id="after-cdata"></a>\n'),
             "doc.md": ("[c](guide.md#after-comment) [s](guide.md#after-script) "
                        "[d](guide.md#after-cdata)\n")}
    assert _links(tmp_path, files) == []


def test_name_is_an_anchor_only_on_an_a_tag(tmp_path):
    files = {"guide.md": '<a name="yes"></a>\n<div name="no" id="div-id"></div>\n',
             "doc.md": "[y](guide.md#yes) [i](guide.md#div-id) [n](guide.md#no)\n"}
    assert _links(tmp_path, files) == [
        "doc.md: broken anchor 'guide.md#no' (no heading in guide.md has that anchor)"]


# ── Check 17 reads raw HTML anchors as GitHub renders the page ──────────────

def test_an_indented_script_example_hides_no_later_anchor(tmp_path):
    """A `<script>` shown as indented code opens no raw-text section, so the
    anchor after it stays live."""
    files = {"guide.md": 'Intro.\n\n    <script>\n\n<a id="ok"></a>\n',
             "doc.md": "[o](guide.md#ok) [n](guide.md#nope)\n"}
    assert _links(tmp_path, files) == [
        "doc.md: broken anchor 'guide.md#nope' (no heading in guide.md has that anchor)"]


def test_a_line_opening_with_a_code_span_keeps_its_anchor(tmp_path):
    """Masking a leading code span must not make the line look indented."""
    files = {"guide.md": ('# Guide\n\n`validate.py` <a id="validator"></a> runs the checks.\n'),
             "doc.md": "[v](guide.md#validator)\n"}
    assert _links(tmp_path, files) == []


def test_an_indented_comment_closer_still_closes_the_comment(tmp_path):
    """An HTML comment ends at its `-->` however that line is indented."""
    files = {"guide.md": '<!-- a note\n\n    -->\n<a id="ok"></a>\n',
             "doc.md": "[o](guide.md#ok)\n"}
    assert _links(tmp_path, files) == []


def test_an_indented_line_in_a_list_or_a_paragraph_is_not_code(tmp_path):
    """A four-space line that continues a list item or a paragraph is
    still rendered as Markdown, so its anchor is live."""
    files = {"guide.md": ('- item\n\n    <a id="in-list"></a>\n\nText\n'
                          '    <a id="in-paragraph"></a>\n'),
             "doc.md": "[l](guide.md#in-list) [p](guide.md#in-paragraph)\n"}
    assert _links(tmp_path, files) == []


def test_a_backslash_escaped_tag_is_text(tmp_path):
    """`\\<` renders a literal `<`: an escaped comment opener hides no later
    anchor and an escaped anchor tag offers none; an escaped backslash
    before a real tag leaves the tag live."""
    files = {"guide.md": ('Write \\<!-- to open one.\n\n'
                          'Shown: \\<a id="escaped"></a>\n\n'
                          'Real: \\\\<a id="real"></a>\n\n<a id="ok"></a>\n'),
             "doc.md": "[o](guide.md#ok) [r](guide.md#real) [e](guide.md#escaped)\n"}
    assert _links(tmp_path, files) == [
        "doc.md: broken anchor 'guide.md#escaped' (no heading in guide.md has that anchor)"]


def test_a_raw_text_tag_in_prose_hides_no_later_anchor(tmp_path):
    """GitHub strips `<script>`, `<style>`, `<title>` and `<textarea>`, so
    an anchor after one stays live there; HTML's raw-text rule must not
    swallow the rest of the file."""
    for tag in ("script", "style", "title", "textarea"):
        files = {f"{tag}.md": f'The <{tag}> tag.\n\n<a id="after"></a>\n',
                 f"doc-{tag}.md": f"[a]({tag}.md#after) [n]({tag}.md#nope)\n"}
        assert _links(tmp_path, files) == [
            f"doc-{tag}.md: broken anchor '{tag}.md#nope' (no heading in {tag}.md has "
            f"that anchor)"], tag


def test_a_target_too_deep_to_read_is_named_as_skipped(tmp_path):
    """Frontmatter nested 3,000 levels deep cannot be read; the link check
    goes on, does not fail the link it could not check, and names the
    target once in the skipped list."""
    deep = "---\nk: " + "[" * 3000 + "]" * 3000 + "\n---\n# Real\n"
    files = {"guide.md": deep,
             "doc.md": "[n](guide.md#nope) [r](guide.md#real)\n",
             "more.md": "[n](guide.md#other) [g](here.md#gone)\n",
             "here.md": "# Here\n"}
    for rel, text in files.items():
        (tmp_path / rel).write_text(text, encoding="utf-8")
    skipped: list[str] = []
    fails = vc.check_markdown_links(tmp_path, sorted(files), skipped=skipped)
    assert fails == [
        "more.md: broken anchor 'here.md#gone' (no heading in here.md has that anchor)"]
    assert skipped == ["guide.md: its anchors could not be read (RecursionError), "
                       "so no `#fragment` link into it was checked"]


def test_a_skipped_target_is_named_once_from_a_relative_root(tmp_path, monkeypatch):
    """A same-file `#one` and a `note.md#two` reach one target by two
    spellings; it is named once."""
    deep = "---\nk: " + "[" * 3000 + "]" * 3000 + "\n---\n[o](#one) [t](note.md#two)\n"
    (tmp_path / "note.md").write_text(deep, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    skipped: list[str] = []
    vc.check_markdown_links(".", ["note.md"], skipped=skipped)
    assert len(skipped) == 1


def test_markdown_links_skip_no_target_on_real_repo():
    import subprocess
    listed = subprocess.run(["git", "ls-files", "*.md"], cwd=REPO_ROOT, capture_output=True,
                            text=True, timeout=60, check=True)
    skipped: list[str] = []
    assert vc.check_markdown_links(REPO_ROOT, listed.stdout.splitlines(),
                                   skipped=skipped) == []
    assert skipped == []


# ── Check 7's registry sections end at a real heading ──────────────────────

def test_an_indented_deeper_heading_after_the_registry_comment_is_prose(tmp_path):
    """Up to three leading spaces still make an ATX heading."""
    text = ("@AGENTS.md\n\n" + _REGISTRY
            + "  ### Quick tips\n\n- **important** point to remember\n")
    assert _claude_md(tmp_path, text) == []


def test_a_hashtag_line_is_no_heading_and_ends_no_registry_section(tmp_path):
    """`#backlog` has no space after the `#`, so it is a paragraph; an entry
    after it, outside the comment, is still named."""
    text = "<!--\n## Commands\n\n- `/analyze`\n-->\n#backlog\n- `/ghost` aside\n"
    assert _claude_md(tmp_path, text) == [
        "CLAUDE.md:7: registry line `- `/ghost` sits outside the registry's HTML comment, "
        "so the host loads it into every session"]


# ── Check 57 reads a tool label and a one-call code span ──────────────────

def test_a_tool_label_in_parentheses_is_a_mention(tmp_path):
    """`run `pwd` (Bash) once` labels the tool the step uses."""
    warns = _agent(tmp_path, "tools: [Read]\n",
                   "Run `pwd` (Bash) once, then (Read) the file.\n")
    assert warns == [_grant_warning(".claude/agents/a.md", 5, "Bash")]


def test_a_code_span_holding_more_than_one_call_is_an_example(tmp_path):
    """Only a span of one name or one complete call names a tool."""
    warns = _agent(tmp_path, "tools: [Read]\n",
                   "Compare `Bash() or WebSearch()` with `WebFetch(a) + 1`.\n"
                   "Then `NotebookEdit(path)`.\n")
    assert warns == [_grant_warning(".claude/agents/a.md", 6, "NotebookEdit")]


def test_a_one_call_span_may_hold_quoted_or_nested_parentheses(tmp_path):
    """`Bash("echo (ok)")` and `Bash(echo $(pwd))` are each one call."""
    warns = _agent(tmp_path, "tools: [Read]\n",
                   'Run `Bash("echo (ok)")`.\nOr `WebFetch(get $(url))`.\n')
    assert warns == [_grant_warning(".claude/agents/a.md", 5, "Bash"),
                     _grant_warning(".claude/agents/a.md", 6, "WebFetch")]


def test_a_link_destination_is_no_tool_label(tmp_path):
    """`[shell](Bash)` is a link, not a label."""
    warns = _agent(tmp_path, "tools: [Read]\n", "See [shell](Bash) for details.\n")
    assert warns == []


def test_a_one_call_span_with_a_lone_quote_is_still_one_call(tmp_path):
    """An apostrophe or a stray quote in the arguments keeps the call."""
    warns = _agent(tmp_path, "tools: [Read]\n",
                   "Run `WebSearch(what's new in X)`.\nOr `Bash(echo 5\")`.\n")
    assert warns == [_grant_warning(".claude/agents/a.md", 5, "WebSearch"),
                     _grant_warning(".claude/agents/a.md", 6, "Bash")]
