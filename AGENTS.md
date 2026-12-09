# Agent guide

repokit is public and other repositories run its actions with their own tokens. Treat every change as a change to those repositories' CI.

- Keep data from real sites out of the repository: no real names, emails, phone numbers, tax PINs, document IDs, hostnames or amounts in code, tests, docs or commit messages. Use the invented forms in the README. Real-looking samples belong only in `tests/test_gitleaks_rules.py`, which the scan allowlists.
- Pin third-party actions that receive a secret to a commit, with the version in a comment.
- An action states the permissions its job needs in its description; it cannot set them itself.
- Change behaviour with a test. Run ruff and pytest before committing (see the README).
- Notes for every user-visible change go under `## [Unreleased]` in CHANGELOG.md. A release is a `bump: version X` commit that sets `__version__` in `repokit/__init__.py` and renames the heading; the tag follows on merge.
