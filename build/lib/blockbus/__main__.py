"""Enable `python -m blockbus ...`.

This is a thin wrapper around the Typer CLI defined in `blockbus.cli`.
"""

from .cli import app


def main() -> None:
    app()


if __name__ == "__main__":
    main()
