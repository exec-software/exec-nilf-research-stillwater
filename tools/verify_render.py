# Copyright (C) MMVIII - MMXXVI Execute Software.  All rights reserved.
"""Check a built Stillwater executable or NIL artifact in an isolated directory."""

import argparse
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

if __package__:
    from .frame_io import HEIGHT, WIDTH, read_frame
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from frame_io import HEIGHT, WIDTH, read_frame

# Hash of the complete 512 x 288 TGA, including the orientation descriptor.
FRAMES = {
    (37, 0): "0d16f8e90345f49279bdafd8a728a6f555a0128f5bf9b3fd6342db87aeb8e88e",
    (38, 0): "86c36e7f54877c63874d9155cf42865f73180678d15f0278f2f4595973a294a9",
    (37, -42): "1935f8079ad4467d36ffa885323f2e448f3deec14c45d16f9db2736c63f746a8",
}


def verify(command, root):
    def run(*args, status=0):
        result = subprocess.run(
            [*command, *map(str, args)],
            cwd=root,
            capture_output=True,
            timeout=90,
            text=True,
            check=False,
        )
        if result.returncode != status:
            raise AssertionError(f"Expected exit {status} for {args}, got {result}")
        return result.stdout

    usage = run("--help")
    if (
        "OUTPUT.tga" not in usage
        or "[--live]" not in usage
        or run("-h") != usage
        or run("--live", "--help") != usage
        or "Stillwater" not in run("--version")
    ):
        raise AssertionError("Missing CLI information")
    for args in [
        ("bad",),
        (-1,),
        (10000,),
        (0, "bad"),
        (0, -129),
        (0, 129),
        (0, 0, "bad"),
        (0, 0, 0),
        (0, 0, 4),
        (0, 0, 1, "extra"),
    ]:
        if run("invalid.tga", *args, status=64) != usage:
            raise AssertionError(f"Invalid input did not print usage for {args}")
    if (root / "invalid.tga").exists():
        raise AssertionError("Invalid input wrote a frame")

    target = root / "artifacts" / "stillwater.tga"
    target.parent.mkdir()
    run()
    baseline = read_frame(target, 1)
    # Reusing the same path checks atomic replacement. Vary one control at a time.
    for (seed, camera), digest in FRAMES.items():
        if (seed, camera) != (37, 0):
            # Omit trailing arguments to check the camera and scale defaults.
            args = (seed, camera) if camera else (seed,)
            run(target, *args)
        if hashlib.sha256(read_frame(target, 1)).hexdigest() != digest:
            raise AssertionError(f"Frame changed for seed {seed}, camera {camera}")

    scaled = root / "wide view.tga"
    # Validate every copy of every pixel, including the final row and column.
    # Without a watcher, --live should render once with the same defaults.
    for scale in (2, 3):
        if run("--live", scaled, 37, 0, scale) != f"Saved {scaled}\n":
            raise AssertionError("The save message did not preserve the output path")
        actual = read_frame(scaled, scale)[18:]
        block = WIDTH * 3 * scale * scale
        for y in range(HEIGHT):
            start = 18 + y * WIDTH * 3
            row = baseline[start:start + WIDTH * 3]
            wide = b"".join(row[x:x + 3] * scale for x in range(0, len(row), 3))
            if actual[y * block:(y + 1) * block] != wide * scale:
                raise AssertionError(f"Row {y} at scale {scale} differs from the default scene")
    run("missing/destination.tga", status=1)
    print("Stillwater render, scaling, seed, camera, input and write checks passed.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--interpreter", type=Path, help="Required for a .nil artifact")
    mode.add_argument("--bundle", action="store_true",
                      help="Pass guest arguments through the bundled NIL interpreter")
    args = parser.parse_args()
    command = [args.artifact.resolve(strict=True)]
    if args.interpreter:
        command = [args.interpreter.resolve(strict=True), "--strict-bounds", *command, "--"]
    elif args.artifact.suffix == ".nil":
        parser.error("supply --interpreter for the .nil artifact")
    elif args.bundle:
        command.extend(["--strict-bounds", "--"])
    with tempfile.TemporaryDirectory(prefix="stillwater-") as directory:
        verify(command, Path(directory))


if __name__ == "__main__":
    main()
