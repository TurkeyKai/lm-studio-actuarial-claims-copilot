"""Allow running as `python3 -m claims_copilot`."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
