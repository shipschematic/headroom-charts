import argparse

from headroom_charts import theme
from headroom_charts.app import run


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Live headroom token-savings dashboard")
    parser.add_argument(
        "--theme",
        choices=sorted(theme.PALETTES),
        default="dark",
        help="palette to use (default: dark)",
    )
    args = parser.parse_args(argv)
    theme.set_theme(args.theme)
    run()


if __name__ == "__main__":
    main()
