"""Ticket #7: binary artifacts must stay a second, release-only output.

The workflow file is the public contract here. These tests guard the four acceptance
criteria without needing a runner: the four targets, a workflow separate from the
Python release, GitHub Release as the only destination, and a reported artifact size.
What they cannot prove is that PyInstaller actually freezes `rich` on each OS.
"""

from __future__ import annotations

import importlib.util
import pathlib

import pytest

from headroom_charts import cli

ROOT = pathlib.Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "binaries.yml"


def test_binary_workflow_contract() -> None:
    text = WORKFLOW.read_text()

    # Separate workflow: runs after Release completes, never called by its job.
    # A release made with GITHUB_TOKEN emits no `release: published` event, so
    # `workflow_run` is the only automatic trigger that fires for tagged releases.
    assert "workflow_run:" in text
    assert 'workflows: ["Release"]' in text
    assert "types: [completed]" in text
    assert "head_sha" in text
    assert "workflow_dispatch:" in text
    assert "workflow_call" not in text
    assert "needs:" not in text

    # One build per requested OS/arch; Windows freezes to a `.exe`.
    for target in ("linux-x86_64", "macos-arm64", "macos-x86_64", "windows"):
        assert target in text
    assert "pyinstaller" in text.lower()
    assert "dist-bin/headroom-charts.exe" in text
    assert "${{ matrix.source }}" in text

    # Attached to the GitHub Release, never to PyPI.
    assert "gh release upload" in text
    lowered = text.lower()
    assert "pypi" not in lowered
    assert "twine" not in lowered
    assert "uv publish" not in lowered

    # Size reported, since ~30MB for a one-dependency TUI is the trade being weighed.
    assert "freeze/report_size.py" in text
    assert "GITHUB_STEP_SUMMARY" in text


def test_freeze_entrypoint_calls_the_console_main(monkeypatch) -> None:
    """The frozen binary must reach the same `main` the console script uses."""
    calls: list[bool] = []
    monkeypatch.setattr(cli, "main", lambda: calls.append(True))

    module = load_by_path("freeze_entrypoint", ROOT / "freeze" / "entrypoint.py")
    module.main()
    assert calls == [True]


def load_by_path(name: str, path: pathlib.Path):
    """Load a `freeze/` script by path; the directory is not an importable package."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def report_size():
    """Load the size helper by path."""
    return load_by_path("report_size", ROOT / "freeze" / "report_size.py")


def test_format_size_uses_binary_units(report_size) -> None:
    assert report_size.format_size(0) == "0.0 MiB"
    assert report_size.format_size(1024 * 1024) == "1.0 MiB"
    assert report_size.format_size(int(28.4 * 1024 * 1024)) == "28.4 MiB"


def test_report_size_stages_artifact_and_prints_summary(
    report_size, tmp_path, monkeypatch, capsys
) -> None:
    """The helper must stage the renamed file and state its size in the job summary."""
    monkeypatch.chdir(tmp_path)
    source = tmp_path / "headroom-charts"
    source.write_bytes(b"x" * (1024 * 1024))

    assert report_size.main([str(source), "headroom-charts-linux-x86_64", "linux-x86_64"]) == 0

    staged = tmp_path / "release" / "headroom-charts-linux-x86_64"
    assert staged.stat().st_size == 1024 * 1024
    out = capsys.readouterr().out
    assert "linux-x86_64" in out
    assert "headroom-charts-linux-x86_64" in out
    assert "1.0 MiB" in out
