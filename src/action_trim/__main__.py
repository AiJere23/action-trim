"""Allow running via `python3 -m action_trim`."""

from __future__ import annotations

import sys

from action_trim.cli import main

if __name__ == "__main__":
    sys.exit(main())
