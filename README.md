# repokit

Shared checks, hooks and release tooling for my repositories. Each repository pins repokit to a commit and keeps only short workflow files of its own, so a fix lands here once and each repository takes it with a one-line pin change.

## What it provides

| Piece | Where it runs | What it does |
|---|---|---|
| `actions/secrets` | CI | gitleaks with repokit's rules: the default secret rules plus IBANs, Kenyan tax PINs and Kenyan mobile numbers. A PR scans only its own commits; other events scan the full history, optionally against a baseline. |
| `actions/identifiers` | CI | Fails when a PR's changes, commit messages, title or body hold identifiers of a real site. Fails when the pattern secret is missing. |
| `actions/attribution` | CI | Strips coding-tool attribution from the PR title and body, and fails when a commit message holds it. |
| `actions/review` | CI | Claude Code reviews the PR, reading the earlier comments first so findings are not repeated. |
| `actions/notify` | CI | Comments the CI result for the PR's latest commit, once, and assigns the author. Driven by `workflow_run`, so no job sits waiting. |
| `actions/release-status` | CI | Reports what is unreleased since the last tag and whether a release is due today (see [Release cadence](#release-cadence)). |
| `actions/tag-release` | CI | Tags the commit when a push changes the app's `__version__`. |
| `secrets`, `identifiers`, `identifiers-message`, `attribution-message` | pre-commit | The same checks on your machine before a commit exists. |

The app is the `[project] name` in `pyproject.toml`; its version is `__version__` in `<app>/__init__.py`, its patches are `<app>/patches.txt`, and release notes come from `CHANGELOG.md` (either `## [Unreleased]` / `## [1.2.0] - date` or `## Unreleased` / `## 1.2.0 — date` headings).

## Adopting it

1. Copy the files in [examples/](examples/) into `.github/workflows/`, replace `<sha>` with the repokit commit to pin and `<login>` with your GitHub login, and list every PR workflow in `notify.yml`.
2. Add the repository secrets the workflows pass in: `CLAUDE_CODE_OAUTH_TOKEN` for the review and `IDENTIFIER_PATTERNS` for the identifier check. Secrets do not cross repository owners, so each repository holds its own.
3. Add the hooks to `.pre-commit-config.yaml`, then run `pre-commit install --install-hooks -t pre-commit -t commit-msg`:

   ```yaml
   - repo: https://github.com/pnwilly/repokit
     rev: <sha>
     hooks:
       - id: secrets
       - id: identifiers
         args: [--set, <name>]
       - id: identifiers-message
         args: [--set, <name>]
       - id: attribution-message
   ```

   The secrets hook needs [gitleaks](https://github.com/gitleaks/gitleaks#installing) on your PATH.

## Release cadence

Repositories release in daily batches:

- Each PR adds its notes under the Unreleased heading of `CHANGELOG.md`.
- At most one release a day: the last PR to merge that day ends with `bump: version X`, which sets `__version__` and renames the Unreleased heading. The tag and the GitHub Release follow on merge.
- A second release the same day is only for a fix to a production blocker, such as records nobody can approve or save.
- Code lines and new patches are reported for information. A new patch takes effect only once its release is deployed, so ship it in that day's release when the feature needs it live.

`actions/release-status` applies this: it reports a release as due when there are commits since the last tag and no version was tagged today (UTC), and warns when a PR bumps again on a day that already has a release.

## Private data

Identifier patterns are never committed. One case-insensitive regex per line, read from the `IDENTIFIER_PATTERNS` secret in CI and from `~/.config/identifiers/<name>` on your machine; repositories that serve the same site share one `<name>`. Only locations are printed, never the patterns or the matched text.

Tests and docs use invented data: `example.com` addresses, `A000000000X` tax PINs, `0700 000 xxx` phone numbers and the published example IBANs. Those pass the secrets rules; anything shaped like real data does not.

A repository with its own `.gitleaks.toml` uses it instead of repokit's rules; to keep them, copy repokit's rules into it.

## Updating a pin

Pin to a commit, never a branch or a moving tag: a change here then cannot alter what runs in another repository with that repository's token. To take a new version, change `<sha>` in that repository's workflows and pre-commit config in one PR, which its own review then checks.

## Developing

```bash
uv run --no-project --with pytest --with ruff sh -c 'ruff check . && ruff format --check . && python -m pytest -q'
```

The gitleaks rule tests skip when gitleaks is not installed; CI installs it. repokit runs its own actions on itself from `./actions`.
