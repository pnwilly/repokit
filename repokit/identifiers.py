"""Block identifiers of real sites (people, companies, document IDs, hostnames) from a repository.

Patterns are private and never committed: one case-insensitive regex per line, read from the
IDENTIFIER_PATTERNS environment variable (a CI secret), else the file in IDENTIFIER_PATTERNS_FILE,
else ~/.config/identifiers/<set>. Only locations are printed, never the patterns or the matched text.
In CI a missing pattern list fails the check, so a forgotten secret cannot pass as clean.
"""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

PATTERNS_DIR = Path.home() / ".config" / "identifiers"


def load_patterns(pattern_set: str | None) -> list[re.Pattern]:
	text = os.environ.get("IDENTIFIER_PATTERNS", "")
	if not text.strip():
		path = os.environ.get("IDENTIFIER_PATTERNS_FILE") or (pattern_set and PATTERNS_DIR / pattern_set)
		text = Path(path).read_text() if path and Path(path).is_file() else ""
	lines = (line.strip() for line in text.splitlines())
	return [re.compile(line, re.IGNORECASE) for line in lines if line and not line.startswith("#")]


def matching_lines(text: str, patterns: list[re.Pattern], name: str) -> list[str]:
	return [
		f"{name}:{number}"
		for number, line in enumerate(text.splitlines(), 1)
		if any(pattern.search(line) for pattern in patterns)
	]


def added_line_matches(diff: str, patterns: list[re.Pattern]) -> list[str]:
	"""Locations of matching added lines in a `git diff -U0`."""
	found, path, number = [], "", 0
	for line in diff.splitlines():
		if line.startswith("+++ "):
			path = line[6:] if line.startswith("+++ b/") else line[4:]
		elif hunk := re.match(r"@@ -\S+ \+(\d+)", line):
			number = int(hunk[1])
		elif line.startswith("+"):
			if any(pattern.search(line[1:]) for pattern in patterns):
				found.append(f"{path}:{number}")
			number += 1
	return found


def commit_message(path: str | None) -> str:
	"""The message being committed, without comment lines; found through git in linked worktrees too."""
	path = path or git("rev-parse", "--git-path", "COMMIT_EDITMSG").strip()
	return "\n".join(line for line in Path(path).read_text().splitlines() if not line.startswith("#"))


def git(*args: str) -> str:
	return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def find(args: argparse.Namespace, patterns: list[re.Pattern]) -> list[str]:
	if args.staged:
		return added_line_matches(git("diff", "--cached", "-U0", "--no-color"), patterns)
	if args.commit_msg is not None:
		return matching_lines(commit_message(args.commit_msg or None), patterns, "commit message")
	if args.range:
		base, head = args.range
		found = added_line_matches(git("diff", "-U0", "--no-color", f"{base}...{head}"), patterns)
		for sha in git("rev-list", f"{base}..{head}").split():
			found += matching_lines(git("log", "-1", "--format=%B", sha), patterns, f"commit {sha[:7]}")
		return found
	return matching_lines(sys.stdin.read(), patterns, args.text)


def parse_args(argv: list[str]) -> argparse.Namespace:
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
	mode = parser.add_mutually_exclusive_group(required=True)
	mode.add_argument("--staged", action="store_true", help="added lines in the staged diff")
	mode.add_argument("--commit-msg", nargs="?", const="", metavar="FILE", help="a commit message")
	mode.add_argument("--range", nargs=2, metavar=("BASE", "HEAD"), help="changes and messages in BASE..HEAD")
	mode.add_argument("--text", metavar="NAME", help="stdin, reported as NAME")
	parser.add_argument("--set", dest="pattern_set", help="pattern file name under ~/.config/identifiers")
	return parser.parse_args(argv)


def main(argv: list[str] | None = None):
	args = parse_args(sys.argv[1:] if argv is None else argv)
	patterns = load_patterns(args.pattern_set)
	if not patterns:
		if os.environ.get("GITHUB_ACTIONS") == "true":
			raise SystemExit("check_identifiers: IDENTIFIER_PATTERNS is empty; set the repository secret")
		print("check_identifiers: no patterns configured; skipped", file=sys.stderr)
		return
	found = find(args, patterns)
	if found:
		print("Identifiers of a real site found (use invented names, example.com, placeholder IDs):")
		print("\n".join(f"  {location}" for location in found))
		raise SystemExit(1)


if __name__ == "__main__":
	main()
