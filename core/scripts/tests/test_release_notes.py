"""Tests for core/scripts/release_notes.py, which the release workflow runs
after each push to main to name and describe the GitHub release."""
import re
import subprocess
import sys

import pytest

from conftest import REPO_ROOT, SCRIPTS

from release_notes import ReleaseError, read_release

REPO = "https://github.com/Ninety2UA/pm-operating-system"

README = """# Title

<a name="whats-new"></a>
## What's new in v1.4.0

New [ledger](docs/ledger/wave.md#rows), the [docs folder](docs/), a [local file](./setup.sh),
an [outside link](https://example.com/x), an [anchor](#install), ![a picture](docs/images/a.png),
a [rooted path](/docs/x.md) and a [titled link](docs/y.md "Y").

Second paragraph.

---

## Install

Text.

## Release history

| Version | Date | Summary |
|---|---|---|
| [v1.4.0](https://github.com/Ninety2UA/pm-operating-system/releases/tag/v1.4.0) | 2026-12-10 | Newest summary |
| [unversioned](docs/ledger/wave.md) | 2026-12-07 | A wave |
| [v1.3.0](https://github.com/Ninety2UA/pm-operating-system/releases/tag/v1.3.0) | 2026-04-14 | Older summary |
"""

_HEAD = "## What's new in v1.4.0\n"
EMPTY_SECTION = README[:README.index(_HEAD) + len(_HEAD)] + README[README.index("\n---\n"):]


def test_version_title_and_notes_come_from_the_readme():
    # Breaks if the heading pattern, the newest-row lookup or the section bounds change.
    release = read_release(README, REPO)
    assert release.version == "1.4.0"
    assert release.title == "v1.4.0: Newest summary"
    assert release.notes == (
        f"New [ledger]({REPO}/blob/v1.4.0/docs/ledger/wave.md#rows), "
        f"the [docs folder]({REPO}/tree/v1.4.0/docs), "
        f"a [local file]({REPO}/blob/v1.4.0/setup.sh),\n"
        f"an [outside link](https://example.com/x), an [anchor]({REPO}/blob/v1.4.0/README.md#install), "
        f"![a picture]({REPO}/raw/v1.4.0/docs/images/a.png),\n"
        f"a [rooted path]({REPO}/blob/v1.4.0/docs/x.md) and a [titled link]({REPO}/blob/v1.4.0/docs/y.md \"Y\").\n\n"
        "Second paragraph.\n"
    )


def test_notes_stop_at_the_next_heading_without_a_rule():
    # Breaks if the section end only looks for the horizontal rule.
    text = README.replace("\n---\n", "\n")
    assert read_release(text, REPO).notes.endswith("Second paragraph.\n")


@pytest.mark.parametrize("text, message", [
    (README.replace("## What's new in v1.4.0", "## What's new"),
     "no \"## What's new in vX.Y.Z\" heading"),
    (README + "\n## What's new in v1.5.0\n\nMore.\n", "2 What's new headings (v1.4.0, v1.5.0)"),
    (EMPTY_SECTION, "the What's new section for v1.4.0 is empty"),
    (README.replace("[v1.4.0](https", "[v1.3.9](https"),
     "What's new names v1.4.0 but the newest Release history row is v1.3.9"),
    (README.split("## Release history")[0], "no versioned row in the Release history table"),
])
def test_unreleasable_readme_is_refused(text, message):
    # Each case breaks if its guard in read_release is removed.
    with pytest.raises(ReleaseError, match=message.replace("(", r"\(").replace(")", r"\)")):
        read_release(text, REPO)


def test_cli_prints_the_field_and_exits_1_on_a_bad_readme(tmp_path):
    good = tmp_path / "README.md"
    good.write_text(README, encoding="utf-8")
    run = subprocess.run([sys.executable, str(SCRIPTS / "release_notes.py"), "--field", "title", str(good)],
                         capture_output=True, text=True, timeout=60)
    assert (run.returncode, run.stdout) == (0, "v1.4.0: Newest summary\n")

    bad = tmp_path / "BAD.md"
    bad.write_text("# nothing\n", encoding="utf-8")
    run = subprocess.run([sys.executable, str(SCRIPTS / "release_notes.py"), "--field", "version", str(bad)],
                         capture_output=True, text=True, timeout=60)
    assert run.returncode == 1 and run.stdout == ""
    assert "no \"## What's new in vX.Y.Z\" heading" in run.stderr


def test_release_notes_green_on_real_repo():
    # The published README must always be releasable, or the workflow fails after a publish.
    release = read_release((REPO_ROOT / "README.md").read_text(encoding="utf-8"), REPO)
    assert release.notes.strip()
    assert not re.search(r"\]\((?!https?://|mailto:)", release.notes)
