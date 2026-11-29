"""Ticket #3: README shows the committed dashboard screenshot with its capture setup."""

from __future__ import annotations

import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_readme_shows_the_committed_screenshot_near_the_top() -> None:
    readme = (ROOT / "README.md").read_text()
    image = ROOT / "docs" / "assets" / "screenshot.png"

    assert image.is_file()
    assert image.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    lines = readme.splitlines()
    image_lines = [i for i, line in enumerate(lines) if "docs/assets/screenshot.png" in line]
    assert image_lines
    assert image_lines[0] < 8


def test_readme_names_terminal_and_font_for_box_alignment() -> None:
    readme = (ROOT / "README.md").read_text()

    assert "GNOME Terminal" in readme
    assert "DejaVu Sans Mono" in readme
