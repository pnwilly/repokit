"""Scan staged changes for secrets and personal data with gitleaks before they are committed.

Uses the repository's own .gitleaks.toml when it has one, else repokit's rules.
"""

import shutil
import subprocess
import sys
from pathlib import Path

DEFAULT_CONFIG = Path(__file__).with_name("gitleaks.toml")


def config_path() -> Path:
	own = Path(".gitleaks.toml")
	return own if own.is_file() else DEFAULT_CONFIG


def main():
	if not shutil.which("gitleaks"):
		raise SystemExit("gitleaks is not installed: https://github.com/gitleaks/gitleaks#installing")
	command = ["gitleaks", "git", "--pre-commit", "--staged", "--redact", "--no-banner"]
	result = subprocess.run([*command, "--config", str(config_path()), "."])
	sys.exit(result.returncode)


if __name__ == "__main__":
	main()
