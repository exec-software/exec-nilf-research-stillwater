# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Test moving pixel ranges together with the fixed cue and audio tracks."""

import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_track_session
from motion_watch import FRAME_BYTES, WIDTH
from test_track_session import lines
from track_session import open_session, request


def pixel(session, x=378, y=170):
    return request(session, dict(op="pixel", x=x, y=y))


class PixelSession(unittest.TestCase):
    # The two fixture commands start at the same pixel. The second hides the first.
    setUp = test_track_session.TrackSession.setUp
    fixture = test_track_session.TrackSession.fixture
    cli = test_track_session.TrackSession.cli

    def with_background(self, data=bytes(FRAME_BYTES)):
        from hive.archive import DataArchive, pack_chunks
        from hive.provenance import Provenance
        from hive.views import AssetView

        pin = self.fixture()
        path = self.folder / "background.hva"
        root = pack_chunks([data], path, size=len(data))["root_sha256"]
        with Provenance.open(self.capture, expected=pin) as source, DataArchive.open(path, expected=root) as archive:
            child = source.fork()
            child.asset("background", AssetView(archive))
            self.capture = self.folder / "sample.hva"
            return child.save(self.capture)["root_sha256"]

    def test_move_exposes_hidden_record_and_updates_all_tracks(self):
        from hive.provenance import Provenance

        pin = self.with_background()
        with open_session(self.capture, expected=pin, pixels=True) as live:
            initial = pixel(live)
            self.assertEqual((initial["rgb"], initial["record"], initial["writer"]["hit"]), ("bd9890", 1, 2))
            move = request(live, dict(op="edit", record=1, revision=0, x=0, y=287, width=2, rgb=0x123456))
            work = move["targets"]["before-frame"]
            self.assertEqual((work["recomputed_bytes"], work["changed_bytes"]), (9, 9))
            self.assertEqual((pixel(live)["rgb"], pixel(live)["record"]), ("111111", 0))
            for x in (0, 1):
                self.assertEqual(pixel(live, x, 287), dict(x=x, y=287, rgb="123456", record=1,
                                                          status="unknown", writer=None))
            self.assertIsNone(pixel(live, 2, 287)["record"])
            row = request(live, dict(op="inspect", record=1))
            self.assertEqual((row["cue"], row["left"], row["right"]), ("x=000 y=287 ×002 #123456", 0, 287*16))
            request(live, dict(op="undo", revision=1))
            self.assertEqual(pixel(live), initial)
            self.assertIsNone(pixel(live, 1, 287)["record"])
            request(live, dict(op="redo", revision=2))
            receipt = request(live, dict(op="freeze", revision=3), self.output)

        with Provenance.open(self.output, expected=receipt["root_sha256"]) as book:
            preview = book.view("preview-frame")
            self.assertEqual(preview.archive.root_sha256, work["root_sha256"])
            self.assertEqual(book.view("before-frame").pixel(0, 378, 170).value, "bd9890")
            self.assertEqual(book.view("edited-frame").pixel(0, 378, 171).value, "bd9890")
            trace = book.trace("preview-frame", preview.pixel(0, 1, 287))
            self.assertEqual(trace["status"], "unknown")
            self.assertEqual(trace["spans"][0]["path"][1], dict(asset="draft-commands", offset=16, length=16))

    def test_same_color_still_changes_owner(self):
        pin = self.with_background()
        with open_session(self.capture, expected=pin, pixels=True) as live:
            hidden = request(live, dict(op="edit", record=0, revision=0, rgb=0xbd9890))
            self.assertEqual(hidden["targets"]["before-frame"]["changed_bytes"], 0)
            self.assertEqual(pixel(live)["record"], 1)
            moved = request(live, dict(op="edit", record=1, revision=1, x=379))
            self.assertEqual(moved["targets"]["before-frame"]["changed_bytes"], 3)
            self.assertEqual((pixel(live)["rgb"], pixel(live)["record"]), ("bd9890", 0))
            self.assertEqual(pixel(live, 379)["record"], 1)
            request(live, dict(op="undo", revision=2))
            self.assertEqual(pixel(live)["record"], 1)

    def test_pixel_protocol_and_recorded_binding(self):
        from hive.provenance import Provenance

        pin = self.with_background()
        commands = lines(dict(op="pixel", x=True, y=0), dict(op="pixel", x=512, y=170),
                         dict(op="pixel", x=378, y=170, revision=0), dict(op="bind", source="edited", revision=0),
                         dict(op="pixel", x=378, y=170), dict(op="pixel", x=378, y=171),
                         dict(op="freeze", revision=1))
        result = self.cli(pin, commands, "--pixels", "-o", self.output)
        self.assertEqual(result.returncode, 0, result.stderr)
        ready, *errors, change, background, painted, receipt = map(json.loads, result.stdout.splitlines())
        self.assertTrue(ready["ok"] and change["ok"] and receipt["ok"])
        self.assertEqual([(e["ok"], e["revision"]) for e in errors], [(False, 0)] * 3)
        self.assertEqual((background["record"], background["writer"], background["rgb"]), (None, None, "000000"))
        self.assertEqual((painted["record"], painted["writer"]["visits"]), (1, "edited"))
        with Provenance.open(self.output, expected=receipt["root_sha256"]) as book:
            preview = book.view("preview-frame")
            self.assertEqual(preview.archive.root_sha256, book.view("edited-frame").archive.root_sha256)
            trace = book.trace("preview-frame", preview.pixel(0, 378, 171))
            self.assertEqual(trace["spans"][0]["writer"], painted["writer"])

    def test_opt_in_requires_background_matching_both_recordings(self):
        pin = self.fixture()
        with open_session(self.capture, expected=pin) as live:
            with self.assertRaisesRegex(ValueError, "--pixels"):
                pixel(live)
        with self.assertRaisesRegex(ValueError, "--with-background"):
            with open_session(self.capture, expected=pin, pixels=True):
                self.fail("missing background")
        # Corrupt a pixel hidden only in the original. The second render must expose it.
        background = bytearray(FRAME_BYTES)
        background[(170 * WIDTH + 378) * 3] = 255
        self.capture = self.folder / "other.hva"
        corrupt = self.with_background(bytes(background))
        with self.assertRaisesRegex(ValueError, "edited commands"):
            with open_session(self.capture, expected=corrupt, pixels=True):
                self.fail("mismatched background")


if __name__ == "__main__":
    unittest.main()
