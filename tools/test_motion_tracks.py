# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Exercise the offline motion tracks with two small, self-contained traces."""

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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from motion_tracks import build_tracks
from motion_watch import LAYOUT, RECORD
from nil_paths import ROOT, hive_path, sdk_root


class MotionTracks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.library = hive_path(sdk_root())
        except SystemExit as error:
            if os.environ.get("NIL_SDK"):
                raise
            raise unittest.SkipTest(str(error)) from error
        sys.path.insert(0, str(cls.library))
        cls.addClassCleanup(sys.path.pop, 0)

    def setUp(self):
        tmp = TemporaryDirectory(prefix="motion tracks ")
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.capture = self.folder / "tick.hva"
        self.output = self.folder / "tracks.hva"

    def fixture(self, *, written=16, width=1):
        """The second command covers the first one. Both commands must stay queryable."""
        from hive.archive import DataArchive, pack_chunks
        from hive.data import DataGraph
        from hive.provenance import Provenance
        from hive.views import AssetView, pack_video

        book = Provenance()
        fingerprints = b64encode(sha256(b"0").digest() + sha256(b"4").digest()).decode("ascii")
        frame = dict(probe_count=2, columns=dict(cursor=fingerprints), state={}, instructions=2,
                     exit_code=0, stdout=sha256(b"").hexdigest())
        with TemporaryDirectory(dir=self.folder) as tmp, ExitStack() as stack:
            for generation, revision in enumerate(("before", "edited"), 1):
                reference = dict(schema="nil.visits.v1", target=dict(file="test.ny", line=1),
                                 generation=generation, frames=[frame])
                book.visits(revision, reference, source=b"// fixture")
                commands, image = revision + "-commands", revision + "-frame"
                x, y = 378, 169 + generation
                data = RECORD.pack(x, y, width, 0x111111) + RECORD.pack(x, y, 1, 0xbd9890)
                path = Path(tmp) / commands
                pin = pack_chunks([data], path, size=len(data))["root_sha256"]
                book.asset(commands, AssetView(stack.enter_context(DataArchive.open(path, expected=pin))))
                book.record(commands, 0, written, visits=revision, frame=1, hit=1, values=dict(cursor=0))
                book.record(commands, 16, 16, visits=revision, frame=1, hit=2, values=dict(cursor=4))
                raw = bytearray(512 * 288 * 3)
                pos = (y * 512 + x) * 3
                raw[pos:pos + 3] = bytes.fromhex("9098bd")
                picture = DataGraph.bgr24(512, 288, bytes(raw))
                path = Path(tmp) / image
                pin = pack_video([picture], path, count=1, fps=24)["root_sha256"]
                video = AssetView(stack.enter_context(DataArchive.open(path, expected=pin)))
                book.asset(image, video)
                book.derive(image, video.pixel(0, x, y).offset, 3, source=commands,
                            source_offset=16, source_length=16)
            return book.save(self.capture)["root_sha256"]

    def test_cross_media_writers(self):
        from hive.provenance import Provenance

        pin = self.fixture()
        result = build_tracks(self.capture, self.output, expected=pin)
        self.assertEqual((result["parent_root_sha256"], result["assets"]), (pin, 8))
        self.assertNotEqual(result["root_sha256"], pin)
        with Provenance.open(self.output, expected=result["root_sha256"]) as book:
            self.assertEqual(len(book.verify()["content_sha256"]), 8)
            for rev, y in (("before", 170), ("edited", 171)):
                commands, image = rev + "-commands", rev + "-frame"
                cues, audio = rev + "-cues", rev + "-audio"
                text, sound = book.view(cues), book.view(audio)
                self.assertEqual(text.text(1, 0, 24).value, f"x=378 y={y} ×001 #bd9890")
                self.assertEqual(text.text(1, 12).value, "×")
                self.assertEqual((sound.audio.frames, sound.audio.rate, sound.audio.channels), (128, 8000, 2))
                self.assertEqual(sound.sample(64, 0).value, 378 * 16)
                self.assertEqual(sound.sample(64, 1).value, y * 16)
                self.assertEqual(sound.sample(96, 1).value, -y * 16)
                for name, selection in ((cues, text.text(1, 8, 3)), (audio, sound.sample(127, 1)),
                                        (image, book.view(image).pixel(0, 378, y))):
                    span, = book.trace(name, selection)["spans"]
                    self.assertEqual(span["path"][-1], dict(asset=commands, offset=16, length=16))
                    writer = span["writer"]
                    self.assertEqual((writer["visits"], writer["frame"], writer["hit"]), (rev, 1, 2))
                self.assertEqual(book.explain(audio, 0, sound.audio.offset)["status"], "unknown")
                self.assertEqual(book.explain(cues, text.text(1, 0).offset - 1)["status"], "unknown")
                self.assertEqual({s["asset"] for s in book.outputs(rev, 1, 1)["spans"]}, {commands, cues, audio})
                formats = {commands: LAYOUT, image: "pixel", cues: "text", audio: "sample"}
                report = book.related(cues, text.text(1, 8, 3), coordinates=formats)
                effects = {s["asset"]: s for s in report["effects"]}
                self.assertEqual(set(effects), set(formats))
                self.assertEqual(effects[image]["first"]["selector"], book.view(image).pixel(0, 378, y).selector)
                self.assertEqual(effects[audio]["last"]["selector"], sound.sample(127, 1).selector)
                self.assertEqual(effects[cues]["last"]["selector"], text.text(1, 23).selector)
                self.assertEqual(effects[commands]["first"]["selector"]["record"], 1)

    def test_isolated_cli_and_immutable_input(self):
        pin = self.fixture()
        cmd = [sys.executable, "-IBS", ROOT / "tools/motion_tracks.py", self.capture, "--hive", self.library,
               "-o", self.output, "--expect-root"]

        def run(root):
            return subprocess.run([*cmd, root], cwd=self.folder, capture_output=True, timeout=30)

        original = self.capture.read_bytes()
        self.assertNotEqual(run("0" * 64).returncode, 0)
        self.assertFalse(self.output.exists())
        process = run(pin)
        self.assertEqual(process.returncode, 0, process.stderr)
        expected = self.folder / "again.hva"
        self.assertEqual(json.loads(process.stdout)["root_sha256"],
                         build_tracks(self.capture, expected, expected=pin)["root_sha256"])
        self.assertNotEqual(run(pin).returncode, 0)
        self.assertEqual(self.output.read_bytes(), expected.read_bytes())
        self.assertEqual(self.capture.read_bytes(), original)

    def test_reject_unrecorded_or_invalid_commands(self):
        for options in (dict(written=15), dict(width=135)):
            with self.subTest(options=options):
                pin = self.fixture(**options)
                with self.assertRaises(ValueError):
                    build_tracks(self.capture, self.output, expected=pin)
                self.assertFalse(self.output.exists())
                self.capture.unlink()


if __name__ == "__main__":
    unittest.main()
