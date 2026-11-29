# Releasing on GitHub

There is no PyPI publication. The GitHub Release is the install source: it carries the
sdist, the wheel, and four standalone binaries. A `v*` tag is the version truth, and
its name must equal `pyproject.toml`'s `version` without the `v`.

## Each release

1. Land and verify the change on `main`. CI runs ruff, mypy, pytest, build and
   `uvx twine check dist/*`.
2. Set `version` in `pyproject.toml` to the version being claimed and commit it.
   The release workflow rejects a tag whose `v` prefix does not match it.
3. Before tagging, build locally with `uv build` and check the built wheel:
   run `uvx --from dist/<version>.whl headroom-charts --once --demo` and compare
   its frame with `python headroom-charts.py` from the repo root at the same
   terminal size. Also run it without `--demo` against a real
   `~/.headroom/savings_events.jsonl`. A bad wheel cannot be fixed by re-uploading
   the same version, so check it first.
4. Tag the reviewed commit and push: `git tag v1.0.0 && git push origin v1.0.0`.
5. `release.yml` checks the tag against `pyproject.toml`, builds, runs twine
   check, smoke-tests the wheel with `--once --demo` in a clean environment, and
   attaches the sdist and wheel to the GitHub Release. `binaries.yml` then builds
   the four PyInstaller assets and uploads them to that same Release.
6. Verify the published Release, without cloning the repo:
   `uvx --from https://github.com/shipschematic/headroom-charts/releases/download/v1.0.0/headroom_charts-1.0.0-py3-none-any.whl headroom-charts --once --demo`
   must print a frame. Run it against a real `~/.headroom/savings_events.jsonl`
   too, and compare with `python headroom-charts.py` from a checkout at the same
   terminal size.

No index credentials, OIDC token, or GitHub environment are needed. Release assets
are the only distribution channel.

## Reconciling the placeholder `v1.0.0`

The existing `v1.0.0` Release has no assets and no PyPI upload. Before attaching
artifacts, move the tag to the reviewed commit:

```bash
git tag -f v1.0.0
git push --force origin v1.0.0
gh release edit v1.0.0 --target <commit>
```

Never move a tag after assets have been attached. A new version needs a new tag.
