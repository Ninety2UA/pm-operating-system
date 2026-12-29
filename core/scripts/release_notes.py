#!/usr/bin/env python3
"""Read the current release from README.md: its version, title and notes.

The README is the one place a release is written down. Its section heading
"## What's new in vX.Y.Z" names the version and holds the notes for that
version only; the Release history table carries one row per version, newest
first, whose summary becomes the release title. `.github/workflows/release.yml`
runs this script after each push to main and publishes the GitHub release.

Usage:
    python3 core/scripts/release_notes.py --field version|title|notes [README]
                                          [--repo-url URL]

Exit 0 prints the field. Exit 1 prints why the README cannot be released (no
or several version headings, an empty section, or a Release history whose
newest row names another version). Exit 2 is a usage error.

Stdlib only, no I/O beyond reading the README, so the workflow needs no setup.
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

DEFAULT_REPO_URL = "https://github.com/Ninety2UA/pm-operating-system"

HEADING = re.compile(r"^## What's new in v(\d+\.\d+\.\d+)[ \t]*$", re.MULTILINE)
# A Release history row: | [vX.Y.Z](link) | date | summary |
ROW = re.compile(r"^\| \[v(\d+\.\d+\.\d+)\]\([^)]*\) \| [^|]* \| (.+?) \|[ \t]*$", re.MULTILINE)
# An inline Markdown link or image: [text](target) or [text](target "title").
# Reference-style links and links nested inside link text are not rewritten.
LINK = re.compile(r'(!?)\[([^\[\]]*)\]\(([^)\s]+)((?:\s+"[^"]*")?)\)')


class ReleaseError(Exception):
    """The README does not describe a releasable version."""


@dataclass(frozen=True)
class Release:
    version: str
    title: str
    notes: str


def absolute_links(text: str, repo_url: str, ref: str) -> str:
    """Rewrite relative link targets to the repository on GitHub at `ref`.

    A release page has no repository context, so a relative link there is
    broken. Links point at the release tag, not main, so old notes keep
    working after a file moves. An image takes the raw file, a target ending
    in "/" is a folder (tree), any other target a file (blob), and a bare
    "#anchor" points into the README. Absolute and mailto links stay as they are.
    """
    def rewrite(match: re.Match[str]) -> str:
        bang, label, target, title = match.groups()
        if re.match(r"(?:https?:|mailto:)", target):
            return match.group(0)
        if target.startswith("#"):
            url = f"{repo_url}/blob/{ref}/README.md{target}"
        else:
            while target.startswith("./"):
                target = target[2:]
            target = target.lstrip("/")
            path, anchor = (target.split("#", 1) + [""])[:2]
            anchor = f"#{anchor}" if anchor else ""
            if bang:
                url = f"{repo_url}/raw/{ref}/{path}"
            elif path.endswith("/"):
                url = f"{repo_url}/tree/{ref}/{path.rstrip('/')}{anchor}"
            else:
                url = f"{repo_url}/blob/{ref}/{path}{anchor}"
        return f"{bang}[{label}]({url}{title})"

    return LINK.sub(rewrite, text)


def read_release(readme: str, repo_url: str = DEFAULT_REPO_URL) -> Release:
    headings = list(HEADING.finditer(readme))
    if not headings:
        raise ReleaseError("README.md has no \"## What's new in vX.Y.Z\" heading")
    if len(headings) > 1:
        found = ", ".join("v" + h.group(1) for h in headings)
        raise ReleaseError(f"README.md has {len(headings)} What's new headings ({found}); keep one")
    version = headings[0].group(1)

    body_start = headings[0].end()
    ends = [m.start() for m in re.finditer(r"^(?:---[ \t]*$|## )", readme[body_start:], re.MULTILINE)]
    body = readme[body_start:body_start + ends[0]] if ends else readme[body_start:]
    body = re.sub(r"^<a name=\"[^\"]*\"></a>[ \t]*$", "", body, flags=re.MULTILINE).strip()
    if not body:
        raise ReleaseError(f"the What's new section for v{version} is empty")

    rows = list(ROW.finditer(readme))
    if not rows:
        raise ReleaseError("README.md has no versioned row in the Release history table")
    newest_version, summary = rows[0].group(1), rows[0].group(2).strip()
    if newest_version != version:
        raise ReleaseError(
            f"What's new names v{version} but the newest Release history row is v{newest_version}"
        )

    return Release(version=version, title=f"v{version}: {summary}",
                   notes=absolute_links(body, repo_url.rstrip("/"), f"v{version}") + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("readme", nargs="?", default="README.md")
    parser.add_argument("--field", required=True, choices=("version", "title", "notes"))
    parser.add_argument("--repo-url", default=DEFAULT_REPO_URL)
    args = parser.parse_args(argv)
    try:
        text = Path(args.readme).read_text(encoding="utf-8")
        release = read_release(text, args.repo_url)
    except OSError as exc:
        print(f"release_notes: cannot read {args.readme}: {exc.strerror}", file=sys.stderr)
        return 1
    except ReleaseError as exc:
        print(f"release_notes: {exc}", file=sys.stderr)
        return 1
    value = getattr(release, args.field)
    sys.stdout.write(value if value.endswith("\n") else value + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
