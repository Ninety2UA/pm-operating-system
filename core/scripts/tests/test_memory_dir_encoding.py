"""Claude Code's per-project folder name turns every non-alphanumeric character
of the absolute path into `-`; a dotted path (`/home/sam/my.project`) must not
be encoded with `/` alone, or check 12 looks in a folder that does not exist.

The rule lives once, in `validate_checks.encoded_home`, which the validator and
the test harness call; the adapter build cannot call it from a skill body, so
it emits the equivalent shell expression (`sed 's/[^A-Za-z0-9]/-/g'`). These tests run the artifacts
and read their output, never their source."""
import os
import subprocess
import sys

from conftest import REPO_ROOT, copy_tracked_repo, default_memory_dir

import build_adapters as ba


def test_a_dotted_project_path_encodes_the_dot(tmp_path):
    got = default_memory_dir(tmp_path, tmp_path / "r.oot" / "repo_x")
    want = "-".join(["", *str(tmp_path).strip("/").split("/"), "r", "oot", "repo", "x"])
    assert got == tmp_path / ".claude" / "projects" / want.replace("_", "-").replace(".", "-") / "memory"


def test_validator_finds_the_memory_folder_of_a_dotted_project_path(tmp_path):
    """Run validate.py over a copy of the repository at a path with a dot and
    an underscore in it, under a fake HOME that holds the memory folder at
    Claude Code's encoding (every character outside A-Z, a-z, 0-9 becomes
    `-`, spelled out here by hand). Check 12 must find it: its MEMORY.md links
    a missing file, and the validator names that link. With `/`-only encoding
    it would look elsewhere and print its not-found notice instead."""
    root = copy_tracked_repo(tmp_path / "a.b" / "pm_os")

    home = tmp_path / "home"
    encoded = "".join(c if c.isascii() and c.isalnum() else "-" for c in str(root.resolve()))
    memory = home / ".claude" / "projects" / encoded / "memory"
    memory.mkdir(parents=True)
    (memory / "MEMORY.md").write_text("- [gone](gone-note.md)\n", encoding="utf-8")

    env = {**os.environ, "HOME": str(home), "PERSONAL_OS_ROOT": str(root)}
    env.pop("PERSONAL_OS_MEMORY_DIR", None)
    proc = subprocess.run([sys.executable, str(REPO_ROOT / "core/scripts/validate.py")],
                          capture_output=True, text=True, cwd=root, env=env, timeout=300)
    assert "MEMORY.md links gone-note.md" in proc.stdout, proc.stdout[-3000:] + proc.stderr[-3000:]
    assert "memory dir not found" not in proc.stdout


def test_the_adapter_build_spells_the_folder_name_with_the_same_rule(tmp_path):
    """The portable shell form a generated skill carries, run on a dotted
    path, gives the folder name Claude Code uses."""
    cmd = ba.transform_body("${CLAUDE_PROJECT_DIR//\\//-}")
    assert cmd.startswith("$(") and cmd.endswith(")")
    work = tmp_path / "a.b" / "c_d"
    work.mkdir(parents=True)
    out = subprocess.run(["sh", "-c", f"printf '%s' \"{cmd}\""], cwd=work,
                         capture_output=True, text=True, timeout=30, check=True).stdout
    assert out == "".join(c if c.isascii() and c.isalnum() else "-" for c in str(work.resolve()))
