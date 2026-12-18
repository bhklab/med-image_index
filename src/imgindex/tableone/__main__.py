"""Profile a collection, or build its table one, from the command line."""

from __future__ import annotations

import sys

from imgindex.tableone.cli import main

if __name__ == "__main__":
    sys.exit(main())
