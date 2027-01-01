# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Compare the retained water strokes before, during and after a live edit."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nil_paths import ROOT, hive_path, sdk_root


class WriterMap(unittest.TestCase):
    def test_background_requires_capture_destination(self):
        result = subprocess.run([sys.executable, "-I", ROOT / "tools/check_motion.py", "--with-background"],
                                capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"--with-background requires --provenance", result.stderr)

    def test_clipped_and_split_writes(self):
        from motion_watch import _command_runs, _visible_spans
        # Hits 1 and 3 emit nothing. Hit 2 emits two records and the last hit one.
        self.assertEqual(list(_command_runs([0, 0, 8, 8], 3)), [(2, 0, 8), (4, 8, 12)])
        for invalid in ([], [4], [0, 2], [0, 4, 0], [0, None], [0, 16], [False]):
            with self.subTest(cursors=invalid), self.assertRaises(RuntimeError):
                list(_command_runs(invalid, 3))
        # Even when colors agree, an intervening overwrite splits the first run.
        strokes = [(7, 2, 4, 4), (8, 2, 2, 5), (8, 2, 2, 4)]
        self.assertEqual(list(_visible_spans(strokes)), [(0, 7, 2, 1), (2, 8, 2, 2), (0, 10, 2, 1)])
        for invalid in ((511, 2, 2, 0), (-1, 0, 2, 0), (0, 288, 1, 0), (0, 1, 0, 0), (0, 0, 1, 1 << 24)):
            with self.subTest(record=invalid), self.assertRaises(RuntimeError):
                list(_visible_spans([invalid]))

    def test_dirty_overlap_and_exposure(self):
        from motion_watch import FRAME_BYTES, RECORD, _dirty_spans

        # Moving the middle stroke exposes the first one and the true background.
        # The last command still hides part of the move in both revisions.
        background = bytes.fromhex("010203") * (FRAME_BYTES // 3)
        first = RECORD.pack(1, 0, 2, 0xA1B2C3)
        last = RECORD.pack(4, 0, 2, 0x001122)
        before = first + RECORD.pack(2, 0, 3, 0x445566) + last
        after = first + RECORD.pack(4, 0, 3, 0x445566) + last
        self.assertEqual(list(_dirty_spans(background, before, after)),
                         [(2, 0, bytes.fromhex("c3b2a1 010203 221100 221100 665544"))])
        self.assertEqual(list(_dirty_spans(background, after, after)), [])
        # An entirely hidden change still gets replayed. Its BGR value stays the same.
        covered = RECORD.pack(4, 0, 1, 1) + last
        changed = RECORD.pack(4, 0, 1, 2) + last
        self.assertEqual(list(_dirty_spans(background, covered, changed)), [(4, 0, bytes.fromhex("221100"))])

    def test_dirty_split_and_clipped_commands(self):
        from motion_watch import FRAME_BYTES, RECORD, _dirty_spans

        background = bytes(FRAME_BYTES)
        # A clipped call writes no records. Its replacement emits two separated runs.
        split = RECORD.pack(0, 287, 1, 0xffffff) + RECORD.pack(511, 287, 1, 0x112233)
        self.assertEqual(list(_dirty_spans(background, b"", split)),
                         [(0, 287, bytes.fromhex("ffffff")), (511, 287, bytes.fromhex("332211"))])
        self.assertEqual(list(_dirty_spans(background, split, b"")),
                         [(0, 287, bytes(3)), (511, 287, bytes(3))])
        with self.assertRaises(RuntimeError):
            list(_dirty_spans(background, RECORD.pack(-1, 287, 1, 0), b""))
        with self.assertRaises(RuntimeError):
            list(_dirty_spans(b"", split, split))


@unittest.skipUnless(os.name == "posix", "Live sessions require a POSIX host")
class MotionTrace(unittest.TestCase):
    def check_motion(self, *options):
        try:
            sdk = sdk_root()
            hive_path(sdk)
        except SystemExit as error:
            if os.environ.get("NIL_SDK"):
                raise
            raise unittest.SkipTest(str(error)) from error

        result = subprocess.run([sys.executable, "-I", ROOT / "tools/check_motion.py", *options],
                                env=dict(os.environ, NIL_SDK=str(sdk)), capture_output=True, timeout=600)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["generations"], [1, 2, 3])
        self.assertEqual(report["target"], dict(file="landscape.hvb", function="stroke", id=8))
        self.assertEqual(report["visits"], [429, 413, 419])
        self.assertIs(report["restored"], True)
        return report

    def test_late_open_water_fleck(self):
        report = self.check_motion("--all-visits", "--details")
        self.assertEqual(report["compared"], 1261)
        self.assertEqual(report["difference_count"], 1)
        self.assertEqual(report["change"], dict(frame=2, hit=293, input="5", parameter="y", actual=171))
        self.assertEqual(set(report), {"generations", "target", "visits", "compared",
                                       "difference_count", "change", "restored"})

    def test_explain_open_water_fleck(self):
        report = self.check_motion("--explain")
        self.assertEqual((report["compared"], report["difference_count"]), (1261, 1))
        argument = dict(kind="rewired", slot=4, before=80, after=570, op="binary", operator="+")
        origin = dict(id=5, op="param", path=[5, 8], argument=argument)
        caller = dict(file="landscape.hvb", function="motion", id=159)
        explanation = dict(status="traced", caller=caller, origins=[origin])
        self.assertEqual(report["change"], dict(frame=2, hit=293, input="5", parameter="y",
                                                explanation=explanation))

    def test_watch_visible_command_and_pixels(self):
        report = self.check_motion("--watch")
        self.assertEqual(report["change"]["hit"], 293)
        self.assertEqual(report["change"]["explanation"]["caller"],
                         dict(file="landscape.hvb", function="motion", id=159))
        watch = report["watch"]
        self.assertNotIn("incremental", watch)
        self.assertEqual((watch["tick"], watch["cursor"], watch["record"]), (3, 664, 166))
        self.assertIs(watch["restored"], True)
        field = watch["field"]
        self.assertEqual(field["before"]["layout"], dict(stride=16, records=277))
        self.assertEqual(field["before"]["offset"], 2660)
        self.assertEqual(field["before"]["selector"]["name"], "y")
        self.assertEqual((field["before"]["value"], field["after"]["value"]), (170, 171))
        self.assertEqual(len(watch["pixels"]), 2)
        old, new = watch["pixels"]
        for event in (field, old, new):
            self.assertIs(event["changed"], True)
            self.assertIs(event["moved"], False)
            self.assertNotEqual(event["before"]["root_sha256"], event["after"]["root_sha256"])
        for revision in ("before", "after"):
            self.assertEqual(old[revision]["root_sha256"], new[revision]["root_sha256"])
        for event, y in zip((old, new), (170, 171)):
            self.assertEqual(event["before"]["selector"], dict(kind="pixel", frame=0, x=378, y=y))
        self.assertEqual(old["before"]["value"], "bd9890")
        self.assertEqual(new["after"]["value"], old["before"]["value"])

    def test_incremental_watch(self):
        with tempfile.TemporaryDirectory(prefix="incremental motion ") as tmp:
            path = Path(tmp) / "tick.hva"
            report = self.check_motion("--incremental", "--chain", "--provenance", path)
            self.assertTrue(path.is_file())
            self.assertEqual(report["provenance"]["assets"], 4)
            watch = report["watch"]
            stats = watch["incremental"]
            self.assertEqual(stats["frame_pixels"], 512 * 288)
            self.assertEqual(stats["dirty_pixels"], 2)
            self.assertEqual(stats["reused_pixels"], 512 * 288 - 2)
            self.assertEqual(stats["changed_pixels"], 2)
            self.assertEqual(stats["changed_bytes"], 6)
            self.assertEqual(stats["patches"], 2)
            self.assertEqual(stats["changed_segments"], 1)
            self.assertEqual(stats["root_sha256"], watch["pixels"][0]["after"]["root_sha256"])

    def test_capture_shared_background(self):
        from motion_watch import FRAME_BYTES, RECORD, WIDTH

        with tempfile.TemporaryDirectory(prefix="motion background ") as tmp:
            path = Path(tmp) / "tick.hva"
            report = self.check_motion("--with-background", "--provenance", path)
            self.assertIn("incremental", report["watch"])
            self.assertEqual(report["provenance"]["assets"], 5)
            sys.path.insert(0, str(hive_path(sdk_root())))
            self.addCleanup(sys.path.pop, 0)
            from hive.provenance import Provenance

            with Provenance.open(path, expected=report["provenance"]["root_sha256"]) as book:
                background = book.view("background")
                self.assertEqual(background.size, FRAME_BYTES)
                self.assertEqual(book.explain("background", 0, FRAME_BYTES)["status"], "unknown")
                for revision in ("before", "edited"):
                    pixels = bytearray(background.read(0, FRAME_BYTES))
                    commands = book.view(revision + "-commands")
                    for x, y, width, rgb in RECORD.iter_unpack(commands.read(0, commands.size)):
                        start = 3 * (y * WIDTH + x)
                        pixels[start:start + 3 * width] = rgb.to_bytes(3, "little") * width
                    self.assertEqual(bytes(pixels), book.view(revision + "-frame").frame(0).raw())

    def test_reopen_pixel_writers(self):
        from motion_watch import LAYOUT, RECORD

        with tempfile.TemporaryDirectory(prefix="stillwater trace ") as tmp:
            path = Path(tmp) / "tick.hva"
            report = self.check_motion("--provenance", path)
            self.assertEqual(report["provenance"]["assets"], 4)
            # The capture process and its private VM have exited. Read just the file.
            sys.path.insert(0, str(hive_path(sdk_root())))
            from hive.provenance import Provenance

            pin = report["provenance"]["root_sha256"]
            with Provenance.open(path, expected=pin) as book:
                self.assertEqual(book.source("before"), (ROOT / "code/terrain/landscape.hvb").read_bytes())
                self.assertNotEqual(book.source("before"), book.source("edited"))
                for revision, row, generation in (("before", 170, 1), ("edited", 171, 2)):
                    name = revision + "-frame"
                    image = book.view(name)
                    commands = book.view(revision + "-commands")
                    raw = commands.read(0, commands.size)
                    self.assertEqual(len(raw), 277 * RECORD.size)
                    writers, visible = [], {}
                    for index, (x, y, width, color) in enumerate(RECORD.iter_unpack(raw)):
                        field = commands.field(LAYOUT, index, "y")
                        span, = book.trace(revision + "-commands", field)["spans"]
                        writer = span["writer"]
                        self.assertEqual((writer["generation"], writer["frame"]), (generation, 2))
                        self.assertEqual(writer["target"], report["target"])
                        writers.append(writer)
                        for column in range(x, x + width):
                            visible[column, y] = index, f"{color:06x}"
                    self.assertEqual(len(visible), 1251)
                    self.assertEqual(len({index for index, color in visible.values()}), 273)
                    for (x, y), (index, color) in visible.items():
                        pixel = image.pixel(0, x, y)
                        self.assertEqual(pixel.value, color)
                        span, = book.trace(name, pixel)["spans"]
                        self.assertEqual(span["path"][-1], dict(asset=revision + "-commands",
                                                               offset=index * RECORD.size, length=RECORD.size))
                        self.assertEqual(span["writer"], writers[index])
                    self.assertEqual(visible[378, row], (166, "bd9890"))
                    self.assertEqual(writers[166]["hit"], 293)
                    self.assertEqual(writers[166]["callers"], [report["change"]["explanation"]["caller"]])
                    background = image.pixel(0, 378, 171 if row == 170 else 170)
                    span, = book.trace(name, background)["spans"]
                    self.assertIsNone(span["writer"])

    def test_nested_open_water_fleck(self):
        path = ROOT / "code/terrain/landscape.hvb"
        original = path.read_bytes()
        report = self.check_motion("--nested", "--details")
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual((report["compared"], report["difference_count"]), (1261, 1))
        forwarded = dict(slot=4, before=5, after=5, op="param", kind="same_source")
        upstream = dict(caller=dict(file=path.name, function="motion", id=159),
                        argument=dict(kind="rewired", slot=4, before=80, after=570, op="binary", operator="+"))
        origin = dict(id=5, op="param", path=[5, 8], argument=forwarded, upstream=[upstream])
        caller = dict(file=path.name, function="forward_stroke", id=8)
        explanation = dict(status="traced", caller=caller, origins=[origin])
        self.assertEqual(report["change"], dict(frame=2, hit=293, input="5", parameter="y",
                                                actual=171, explanation=explanation))

    def test_calculated_open_water_fleck(self):
        path = ROOT / "code/terrain/landscape.hvb"
        original = path.read_bytes()
        report = self.check_motion("--arithmetic")
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual((report["compared"], report["difference_count"]), (1261, 1))
        upstream = dict(caller=dict(file=path.name, function="motion", id=159),
                        argument=dict(kind="rewired", slot=4, before=80, after=570, op="binary", operator="+"))
        # Width is read twice by the calculation but only the row changed.
        operand = dict(id=5, op="param", kind="value_changed", path=[5, 8, 9], upstream=[upstream])
        computed = dict(slot=4, before=9, after=9, op="binary", operator="-", kind="same_source")
        origin = dict(id=5, op="param", path=[5, 8], argument=computed, operands=[operand])
        caller = dict(file=path.name, function="forward_stroke", id=10)
        explanation = dict(status="traced", caller=caller, origins=[origin])
        self.assertEqual(report["change"], dict(frame=2, hit=293, input="5", parameter="y",
                                                explanation=explanation))

    def test_earlier_coordinate_call_supplies_the_row(self):
        path = ROOT / "code/terrain/landscape.hvb"
        original = path.read_bytes()
        report = self.check_motion("--returns", "--details")
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual((report["compared"], report["difference_count"]), (1261, 1))
        upstream = dict(caller=dict(file=path.name, function="motion", id=159),
                        argument=dict(kind="rewired", slot=4, before=80, after=570, op="binary", operator="+"))
        # Call 9 returns the column from the same helper after call 8 returned the row.
        argument = dict(slot=0, before=5, after=5, op="param", kind="same_source")
        operand = dict(id=1, op="param", kind="value_changed", path=[1, 3, 4],
                       argument=argument, upstream=[upstream])
        site = dict(file=path.name, function="stroke_coordinate", id=5)
        returned = dict(site=site, root=4, operands=[operand])
        earlier = dict(slot=4, before=8, after=8, op="call", kind="same_source")
        origin = dict(id=5, op="param", path=[5, 8], argument=earlier, returned=returned)
        caller = dict(file=path.name, function="forward_stroke", id=10)
        explanation = dict(status="traced", caller=caller, origins=[origin])
        self.assertEqual(report["change"], dict(frame=2, hit=293, input="5", parameter="y",
                                                actual=171, explanation=explanation))

    def test_row_crosses_two_completed_helpers(self):
        path = ROOT / "code/terrain/landscape.hvb"
        original = path.read_bytes()
        report = self.check_motion("--chain", "--details")
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual((report["compared"], report["difference_count"]), (1261, 1))
        # Read the trace from the innermost calculation back to the live callers.
        first = dict(caller=dict(file=path.name, function="forward_stroke", id=8),
                     argument=dict(slot=0, before=5, after=5, op="param", kind="same_source"))
        edit = dict(caller=dict(file=path.name, function="motion", id=159),
                    argument=dict(kind="rewired", slot=4, before=80, after=570, op="binary", operator="+"))
        argument = dict(slot=1, before=1, after=1, op="param", kind="same_source")
        axis = dict(id=2, op="param", kind="value_changed", path=[2, 3, 4],
                    argument=argument, upstream=[first, edit])
        inner = dict(site=dict(file=path.name, function="stroke_axis", id=5), root=4, operands=[axis])
        call = dict(id=3, op="call", kind="value_changed", path=[3], returned=inner)
        outer = dict(site=dict(file=path.name, function="stroke_coordinate", id=4), root=3, operands=[call])
        earlier = dict(slot=4, before=8, after=8, op="call", kind="same_source")
        origin = dict(id=5, op="param", path=[5, 8], argument=earlier, returned=outer)
        caller = dict(file=path.name, function="forward_stroke", id=10)
        explanation = dict(status="traced", caller=caller, origins=[origin])
        self.assertEqual(report["change"], dict(frame=2, hit=293, input="5", parameter="y",
                                                actual=171, explanation=explanation))

    def test_one_fleck_in_one_frame(self):
        report = self.check_motion("--details")
        self.assertEqual(report["change"], dict(frame=2, hit=3, input="5", parameter="y"))

        def samples(trace):
            frames = trace["frames"]
            self.assertEqual([frame["probe_count"] for frame in frames], report["visits"])
            self.assertEqual([len(frame["hits"]) for frame in frames], [8, 8, 8])
            return [[hit["values"] for hit in frame["hits"]] for frame in frames]

        original = samples(report["before"])
        self.assertEqual(samples(report["restored_trace"]), original)
        # All first hits and all visit counts are unchanged. Only the third
        # retained stroke in the second frame moves down by one pixel.
        self.assertEqual(original[1][2], {"3": 8, "5": 179})
        original[1][2]["5"] = 180
        self.assertEqual(samples(report["edited"]), original)


if __name__ == "__main__":
    unittest.main()
