"""Theme selection at the CLI and rendered contrast at the console seam."""

from __future__ import annotations

import re

import pytest
from rich.console import Console

from headroom_charts import app, cli, theme

FIXTURE = "tests/data/events.jsonl"
WHITE = "#FFFFFF"
MIN_TEXT_CONTRAST = 4.5
SGR = re.compile(r"\x1b\[([0-9;]+)m")


@pytest.fixture(autouse=True)
def restore_default_theme():
    theme.set_theme("dark")
    yield
    theme.set_theme("dark")


def render_frame() -> str:
    original = app.SAVINGS_FILE
    app.SAVINGS_FILE = FIXTURE
    console = Console(force_terminal=True, color_system="truecolor", width=100, height=30)
    try:
        with console.capture() as capture:
            console.print(app.generate_dashboard())
    finally:
        app.SAVINGS_FILE = original
    return capture.get()


def luminance(hex_color: str) -> float:
    channels = [int(hex_color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(hex_color: str, other: str) -> float:
    a, b = luminance(hex_color), luminance(other)
    high, low = max(a, b), min(a, b)
    return (high + 0.05) / (low + 0.05)


def color_runs(frame: str) -> list[tuple[str, str]]:
    """(foreground, background) pairs for each non-blank run of styled text."""
    foreground = background = WHITE
    runs: list[tuple[str, str]] = []
    position = 0
    for match in SGR.finditer(frame):
        text = frame[position : match.start()]
        if text.strip():
            runs.append((foreground, background))
        position = match.end()
        tokens = match.group(1).split(";")
        index = 0
        while index < len(tokens):
            code = tokens[index]
            if code == "0":
                foreground = background = WHITE
                index += 1
            elif code == "38":
                foreground = "#{:02X}{:02X}{:02X}".format(
                    *(int(part) for part in tokens[index + 2 : index + 5])
                )
                index += 5
            elif code == "48":
                background = "#{:02X}{:02X}{:02X}".format(
                    *(int(part) for part in tokens[index + 2 : index + 5])
                )
                index += 5
            elif code == "39":
                foreground = WHITE
                index += 1
            elif code == "49":
                background = WHITE
                index += 1
            else:
                index += 1
    return runs


def test_cli_accepts_light_theme(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr(cli, "run", lambda: calls.append("run"))

    cli.main(["--theme", "light"])

    assert calls == ["run"]
    assert theme.PALETTES["light"]["HARVEST"] == app.HARVEST
    assert app.TEXT_FG == "#432818"


def test_cli_defaults_to_the_original_palette(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "run", lambda: None)

    cli.main([])

    assert app.HARVEST == "#BB9457"


def test_cli_rejects_unknown_theme(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as error:
        cli.main(["--theme", "solarized"])

    assert error.value.code == 2
    assert "--theme" in capsys.readouterr().err


def test_light_frame_text_is_readable_on_white() -> None:
    theme.set_theme("light")

    runs = color_runs(render_frame())

    assert runs
    unreadable = sorted(pair for pair in runs if contrast(*pair) < MIN_TEXT_CONTRAST)
    assert unreadable == []


def test_light_frame_differs_from_the_default() -> None:
    default_frame = render_frame()
    theme.set_theme("light")

    assert render_frame() != default_frame
