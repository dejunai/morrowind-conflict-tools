"""Single source of truth for the package version. Credit: dej (dejunai)."""

__version__ = "0.97-beta"

# the test suite (python -X utf8 -m pytest tests -q) on the code this version was cut from; update with each bump
TESTED = "2026-12-04: Python 3.15 2584 passed, 43 skipped; Python 3.9 2621 passed, 6 skipped"


def version_label(tool=None):
    """'Morrowind Conflict Tools 0.97-beta', optionally with the tool name in parentheses."""
    base = f"Morrowind Conflict Tools {__version__}"
    return f"{base} ({tool})" if tool else base
