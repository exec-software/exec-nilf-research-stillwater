# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Check native replay and publication without a live VM or compiled application."""

from base64 import b64encode
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_hivepick
from frame_io import WIDTH, HEIGHT
from motion_tracks import RECORD
from nil_paths import ROOT, sdk_root


class Hivepick(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.sdk = Path(os.environ["NIL_SDK"]).resolve() if os.environ.get("NIL_SDK") else sdk_root()
            cls.tool = check_hivepick.native_tool(cls.sdk)
        except (SystemExit, ValueError) as error:
            raise unittest.SkipTest(str(error)) from error
        sys.path.insert(0, str(cls.sdk / "hive.zip"))
        cls.addClassCleanup(sys.path.pop, 0)

    def setUp(self):
        tmp = TemporaryDirectory(prefix="native picks ")
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.capture = self.folder / "tick.hva"
        self.output = self.folder / "new graphs"
        self.pin = self.fixture()

    def fixture(self):
        """Mimic the watched strokes, including the later command covering row 181."""
        from hive.archive import DataArchive, pack_chunks
        from hive.data import DataGraph
        from hive.provenance import Provenance
        from hive.views import AssetView, pack_video

        book = Provenance()
        background = bytes(WIDTH * HEIGHT * 3)
        frame = dict(probe_count=1, columns=dict(cursor=b64encode(sha256(b"0").digest()).decode()),
                     state={}, instructions=1, exit_code=0, stdout=sha256(b"").hexdigest())
        with ExitStack() as stack:
            def add(name, data, video=False):
                path = self.folder / name
                if video:
                    graph = DataGraph.bgr24(WIDTH, HEIGHT, data)
                    receipt = pack_video([graph], path, count=1, fps=24)
                else:
                    receipt = pack_chunks([data], path, size=len(data))
                archive = stack.enter_context(DataArchive.open(path, expected=receipt["root_sha256"]))
                book.asset(name, AssetView(archive))

            add("background", background)
            for name, y in (("before", 170), ("edited", 171)):
                stream = dict(schema="nil.visits.v1", target=dict(file="test.ny", line=1),
                              generation=y, frames=[frame])
                book.visits(name, stream, source=b"// fixture")
                records = [(0, 0, 1, 0)] * 277
                records[166] = (378, y, 1, 0xbd9890)
                records[172] = (376, 181, 5, 0x123456)
                commands = b"".join(RECORD.pack(*row) for row in records)
                add(name + "-commands", commands)
                book.record(name + "-commands", 0, len(commands), visits=name, frame=1, hit=1,
                            values=dict(cursor=0))
                image = bytearray(background)
                for x, line, width, color in records:
                    start = 3 * (line * WIDTH + x)
                    image[start:start + 3 * width] = color.to_bytes(3, "little") * width
                add(name + "-frame", bytes(image), video=True)
            return book.save(self.capture)["root_sha256"]

    def run_check(self, pin):
        return subprocess.run([sys.executable, "-IBS", ROOT / "tools/check_hivepick.py", self.capture,
                               "--expect-root", pin, "--sdk", self.sdk, "-o", self.output],
                              cwd=self.folder, capture_output=True, timeout=60)

    def test_movable_graphs_and_hidden_owner(self):
        run = self.run_check(self.pin)
        self.assertEqual(run.returncode, 0, run.stderr)
        moved = self.output.rename(self.folder / "relocated")
        report = json.loads((moved / "manifest.json").read_bytes())
        self.assertEqual(report, json.loads(run.stdout))
        self.assertEqual(report["capture_root_sha256"], self.pin)
        self.assertEqual(len(list(moved.iterdir())), 7)
        for name, row in (("before", 170), ("edited", 171), ("manual", 181)):
            state = report["revisions"][name]
            for kind in ("commands", "frame"):
                graph = state[kind]
                self.assertEqual(graph["file"], f"{name}-{kind}.hvd")
                self.assertEqual(sha256((moved / graph["file"]).read_bytes()).hexdigest(), graph["sha256"])
            self.assertEqual(state["selected"]["hex"], RECORD.pack(378, row, 1, 0xbd9890).hex())
        manual = report["revisions"]["manual"]
        self.assertEqual([p["record"] for p in manual["pixels"]], [None, None, 172])
        commands = manual["commands"]
        run = subprocess.run([self.tool, "owner", commands["file"], commands["sha256"],
                              "512", "288", "378", "181"], cwd=moved, capture_output=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout)["value"], 0x123456)

    def test_wrong_capture_pin_leaves_no_export(self):
        self.assertNotEqual(self.run_check("0" * 64).returncode, 0)
        self.assertFalse(self.output.exists())

    def test_existing_directory_is_untouched(self):
        self.output.mkdir()
        keep = self.output / "manifest.json"
        keep.write_bytes(b"keep")
        self.assertNotEqual(self.run_check(self.pin).returncode, 0)
        self.assertEqual(list(self.output.iterdir()), [keep])
        self.assertEqual(keep.read_bytes(), b"keep")

    def test_native_disagreement_leaves_no_export(self):
        wrong = subprocess.CompletedProcess([], 0, b'{"schema":"hive.pick.v1","op":"bytes","value":"00"}')
        with patch.object(subprocess, "run", return_value=wrong):
            with self.assertRaisesRegex(ValueError, "disagrees"):
                check_hivepick.check(self.capture, expected=self.pin, tool=self.tool, output=self.output)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
