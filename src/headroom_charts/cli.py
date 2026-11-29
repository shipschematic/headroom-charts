import argparse
import math

from headroom_charts import app, theme
from headroom_charts.app import configure, render_once, run


def positive_int(value: str) -> int:
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return number


def positive_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("must be a positive finite number")
    return number


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Live headroom token-savings dashboard")
    parser.add_argument(
        "--theme",
        choices=sorted(theme.PALETTES),
        default="dark",
        help="palette to use (default: dark)",
    )
    parser.add_argument(
        "--file",
        default=app.SAVINGS_FILE,
        help=f"events log to read (default: {app.SAVINGS_FILE})",
    )
    parser.add_argument(
        "--bars",
        type=positive_int,
        default=app.MAX_BARS,
        help=f"how many recent events the window plots (default: {app.MAX_BARS})",
    )
    parser.add_argument(
        "--height",
        type=positive_int,
        default=app.CHART_HEIGHT,
        help=f"height of the vertical bars in rows (default: {app.CHART_HEIGHT})",
    )
    parser.add_argument(
        "--interval",
        type=positive_float,
        default=app.INTERVAL,
        help=f"seconds between repaints (default: {app.INTERVAL})",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="draw one frame to stdout and exit, without taking over the terminal",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="draw bundled sample events instead of reading the events log",
    )
    args = parser.parse_args(argv)
    theme.set_theme(args.theme)
    if args.demo:
        app.use_demo_events()
    configure(path=args.file, bars=args.bars, height=args.height, interval=args.interval)
    if args.once:
        render_once()
    else:
        run()


if __name__ == "__main__":
    main()
