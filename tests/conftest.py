import subprocess

import pytest


def run_git(path, *args):
	return subprocess.run(["git", *args], cwd=path, capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def repo(tmp_path, monkeypatch):
	"""An empty git repository as the working directory."""
	run_git(tmp_path, "init", "-q", "-b", "main")
	run_git(tmp_path, "config", "user.email", "dev@example.com")
	run_git(tmp_path, "config", "user.name", "Dev")
	run_git(tmp_path, "config", "commit.gpgsign", "false")
	run_git(tmp_path, "config", "core.hooksPath", "/dev/null")
	monkeypatch.chdir(tmp_path)
	return tmp_path


def commit(path, files: dict[str, str], message: str) -> str:
	for name, text in files.items():
		target = path / name
		target.parent.mkdir(parents=True, exist_ok=True)
		target.write_text(text)
	run_git(path, "add", "-A")
	run_git(path, "commit", "-q", "-m", message)
	return run_git(path, "rev-parse", "HEAD")
