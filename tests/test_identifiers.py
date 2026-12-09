import re

import pytest
from conftest import commit, run_git

from repokit import identifiers

PATTERNS = [re.compile("acme trading", re.IGNORECASE)]


@pytest.fixture(autouse=True)
def no_patterns(monkeypatch, tmp_path):
	monkeypatch.delenv("IDENTIFIER_PATTERNS", raising=False)
	monkeypatch.delenv("IDENTIFIER_PATTERNS_FILE", raising=False)
	monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
	monkeypatch.setattr(identifiers, "PATTERNS_DIR", tmp_path / "identifiers")


def test_added_lines_report_path_and_new_line_number():
	diff = "\n".join(
		[
			"+++ b/app/fixture.py",
			"@@ -1,0 +10,2 @@",
			"+name = 'Example Co'",
			"+name = 'ACME Trading'",
			"--- a/app/old.py",
			"+++ /dev/null",
		]
	)
	assert identifiers.added_line_matches(diff, PATTERNS) == ["app/fixture.py:11"]


def test_pattern_set_file_is_read_and_comments_skipped(tmp_path):
	(tmp_path / "identifiers").mkdir()
	(tmp_path / "identifiers" / "shop").write_text("# people\nacme\n\n")
	assert [pattern.pattern for pattern in identifiers.load_patterns("shop")] == ["acme"]


def test_environment_patterns_win_over_the_file(monkeypatch, tmp_path):
	(tmp_path / "identifiers").mkdir()
	(tmp_path / "identifiers" / "shop").write_text("from-file\n")
	monkeypatch.setenv("IDENTIFIER_PATTERNS", "from-secret")
	assert [pattern.pattern for pattern in identifiers.load_patterns("shop")] == ["from-secret"]


def test_missing_patterns_skip_locally(capsys):
	identifiers.main(["--text", "PR"])
	assert "skipped" in capsys.readouterr().err


def test_missing_patterns_fail_in_ci(monkeypatch):
	monkeypatch.setenv("GITHUB_ACTIONS", "true")
	with pytest.raises(SystemExit, match="IDENTIFIER_PATTERNS is empty"):
		identifiers.main(["--text", "PR"])


def test_range_checks_changes_and_messages_without_printing_matches(repo, monkeypatch, capsys):
	monkeypatch.setenv("IDENTIFIER_PATTERNS", "acme trading")
	base = commit(repo, {"README.md": "start\n"}, "chore: start")
	commit(repo, {"app.py": "x = 1\ncustomer = 'ACME Trading'\n"}, "feat: bill ACME Trading")
	with pytest.raises(SystemExit):
		identifiers.main(["--range", base, "HEAD"])
	output = capsys.readouterr().out
	assert "app.py:2" in output
	assert "commit " in output
	assert "ACME" not in output


def test_staged_changes_are_checked(repo, monkeypatch):
	monkeypatch.setenv("IDENTIFIER_PATTERNS", "acme trading")
	commit(repo, {"README.md": "start\n"}, "chore: start")
	(repo / "app.py").write_text("customer = 'ACME Trading'\n")
	run_git(repo, "add", "app.py")
	with pytest.raises(SystemExit):
		identifiers.main(["--staged", "--set", "shop"])


def test_commit_message_is_found_without_a_file_argument(repo, monkeypatch):
	monkeypatch.setenv("IDENTIFIER_PATTERNS", "acme trading")
	commit(repo, {"README.md": "start\n"}, "chore: start")
	(repo / ".git" / "COMMIT_EDITMSG").write_text("fix: ACME Trading invoice\n# comment\n")
	with pytest.raises(SystemExit):
		identifiers.main(["--commit-msg"])
