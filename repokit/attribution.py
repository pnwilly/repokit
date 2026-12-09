"""Keep coding-tool attribution out of commit messages and pull request text.

Only line-shaped attribution is matched: Co-authored-by trailers naming a tool, and
"Made with" / "Generated with" footers. The same words in prose are left alone.

Usage: attribution --commit-msg [FILE]   fail if the message being committed has attribution
       attribution --range BASE HEAD     fail if a commit message in BASE..HEAD has attribution
       attribution --pull-request        strip attribution from the PR title and body in place
"""

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

TOOLS = "claude|anthropic|openai|chatgpt|gpt-|copilot|gemini|cursor|cody|aider"
PATTERNS = [
	re.compile(rf"^co-authored-by:.*({TOOLS}|cursoragent@|noreply@cursor\.com).*$", re.I | re.M),
	re.compile(
		rf"^[ \t]*(made|generated) with[ \t]+\[?({TOOLS})( code| agent| cli)?\]?(\([^)\n]*\))?\.?[ \t]*$",
		re.I | re.M,
	),
	re.compile(r"^[ \t]*(made-with|generated-by):.*$", re.I | re.M),
	re.compile(r"^[ \t]*🤖.*generated.*$", re.I | re.M),
]


def attribution_lines(text: str) -> list[int]:
	"""Line numbers holding attribution."""
	return [
		number
		for number, line in enumerate(text.splitlines(), 1)
		if any(pattern.fullmatch(line) for pattern in PATTERNS)
	]


def strip(text: str) -> str:
	for pattern in PATTERNS:
		text = pattern.sub("", text)
	return re.sub(r"\n{3,}", "\n\n", text).strip()


def git(*args: str) -> str:
	return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def check_commit_message(path: str | None) -> list[str]:
	path = path or git("rev-parse", "--git-path", "COMMIT_EDITMSG").strip()
	message = "\n".join(line for line in Path(path).read_text().splitlines() if not line.startswith("#"))
	return [f"commit message:{number}" for number in attribution_lines(message)]


def check_range(base: str, head: str) -> list[str]:
	return [
		f"commit {sha[:7]}:{number}"
		for sha in git("rev-list", f"{base}..{head}").split()
		for number in attribution_lines(git("log", "-1", "--format=%B", sha))
	]


def clean_pull_request():
	"""Rewrite the PR title and body from the Actions event without attribution."""
	pull_request = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())["pull_request"]
	title, body = pull_request["title"], pull_request.get("body") or ""
	clean_title, clean_body = strip(title), strip(body)
	if (clean_title, clean_body) == (title, body.strip()):
		return
	request = urllib.request.Request(
		pull_request["url"],
		data=json.dumps({"title": clean_title, "body": clean_body}).encode(),
		headers={
			"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
			"Accept": "application/vnd.github+json",
		},
		method="PATCH",
	)
	urllib.request.urlopen(request).close()
	print("Removed tool attribution from the pull request title or body")


def main(argv: list[str] | None = None):
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
	mode = parser.add_mutually_exclusive_group(required=True)
	mode.add_argument("--commit-msg", nargs="?", const="", metavar="FILE")
	mode.add_argument("--range", nargs=2, metavar=("BASE", "HEAD"))
	mode.add_argument("--pull-request", action="store_true")
	args = parser.parse_args(sys.argv[1:] if argv is None else argv)
	if args.pull_request:
		clean_pull_request()
		return
	found = check_range(*args.range) if args.range else check_commit_message(args.commit_msg or None)
	if found:
		print("Tool attribution found; remove it from the commit message:")
		print("\n".join(f"  {location}" for location in found))
		raise SystemExit(1)


if __name__ == "__main__":
	main()
