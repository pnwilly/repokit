"""Report what is unreleased since the last version tag and whether the batch is due a release.

Releases go out at most once a day: a batch is due when it has commits and no version was tagged today
(UTC). Code lines and new patches are reported but do not make a release due on their own.

The app is the `[project] name` in pyproject.toml; its version is `__version__` in <app>/__init__.py
and its patches are listed in <app>/patches.txt when the app has them.

Usage: release                      write the report to stdout and the CI job summary
       release --exclude PATHSPEC   also leave these paths out of the code line count
       release --version-at REV     print the app version at a commit, empty if it has none
       release --notes VERSION      print the CHANGELOG section of VERSION, for the GitHub Release
"""

import argparse
import os
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

NOT_CODE = (":!tests", ":!*/tests/*", ":!*.md")
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
CHANGELOG = "CHANGELOG.md"


def git(*args: str, check: bool = True) -> str:
	return subprocess.run(["git", *args], capture_output=True, text=True, check=check).stdout.strip()


def app_name() -> str:
	return tomllib.loads(Path("pyproject.toml").read_text())["project"]["name"]


def version_at(revision: str) -> str:
	source = git("show", f"{revision}:{app_name()}/__init__.py", check=False)
	match = re.search(r'^__version__ = "([^"]+)"', source, re.MULTILINE)
	return match[1] if match else ""


def count_code_lines(numstat: str) -> int:
	"""Added plus removed lines from `git diff --numstat`; binary files count as none."""
	total = 0
	for row in numstat.splitlines():
		added, removed, _ = row.split("\t", 2)
		if added != "-":
			total += int(added) + int(removed)
	return total


def new_patches(patches_diff: str) -> list[str]:
	"""Patch entries added to patches.txt, from its `git diff -U0`."""
	added = (
		line[1:].strip()
		for line in patches_diff.splitlines()
		if line.startswith("+") and not line.startswith("+++")
	)
	return [line for line in added if line and not line.startswith(("[", "#"))]


def is_unreleased_heading(heading: str) -> bool:
	return heading in ("## Unreleased", "## [Unreleased]")


def is_version_heading(heading: str, version: str) -> bool:
	return re.match(rf"## \[?{re.escape(version)}\]?(\s|$)", heading) is not None


def top_heading(changelog: str) -> str:
	return next((line.strip() for line in changelog.splitlines() if line.startswith("## ")), "")


def changelog_issue(changelog: str, version: str, bumped: bool, code_lines: int) -> str:
	"""What the changelog is missing for this state, or an empty string."""
	heading = top_heading(changelog)
	if bumped and not is_version_heading(heading, version):
		return f"The top CHANGELOG heading is `{heading}`; the bump should rename the Unreleased heading to version {version}."
	if not bumped and code_lines and not is_unreleased_heading(heading):
		return "Add this change's notes under an `## Unreleased` heading in CHANGELOG.md."
	return ""


@dataclass
class Batch:
	"""What changed since the last version tag."""

	tag: str
	version: str
	code_lines: int
	patches: list[str]
	commits: int
	tagged_on: str = ""
	today: str = ""

	@property
	def is_bumped(self) -> bool:
		return self.version != self.tag.removeprefix("v")

	@property
	def is_released_today(self) -> bool:
		return bool(self.tag) and self.tagged_on == self.today

	@property
	def is_release_due(self) -> bool:
		return self.commits > 0 and not self.is_bumped and not self.is_released_today


def summary(batch: Batch, issue: str = "") -> str:
	if batch.is_bumped and batch.is_released_today:
		verdict = (
			f"Releases v{batch.version}, a second release today after {batch.tag}. Keep that for a fix to a "
			"production blocker; otherwise leave the bump for tomorrow's release."
		)
	elif batch.is_bumped:
		verdict = f"Releases v{batch.version}; the tag is created when this reaches the default branch."
	elif batch.is_released_today:
		verdict = (
			f"{batch.tag} was released today. Notes go under Unreleased; the next release is tomorrow, "
			"unless this fixes a production blocker."
		)
	elif batch.is_release_due:
		verdict = "Release due today: add `bump: version X` as the last commit of the day's last PR to merge."
	else:
		verdict = "Nothing unreleased."
	since = batch.tag or "the first commit"
	text = (
		f"### Release\n\nSince {since}: {batch.code_lines} code lines (tests and Markdown excluded), "
		f"{len(batch.patches)} new patches, {batch.commits} commits.\n\n{verdict}\n"
	)
	return text + (f"\n{issue}\n" if issue else "")


def release_notes(changelog: str, version: str) -> str:
	"""The body of the version's CHANGELOG section, for the GitHub Release."""
	match = re.search(
		rf"^## \[?{re.escape(version)}\]?(?:[ \t][^\n]*)?\n(.*?)(?=^## |\Z)",
		changelog,
		re.MULTILINE | re.DOTALL,
	)
	if not match:
		raise SystemExit(f"No CHANGELOG section for {version}")
	return match[1].strip()


def collect(exclude: list[str]) -> Batch:
	app = app_name()
	tag = git("describe", "--tags", "--abbrev=0", "--match", "v*", check=False)
	base = tag or EMPTY_TREE
	pathspecs = (".", *NOT_CODE, *(f":!{path}" for path in exclude))
	commits = git("rev-list", "--count", "--no-merges", f"{tag}..HEAD" if tag else "HEAD")
	return Batch(
		tag=tag,
		version=version_at("HEAD"),
		code_lines=count_code_lines(git("diff", "--numstat", base, "HEAD", "--", *pathspecs)),
		patches=new_patches(git("diff", "-U0", base, "HEAD", "--", f"{app}/patches.txt")),
		commits=int(commits),
		tagged_on=utc_day(int(git("log", "-1", "--format=%ct", tag))) if tag else "",
		today=utc_day(datetime.now(UTC).timestamp()),
	)


def utc_day(timestamp: float) -> str:
	return datetime.fromtimestamp(timestamp, UTC).date().isoformat()


def report(exclude: list[str]) -> str:
	batch = collect(exclude)
	changelog = git("show", f"HEAD:{CHANGELOG}", check=False)
	return summary(batch, changelog_issue(changelog, batch.version, batch.is_bumped, batch.code_lines))


def main(argv: list[str] | None = None):
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
	parser.add_argument("--exclude", action="append", default=[], metavar="PATHSPEC")
	parser.add_argument("--version-at", metavar="REV")
	parser.add_argument("--notes", metavar="VERSION")
	args = parser.parse_args(sys.argv[1:] if argv is None else argv)
	if args.version_at:
		print(version_at(args.version_at))
		return
	if args.notes:
		print(release_notes(git("show", f"HEAD:{CHANGELOG}"), args.notes))
		return
	text = report(args.exclude)
	print(text)
	if os.environ.get("GITHUB_STEP_SUMMARY"):
		with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as file:
			file.write(text)


if __name__ == "__main__":
	main()
