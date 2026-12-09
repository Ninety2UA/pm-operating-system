#!/usr/bin/env python3
"""U14 enforcement checks as pure functions over a root path (or text
inputs), so each is fixture-testable in isolation and wired into the
sequential validator against the real repo. Fail-class checks return a
list of blocking problems; warn-class return non-blocking notices.

Home of tests: core/scripts/tests/test_validate_checks.py.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import unicodedata
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path

# ── Canonical model roster — declared ONCE (KTD-1 / R2) ──────────────────────
CURRENT_MODEL_ALIASES = {
    "haiku", "sonnet", "opus", "fable", "inherit",
    "default", "best", "opusplan", "sonnet[1m]", "opus[1m]",
}
CURRENT_MODEL_IDS = {
    # current defaults (verified 2026-12-05 against the Claude Code release
    # tags v2.1.280, v2.1.284, v2.1.293 and v2.1.321): Fable 5.2, Opus 5.5,
    # Sonnet 5.5 and Haiku 5.5 are the defaults
    "claude-fable-5-2", "claude-opus-5-5", "claude-sonnet-5-5",
    "claude-haiku-5-5",
    # earlier defaults, still Active (verified 2026-09-11 against the
    # deprecations table): Fable 5.1, Opus 5, Fable 5, Opus 4.8
    "claude-fable-5-1", "claude-opus-5",
    "claude-fable-5", "claude-sonnet-5", "claude-opus-4-8",
    "claude-haiku-4-5-20251001",
    # legacy-but-Active per the deprecations table (docs/capabilities.md)
    "claude-opus-4-7", "claude-opus-4-6", "claude-opus-4-5",
    "claude-opus-4-5-20251101", "claude-sonnet-4-6",
    "claude-sonnet-4-5-20250929",
    # dateless convenience aliases for Active models (cap-models: dateless
    # is a valid alias pre-4.6 and the canonical ID for 4.6+)
    "claude-haiku-4-5", "claude-sonnet-4-5",
}
# Model-ID SHAPE: `claude-` then eventually a digit (distinguishes real IDs
# like claude-opus-4-8 from non-model tokens like claude-code). The trailing
# class excludes a final `.`/`-` and does not span a version separator, so a
# current ID at a sentence end ("…claude-opus-4-8.") or a longer suffix
# ("claude-opus-4-8-20260101") is captured exactly, not mangled into a
# false-positive. `[a-z]+` segments must not themselves end in a digit run
# that belongs to the id.
MODEL_ID_RE = re.compile(r"claude-(?:[a-z]+-)*\d[a-z0-9]*(?:-[a-z0-9]+)*")

# Frontmatter-bearing framework files (tiering scans these).
_FRONTMATTER_GLOBS = (
    ".claude/skills/*/SKILL.md",
    ".claude/agents/*.md",
    ".claude/commands/*.md",
)
# All framework content, incl. references/ (roster scans these — a retired
# ID in a reference file is just as stale).
_CONTENT_GLOBS = _FRONTMATTER_GLOBS + (".claude/skills/**/references/**/*.md",)


def _frontmatter_md(root: Path):
    for g in _FRONTMATTER_GLOBS:
        yield from root.glob(g)


def _content_md(root: Path):
    seen = set()
    for g in _CONTENT_GLOBS:
        for f in root.glob(g):
            if f not in seen:
                seen.add(f)
                yield f


# ── BOM check (fail): Claude Code silently ignores a skill/agent/command file
# whose .md starts with a UTF-8 byte-order mark (fixed upstream in v2.1.239
# as a diagnosis; the file still loads wrong on older builds). Check 1 already
# hard-fails such a file as "no frontmatter fence"; this names the cause.
_BOM = b"\xef\xbb\xbf"
_ROOT_DOC_FILES = ("AGENTS.md", "CLAUDE.md")
_BOM_EXTRA = _ROOT_DOC_FILES + ("docs/*.md",)


def check_bom(root: Path | str) -> list[str]:
    root = Path(root)
    files = list(_frontmatter_md(root))
    for g in _BOM_EXTRA:
        files.extend(root.glob(g))
    out = []
    for f in sorted(set(files)):
        try:
            with f.open("rb") as fh:
                head = fh.read(3)
        except OSError:
            continue
        if head == _BOM:
            out.append(f"{f.relative_to(root)}: starts with a UTF-8 BOM "
                       "(Claude Code ignores such files)")
    return out


def check_model_roster(root: Path | str) -> list[str]:
    """Fail any framework markdown file referencing a model ID outside the
    current roster (i.e. a retired ID). Aliases and non-model `claude-*`
    tokens are ignored by construction."""
    root = Path(root)
    fails = []
    for f in sorted(_content_md(root)):
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            for m in MODEL_ID_RE.findall(line):
                if m not in CURRENT_MODEL_IDS:
                    fails.append(f"{f.relative_to(root)}:{i}: retired/unknown "
                                 f"model ID `{m}`")
    return fails


# ── tiering presence (R2 enforcement) ────────────────────────────────────────
def _frontmatter_block(text: str) -> str | None:
    """The frontmatter block: the opening `---` line through the line before
    the first later line that is exactly `---` (a `---` inside a value or a
    horizontal rule in the body is not a fence). None without an opening
    fence; the whole text when the block is never closed."""
    if not text.startswith("---"):
        return None
    lines = text.splitlines()
    for i, line in enumerate(lines[1:], start=1):
        if line.rstrip("\r") == "---":
            return "\n".join(lines[:i])
    return text


def _top_level_key(text: str, key: str):
    fm = _frontmatter_block(text)
    if fm is None:
        return None
    m = re.search(rf"(?m)^{re.escape(key)}:\s*(.+)$", fm)
    return m.group(1).strip() if m else None


def _scalar_key(text: str, key: str) -> str:
    """A top-level frontmatter key read as YAML reads its value: quotes and a
    trailing `# comment` are removed (`"archived"  # gate 2` is `archived`),
    then lowercased. A value that does not parse as YAML is taken as its raw
    text without the comment; a list or a map is not a scalar and reads "".
    Empty when the key is absent."""
    raw = _top_level_key(text, key)
    if raw is None:
        return ""
    import yaml
    try:
        value = yaml.safe_load(raw)
    except yaml.YAMLError:
        value = raw.split("#")[0]
    if value is None or isinstance(value, (list, dict)):
        return ""
    return str(value).strip().lower()


def _undetermined(subject: str) -> list[str]:
    """The one line a git-backed check emits when git cannot answer at all,
    so silence is never mistaken for a clean result."""
    return [f"could not determine {subject}: git is unavailable or the root "
            f"is not a git repository"]


def encoded_home(home: str) -> str:
    """The home directory as Claude Code spells it inside a per-project folder
    name under `~/.claude/projects/`: every character that is not a letter or
    a digit becomes `-` (`/home/sam/my.project` → `-home-sam-my-project`)."""
    return re.sub(r"[^A-Za-z0-9]", "-", home)


def home_tilde(path: str, home: str) -> str:
    """`~/...` form for a path under the home directory, so no username
    reaches output a PR may quote; any other path is returned unchanged.

    The `~` prefix alone is not enough: Claude Code names each project's
    folder under `~/.claude/projects/` after the project's absolute path, so
    `~/.claude/projects/-Users-<name>-repo/memory` still names the account
    (obra/superpowers#2743). The project-folder segment right under a
    `.claude/projects/` pair has the encoded home it starts with replaced by
    `~` as well (`~-repo`); a segment anywhere else is left alone, so
    `/srv/-root-cause-notes` keeps its name when the home is `/root`."""
    if path == home or path.startswith(home + "/"):
        path = "~" + path[len(home):]
    enc = encoded_home(home)
    if len(enc) > 1:
        segs = path.split("/")
        for i in range(2, len(segs)):
            seg = segs[i]
            if (segs[i - 2] == ".claude" and segs[i - 1] == "projects"
                    and (seg == enc or seg.startswith(enc + "-"))):
                segs[i] = "~" + seg[len(enc):]
        path = "/".join(segs)
    return path


def check_tiering_presence(root: Path | str) -> list[str]:
    """Every skill/agent/command carries a deliberate `model:` assignment
    (a pin or explicit `inherit`). The two watcher skills, pinned at
    creation, pass."""
    root = Path(root)
    fails = []
    for f in sorted(_frontmatter_md(root)):
        model = _top_level_key(f.read_text(encoding="utf-8"), "model")
        if not model:
            fails.append(f"{f.relative_to(root)}: no `model:` assignment "
                         f"(pin or explicit `inherit` required)")
    return fails


# ── degradation coverage join (R4 / U14) ─────────────────────────────────────
def _table_rows(text: str):
    """Yield lists-of-cells for every pipe-table data row (skips separators)."""
    for line in text.splitlines():
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if all(set(c) <= set("-: ") for c in cells):  # separator row
            continue
        yield cells


def _claude_native_ids(manifest_text: str) -> set[str]:
    ids = set()
    for cells in _table_rows(manifest_text):
        if len(cells) >= 3 and cells[2] == "claude-native":
            ids.add(cells[0])
    return ids


# Matrix verdicts that put a change into the tree. `adapt` was missing until
# 2026-12: 27 matrix rows carry it, so the join skipped them all.
ADOPTING_VERDICTS = ("adopt", "adopt-partial", "adapt")

# A capability needs a degradation mechanism only when it is adopted INTO a
# generated body (skill/agent/command). Rows targeting non-generated
# surfaces (hooks, setup.sh, core/, docs/) never reach the portable tree.
_GENERATED_TARGET = re.compile(r"\.claude/(?:skills|agents|commands)/")


def check_degradation_coverage(manifest_text: str, matrix_text: str) -> list[str]:
    """The three-way join: an adoption-matrix row tagged adopt(-partial) or
    adapt (an adaptation lands in the generated body just the same),
    whose id is a manifest claude-native capability AND whose target lands
    in a generated body, must name a degradation mechanism unless it is
    explicitly portable prose."""
    native = _claude_native_ids(manifest_text)
    fails = []
    for cells in _table_rows(matrix_text):
        if len(cells) < 4:
            continue
        cid, verdict = cells[0], cells[1]
        targets = cells[3]
        if verdict not in ADOPTING_VERDICTS:
            continue
        if cid not in native:
            continue
        if not _GENERATED_TARGET.search(targets):
            continue  # not adopted into a generated body — no fence needed
        # A row missing the degradation column entirely (truncated to <5
        # cells) is a violation, not a skip — that is exactly the omission
        # the check exists to catch.
        degradation = cells[4] if len(cells) >= 5 else ""
        deg = degradation.lower()
        # Require an affirmative "yes" mechanism or an explicit, unqualified
        # "portable prose" exemption. A negated form ("not portable prose")
        # must not pass.
        exempt_portable = ("portable prose" in deg
                           and "not portable prose" not in deg
                           and "n't portable prose" not in deg)
        if deg.startswith("yes") or exempt_portable:
            continue
        fails.append(f"degradation-coverage: adopt row `{cid}` (claude-native, "
                     f"generated target) names no degradation mechanism: "
                     f"'{degradation or '<missing column>'}'")
    return fails


# ── tracked-artifact secret-scan (KTD-13, blocking) ──────────────────────────
_SECRET_PATTERNS = (
    (re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"), "private key header"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "AWS access key id"),
    (re.compile(r"\bASIA[0-9A-Z]{16}\b"), "AWS temp key id"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"), "GitHub token"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"), "GitHub fine-grained PAT"),
    (re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"), "Slack token"),
    # Anthropic and OpenAI-project keys carry hyphens right after the prefix,
    # so match the broader shape; the generic sk- backstop follows.
    (re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}"), "Anthropic API key"),
    (re.compile(r"\bsk-proj-[A-Za-z0-9_-]{20,}"), "OpenAI project key"),
    (re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"), "API secret key"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{30,}"), "Google API key"),
    (re.compile(r"\bya29\.[0-9A-Za-z_-]{20,}"), "Google OAuth token"),
    (re.compile(r"\bglpat-[0-9A-Za-z_-]{20,}"), "GitLab PAT"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
     "JWT"),
    # Credential assignments — quoted OR unquoted value with enough entropy.
    (re.compile(r"(?i)\b(?:password|passwd|secret|api[_-]?key|access[_-]?token"
                r"|auth[_-]?token|client[_-]?secret)\b\s*[:=]\s*"
                r"(?:['\"][^'\"]{6,}['\"]|[^\s'\"#]{8,})"),
     "credential assignment"),
)
_SECRET_SCAN_ROOTS = ("docs/ledger", "docs/capabilities.md", "core/watchers")
_ALLOW_ESCAPE = "# secret-scan: allow"


def check_tracked_secret_scan(root: Path | str) -> list[str]:
    """Blocking scan of portfolio-public tracked artifacts for
    credential-shaped strings. Git SHAs (40-char hex) are not matched by
    any pattern; an inline `# secret-scan: allow` exempts a line."""
    root = Path(root)
    targets: list[Path] = []
    for rel in _SECRET_SCAN_ROOTS:
        p = root / rel
        if p.is_dir():
            targets += [f for f in p.rglob("*") if f.is_file()]
        elif p.is_file():
            targets.append(p)
    fails = []
    for f in sorted(targets):
        try:
            text = f.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if _ALLOW_ESCAPE in line:
                continue
            for pat, label in _SECRET_PATTERNS:
                if pat.search(line):
                    fails.append(f"{f.relative_to(root)}:{i}: possible {label} "
                                 f"in tracked artifact")
                    break
    return fails


# ── guard-wiring (KTD-5) ─────────────────────────────────────────────────────
def check_guard_wiring(root: Path | str) -> list[str]:
    """Wiring is NEVER required — the committed-but-unwired guard (and a
    skip-adopter with no guard at all) always passes. But when
    settings.local.json wires any command hook, that hook must resolve to an
    existing, executable script, whatever it points at."""
    import os
    root = Path(root)
    fails = []
    # Any command hook wired locally must resolve to an existing, executable
    # script — this subsumes the guard and never requires it to be wired.
    for hk in _local_command_hooks(root):
        cmd = hk.get("command", "")
        if not isinstance(cmd, str):
            continue
        m = re.search(r"\$CLAUDE_PROJECT_DIR/(\S+)", cmd)
        if not m:
            continue
        # Strip surrounding quotes the command may carry around the
        # path (the style Claude Code's own docs use).
        rel = m.group(1).strip('"\'')
        target = root / rel
        if not target.exists():
            fails.append(f"hook wired in settings.local.json to a "
                         f"missing path: {cmd}")
        elif not os.access(target, os.X_OK):
            fails.append(f"hook wired but not executable: {target.name}")
    return fails


# ── warn-class ───────────────────────────────────────────────────────────────
def _git_sha_exists(root: Path, sha: str) -> bool:
    r = subprocess.run(["git", "cat-file", "-e", f"{sha}^{{commit}}"],
                       cwd=root, capture_output=True, timeout=10)
    return r.returncode == 0


def _history_gap(root: Path, subject: str) -> list[str] | None:
    """One "could not determine" line when git cannot see the full history
    under `root`: git missing, not a repository, or a shallow clone. In a
    shallow clone every commit older than the cut-off is absent, so a history
    lookup reads as "no such commit" for every old SHA; that answer is "can't
    tell", never "dangling" (addyosmani/agent-skills#821). None when the full
    history is there."""
    shallow = _git_stdout(root, "rev-parse", "--is-shallow-repository")
    if shallow is None:
        return _undetermined(subject)
    if shallow == "true":
        return [f"could not determine {subject}: this is a shallow clone, so "
                f"older commits are absent from it; run `git fetch "
                f"--unshallow` for an answer"]
    return None


def check_ledger_links(root: Path | str) -> list[str]:
    """Warn on an `Adopted-in` provenance SHA that does not resolve in git
    (a dangling implementing-commit link). Legitimately-deferred `—` rows
    do not warn. A history git cannot fully see (shallow clone, no git, no
    repository) yields one "could not determine" line instead of a warning
    per SHA."""
    root = Path(root)
    ledger_dir = root / "docs" / "ledger"
    if not ledger_dir.is_dir():
        return []
    sha_re = re.compile(r"`([0-9a-f]{7,40})`")
    links = []
    for f in sorted(ledger_dir.glob("*.md")):
        for cells in _table_rows(f.read_text(encoding="utf-8")):
            if not cells or cells[-1] == "—":
                continue
            m = sha_re.fullmatch(cells[-1])
            if m:
                links.append((f, cells[0], m.group(1)))
    if not links:
        return []
    gap = _history_gap(root, "ledger commit links")
    if gap is not None:
        return gap
    warns = []
    for f, row, sha in links:
        try:
            exists = _git_sha_exists(root, sha)
        except (OSError, subprocess.SubprocessError):
            return _undetermined("ledger commit links")
        if not exists:
            warns.append(f"{f.relative_to(root)}: adopt line `{row}` "
                         f"links dangling commit `{sha}`")
    return warns


def check_live_registry(root: Path | str) -> list[str]:
    """Warn when a present live registry fails schema validation."""
    root = Path(root)
    reg = root / "knowledge" / "currency" / "repo-registry.json"
    if not reg.exists():
        return []
    currency = _currency_module()
    try:
        data = json.loads(reg.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as e:
        return [f"live registry unreadable: {e}"]
    return [f"live registry: {e}" for e in currency.validate_registry(data)]


def check_currency_lock_ignored(root: Path | str) -> list[str]:
    """Warn if the currency lock is not gitignored (check 35 covers only
    .claude/*.lock — this lock lives under knowledge/currency/)."""
    root = Path(root)
    lock = "knowledge/currency/currency.lock"
    try:
        r = subprocess.run(["git", "check-ignore", lock], cwd=root,
                           capture_output=True, timeout=10)
        if r.returncode != 0:
            return [f"{lock} is not gitignored (KTD-6 lock hygiene)"]
    except Exception:
        pass
    return []


# ── skill size (warn) — ops/decisions/2026-12-05-cli-watch.md D-005 ─────────
SKILL_LINE_BUDGET = 500  # the Agent Skills spec's body guidance


def check_skill_size(root: Path | str) -> list[str]:
    """Name each source SKILL.md over the on-demand line budget. Warn only:
    the fix is moving detail into that skill's references/, a judgment call."""
    root = Path(root)
    warns = []
    for f in sorted(root.glob(".claude/skills/*/SKILL.md")):
        lines = len(f.read_text(encoding="utf-8").splitlines())
        if lines > SKILL_LINE_BUDGET:
            warns.append(f"{f.relative_to(root)}: {lines} lines, over the "
                         f"{SKILL_LINE_BUDGET}-line skill budget; move detail "
                         f"into references/")
    return warns


# ── guard-wiring timeout notice (warn, KTD6) ─────────────────────────────────
_GUARD_TIMEOUT_FLOOR = 600  # the platform default for a PreToolUse command hook


def _local_command_hooks(root: Path):
    """Yield the command-hook dicts wired in .claude/settings.local.json;
    nothing when the file is absent or malformed (same tolerance as
    check_guard_wiring, which stays the fail-class owner of wiring)."""
    local = root / ".claude" / "settings.local.json"
    if not local.exists():
        return
    try:
        settings = json.loads(local.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return
    hooks = settings.get("hooks") if isinstance(settings, dict) else None
    if not isinstance(hooks, dict):
        return
    for configs in hooks.values():
        if not isinstance(configs, list):
            continue
        for cfg in configs:
            if not isinstance(cfg, dict):
                continue
            for hk in cfg.get("hooks", []) or []:
                if isinstance(hk, dict) and hk.get("type") == "command":
                    yield hk


def check_guard_wiring_timeout(root: Path | str) -> list[str]:
    """Warn when the wired report-only guard declares an explicit `timeout`
    below the platform default. A host-side hook timeout is fail-open, so a
    lower value narrows the window in which the guard's own stall budget
    can deny; the documented wiring block carries no timeout (KTD6).
    Absent or >= 600 is silent."""
    root = Path(root)
    warns = []
    for hk in _local_command_hooks(root):
        cmd = hk.get("command", "")
        if not isinstance(cmd, str) or "report-only-guard.sh" not in cmd:
            continue
        t = hk.get("timeout")
        if isinstance(t, bool) or not isinstance(t, (int, float)):
            continue
        if t < _GUARD_TIMEOUT_FLOOR:
            warns.append(f"settings.local.json wires the report-only guard "
                         f"with timeout {t:g} < {_GUARD_TIMEOUT_FLOOR} — a "
                         f"host-side hook timeout is fail-open; drop it so "
                         f"the platform default applies and the guard's own "
                         f"stall budget is what denies")
    return warns


# ── secret-bypass lint (warn, R10) ───────────────────────────────────────────
# In prose a path token ends at whitespace, a quote or backtick, or sentence
# punctuation. A following word char, hyphen, slash, or dotted suffix means
# the glob has not matched the whole token (bash `*.key` never matches
# `server.key.bak`); a preceding word char, hyphen, dot, or slash means an
# unanchored literal like `/etc/shadow` is only a tail of a longer token.
_TOK_END = r"(?![\w\-/]|\.\w)"
_TOK_START = r"(?<![\w\-./])"


def _credential_glob_re(glob: str) -> re.Pattern:
    """Translate one bash case-pattern literal into a prose regex: a leading
    `*` is any prefix (no left anchor), a trailing `*` any suffix, an
    interior `*` any run of non-space characters. `.env` is the one
    deliberate tightening — it keeps its leading dot behind a non-word
    lookbehind so `process.env` and "env var" never match, and the
    `.example|.sample|.template|.dist` suffixes stay readable."""
    if glob == "*.env":
        return re.compile(r"(?<!\w)\.env" + _TOK_END)
    if glob == "*.env.*":
        return re.compile(r"(?<!\w)\.env\.(?!(?:example|sample|template|dist)\b)\w")
    body = r"\S*?".join(re.escape(p) for p in glob.split("*") if p)
    left = "" if glob.startswith("*") else _TOK_START
    right = "" if glob.endswith("*") else _TOK_END
    return re.compile(left + body + right)


# Declared ONCE: one entry per literal of the guard's `credential_shaped()`
# case block (.claude/hooks/report-only-guard.sh), in the guard's order. The
# parity test parses that block from disk and asserts the key set matches.
# Keys are the bash globs — the only thing a message ever echoes.
CREDENTIAL_PATH_PATTERNS: dict[str, re.Pattern] = {
    glob: _credential_glob_re(glob) for glob in (
        "*/.ssh", "*/.ssh/*", "*id_rsa*", "*id_ed25519*", "*id_ecdsa*",
        "*id_dsa*",
        "*/.aws", "*/.aws/*", "*/.config/gcloud", "*/.config/gcloud/*",
        "*/.config/gh", "*/.config/gh/*",
        "*/.gnupg", "*/.gnupg/*", "*/.netrc", "*/.pgpass", "*.htpasswd",
        "*/.docker/config.json", "*/.kube/config", "*/.kube",
        "*/.zsh_history", "*/.bash_history", "*/.python_history",
        "*/.node_repl_history",
        "*/.git-credentials", "*/.npmrc", "*/.pypirc",
        "/etc/shadow", "/etc/gshadow", "/etc/master.passwd",
        "*.tfstate", "*.tfstate.*",
        "*.pem", "*.key", "*.p12", "*.pfx", "*.gpg", "*.asc", "*.env",
        "*.env.*",
        "*client_secret*",
        "*secret*.json", "*secret*.txt", "*secret*.yaml", "*secret*.yml",
        "*secret*.env",
        "*token*.json", "*token*.txt", "*-token", "*_token",
        "*password*.json", "*password*.txt", "*credential*.json",
        "*apikey*", "*api_key*",
    )
}
_READ_VERB_RE = re.compile(
    r"\b(read|cat|grep|glob|head|tail|open|print|dump|echo|source|view)\b",
    re.IGNORECASE)
_NEGATION_RE = re.compile(r"^(?:never|not|don['’]t|no)$", re.IGNORECASE)
_READ_WINDOW = 60        # max chars between the verb's end and the path
_NEGATION_TOKENS = 3     # tokens immediately before the verb that can negate it
_BYPASS_SCAN_GLOBS = (".claude/skills/**/*.md", ".claude/agents/*.md",
                      ".claude/commands/*.md")
_BYPASS_SCAN_FILES = _ROOT_DOC_FILES
_LIST_ITEM_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
_HEADING_RE = re.compile(r"^\s*#{1,6}\s")
_RULE_RE = re.compile(r"^\s*(?:---|\*\*\*|___)\s*$")
_FENCE_RE = re.compile(r"^\s*(?:```|~~~)")


def _prose_items(text: str):
    """Split markdown into (first_line, text) scan units: a list item with
    its wrapped continuation lines, a paragraph, a heading, or — inside a
    code fence — each line on its own (a fenced `grep .env` is a command,
    not prose, and a neighbouring comment does not negate it)."""
    items, buf, start, fenced = [], [], 0, False

    def flush():
        if buf:
            items.append((start, " ".join(l.strip() for l in buf)))
        buf.clear()

    for i, line in enumerate(text.splitlines(), 1):
        if _FENCE_RE.match(line):
            flush()
            fenced = not fenced
            continue
        if fenced:
            if line.strip():
                items.append((i, line.strip()))
            continue
        if not line.strip() or _RULE_RE.match(line):
            flush()
            continue
        if _HEADING_RE.match(line):
            flush()
            items.append((i, line.strip()))
            continue
        if _LIST_ITEM_RE.match(line):
            flush()
            start = i
        elif not buf:
            start = i
        buf.append(line)
    flush()
    return items


_NEGATABLE_VERBS = frozenset({"forget", "fail", "skip", "omit", "neglect", "hesitate"})


def _negated(text: str, verb_start: int) -> bool:
    """True when a negation word within the window cancels the read verb.
    A negatable verb between the negation and the read verb ("do not
    forget to read") means the negation binds to that verb instead, so
    the read is still an instruction."""
    tokens = [t.strip("*_`\"'(),.;:!?") for t in text[:verb_start].split()[-_NEGATION_TOKENS:]]
    for i, tok in enumerate(tokens):
        if _NEGATION_RE.match(tok):
            return not any(u.lower() in _NEGATABLE_VERBS for u in tokens[i + 1:])
    return False


def _match_credential_near_verb(item: str, verbs) -> tuple[list[str], str | None]:
    """Labels of every credential pattern that appears within _READ_WINDOW
    chars after an (un-negated) read verb in `item`, plus the first such
    verb; ([], None) when nothing is in range."""
    labels, verb = [], None
    for label, pat in CREDENTIAL_PATH_PATTERNS.items():
        for pm in pat.finditer(item):
            hit = next((v for v in verbs if v.end() <= pm.start()
                        and pm.start() - v.end() <= _READ_WINDOW), None)
            if hit:
                labels.append(label)
                verb = verb or hit.group(1).lower()
                break
    return labels, verb


def check_secret_bypass_instructions(root: Path | str) -> list[str]:
    """Warn on catalog prose that tells an agent to read a credential-shaped
    path — the report-only guard denies exactly these reads at marker time,
    so the instruction is a bypass the guard cannot honour. Scans per
    paragraph / list item (prose wraps); an imperative read verb within
    60 characters before a credential path flags unless a negation sits
    within three tokens before the verb or the item carries
    `# secret-scan: allow`. Messages name the glob label, never the text."""
    root = Path(root)
    files = set()
    for g in _BYPASS_SCAN_GLOBS:
        files.update(f for f in root.glob(g) if f.is_file())
    for rel in _BYPASS_SCAN_FILES:
        if (root / rel).is_file():
            files.add(root / rel)
    warns = []
    for f in sorted(files):
        try:
            text = f.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for line_no, item in _prose_items(text):
            if _ALLOW_ESCAPE in item:
                continue
            verbs = [m for m in _READ_VERB_RE.finditer(item)
                     if not _negated(item, m.start())]
            if not verbs:
                continue
            labels, verb = _match_credential_near_verb(item, verbs)
            if labels:
                warns.append(f"{f.relative_to(root)}:{line_no}: instructs "
                             f"`{verb}` on a credential-shaped path "
                             f"({', '.join(labels)}) — the guard denies that "
                             f"read; negate it, switch to printenv, or mark "
                             f"`# secret-scan: allow`")
    return warns


# ── backup coverage (warn, R11) ──────────────────────────────────────────────
def _git_stdout(root: Path, *args: str):
    """stdout of a git command against `root`, or None when git is
    unavailable, `root` is not a repository, or the command fails."""
    try:
        r = subprocess.run(["git", "-C", str(root), *args],
                           capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def check_backup_coverage(root: Path | str) -> list[str]:
    """Warn when the framework cannot be recreated from its remote: no
    `origin` remote, or `main` tracks an upstream and is ahead of it.

    The probe is classified before anything is decided (R7): git missing or
    a root that is not a repository yields one "could not determine" line,
    because silence there is indistinguishable from "fully backed up" — the
    exact reading this check exists to prevent. `main` with no upstream
    stays silent: there is nothing to compare against. (RW-2026-09-12-7)
    """
    root = Path(root)
    if _git_stdout(root, "rev-parse", "--is-inside-work-tree") is None:
        return _undetermined("backup coverage")
    remotes = _git_stdout(root, "remote") or ""
    warns = []
    if "origin" not in remotes.split():
        warns.append("no `origin` remote — the framework cannot be recreated "
                     "from a remote; add one and push `main`")
    upstream = _git_stdout(root, "rev-parse", "--abbrev-ref",
                           "--symbolic-full-name", "main@{upstream}")
    if not upstream:
        return warns
    ahead = _git_stdout(root, "rev-list", "--count", f"{upstream}..main")
    if ahead and ahead.isdigit() and int(ahead) > 0:
        warns.append(f"`main` is {ahead} commit(s) ahead of `{upstream}` — "
                     f"push so the remote holds a full copy")
    return warns


# ── privacy-placement (warn) — R5 / RW-2026-09-12-5 ──────────────────────────
# Only the repository's own ignore rules count. `core.excludesFile=/dev/null`
# drops the user's global exclude file, so the finding does not depend on whose
# shell ran the validator. (A clone's own `.git/info/exclude` is part of that
# checkout and still counts — `--exclude-standard` includes it by design.)
_REPO_IGNORE_RULES_ONLY = ("-c", "core.excludesFile=/dev/null")


def _nul_fields(out: str | None) -> list[str] | None:
    """Split a `-z` git listing, or None when the command could not run."""
    return None if out is None else [f for f in out.split("\0") if f]


def _ignore_rule(root: Path, rel: str) -> str:
    """`<source>:<line>:<pattern>` for the rule that ignores `rel`.
    `--no-index` is required: without it `check-ignore` prints nothing at all
    for a path that is already tracked, which is every path this check sees."""
    out = _git_stdout(root, *_REPO_IGNORE_RULES_ONLY,
                      "check-ignore", "-v", "--no-index", "--", rel)
    return out.splitlines()[0].split("\t")[0] if out else "an ignore rule"


def check_privacy_placement(root: Path | str) -> list[str]:
    """Warn on a tracked file the repository's own ignore rules say should be
    ignored. An ignore rule has no effect on a file already in the index, so
    the rule reads as enforced while the file keeps shipping to every clone —
    and these rules exist to keep personal data out of one. Git evaluates the
    rules, negations included, so there is no hand-kept path list to drift.
    A probe that cannot run says so rather than reporting a clean tree."""
    root = Path(root)
    listed = _nul_fields(_git_stdout(
        root, *_REPO_IGNORE_RULES_ONLY,
        "ls-files", "-i", "-c", "--exclude-standard", "-z"))
    if listed is None:
        return _undetermined("tracked-but-ignored files")
    return [f"{rel}: tracked but ignored by {_ignore_rule(root, rel)} — an "
            f"ignore rule has no effect on an already-tracked file; "
            f"`git rm --cached {rel}` untracks it and keeps it on disk, or "
            f"add a `!` negation if tracking it is intended"
            for rel in listed]


# ── tree-hygiene (warn) — R6 / RW-2026-09-12-6 ───────────────────────────────
def _symlink_target_label(root: Path, rel: str) -> str:
    """The link's stored target, reduced so no username reaches output a PR
    may quote: a target under the home directory prints in `~` form, any other
    absolute target is named but never shown."""
    target = _git_stdout(root, "cat-file", "blob", f":{rel}")
    if not target:
        return "an unreadable target"
    label = home_tilde(target, str(Path.home()))
    if label != target:
        return label
    if target.startswith("/"):
        return "an absolute target outside the repository"
    if os.path.normpath(target).split(os.sep)[0] == "..":
        return "a relative target outside the repository"  # never print what it climbs into
    return target


def check_tracked_tree_hygiene(root: Path | str) -> list[str]:
    """Warn on two index-level defects every clone inherits: a tracked symlink
    (the link travels, its target may not exist or may sit outside the repo)
    and two tracked paths that differ only under case folding (a
    case-insensitive checkout can hold just one of them, so the other silently
    goes missing). Both halves read `git ls-files`, never the filesystem, so
    the answer is the same on a case-folding and a case-sensitive host."""
    root = Path(root)
    listed = _nul_fields(_git_stdout(root, "ls-files", "-s", "-z"))
    if listed is None:
        return _undetermined("tracked-tree hygiene")
    warns: list[str] = []
    groups: dict[str, list[str]] = {}
    for entry in listed:
        meta, _, rel = entry.partition("\t")
        if not rel:
            continue
        groups.setdefault(
            unicodedata.normalize("NFC", rel).casefold(), []).append(rel)
        if meta.split()[:1] == ["120000"]:
            warns.append(f"{rel}: tracked symlink → "
                         f"{_symlink_target_label(root, rel)} — every clone "
                         f"gets the link; `git rm --cached {rel}` untracks it")
    for key in sorted(groups):
        group = sorted(set(groups[key]))
        if len(group) > 1:
            warns.append(f"tracked paths collide under case folding: "
                         f"{', '.join(group)} — a case-insensitive checkout "
                         f"can hold only one of them; rename all but one")
    return warns


# ── staleness report (R17, warn-only, --staleness-report mode) ───────────────
def staleness_report(root: Path | str) -> list[str]:
    """List project specs referencing retired model IDs — a flag, never a
    failure (projects/ is gitignored, out of scope for rewriting)."""
    root = Path(root)
    flags = []
    projects = root / "projects"
    if not projects.is_dir():
        return flags
    for spec in sorted(projects.glob("*/spec.md")):
        for i, line in enumerate(spec.read_text(encoding="utf-8").splitlines(), 1):
            for m in MODEL_ID_RE.findall(line):
                if m not in CURRENT_MODEL_IDS:
                    flags.append(f"{spec.relative_to(root)}:{i}: retired model "
                                 f"ID `{m}`")
    return flags


# ── staleness report extensions (local mode only, KTD5) ──────────────────────
_WATCHER_MAX_AGE_DAYS = 14
_RATCHET_STEMS = {"active": "activ", "paused": "paus", "archived": "archiv"}
_DATED_LOG_LINE_RE = re.compile(r"^\s*[-*]\s*(?:\*\*)?\d{4}-\d{2}-\d{2}")
_PROGRESS_HEADING_RE = re.compile(r"(?im)^##\s+Progress Log\s*$")


def _currency_module():
    try:
        import currency
    except ImportError:
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import currency
    return currency


def watcher_report_staleness(root: Path | str, today: date | None = None,
                             max_age_days: int = _WATCHER_MAX_AGE_DAYS) -> list[str]:
    """Per watcher, flag the newest completed report when it is older than
    `max_age_days` — a watcher that silently stopped firing looks green to
    every point-in-time check. Silent for a watcher with no completed
    report (a first run is not stale). Reads gitignored data: local mode."""
    root = Path(root)
    reports = root / "knowledge" / "currency" / "reports"
    if not reports.is_dir():
        return []
    today = today or date.today()
    currency = _currency_module()
    flags = []
    for wdir in sorted(p for p in reports.iterdir() if p.is_dir()):
        done = currency.completed_reports(wdir)  # oldest → newest
        if not done:
            continue
        newest = done[-1]
        age = (today - date.fromisoformat(newest.stem)).days
        if age > max_age_days:
            flags.append(f"{wdir.name}: newest completed report {newest.name} "
                         f"is {age} days old (threshold {max_age_days})")
    return flags


def _section(text: str, heading_re: re.Pattern) -> str:
    m = heading_re.search(text)
    if not m:
        return ""
    body = text[m.end():]
    nxt = re.search(r"(?m)^##\s", body)
    return body[:nxt.start()] if nxt else body


def project_progress_ratchet(root: Path | str) -> list[str]:
    """Projects whose `project_status` is active/paused/archived but whose
    Progress Log has no dated line recording that transition — the status
    moved without the log ratcheting with it. Best effort: a dated line
    mentioning the status stem counts. Paths only (projects/ is
    gitignored: local mode)."""
    root = Path(root)
    projects = root / "projects"
    if not projects.is_dir():
        return []
    flags = []
    for idea in sorted(projects.glob("*/idea.md")):
        try:
            text = idea.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        stem = _RATCHET_STEMS.get(_scalar_key(text, "project_status"))
        if not stem:
            continue
        log = _section(text, _PROGRESS_HEADING_RE)
        if not any(_DATED_LOG_LINE_RE.match(l) and stem in l.lower()
                   for l in log.splitlines()):
            flags.append(str(idea.relative_to(root)))
    return flags


def shelved_without_writeup(root: Path | str) -> list[str]:
    """Projects whose `project_status` is archived or paused but whose folder
    holds no `shelved.md`, the write-up `/launch` asks for at a No-Go, so
    what the stages learned outlives the one-line log reason. A note, never a
    refusal: a project archived by another route is flagged the same way. An
    archived project whose `outcome_kind` is `built` or `merged` did not stop
    at a gate (it shipped, or lives on in another project), so it needs no
    write-up; `dropped`, an unset kind and every paused project are flagged.
    Existence only. Paths only (projects/ is gitignored: local mode)."""
    root = Path(root)
    projects = root / "projects"
    if not projects.is_dir():
        return []
    flags = []
    for idea in sorted(projects.glob("*/idea.md")):
        try:
            text = idea.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        status = _scalar_key(text, "project_status")
        kind = _scalar_key(text, "outcome_kind")
        if status == "archived" and kind in ("built", "merged"):
            continue
        if status in ("archived", "paused") and not (idea.parent / "shelved.md").is_file():
            flags.append(f"{idea.parent.relative_to(root)}: {status} with no "
                         f"shelved.md write-up")
    return flags


# ── unfilled template tokens (local mode) — R9 / RW-2026-09-12-9 ─────────────
_FENCE_CM_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
# A code span opens on a backtick run and closes on the next run of exactly
# the same length; shorter or longer runs inside it are content (CommonMark).
_INLINE_CODE_RE = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)", re.S)
# The placeholders of the task template in docs/app-AGENTS.md (an idea.md
# takes the same frontmatter), whose vocabulary lines are unbracketed, then
# the bracketed forms earlier templates used, which scaffolded files still hold.
_TEMPLATE_TOKENS = ("[Actionable task name]", "[Task name]", "[YYYY-MM-DD]",
                    "[minutes]", "[person or thing]",
                    "category: technical|outreach|research|writing|content|admin|personal|other",
                    "priority: P0|P1|P2|P3",
                    "[Project name]", "[see categories]", "[P0|P1|P2|P3]")
_MUSTACHE_RE = re.compile(r"\{\{[^{}]*\}\}")
_TOKEN_SCAN_GLOBS = ("projects/**/*.md", "tasks/*.md")


def mask_code(lines, inline: bool = True):
    """Blank every fenced block and inline code span to spaces, keeping the
    line count and each line's length so flags keep their real line numbers.
    The fence rule is CommonMark's: a closer is the same character, at least
    as long as the opener, and carries nothing but whitespace after it — so an
    info-string line (```json) never closes a block and a longer fence
    swallows a shorter one. A backtick fence's info string cannot contain a
    backtick, so a line such as ```inline``` is an inline code span, not an
    opener that would blank the rest of the file. `inline=False` keeps inline
    code spans, for a reader that needs a heading's text as written."""
    out, fence = [], None
    for line in lines:
        m = _FENCE_CM_RE.match(line)
        if fence is None:
            if m and m.group(1)[0] == "`" and "`" in m.group(2):
                m = None
            if m:
                fence = (m.group(1)[0], len(m.group(1)))
                out.append(" " * len(line))
            else:
                out.append(line)
            continue
        char, width = fence
        if (m and m.group(1)[0] == char and len(m.group(1)) >= width
                and not m.group(2).strip()):
            fence = None
        out.append(" " * len(line))
    return _mask_inline_code(out) if inline else out


def _mask_inline_code(lines: list[str], keep=None) -> list[str]:
    """Blank inline code spans, line breaks kept. A code span may wrap a line
    inside its paragraph (CommonMark), so spans are matched per block, never
    per line; a block ends where a paragraph cannot continue (a blank line, a
    heading, a list item, a quote or a table row starts a new one), so an
    unclosed backtick stays literal and never swallows the next paragraph.
    A span `keep` accepts stays as written."""
    out: list[str] = []
    block: list[str] = []

    def flush():
        if block:
            joined = _INLINE_CODE_RE.sub(
                lambda mm: mm.group(0) if keep and keep(mm.group(0))
                else re.sub(r"[^\n]", " ", mm.group(0)), "\n".join(block))
            out.extend(joined.split("\n"))
            block.clear()

    for line in lines:
        if _NOT_PARAGRAPH_RE.match(line):
            flush()
        block.append(line)
        if not line.strip():
            flush()
    flush()
    return out


def check_template_tokens(root: Path | str) -> list[str]:
    """Scaffolded files whose placeholders were never filled in, frontmatter
    included — an unfilled `due_date: [YYYY-MM-DD]` parses as a YAML list, so
    the field reads as data rather than as a hole. Code is masked first, so a
    fenced template block or an inline `[YYYY-MM-DD]` span is documentation,
    not a finding. Reads gitignored data: local mode only."""
    root = Path(root)
    flags, seen = [], set()
    for glob in _TOKEN_SCAN_GLOBS:
        for f in sorted(root.glob(glob)):
            if f in seen or not f.is_file():
                continue
            seen.add(f)
            try:
                lines = f.read_text(encoding="utf-8").splitlines()
            except (UnicodeDecodeError, OSError):
                continue
            rel = f.relative_to(root)
            for i, line in enumerate(mask_code(lines), 1):
                hits = [t for t in _TEMPLATE_TOKENS if t in line]
                hits += [m.group(0) for m in _MUSTACHE_RE.finditer(line)]
                flags += [f"{rel}:{i}: unfilled template token `{t}`"
                          for t in hits]
    return flags


# ── synthesized artifacts without a source pointer — R9 / RW-2026-09-12-10 ───
_SOURCE_SCAN_GLOBS = ("knowledge/session-reviews/**/*.md",
                      "knowledge/journals/*/weekly/*.md",
                      "knowledge/journals/*/quarterly/*.md")
_SOURCES_KEY_RE = re.compile(r"^sources:[ \t]*(.*)$")
_SOURCE_ENTRY_RE = re.compile(r"^\s*-\s+(.+?)\s*$")


def _frontmatter_lines(text: str) -> list[str]:
    block = _frontmatter_block(text)
    return block.splitlines() if block is not None else []


def _sources_entries(fm_lines: list[str]):
    """(line number, path) for every entry of a frontmatter `sources:` list,
    or None when the key is absent. Block form and one-line value both parse;
    the line number is the entry's own, so a dangling pointer is addressable."""
    for i, line in enumerate(fm_lines, 1):
        m = _SOURCES_KEY_RE.match(line)
        if not m:
            continue
        inline = m.group(1).strip()
        if inline.startswith("[") and inline.endswith("]"):
            return [(i, s.strip().strip("'\"`"))
                    for s in inline[1:-1].split(",") if s.strip()]
        if inline and not inline.startswith("#"):
            return [(i, inline.strip("'\"`"))]
        entries = []
        for j, nxt in enumerate(fm_lines[i:], i + 1):
            em = _SOURCE_ENTRY_RE.match(nxt)
            if em:
                entries.append((j, em.group(1).strip("'\"`")))
            elif nxt.strip():
                break
        return entries
    return None


def check_source_pointers(root: Path | str) -> list[str]:
    """Synthesized artifacts — session reviews, weekly and quarterly
    summaries — whose raw-source pointer is missing or dangling. Class A: no
    `sources:` key and no `sources_exempt: true  # <reason>`; an exemption
    with no reason is itself class A, because an unexplained exemption is how
    the rule quietly stops applying. Class B: a listed source that no longer
    exists, which is what a real deletion leaves behind. Existence only, never
    content. Reads gitignored data: local mode only."""
    root = Path(root)
    flags, seen = [], set()
    for glob in _SOURCE_SCAN_GLOBS:
        for f in sorted(root.glob(glob)):
            if f in seen or not f.is_file():
                continue
            seen.add(f)
            try:
                text = f.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            rel = f.relative_to(root)
            entries = _sources_entries(_frontmatter_lines(text))
            if entries:
                flags += [f"{rel}:{line_no}: `sources:` entry `{src}` no longer "
                          f"exists" for line_no, src in entries
                          if not (root / src).exists()]
                continue
            exempt = _top_level_key(text, "sources_exempt") or ""
            if exempt.split("#")[0].strip().lower() != "true":
                flags.append(f"{rel}:1: no `sources:` pointer — stamp the "
                             f"journals, reviews, and notes it was "
                             f"synthesized from, or mark "
                             f"`sources_exempt: true  # <reason>`")
            elif not exempt.partition("#")[2].strip():
                flags.append(f"{rel}:1: `sources_exempt: true` carries no "
                             f"reason — add it as a trailing `# <reason>`")
    return flags


# ── decision records whose status went stale: mattpocock/skills#1507 ────────
def _as_list(value) -> list[str]:
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    return [str(value).strip()]


def decision_record_staleness(root: Path | str,
                              today: date | None = None) -> list[str]:
    """Decision records the reader can no longer trust as written: an
    `amends:` or `amended_by:` pointer to a record that does not exist, a
    pointer the other record never returns (the `/decision` skill asks for
    both sides in the same session; a one-way pointer is the failure it
    names), and a `deferred` or `revisit` record whose `revisit_date` has
    passed. Flags only, never a rewrite. Reads gitignored data: local mode."""
    root = Path(root)
    folder = root / "knowledge" / "decisions"
    if not folder.is_dir():
        return []
    today = today or date.today()
    records: dict[str, dict] = {}
    for f in sorted(folder.glob("*.md")):
        block = _frontmatter_block(f.read_text(encoding="utf-8", errors="replace"))
        try:
            import yaml
            meta = yaml.safe_load("\n".join((block or "").splitlines()[1:])) or {}
        except Exception:
            meta = None
        records[f.relative_to(root).as_posix()] = meta if isinstance(meta, dict) else None
    flags = []
    for rel, meta in records.items():
        if meta is None:
            continue  # an unparseable record is the template-token report's business
        for key, back in (("amends", "amended_by"), ("amended_by", "amends")):
            for target in _as_list(meta.get(key)):
                other = records.get(target)
                if target not in records:
                    flags.append(f"{rel}: `{key}:` points at {target}, which does "
                                 f"not exist")
                elif other is not None and rel not in _as_list(other.get(back)):
                    flags.append(f"{rel}: `{key}:` points at {target}, whose "
                                 f"`{back}:` does not point back")
        status = str(meta.get("status") or "").split("#")[0].strip().lower()
        due = _as_date(meta.get("revisit_date"))
        if status in ("deferred", "revisit") and due is not None and due < today:
            flags.append(f"{rel}: status `{status}` with revisit_date "
                         f"{due.isoformat()}, which has passed")
    return flags


def _as_date(value) -> date | None:
    """A `revisit_date` as a date, or None when it is unset or malformed.
    PyYAML parses `2026-12-06` as a date and `2026-12-06T10:00:00Z` as a
    datetime (a date subclass that refuses to compare with a date), so a
    datetime is cut to its date; a string is read as an ISO date or date-time;
    anything else (a list, a map, a number) is malformed and skipped for that
    record only."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    try:
        return date.fromisoformat(text)
    except ValueError:
        pass
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
    except ValueError:
        return None


# ── shared reference copies (fail): addyosmani/agent-skills#670 ─────────────
# Skills keep their own references/ (AS-13 stays skipped: no shared root
# folder, so every skill installs on its own). A file two skills carry by copy
# is declared here once, and the copies must stay byte-identical.
SHARED_REFERENCE_COPIES = {
    "references/research-brief-template.md": ("research-topic", "validate-project"),
}


def check_shared_reference_copies(root: Path | str,
                                  copies: dict | None = None) -> list[str]:
    """Fail when a declared shared copy is missing from one of its skills or
    differs from the first skill's copy, so an edit made in one place shows
    up as drift instead of shipping two diverging templates."""
    root = Path(root)
    copies = SHARED_REFERENCE_COPIES if copies is None else copies
    fails = []
    for rel, skills in sorted(copies.items()):
        paths = [root / ".claude" / "skills" / s / rel for s in skills]
        present = [p for p in paths if p.is_file()]
        fails += [f"{p.relative_to(root)}: missing; {', '.join(skills)} share "
                  f"{rel} by copy" for p in paths if not p.is_file()]
        if len(present) < 2:
            continue
        first = present[0].read_bytes()
        fails += [f"{p.relative_to(root)} differs from "
                  f"{present[0].relative_to(root)}: {', '.join(skills)} share "
                  f"this file by copy, so an edit goes into every copy"
                  for p in present[1:] if p.read_bytes() != first]
    return fails


# ── markdown links and heading anchors (fail, check 17) ──────────────────────
# addyosmani/agent-skills#822 (one fence rule for every reader) and
# google/elephant-goldfish-model#453 (a `#fragment` must name a heading).
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
_ATX_HEADING_RE = re.compile(r"^ {0,3}#{1,6}[ \t]+(.*?)(?:[ \t]+#+)?[ \t]*$")


class _AnchorParser(HTMLParser):
    """Collects `id` on any start tag and `name` on an `<a>`."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.anchors: list[str] = []

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if value and (key == "id" or key == "name" and tag == "a"):
                self.anchors.append(value)

    handle_startendtag = handle_starttag

    def set_cdata_mode(self, *args, **kwargs):
        """Never enter raw-text mode. GitHub strips `<script>`, `<style>`,
        `<title>` and `<textarea>`, so the anchors after one stay live
        there; HTML's rule would read the rest of the file as that tag's
        text."""


def _html_anchors(text: str) -> list[str]:
    """`id=` on any tag and `name=` on an `<a>`, each read on its own, so
    `<a id="one" name="two">` offers both. The whole document is parsed as
    HTML at once, so a tag may span lines and an `id=` inside another
    attribute's value (`title="id='x'"`) is text."""
    parser = _AnchorParser()
    parser.feed(text)
    parser.close()
    return parser.anchors


_LINK_PLACEHOLDERS = ("URL", "url", "path", "filename")

# A backslash escape (CommonMark: any ASCII punctuation); `\\<` is an
# escaped backslash before a real `<`.
_BACKSLASH_ESCAPE_RE = re.compile(r"\\[!-/:-@\[-`{-~]")


def _mask_escaped_lt(text: str) -> str:
    """`\\<` to two spaces: a backslash-escaped `<` is a literal character,
    never a tag or a comment opener. Known limit: escapes do not apply inside
    a raw HTML block, where `\\<a id>` is still a tag; it is masked anyway."""
    return _BACKSLASH_ESCAPE_RE.sub(
        lambda m: "  " if m.group(0) == "\\<" else m.group(0), text)


# `_` emphasis around a word or phrase (`_big_`, `__bold__`); an underscore
# inside a word (snake_case) is not a delimiter and stays.
_UNDERSCORE_EMPHASIS_RE = re.compile(r"(?<![\w`])(_{1,3})(?=[^\s_])(.+?)(?<=[^\s_])\1(?![\w`])")


def github_slug(heading: str) -> str:
    """The anchor GitHub gives a heading: the text as rendered (link targets,
    HTML tags and emphasis markers dropped outside code spans, code spans
    kept as their text, so ``Use `<button>` `` gives `use-button`),
    lower-cased, every character but letters, digits, `_`, `-` and spaces
    removed, spaces turned into hyphens. `*` emphasis falls to the character
    filter; `_` emphasis is a word character, so it is unwrapped first,
    outside code spans only."""
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
    # Code spans by the CommonMark rule mask_code uses (a ``x ` y`` span is
    # one span); emphasis is unwrapped only between them.
    parts, last = [], 0
    def prose(t: str) -> str:
        return re.sub(r"<[^>]+>", "", _UNDERSCORE_EMPHASIS_RE.sub(r"\2", t))
    for m in _INLINE_CODE_RE.finditer(s):
        parts.append(prose(s[last:m.start()]))
        parts.append(m.group(0))
        last = m.end()
    parts.append(prose(s[last:]))
    s = "".join(parts).strip().lower()
    s = re.sub(r"[^\w\- ]", "", s)
    return s.replace(" ", "-")


_FRONTMATTER_KEY_RE = re.compile(r"^[A-Za-z0-9_][\w.-]*[ \t]*:(?:[ \t]|$)")
_SETEXT_UNDERLINE_RE = re.compile(r"^ {0,3}(?:=+|-+)[ \t]*$")
_NOT_PARAGRAPH_RE = re.compile(r"^\s*(?:$|>|\||#{1,6}(?:[ \t]|$)|(?:[-*+]|\d+[.)])[ \t])")


def _is_yaml_map(text: str) -> bool:
    """True when `text` is a non-empty YAML map. The text is composed, not
    loaded, so no constructor runs: `date: 2026-02-30` is a map whose value
    no date can hold, and it is still frontmatter."""
    import yaml
    try:
        node = yaml.compose(text, Loader=yaml.SafeLoader)
    except yaml.YAMLError:
        return False
    return isinstance(node, yaml.MappingNode) and bool(node.value)


def heading_anchors(text: str) -> set[str]:
    """Every anchor a markdown file offers: heading slugs (a repeated slug
    gets the next free `-1`, `-2`, as on GitHub) plus explicit
    `<a name="...">` anchors and an `id="..."` on any tag. ATX (`## Title`) and setext headings (a paragraph underlined
    with `===` or `---`) both count. Headings inside code fences, and the
    frontmatter block (comment lines included), are not headings."""
    seen: dict[str, int] = {}
    anchors: set[str] = set()
    lines = text.splitlines()
    # Frontmatter is blanked before code is masked, so a fence opened inside
    # a YAML block scalar cannot run on over the body. A block counts as
    # frontmatter only when its first line is a `key:` line and the block
    # parses as a non-empty YAML map; a file that opens with a `---` rule and
    # holds prose (a heading, then "Note: ...") keeps its headings. Blank and
    # `# comment` lines before that first key are YAML too.
    block = _frontmatter_block(text)
    if block is not None and block != text:
        body = block.splitlines()[1:]
        first = next((ln for ln in body if ln.strip() and not ln.lstrip().startswith("#")), "")
        if _FRONTMATTER_KEY_RE.match(first) and _is_yaml_map("\n".join(body)):
            skip = len(body) + 2
            lines = [" " * len(ln) for ln in lines[:skip]] + lines[skip:]
    # HTML is read with fenced and inline code and escaped `<` masked, so a
    # `<!--` shown as code or text opens nothing; headings keep their code
    # spans. Indented code blocks are not masked: an anchor shown in one is
    # offered as an anchor, and an unclosed `<!--` shown in one still hides
    # the anchors after it (a raw-text tag such as `<script>` hides nothing,
    # see `_AnchorParser`).
    html = _mask_escaped_lt("\n".join(mask_code(lines)))
    anchors.update(a.lower() for a in _html_anchors(html))
    paragraph: list[str] = []
    for line in mask_code(lines, inline=False):
        m = _ATX_HEADING_RE.match(line)
        if m:
            title = m.group(1)
        elif paragraph and _SETEXT_UNDERLINE_RE.match(line):
            title = " ".join(p.strip() for p in paragraph)
        else:
            # A thematic break (`---` after a blank line) or any other
            # non-paragraph line ends the paragraph a setext line could title.
            starts_none = _NOT_PARAGRAPH_RE.match(line) or _RULE_RE.match(line) \
                or _SETEXT_UNDERLINE_RE.match(line)
            paragraph = [] if starts_none else paragraph + [line]
            continue
        paragraph = []
        # github-slugger: a taken slug tries `-1`, `-2`, ... against every
        # anchor handed out so far, so `A`, `A-1`, `A` give a, a-1, a-2.
        base = slug = github_slug(title)
        while slug in seen:
            seen[base] += 1
            slug = f"{base}-{seen[base]}"
        seen[slug] = 0
        anchors.add(slug)
    return anchors


def check_markdown_links(root: Path | str, tracked: list[str],
                         skipped: list[str] | None = None) -> list[str]:
    """Relative markdown links in the tracked files whose target file is
    missing, or whose `#fragment` names no heading in the target (or, for a
    bare `#fragment`, in the same file). Code is masked with the CommonMark
    fence rule `mask_code` applies everywhere else, so a link inside a
    `~~~` block or a longer fence is an example, not a reference. Each target
    file is parsed once. A target whose anchors cannot be read is appended
    to `skipped` once, by path and error class (never the error text, which
    can quote the file), and its `#fragment` links are left unchecked."""
    from urllib.parse import unquote
    root = Path(root)
    cache: dict[Path, set[str] | None] = {}

    def anchors_of(path: Path):
        path = path.resolve()
        if path not in cache:
            # Any error reading one target skips its anchors and never ends
            # the check for every other file.
            try:
                cache[path] = heading_anchors(path.read_text(encoding="utf-8"))
            except Exception as e:
                cache[path] = None
                if skipped is not None:
                    label = os.path.relpath(path, root.resolve())
                    skipped.append(f"{label}: its anchors could not be read "
                                   f"({type(e).__name__}), so no `#fragment` "
                                   f"link into it was checked")
        return cache[path]

    fails = []
    for rel in tracked:
        fpath = root / rel
        if not fpath.is_file():
            continue
        try:
            text = fpath.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        masked = "\n".join(mask_code(text.splitlines()))
        for m in _MD_LINK_RE.finditer(masked):
            link = m.group(2)
            if link.startswith(("http://", "https://", "mailto:", "/")):
                continue
            if any(c in link for c in "[]<>{}") or link in _LINK_PLACEHOLDERS:
                continue
            target_path, _, fragment = link.partition("#")
            target = (fpath.parent / target_path).resolve() if target_path else fpath
            if target_path and not target.exists():
                fails.append(f"{rel}: broken link '{link}'")
                continue
            if not fragment or target.suffix.lower() != ".md" or not target.is_file():
                continue
            anchors = anchors_of(target)
            if anchors is not None and unquote(fragment).lower() not in anchors:
                where = "this file" if not target_path else target_path
                fails.append(f"{rel}: broken anchor '{link}' (no heading in "
                             f"{where} has that anchor)")
    return fails


# ── CLAUDE.md registry inside one HTML comment (fail, checks 7 and 28) ──────
_REGISTRY_HEADING_RE = re.compile(r"## (?:Commands|Skills|Agents)[ \t]*")
_REGISTRY_ENTRY_RE = re.compile(r"- `/[a-z-]+|- \*\*[a-z-]+\*\*")
# An ATX heading: up to three spaces, one to six `#`, then whitespace or the
# end of the line (`#backlog` is a paragraph). One at the registry's level or
# above ends a registry section; a deeper one (`### Planning`) groups entries
# inside it.
_ATX_LEVEL_RE = re.compile(r" {0,3}(#{1,6})(?:[ \t\r\n]|$)")
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)


def _registry_lines(text: str) -> list[tuple[int, str]]:
    """(offset, line) of every registry heading and of every command or
    `**name**` entry under one, up to the next `#` or `##` heading of any
    other kind, or a deeper heading outside the HTML comment that holds the
    first registry heading. An entry-shaped bullet in another section
    (`- **important** point`) is ordinary prose, as checks 7 and 28 read only
    these sections."""
    out, pos, in_section, home = [], 0, False, None
    for line in text.splitlines(keepends=True):
        if _REGISTRY_HEADING_RE.fullmatch(line.rstrip("\r\n")):
            in_section = True
            if not out:
                home = next((m.span() for m in _HTML_COMMENT_RE.finditer(text)
                             if m.start() <= pos < m.end()), None)
            out.append((pos, line.rstrip("\r\n")))
        elif (h := _ATX_LEVEL_RE.match(line)) and (
                len(h.group(1)) <= 2 or home is not None and not home[0] <= pos < home[1]):
            in_section = False
        elif in_section and (m := _REGISTRY_ENTRY_RE.match(line)):
            out.append((pos, m.group(0)))
        pos += len(line)
    return out


def _registry_home(text: str, lines: list[tuple[int, str]]) -> tuple[int, int] | None:
    """The span of the HTML comment that holds the first registry line, None
    when that line sits in no comment."""
    if not lines:
        return None
    return next((m.span() for m in _HTML_COMMENT_RE.finditer(text)
                 if m.start() <= lines[0][0] < m.end()), None)


def registry_refs(text: str) -> tuple[set[str], set[str], set[str]]:
    """(commands, skills, agents) the CLAUDE.md registry lists, read from the
    lines `_registry_lines` returns, so checks 7 and 28 and the comment check
    read the same sections: a ``- `/name`` entry under any registry heading
    is a command, a `- **name**` entry under `## Skills` or `## Agents` a
    skill or an agent. A bullet elsewhere in the file is prose. When the
    registry opens inside an HTML comment, only lines inside that comment
    count; a line outside it is the placement check's finding, not a
    reference."""
    commands, skills, agents = set(), set(), set()
    heading = ""
    lines = _registry_lines(text)
    home = _registry_home(text, lines)
    for pos, line in lines:
        if home is not None and not home[0] <= pos < home[1]:
            continue
        if _REGISTRY_HEADING_RE.fullmatch(line):
            heading = line.strip()
        elif line.startswith("- `/"):
            commands.add(line[4:])
        elif heading == "## Skills":
            skills.add(line[4:-2])
        elif heading == "## Agents":
            agents.add(line[4:-2])
    return commands, skills, agents


def check_registry_comment(root: Path | str) -> list[str]:
    """Every registry line checks 7 and 28 read from CLAUDE.md (the
    `## Commands`, `## Skills` and `## Agents` headings and their command
    and `**name**` list entries under those headings) sits inside one HTML
    comment. Claude Code strips
    a block-level comment before loading the file, so the registry costs no
    context; a `-->` inside it ends the comment early and loads every line
    after it into each session. One message per registry line outside the
    comment that holds the first one. No CLAUDE.md, or no registry, is
    check 7's business."""
    path = Path(root) / "CLAUDE.md"
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    lines = _registry_lines(text)
    home = _registry_home(text, lines)
    fails = []
    for pos, line in lines:
        if home is None or not home[0] <= pos < home[1]:
            fails.append(f"CLAUDE.md:{text.count(chr(10), 0, pos) + 1}: registry line "
                         f"`{line.strip()}` sits outside the registry's HTML comment, "
                         f"so the host loads it into every session")
    return fails


# ── Agent Skills description cap (fail): docs/capabilities.md skills.standard
SKILL_DESCRIPTION_CAP = 1024  # agentskills.io specification: 1-1024 characters


def check_skill_description_length(root: Path | str) -> list[str]:
    """Fail a skill or command whose `description` is longer than the Agent
    Skills cap. Both are emitted into `.agents/skills/` with the description
    as written, and the capability manifest claims conformance to the
    standard. (Agents are emitted with their lead description; check 38's
    conformance gate covers the generated files.)"""
    import yaml
    root = Path(root)
    files = sorted(root.glob(".claude/skills/*/SKILL.md")) + sorted(
        root.glob(".claude/commands/*.md"))
    fails = []
    for f in files:
        block = _frontmatter_block(f.read_text(encoding="utf-8"))
        try:
            meta = yaml.safe_load("\n".join((block or "").splitlines()[1:])) or {}
        except yaml.YAMLError:
            continue  # check 1 owns parse failures
        desc = str(meta.get("description") or "") if isinstance(meta, dict) else ""
        if len(desc) > SKILL_DESCRIPTION_CAP:
            fails.append(f"{f.relative_to(root)}: description is {len(desc)} "
                         f"characters, over the Agent Skills cap of "
                         f"{SKILL_DESCRIPTION_CAP}")
    return fails


# ── skill names a host already uses (fail): garrytan/gstack#4819 ────────────
# Claude Code commands and bundled skills, each named as `/<name>` in the
# official changelog (github.com/anthropics/claude-code, CHANGELOG.md, read
# 2026-12-07). A project skill of the same name either never loads or hides
# the host's own command. The reserved names stop a same-named skill loading
# outright, per the changelog entry cited. gstack's two version claims (a
# built-in `/ship` at 2.1.331, a reservation at 2.1.286) are not in the
# changelog, so neither name is listed.
CLAUDE_CODE_RESERVED_SKILL_NAMES = {
    "computer-use": "2.1.332 (Macs with computer use on)",
}
CLAUDE_CODE_COMMAND_NAMES = frozenset({
    "add-dir", "agents", "artifacts", "batch", "branch", "btw", "bug",
    "checkup", "claude-api", "clear", "code-review", "compact", "config",
    "context", "copy", "cost", "diff", "doctor", "exit", "export", "feedback",
    "fork", "help", "hooks", "ide", "init", "insights", "install-github-app",
    "login", "logout", "loop", "mcp", "memory", "model", "output-style",
    "permissions", "plan", "plugin", "pr-comments", "privacy-settings",
    "release-notes", "reload-plugins", "rename", "resume", "review", "rewind",
    "sandbox", "schedule", "security-review", "simplify", "skills", "stats",
    "status", "statusline", "tasks", "terminal-setup", "theme", "todos",
    "upgrade", "usage", "verify", "vim",
})


def check_host_builtin_names(root: Path | str) -> list[str]:
    """Fail a skill or command whose name a host already uses."""
    root = Path(root)
    names = [(p.parent.name, p) for p in root.glob(".claude/skills/*/SKILL.md")]
    names += [(p.stem, p) for p in root.glob(".claude/commands/*.md")]
    fails = []
    for name, p in sorted(names):
        if name in CLAUDE_CODE_RESERVED_SKILL_NAMES:
            fails.append(f"{p.relative_to(root)}: `{name}` is a reserved skill "
                         f"name in Claude Code "
                         f"{CLAUDE_CODE_RESERVED_SKILL_NAMES[name]}; the skill "
                         f"does not load there, so rename it")
        elif name in CLAUDE_CODE_COMMAND_NAMES:
            fails.append(f"{p.relative_to(root)}: `/{name}` is a Claude Code "
                         f"command or bundled skill; one of the two is "
                         f"hidden, so rename the skill")
    return fails


# ── verdict vocabulary (fail): Yeachan-Heo/oh-my-claudecode#5155 ────────────
# Each ledger states its row contract in prose ("verdict ∈ {adopt, adapt, …}",
# or the matrix's "Verdicts: `adopt`, …") and calls it machine-parsed; this is
# the parser. A verdict cell outside the file's own declared set is drift a
# consumer such as the degradation join silently skips.
_VERDICT_SET_RE = re.compile(r"verdict\s*∈\s*\{([^}]*)\}", re.IGNORECASE)
_VERDICT_LIST_RE = re.compile(r"Verdicts:\s*((?:`[a-z-]+`[,\s]*(?:and\s+)?)+)",
                              re.IGNORECASE)


def _split_row(line: str) -> list[str]:
    """Cells of one pipe-table row; an escaped `\\|` stays inside its cell."""
    cells = re.split(r"(?<!\\)\|", line.strip().strip("|"))
    return [c.replace("\\|", "|").strip() for c in cells]


def declared_verdicts(text: str) -> set[str] | None:
    """The verdict set a ledger declares, or None when it declares none."""
    flat = " ".join(text.split())
    m = _VERDICT_SET_RE.search(flat)
    if m:
        return {v.strip(" `") for v in m.group(1).split(",") if v.strip(" `")}
    m = _VERDICT_LIST_RE.search(flat)
    if m:
        return set(re.findall(r"`([a-z-]+)`", m.group(1)))
    return None


def check_verdict_vocabulary(root: Path | str) -> list[str]:
    """Every value in a ledger table's `verdict` column belongs to the set
    the same file declares."""
    root = Path(root)
    fails = []
    for f in sorted((root / "docs" / "ledger").glob("*.md")):
        text = f.read_text(encoding="utf-8")
        allowed = declared_verdicts(text)
        if allowed is None:
            continue
        col = None
        for i, line in enumerate(text.splitlines(), 1):
            if not line.strip().startswith("|"):
                col = None
                continue
            cells = _split_row(line)
            if all(set(c) <= set("-: ") for c in cells):
                continue
            lowered = [c.lower() for c in cells]
            if "verdict" in lowered:
                col = lowered.index("verdict")
                continue
            if col is None or col >= len(cells):
                continue
            verdict = cells[col]
            if verdict not in allowed:
                fails.append(f"{f.relative_to(root)}:{i}: verdict `{verdict}` "
                             f"is not in the file's declared set "
                             f"({', '.join(sorted(allowed))})")
    return fails


# ── tools an agent or skill names are granted (gsd-core#6676) ──────────────
# Agents: `tools:` is the whole grant, so a tool the body names and the list
# withholds cannot run. Skills: `allowed-tools` pre-approves without
# restricting, so a missing entry costs a permission prompt, which stalls an
# unattended run; tools that never prompt are not counted there. The check
# cannot tell an instruction from a prohibition by its wording, so every
# ungranted mention only warns (RW-2026-12-07-71).
_CC_TOOLS_DISTINCT = frozenset({"WebFetch", "WebSearch", "NotebookEdit",
                                "TodoWrite", "AskUserQuestion"})
_CC_TOOLS_PLAIN = frozenset({"Read", "Write", "Edit", "Glob", "Grep", "Bash",
                             "Agent", "Skill", "Monitor"})
_PROMPTING_TOOLS = frozenset({"Bash", "Write", "Edit", "WebFetch", "WebSearch",
                              "NotebookEdit"})
_MCP_TOKEN_RE = re.compile(r"mcp__[a-z0-9_-]+__[a-z0-9_]+")
# An inline code span that is one name or one call (`Bash`, `list_tasks(q)`)
# names a tool; any longer span (`Bash() or WebSearch()`) is an example and
# is masked. A call's arguments may hold quoted text, a lone quote and one
# level of nested parentheses (`Bash("echo (ok)")`, `Bash(echo $(pwd))`,
# `WebSearch(what's new)`). Limit: paired apostrophes can join two calls
# into one (`Bash(it's) or WebSearch(it's)` names both); the check only warns.
_CODE_NAME_RE = re.compile(
    r"""(`+)\s*[A-Za-z][\w-]*\s*(?:\((?>"[^"]*"|'[^']*'|\([^()]*\)|[^()])*+\))?\s*\1""", re.S)


_MALFORMED_GRANT = object()


def _grant_set(value):
    """The granted tool names; None when the key is absent; _MALFORMED_GRANT
    when it is neither a string nor a list (`tools: 123`)."""
    if value is None:
        return None
    if isinstance(value, str):
        value = re.split(r"[\s,]+(?![^()]*\))", value)
    if not isinstance(value, list):
        return _MALFORMED_GRANT
    return {str(t).split("(")[0].strip() for t in value if str(t).strip()}


def _granted(tool: str, grants: set[str]) -> bool:
    """A tool is granted by its own name; an MCP tool also by `mcp__*`, by its
    server's wildcard `mcp__<server>__*`, or by the bare server name
    `mcp__<server>`, which Claude Code reads as every tool of that server."""
    if tool in grants or "mcp__*" in grants and tool.startswith("mcp__"):
        return True
    if tool.startswith("mcp__"):
        server = tool.split("__")[1]
        return f"mcp__{server}__*" in grants or f"mcp__{server}" in grants
    return False


def _tool_mentions(lines: list[str], bare_mcp: dict[str, str]):
    """(line index, tool) for each tool named outside code: namespaced MCP
    names, bare MCP names in a code span or as a call (`bare_mcp` maps a bare
    name to its namespaced form), the distinctive Claude Code tool names as
    words, and the plain ones in a code span or as a label in parentheses
    (`run pwd (Bash) once`)."""
    masked = _mask_inline_code(mask_code(lines, inline=False), keep=_CODE_NAME_RE.fullmatch)
    plain = "|".join(sorted(_CC_TOOLS_PLAIN))
    patterns = [(_MCP_TOKEN_RE, lambda n: n),
                (re.compile(rf"\b({'|'.join(sorted(_CC_TOOLS_DISTINCT))})\b"), lambda n: n),
                (re.compile(rf"`({plain})(?=[`(])|(?<!\])\(({plain})\)"), lambda n: n)]
    if bare_mcp:
        names = "|".join(map(re.escape, sorted(bare_mcp)))
        patterns.append((re.compile(rf"`({names})(?=[`(])|\b({names})\s*\("),
                         bare_mcp.get))
    for i, line in enumerate(masked):
        for pattern, full in patterns:
            for m in pattern.finditer(line):
                yield i, full(next((g for g in m.groups() if g), m.group(0)))


def _bare_mcp_names(root: Path) -> dict[str, str]:
    server = root / "core" / "mcp" / "server.py"
    names = {}
    if server.is_file():
        for n in re.findall(r'types\.Tool\(\s*name="([a-z_]+)"',
                            server.read_text(encoding="utf-8")):
            names[n] = f"mcp__manager-ai__{n}"
    for n in ("perplexity_search", "perplexity_research", "perplexity_ask",
              "perplexity_reason"):
        names[n] = f"mcp__perplexity__{n}"
    return names


def check_granted_tools(root: Path | str) -> list[str]:
    """Warnings, one per file and tool: an agent body naming a tool its
    `tools:` withholds, or a skill or command body naming an MCP tool or a
    prompting tool its `allowed-tools` leaves out, at the line of the first
    mention. A mention may be a prohibition, so the message says to grant the
    tool or reword. A file with no such key is not checked: no `tools:` means
    the agent inherits every tool."""
    import yaml
    root = Path(root)
    bare = _bare_mcp_names(root)
    files = ([(f, "tools") for f in sorted(root.glob(".claude/agents/*.md"))]
             + [(f, "allowed-tools") for f in sorted(root.glob(".claude/skills/*/SKILL.md"))
                + sorted(root.glob(".claude/commands/*.md"))])
    warns = []
    for f, key in files:
        text = f.read_text(encoding="utf-8")
        block = _frontmatter_block(text)
        if block is None:
            continue
        try:
            meta = yaml.safe_load("\n".join(block.splitlines()[1:])) or {}
        except yaml.YAMLError:
            continue
        grants = _grant_set(meta.get(key)) if isinstance(meta, dict) else None
        if grants is None:
            continue
        rel = f.relative_to(root)
        if grants is _MALFORMED_GRANT:
            warns.append(f"{rel}: `{key}:` is neither a list nor a string of tool "
                         f"names, so it grants nothing readable")
            continue
        skip = len(block.splitlines())
        first: dict[str, int] = {}
        for i, tool in _tool_mentions(text.splitlines()[skip:], bare):
            if key == "allowed-tools" and not (tool.startswith("mcp__")
                                               or tool in _PROMPTING_TOOLS):
                continue
            if not _granted(tool, grants):
                first.setdefault(tool, skip + i + 1)
        for tool, line in sorted(first.items(), key=lambda kv: (kv[1], kv[0])):
            warns.append(f"{rel}:{line}: names {tool}, which `{key}:` does not grant; "
                         f"grant it, or reword if the mention is a prohibition")
    return warns


def staleness_sections(root: Path | str) -> list[tuple[str, list[str]]]:
    """The local-mode report as (title, flags) sections, seven of them.
    Everything here reads gitignored data, so none of it is ever a
    default-run warning (KTD7). Each section runs on its own: one that raises
    reports the error class as its single flag and the other six still
    print (the error text can quote private data, so it never travels)."""
    sections = (
        ("Retired model IDs in project specs", staleness_report),
        (f"Watcher reports older than {_WATCHER_MAX_AGE_DAYS} days",
         watcher_report_staleness),
        ("Projects whose Progress Log never records their status (ratchet)",
         project_progress_ratchet),
        ("Archived or paused projects with no shelved.md write-up",
         shelved_without_writeup),
        ("Unfilled template tokens in projects/ and tasks/",
         check_template_tokens),
        ("Synthesized artifacts with a missing or dangling source pointer",
         check_source_pointers),
        ("Decision records with a one-way pointer or a passed revisit date",
         decision_record_staleness),
    )
    out = []
    for title, section in sections:
        try:
            flags = section(root)
        except Exception as e:
            flags = [f"section could not run ({e.__class__.__name__}); "
                     f"the other sections are unaffected"]
        out.append((title, flags))
    return out


# ── command-line options: addyosmani/agent-skills#772 ───────────────────────
def unknown_options(argv: list[str], known: set[str]) -> list[str]:
    """Arguments that are not a known option. A typo such as
    `--stalenes-report` must stop the run, not quietly drop the mode it
    meant to switch on and report a clean result."""
    return [a for a in argv if a not in known]


if __name__ == "__main__":
    import sys
    bad = unknown_options(sys.argv[1:], {"--staleness-report"})
    if bad:
        print(f"unknown option(s): {' '.join(bad)}\n"
              f"usage: validate_checks.py [--staleness-report]", file=sys.stderr)
        sys.exit(2)
    root = Path(__file__).resolve().parents[2]
    if "--staleness-report" in sys.argv:
        for title, flags in staleness_sections(root):
            print(f"{title}: {len(flags) or 'none'}")
            for f in flags:
                print(f"  · {f}")
