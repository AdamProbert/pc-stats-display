"""Unmodified copies of three upstream files (GPL-3.0), see README.md here.

They import each other by bare module name, so this folder goes on sys.path.
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import mel007_host as host  # noqa: E402
import mel007_screen as screen  # noqa: E402
import mel007_sim as sim  # noqa: E402

__all__ = ["host", "screen", "sim"]
