"""The GitHub Release is the only distribution channel."""

from __future__ import annotations

import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_release_workflow_attaches_assets_without_index_publishing() -> None:
    text = (ROOT / ".github/workflows/release.yml").read_text()
    lowered = text.lower()

    assert "uv publish" not in lowered
    assert "pypi" not in lowered
    assert "id-token" not in lowered
    assert "softprops/action-gh-release" in text
    assert "dist/*.whl" in text
    assert "dist/*.tar.gz" in text
    assert "files: dist/*" not in text
    assert "--once --demo" in text


def test_binaries_workflow_uses_supported_macos_runners() -> None:
    text = (ROOT / ".github/workflows/binaries.yml").read_text()

    assert "macos-14" not in text
    assert "macos-13" not in text
    assert "os: macos-15" in text
    assert "os: macos-15-intel" in text
