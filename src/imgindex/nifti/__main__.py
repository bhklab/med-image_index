"""Build a NIfTI collection index from the command line."""

from __future__ import annotations

import sys

from imgindex.nifti.cli import main

if __name__ == "__main__":
    sys.exit(main())
