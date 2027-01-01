# Copyright (C) MMVIII - MMXXVI Execute Software.  All rights reserved.
"""Compare a trusted earlier terrain entry and today's checks in one live VM."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from frame_io import read_frame
from nil_paths import ROOT, hive_path, sdk_root
from verify_render import FRAMES

SDK = sdk_root()
sys.path.insert(0, str(hive_path(SDK)))
from hive import LiveBuffer
from hive.profile import by_function, call_targets


def verify(baseline):
    terrain = ROOT / "code" / "terrain"
    files = {name: (terrain / name).read_bytes() for name in (
        "contours.hvb", "fold.hvb", "trail.hvb", "waves.ny", "erosion.matrix", "relief.ny",
    )}
    files["main.hvb"] = baseline.read_bytes()
    candidate = (terrain / "main.hvb").read_bytes()
    digest = FRAMES[37, 0]
    receipts = []

    with TemporaryDirectory(prefix="Stillwater conditions ") as tmp:
        image = Path(tmp) / "view.tga"
        with LiveBuffer("main.hvb", files, sdk=SDK, profile="counts", production=True,
                        args=["--live", str(image), "37", "0", "1"], stdout=subprocess.DEVNULL) as live:
            vm = live.vm

            def checked(event, generation, run):
                profile = vm.profile
                if (event["event"] != "waiting" or event["pid"] != vm.pid
                        or (event["generation"], event["run"]) != (generation, run)
                        or any(event[k] != profile[k] for k in ("pid", "generation", "run"))
                        or profile["totals"]["errors"] or profile["timing"]):
                    raise AssertionError(f"Unexpected event or profile at {generation}/{run}")
                if sha256(read_frame(image, 1)).hexdigest() != digest:
                    raise AssertionError(f"Frame changed at {generation}/{run}")
                image.unlink()  # Require a fresh render even when the pixels stay the same.
                receipts.append({"generation": generation, "run": run})
                return profile

            checked(live.wait(timeout=240), 1, 1)
            # Compare warm frames. First launch also initializes the live loop.
            old = checked(vm.rerun(timeout=240), 1, 2)
            new = checked(live.push("main.hvb", candidate, timeout=240), 2, 1)
            restored = checked(live.restore(1, timeout=240), 3, 1)

    diff = by_function(new, before=old)
    targets = call_targets(new, before=old)
    expected = {("main.hvb", name) for name in ("terrain", "reflection", "elevation")}
    changed = {(row["file"], row["function"]) for row in diff["functions"]}
    if (changed != expected or diff["truncated"] or diff["unattributed"]["delta"]
            or any(row["delta"] >= 0 for row in diff["functions"])):
        raise AssertionError(f"Expected savings in just the three drawing functions, got {diff}")
    if targets["total"] or not targets["unchanged"]:
        raise AssertionError(f"Named calls changed or were missing, got {targets}")
    if (old["totals"] != restored["totals"] or by_function(restored, before=old)["total"]
            or call_targets(restored, before=old)["total"]):
        raise AssertionError("Restoring the baseline did not restore the warm profile")
    return dict(frame_sha256=digest, processes=1, frames=receipts,
                instructions=diff, targets=targets, restored=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="trusted main.hvb from before the condition change")
    print(json.dumps(verify(parser.parse_args().baseline), indent=2))
