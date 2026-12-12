"""Resource path resolution for dev, editable install, serverless, and PyInstaller builds."""

from __future__ import annotations

import sys
from pathlib import Path


def get_project_root() -> Path:
    """Return the root directory containing ``config/`` and ``src/`` (or ``_MEIPASS``)."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass is not None:
        return Path(meipass)
    # src/pike_cpq/paths.py -> parents[2] is repository root
    return Path(__file__).resolve().parents[2]


def get_config_dir() -> Path:
    """Return the directory containing ``rules.json`` and ``costing_data.json``."""
    return get_project_root() / "config"


def get_static_dir() -> Path:
    """Return the directory containing static frontend assets."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass is not None:
        return Path(meipass) / "pike_cpq" / "static"
    return Path(__file__).resolve().parent / "static"
