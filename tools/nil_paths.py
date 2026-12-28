# Copyright (C) MMVIII - MMXXVI Execute Software.  All rights reserved.
"""Locate Stillwater's host toolchain and the independently versioned mobile kit."""

import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _sibling(variable, *names):
    if folder := os.environ.get(variable):
        return Path(folder).expanduser().resolve()
    for name in names:
        candidate = ROOT.parent / name
        if candidate.is_dir():
            return candidate.resolve()
    return ROOT.parent / names[0]


def sdk_root():
    return _sibling("NIL_SDK", "exec-nilf", "exec-nil-framework", "stillwater-nil")


def mobile_root():
    return _sibling("NIL_MOBILE", "exec-nilf-mobile", "exec-nil-framework-mobile")


def hive_path(sdk):
    """Keep the Python frontend and host tools in the same SDK."""
    archive = sdk / "hive.zip"
    if archive.is_file():
        return archive
    if (sdk / "hive/__init__.py").is_file():
        return sdk
    if (sdk / "nilf.units.json").is_file():
        raise SystemExit(
            f"Hivemind is missing from {sdk}. Run git submodule update --init --recursive "
            "in that framework checkout, then build the tools from its root."
        )
    raise SystemExit(f"Set NIL_SDK to a framework checkout or SDK with hive.zip. Tried {sdk}")
