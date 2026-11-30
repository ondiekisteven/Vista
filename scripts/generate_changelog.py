#!/usr/bin/env python3
"""Create Markdown release notes from Git commits since the previous tag.

Examples:
    python scripts/generate_changelog.py --version 0.1.2
    python scripts/generate_changelog.py --version 0.1.2 --to v0.1.2
    python scripts/generate_changelog.py --from v0.1.0 --to v0.1.2
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
APP_VERSION_FILE = ROOT / "src" / "vista" / "app_version.py"
DEFAULT_OUTPUT = ROOT / "CHANGELOG.md"

SECTIONS = [
    ("Added", {"feat", "add", "new"}),
    ("Changed", {"change", "chores", "refactor", "update", "improve", "style"}),
    ("Fixed", {"fix", "bugfix", "hotfix"}),
    ("Documentation", {"docs", "doc"}),
    ("Build and release", {"build", "ci", "release", "chore", "perf", "test"}),
]


def git(*args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return result.stdout.strip()


def current_version() -> str:
    match = re.search(
        r'^APP_VERSION\s*=\s*[\'"]([^\'"]+)[\'"]',
        APP_VERSION_FILE.read_text(encoding="utf-8"),
        re.MULTILINE,
    )
    if not match:
        raise ValueError(f"Could not read APP_VERSION from {APP_VERSION_FILE}")
    return match.group(1)


def latest_tag_before(target: str) -> str | None:
    tags = git("tag", "--merged", target, "--sort=-creatordate").splitlines()
    target_commit = git("rev-parse", target)
    for tag in tags:
        if git("rev-parse", tag) != target_commit:
            return tag
    return None


def classify(subject: str) -> str:
    match = re.match(r"([A-Za-z]+)(?:\([^)]*\))?!?:\s*(.*)", subject)
    if match:
        kind = match.group(1).lower()
        for section, kinds in SECTIONS:
            if kind in kinds:
                return section
    return "Other"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", help="Release version (defaults to src/vista/app_version.py)")
    parser.add_argument("--from", dest="start", help="Starting tag or commit (exclusive)")
    parser.add_argument("--to", dest="end", default="HEAD", help="Ending tag or commit (inclusive, defaults to HEAD)")
    parser.add_argument("--output", type=Path, help="Markdown output path (defaults to CHANGELOG.md)")
    args = parser.parse_args()

    try:
        version = args.version or current_version()
        git("rev-parse", "--verify", f"{args.end}^{{commit}}")
        start = args.start or latest_tag_before(args.end)

        range_spec = f"{start}..{args.end}" if start else args.end
        raw_commits = git("log", "--no-merges", "--format=%h%x09%s", range_spec)

        grouped: dict[str, list[tuple[str, str]]] = {name: [] for name, _ in SECTIONS}
        grouped["Other"] = []
        for line in raw_commits.splitlines():
            short_hash, subject = line.split("\t", 1)
            grouped[classify(subject)].append((short_hash, subject))

        lines = [f"# Vista {version}", ""]
        if start:
            lines.extend([f"Changes since `{start}`:", ""])
        else:
            lines.extend(["Changes in the repository history:", ""])

        for section, _ in SECTIONS:
            commits = grouped[section]
            if commits:
                lines.extend([f"## {section}", ""])
                lines.extend(f"- {subject} (`{short_hash}`)" for short_hash, subject in commits)
                lines.append("")

        if grouped["Other"]:
            lines.extend(["## Other", ""])
            lines.extend(f"- {subject} (`{short_hash}`)" for short_hash, subject in grouped["Other"])
            lines.append("")

        if not raw_commits:
            lines.extend(["No commits found in this range.", ""])

        output = args.output or DEFAULT_OUTPUT
        if not output.is_absolute():
            output = ROOT / output
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text("\n".join(lines), encoding="utf-8")
        print(f"Wrote release notes to {output}")
        return 0
    except (subprocess.CalledProcessError, OSError, ValueError) as error:
        detail = error.stderr.strip() if isinstance(error, subprocess.CalledProcessError) and error.stderr else str(error)
        print(f"Could not generate changelog: {detail}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
