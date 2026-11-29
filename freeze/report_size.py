"""Stage a frozen binary under its release name and report its size.

Called once per matrix job. It prints one Markdown bullet that the workflow appends to
the job summary, so the size of every artifact stays visible without downloading it.
"""

from __future__ import annotations

import argparse
import pathlib
import shutil

MIB = 1024 * 1024
RELEASE_DIR = pathlib.Path("release")


def format_size(num_bytes: int) -> str:
    """Report binary megabytes: the unit people mean by a '30MB bundle'."""
    return f"{num_bytes / MIB:.1f} MiB"


def stage_artifact(source: pathlib.Path, asset: str) -> pathlib.Path:
    """Move the PyInstaller output to `release/<asset>` and return its new path."""
    RELEASE_DIR.mkdir(parents=True, exist_ok=True)
    destination = RELEASE_DIR / asset
    shutil.move(str(source), str(destination))
    return destination


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=pathlib.Path, help="PyInstaller output file")
    parser.add_argument("asset", help="Release asset filename, including .exe on Windows")
    parser.add_argument("target", help="Matrix target, e.g. macos-arm64")
    args = parser.parse_args(argv)

    destination = stage_artifact(args.source, args.asset)
    size = format_size(destination.stat().st_size)
    print(f"- **{args.target}** — `{args.asset}`: **{size}**")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
