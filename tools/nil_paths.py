# Copyright (C) MMVIII - MMXXVI Execute Software.  All rights reserved.
"""Locate Stillwater's host toolchain and the independently versioned mobile kit."""

import os
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
HOST_TOOLS = ("nilbuild", "nilcompiler", "nilassembler", "nilinterpreter", "niltest")


def _sibling(variable, *names):
    if folder := os.environ.get(variable):
        return Path(folder).expanduser().resolve()
    for name in names:
        candidate = ROOT.parent / name
        if candidate.is_dir():
            return candidate.resolve()
    return ROOT.parent / names[0]


def _require_package(folder):
    missing = [name for name in HOST_TOOLS
               if not (folder / name).is_file() or not os.access(folder / name, os.X_OK)]
    missing.extend(name for name in ("nilstd/prelude.ny", "hive.zip")
                   if not (folder / name).is_file())
    if missing:
        raise SystemExit(
            f"Incomplete NIL package at {folder} (missing {', '.join(missing)}). "
            "From Stillwater, run .execute/djinn.an package --project <framework-checkout> "
            "or set NIL_SDK to a complete SDK."
        )
    return folder.resolve()


def sdk_root(path=None):
    """Prefer one version-matched Djinn package over previous in-tree builds."""
    root = (Path(path).expanduser().resolve() if path is not None
            else _sibling("NIL_SDK", "exec-nilf", "exec-nil-framework", "stillwater-nil"))
    if (root / "hive.zip").is_file() or (root / "nilstd/prelude.ny").is_file():
        return _require_package(root)
    output = root / ".execute/djinn-void"
    packages = output / "packages"
    if packages.is_dir() and (root / "VERSION").is_file():
        with (root / "VERSION").open("rb") as stream:
            release = stream.read(257)
        if len(release) > 256 or not re.fullmatch(rb"[0-9]+[.][0-9]+[.][0-9]+", release.strip()):
            raise SystemExit(f"Invalid framework version in {root / 'VERSION'}")
        version = release.strip().decode("ascii")
        for prefix in ("nilf-v", "nil-framework-v"):
            package = packages / (prefix + version)
            if package.exists() or package.is_symlink():
                return _require_package(package)
    for installed in (output / "sdk", root / "sdk"):
        if (installed / "hive.zip").is_file():
            return _require_package(installed)
    if (root / "nilf.units.json").is_file() and (root / "djinn.nilf.nildata").is_file():
        raise SystemExit(
            f"No staged NIL host package in {root}. Initialize its pinned submodules, then "
            "run .execute/djinn.an package --project <framework-checkout> from Stillwater."
        )
    return root


def host_bin(sdk):
    return sdk if (sdk / "hive.zip").is_file() else sdk / "build/bin"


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


if __name__ == "__main__":
    print(_require_package(sdk_root()))
