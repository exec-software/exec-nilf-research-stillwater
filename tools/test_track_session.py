# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Check the interactive session against a complete, independent track build."""

from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motion_tracks
import test_motion_tracks
import track_session
from nil_paths import ROOT, hive_path, sdk_root


def lines(*commands):
    return b"".join(json.dumps(item).encode() + b"\n" for item in commands)


class TrackSession(unittest.TestCase):
    fixture = test_motion_tracks.MotionTracks.fixture

    def setUp(self):
        try:
            self.library = hive_path(sdk_root())
        except SystemExit as error:
            if os.environ.get("NIL_SDK"):
                raise
            raise unittest.SkipTest(str(error)) from error
        sys.path.insert(0, str(self.library))
        self.addCleanup(sys.path.pop, 0)
        test_motion_tracks.MotionTracks.setUp(self)

    def cli(self, root, commands, *options):
        return subprocess.run([sys.executable, "-IBS", ROOT / "tools/track_session.py",
                               self.capture, "--expect-root", root, "--hive", self.library, *options],
                              cwd=self.folder, input=commands, capture_output=True, timeout=30)

    def test_bind_freeze_matches_full_build(self):
        pin = self.fixture()
        full = self.folder / "full.hva"
        expected = motion_tracks.build_tracks(self.capture, full, expected=pin)
        original = self.capture.read_bytes()
        result = self.cli(pin, lines(
            dict(op="inspect", record=1),
            dict(op="bind", source="edited", revision=0),
            dict(op="inspect", record=1),
            dict(op="freeze", revision=1),
            dict(op="bind", source="before", revision=1),
            dict(op="inspect", record=1),
        ), "-o", self.output)
        self.assertEqual(result.returncode, 0, result.stderr)
        replies = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(all(item["ok"] for item in replies), replies)
        ready, before, update, after, receipt, _, restored = replies
        self.assertEqual((ready["op"], ready["records"], ready["revision"]), ("ready", 2, 0))
        self.assertEqual(update["targets"]["before-audio"]["recomputed"], 2)
        self.assertEqual([r["writer"]["visits"] for r in (before, after, restored)],
                         ["before", "edited", "before"])
        self.assertEqual((after["cue"], after["left"], after["right"]),
                         ("x=378 y=171 ×001 #bd9890", 378*16, 171*16))
        self.assertEqual(receipt["root_sha256"], expected["root_sha256"])
        self.assertEqual(self.output.read_bytes(), full.read_bytes())
        self.assertEqual(self.capture.read_bytes(), original)

    def test_one_baseline_and_undo_without_rendering(self):
        pin = self.fixture()
        with patch.object(motion_tracks, "render_cue", wraps=motion_tracks.render_cue) as cue, \
                patch.object(motion_tracks, "render_audio", wraps=motion_tracks.render_audio) as audio, \
                track_session.open_session(self.capture, expected=pin) as session:
            self.assertEqual((cue.call_count, audio.call_count), (2, 2))
            def check():
                return track_session.request(session, dict(op="inspect", record=1))

            original = check()
            report = track_session.request(session, dict(op="edit", record=1, revision=0, x=101,
                                                        y=200, width=3, rgb=0x336699))
            self.assertEqual(report["targets"]["before-cues"]["reused"], 1)
            scratch = check()
            self.assertEqual((scratch["cue"], scratch["left"], scratch["right"]),
                             ("x=101 y=200 ×003 #336699", 101*16, 200*16))
            self.assertIsNone(scratch["writer"])
            self.assertEqual(scratch["status"], "unknown")
            track_session.request(session, dict(op="undo", revision=1))
            self.assertEqual(check(), original)
            track_session.request(session, dict(op="redo", revision=2))
            self.assertEqual(check(), scratch)
            self.assertEqual(session.revision, 3)
            self.assertEqual((cue.call_count, audio.call_count), (3, 3))

    def test_bad_commands_leave_state_intact(self):
        pin = self.fixture()
        injected = self.folder / "unrequested.hva"
        invalid = [
            dict(op="bind", source="draft", revision=0),
            dict(op="edit", record=1, x=100),
            dict(op="edit", record=1, x=100, revision=False),
            dict(op="edit", record=True, x=100, revision=0),
            dict(op="edit", record=1, width=135, revision=0),
            dict(op="edit", record=1, y=288, revision=0),
            dict(op="edit", record=1, rgb=0x1000000, revision=0),
            dict(op="edit", record=1, x=False, revision=0),
            dict(op="edit", record=1, revision=0, file="foo"),
            dict(op="inspect", record=2),
            dict(op="freeze", revision=0, path=str(injected)),
            dict(op="freeze", revision=0),
            dict(op="undo", revision=0),
        ]
        raw = [b'invalid', b'\xff', b'[]', b'{"op":"edit","record":0,"x":1,"x":2,"revision":0}',
               b'[' * 1300, b' ' * 9000 + b'{"op":"edit","record":0,"x":3,"revision":0}']
        data = b"".join(line + b"\n" for line in raw) + lines(*invalid,
            dict(op="edit", record=0, y=40, revision=0),
            dict(op="bind", source="edited", revision=0), dict(op="inspect", record=0))
        output = StringIO()
        with track_session.open_session(self.capture, expected=pin) as session:
            track_session.serve(session, BytesIO(data), output)
        reports = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(len(reports), 1 + len(invalid) + len(raw) + 3)
        for error in reports[1:-3]:
            self.assertEqual((error["ok"], error["revision"]), (False, 0), error)
        self.assertTrue(reports[-3]["ok"])
        self.assertFalse(reports[-2]["ok"])
        self.assertEqual((reports[-1]["right"], reports[-1]["revision"]), (40*16, 1))
        self.assertFalse(injected.exists())

    def test_scratch_freeze_is_explicit_and_has_no_observed_writer(self):
        from hive.provenance import Provenance

        pin = self.fixture()
        self.assertEqual(self.cli(pin, b"", "-o", self.output).returncode, 0)
        self.assertFalse(self.output.exists())
        result = self.cli(pin, lines(dict(op="edit", record=1, y=150, revision=0),
                                     dict(op="freeze", revision=1), dict(op="freeze", revision=1),
                                     dict(op="inspect", record=1)), "-o", self.output)
        self.assertEqual(result.returncode, 0, result.stderr)
        _, _, saved, repeat, inspect = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(saved["ok"], saved)
        self.assertFalse(repeat["ok"])
        self.assertIsNone(inspect["writer"])
        with Provenance.open(self.output, expected=saved["root_sha256"]) as book:
            self.assertEqual(book.view("edited-cues").text(1, 8, 3).value, "150")
            self.assertEqual(book.view("edited-commands").field("x:i32le,y:i32le,w:i32le,c:i32le",
                                                             1, "y").value, 171)
            self.assertEqual(book.trace("edited-audio", book.view("edited-audio").sample(64, 1))["status"],
                             "unknown")

    def test_reject_wrong_root_and_unequal_counts_at_startup(self):
        pin = self.fixture(extra=True)
        for root in ("0" * 64, pin):
            result = self.cli(root, b"", "-o", self.output)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(result.stdout)
            self.assertTrue(json.loads(result.stderr)["error"])
            self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
