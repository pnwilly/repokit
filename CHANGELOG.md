# Changelog

All notable changes to this project are documented in this file. The format is based on Keep a Changelog.

## [0.2.0] - 2026-12-11

### Changed

- Releases go out at most once a day. `release-status` reports a release as due when there are commits since the last tag and none was tagged today (UTC), says so when one already was, and warns when a PR bumps a second time in a day; code lines and new patches no longer make a release due on their own. The README describes the cadence

## [0.1.0] - 2026-12-09

### Added

- Actions for secrets and personal data (gitleaks with IBAN, Kenyan tax PIN and Kenyan mobile rules), real-site identifiers, tool attribution, PR review, CI result notification, release status and release tagging, with matching pre-commit hooks and example workflows
- A pull request's secrets scan covers only its own commits, so data already in a repository's history does not fail every PR
- The identifier check fails in CI when its pattern secret is missing, instead of passing as clean
- CI notification runs when each workflow finishes instead of polling for up to 20 minutes, and gives checks from outside GitHub Actions, such as CodeQL, a bounded wait
- The PR review reads earlier comments first and lists findings that are still open once, instead of repeating them on every push
- Release status works before a repository's first tag and reads either changelog heading style
