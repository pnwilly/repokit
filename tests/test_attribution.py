import json

import pytest
from conftest import commit

from repokit import attribution

MESSAGE = """feat: add the report

Body text that was generated with care.

Co-authored-by: Claude <noreply@anthropic.com>
Co-authored-by: Jane Dev <jane@example.com>
"""


@pytest.mark.parametrize(
	"line",
	[
		"Co-Authored-By: Claude Opus <noreply@anthropic.com>",
		"Co-authored-by: Cursor Agent <cursoragent@cursor.com>",
		"🤖 Generated with [Claude Code](https://claude.com/claude-code)",
		"Generated with Claude Code",
		"Made with [Cursor](https://cursor.com)",
		"Made-with: Cursor",
	],
)
def test_attribution_lines_are_found(line):
	assert attribution.attribution_lines(f"feat: x\n\n{line}\n") == [3]


@pytest.mark.parametrize(
	"line",
	[
		"Co-authored-by: Jane Dev <jane@example.com>",
		"Generated with Claude, then checked by hand against the ledger.",
		"Explain why the Cursor position resets.",
	],
)
def test_prose_and_human_trailers_are_left_alone(line):
	assert attribution.attribution_lines(line) == []


def test_strip_keeps_human_coauthor_and_tidies_blank_lines():
	assert attribution.strip(MESSAGE) == (
		"feat: add the report\n\nBody text that was generated with care.\n\n"
		"Co-authored-by: Jane Dev <jane@example.com>"
	)


def test_range_reports_the_commit(repo):
	base = commit(repo, {"a.txt": "a"}, "chore: start")
	commit(repo, {"b.txt": "b"}, MESSAGE)
	assert [found.split(":")[1] for found in attribution.check_range(base, "HEAD")] == ["5"]


def test_pull_request_is_patched_only_when_it_changes(tmp_path, monkeypatch):
	sent = []
	monkeypatch.setattr(
		attribution.urllib.request, "urlopen", lambda request: sent.append(request) or open(__file__)
	)
	monkeypatch.setenv("GITHUB_TOKEN", "test-token")
	event = tmp_path / "event.json"
	monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))

	event.write_text(
		json.dumps(
			{
				"pull_request": {
					"url": "https://api.example.com/pr/1",
					"title": "feat: x",
					"body": "Plain body",
				}
			}
		)
	)
	attribution.clean_pull_request()
	assert sent == []

	body = "Plain body\n\n🤖 Generated with [Claude Code](https://claude.com/claude-code)"
	event.write_text(
		json.dumps(
			{"pull_request": {"url": "https://api.example.com/pr/1", "title": "feat: x", "body": body}}
		)
	)
	attribution.clean_pull_request()
	assert json.loads(sent[0].data) == {"title": "feat: x", "body": "Plain body"}
	assert sent[0].get_method() == "PATCH"
