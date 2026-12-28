# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Check the mobile Hivemind animation and optionally export a three-seed loop."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nil_paths import ROOT, host_bin, sdk_root


def clip(folder, destination):
    from PIL import Image

    # Every second simulation tick gives 12 fps. Keep one palette across
    # scenes so stationary pixels do not flicker as the highlights change.
    frames = []
    for tick in range(2, 181, 2):
        with Image.open(folder / f"{tick}.png") as frame:
            frames.append(frame.convert("RGB"))
    samples = Image.new("RGB", (512, 288 * 3))
    for i, frame in enumerate(frames[::30]):
        samples.paste(frame, (0, 288 * i))
    palette = samples.quantize(colors=256)
    indexed = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in frames]
    # GIF delays are in hundredths of a second. Three frames take 250 ms.
    with destination.open("xb") as stream:
        indexed[0].save(stream, format="GIF", save_all=True, append_images=indexed[1:],
                        loop=0, duration=[80, 80, 90] * 30, disposal=1)
    print(f"Saved {destination}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--gif", type=Path, help="new GIF path (requires Pillow)")
    args = parser.parse_args()
    sdk = sdk_root()
    try:
        with tempfile.TemporaryDirectory(prefix="stillwater-motion-") as folder:
            work = Path(folder)
            program = work / "motion-check"
            subprocess.run([
                host_bin(sdk) / "nilcompiler", "--quiet", "--native", "-I", sdk / "nilstd",
                "-I", ROOT / "code/terrain", "-I", ROOT / "mobile/src",
                ROOT / "tools/motion_check.ny", "-o", program,
            ], check=True, cwd=work, timeout=120)
            subprocess.run([program, *(["--frames"] if args.gif else [])],
                           check=True, cwd=work, timeout=120)
            if args.gif:
                clip(work, args.gif)
    except (ImportError, OSError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"verify_motion: {exc}\n")


if __name__ == "__main__":
    main()
