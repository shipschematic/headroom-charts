"""PyInstaller entry point.

Importing `main` from the console-script module keeps the binary on the same path as
`headroom-charts` and `python -m headroom_charts`. There is no second implementation to
drift: all three end at `headroom_charts.app.run`.
"""

from headroom_charts.cli import main

if __name__ == "__main__":
    main()
