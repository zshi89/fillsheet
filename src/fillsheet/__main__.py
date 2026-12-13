"""Allow running fillsheet via `python -m fillsheet`."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
