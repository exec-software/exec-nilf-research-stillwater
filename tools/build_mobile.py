# Copyright (C) MMVIII - MMXXVI Execute Software.  All rights reserved.
"""Check Stillwater's graphs and build an APK or desktop app with nilmobile."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
RESEARCH_TOOLS = ("nilbuild", "nilcompiler", "nilassembler")


def build(args):
    kit = args.kit.expanduser().resolve()
    sdk = args.sdk.expanduser().resolve()
    tools = sdk / "build/bin" if (sdk / "build/bin").is_dir() else sdk
    mobile = kit / "sdk"
    if not (kit / "nilmobile").is_file():
        raise FileNotFoundError(f"Missing {kit / 'nilmobile'}. Set NIL_MOBILE or --kit.")
    if not (mobile / "nilstd").is_dir():
        raise FileNotFoundError(f"Run scripts/update-sdk.sh in {kit} to prepare its SDK.")
    for name in RESEARCH_TOOLS:
        if not (tools / name).is_file():
            raise FileNotFoundError(f"Missing {tools / name}. Set NIL_SDK or --sdk to a Hivemind build.")

    subprocess.run(
        [sys.executable, "-B", ROOT / "tools/sculpt.py", "--check"],
        cwd=ROOT, env=dict(os.environ, NIL_SDK=str(sdk)), check=True,
    )
    command = [kit / "nilmobile", "build", ROOT / "mobile", "--target", args.target]
    for abi in args.abi:
        command.extend(["--abi", abi])
    if args.release:
        command.append("--release")

    # Keep the kit's target runtimes, standard library, headers and notices.
    # Only the three tools that read Hivemind projects come from the research SDK.
    with tempfile.TemporaryDirectory(prefix="stillwater-sdk-") as folder:
        overlay = Path(folder)
        for item in mobile.iterdir():
            if item.name not in RESEARCH_TOOLS:
                (overlay / item.name).symlink_to(item, target_is_directory=item.is_dir())
        for name in RESEARCH_TOOLS:
            (overlay / name).symlink_to(tools / name)
        subprocess.run(command, cwd=ROOT, env=dict(os.environ, NIL_SDK=folder), check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--kit", type=Path, help="mobile kit checkout (NIL_MOBILE)",
                        default=os.environ.get("NIL_MOBILE") or ROOT.parent / "exec-nil-framework-mobile")
    parser.add_argument("--sdk", type=Path, help="Hivemind checkout or installed SDK (NIL_SDK)",
                        default=os.environ.get("NIL_SDK") or ROOT.parent / "exec-nil-framework")
    parser.add_argument("--target", choices=("android", "desktop"), default="android")
    parser.add_argument("--abi", choices=("arm64-v8a", "x86_64"), action="append", default=[],
                        help="Android ABI, repeatable (default builds both)")
    parser.add_argument("--release", action="store_true", help="build an unsigned release APK")
    args = parser.parse_args()
    if args.target == "desktop" and (args.abi or args.release):
        parser.error("--abi and --release apply only to Android")
    try:
        build(args)
    except subprocess.CalledProcessError as error:
        return error.returncode
    except OSError as error:
        parser.exit(1, f"build_mobile: {error}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
