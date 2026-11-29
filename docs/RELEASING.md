# Releasing to PyPI

Publishing stays manual. PyPI releases are immutable, so a botched `0.1.0` can only
be skipped, not replaced. A human approves the first upload.

## One-time setup

1. On PyPI, add a trusted publisher for the repository that hosts this code:
   owner `shipschematic`, repository `headroom-charts`, workflow `release.yml`,
   environment `pypi`.
2. In GitHub, create environment `pypi` and add required reviewers. That is the
   human approval gate before OIDC can mint a publish token. Without reviewers,
   a tag push publishes with no human approval.
3. Store no PyPI token in repository secrets. The workflow uses OIDC only.

## Each release

1. Land and verify the change on `main`. CI runs ruff, mypy, pytest, build and
   `uvx twine check dist/*`.
2. Set `version` in `pyproject.toml` to the version being claimed and commit it.
   The release workflow rejects a tag whose `v` prefix does not match it.
3. Before tagging, build locally with `uv build` and check the built wheel:
   run `uvx --from dist/<version>.whl headroom-charts` against a real
   `~/.headroom/savings_events.jsonl`, and compare its screen with
   `python headroom-charts.py` from the repo root at the same terminal size.
   Do this before publish; a failed check cannot be fixed by re-uploading.
4. Confirm `headroom-charts` is still unclaimed on PyPI, then claim it with the
   `0.1.0` sdist in that same publish action.
5. Tag the reviewed commit and push: `git tag v0.1.0 && git push origin v0.1.0`.
6. `release.yml` checks the tag against `pyproject.toml`, builds, runs twine
   check, smoke-tests the wheel in a clean environment, runs `uv publish
   --trusted-publishing always`, and attaches the sdist and wheel to the GitHub
   Release.
7. Approve the `pypi` environment when GitHub asks.
8. Verify from a machine that never cloned the repo: `uvx headroom-charts`
   against a real `~/.headroom/savings_events.jsonl`. Its screen must match
   `python headroom-charts.py` from the repo root at the same terminal size.
