import pytest
from conftest import commit, run_git

from repokit import release
from repokit.release import Batch

PYPROJECT = '[project]\nname = "shop"\n'
KEEP_A_CHANGELOG = (
	"# Changelog\n\n## [Unreleased]\n\n### Fixed\n\n- A fix\n\n## [0.0.2] - 2026-01-02\n\n- Old\n"
)


def test_release_is_due_on_a_new_patch_or_enough_code():
	assert Batch("v1.0.0", "1.0.0", 10, ["shop.patches.fix"], 1).is_release_due
	assert Batch("v1.0.0", "1.0.0", 200, [], 1).is_release_due
	assert not Batch("v1.0.0", "1.0.0", 199, [], 1).is_release_due


def test_new_patches_ignore_sections_and_comments():
	diff = "+++ b/shop/patches.txt\n+[post_model_sync]\n+# note\n+shop.patches.fix_totals\n"
	assert release.new_patches(diff) == ["shop.patches.fix_totals"]


@pytest.mark.parametrize("heading", ["## [0.0.3] - 2026-02-01", "## 0.0.3 — 2026-02-01", "## [0.0.3]"])
def test_version_heading_styles(heading):
	assert release.is_version_heading(heading, "0.0.3")
	assert not release.is_version_heading(heading, "0.0.30")


def test_notes_read_either_changelog_style():
	assert release.release_notes(KEEP_A_CHANGELOG, "0.0.2") == "- Old"
	assert release.release_notes("## 0.1.0 — 2026-03-01\n\n- New\n\n## 0.0.9 — x\n", "0.1.0") == "- New"


def test_bump_without_renamed_heading_is_flagged():
	issue = release.changelog_issue(KEEP_A_CHANGELOG, "0.0.3", bumped=True, code_lines=5)
	assert "rename the Unreleased heading" in issue
	assert release.changelog_issue(KEEP_A_CHANGELOG, "0.0.2", bumped=False, code_lines=5) == ""


def test_first_release_works_without_any_tag(repo):
	commit(repo, {"pyproject.toml": PYPROJECT, "shop/__init__.py": '__version__ = "0.1.0"\n'}, "feat: start")
	batch = release.collect([])
	assert (batch.tag, batch.version, batch.commits) == ("", "0.1.0", 1)
	assert batch.is_bumped
	assert "Since the first commit" in release.summary(batch)


def test_report_counts_code_since_the_tag_and_skips_tests_and_exclusions(repo):
	commit(repo, {"pyproject.toml": PYPROJECT, "shop/__init__.py": '__version__ = "0.1.0"\n'}, "feat: start")
	run_git(repo, "tag", "v0.1.0")
	commit(
		repo,
		{
			"shop/api.py": "a = 1\nb = 2\n",
			"shop/tests/test_api.py": "x = 1\n",
			"tests/test_more.py": "y = 1\n",
			"shop/data/rates.json": "{}\n",
			"shop/patches.txt": "shop.patches.fix\n",
			"CHANGELOG.md": "## Unreleased\n\n- x\n",
		},
		"feat: api",
	)
	batch = release.collect(["shop/data"])
	assert (batch.code_lines, batch.patches, batch.commits) == (3, ["shop.patches.fix"], 1)
	assert batch.is_release_due and not batch.is_bumped


def test_version_at_reads_any_commit(repo):
	first = commit(repo, {"pyproject.toml": PYPROJECT, "shop/__init__.py": '__version__ = "0.1.0"\n'}, "a")
	commit(repo, {"shop/__init__.py": '__version__ = "0.2.0"\n'}, "bump: version 0.2.0")
	assert release.version_at(first) == "0.1.0"
	assert release.version_at("HEAD") == "0.2.0"
	assert release.version_at("0000000000000000000000000000000000000000") == ""
