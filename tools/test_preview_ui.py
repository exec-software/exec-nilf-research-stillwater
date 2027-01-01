# Copyright (C) MMVIII - MMXXVI Execute Software.  All rights reserved.
"""Exercise the preview's decoder and state. DISPLAY also enables Tk integration."""

from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
import os
import struct
import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

if __package__:
    from . import preview, preview_ui
    from .frame_io import compare_frames
    from .playback import next_seed
    from .preview_ui import FOOTER, HEADER, HEIGHT, WIDTH, Preview, Session, read_tga
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import preview
    import preview_ui
    from frame_io import compare_frames
    from playback import next_seed
    from preview_ui import FOOTER, HEADER, HEIGHT, WIDTH, Preview, Session, read_tga


def tga(scale=1):
    # The bright corners distinguish RGB from BGR and top from bottom. Include
    # zero, space and newline bytes inside the PPM raster, too.
    w, h = WIDTH * scale, HEIGHT * scale
    header = struct.pack("<BBB9xHHBB", 0, 0, 2, w, h, 24, 32)
    dark = b"\x00\x20\x0a"
    top = b"\x04\x78\xf0" * scale + dark * (w - scale)
    bottom = dark * (w - scale) + b"\xff\x90\x01" * scale
    return header + top * scale + dark * w * (h - 2 * scale) + bottom * scale


def probe(value):
    return {
        "event": "probe",
        "function": "centerline",
        "root": 6,
        "nodes": [[6, "int", value]],
        "values": {},
    }


ISSUE = {
    "code": "NIL0002",
    "severity": "error",
    "path": "/project/code/terrain/erosion.matrix",
    "start": 453,
    "length": 61,
    "message": "Undefined identifier 'missingValue'",
}


class DecoderTests(unittest.TestCase):
    def test_pixel_deltas_use_logical_samples_and_half_open_bounds(self):
        original = tga()
        for scale in (1, 2, 3):
            delta = compare_frames(original, tga(scale))
            self.assertEqual((delta.changed, delta.bounds, delta.highlight), (0, None, None))
        edit = bytearray(original)
        edit[18 + (WIDTH * 3 + 19) * 3] ^= 1
        delta = compare_frames(tga(3), edit, highlight=True)
        self.assertEqual((delta.changed, delta.bounds), (1, (19, 3, 20, 4)))
        self.assertEqual(len(delta.highlight), WIDTH * HEIGHT * 3)
        self.assertEqual(delta.highlight.count(b"\x78\xbc\xff"), 1)
        edit[18] ^= 1
        edit[-1] ^= 1
        delta = compare_frames(edit, tga(2))
        self.assertEqual((delta.changed, delta.bounds), (3, (0, 0, WIDTH, HEIGHT)))

    def test_all_output_sizes_and_pixel_order(self):
        with tempfile.TemporaryDirectory() as folder:
            frame = Path(folder) / "test frame.tga"
            for scale in (1, 2, 3):
                with self.subTest(scale=scale):
                    frame.write_bytes(tga(scale))
                    w, h, ppm = read_tga(frame)
                    self.assertEqual((w, h), (WIDTH * scale, HEIGHT * scale))
                    prefix = f"P6\n{w} {h}\n255\n".encode()
                    self.assertTrue(ppm.startswith(prefix))
                    rgb = ppm[len(prefix) :]
                    self.assertEqual(len(rgb), w * h * 3)
                    self.assertEqual(rgb[: 3 * scale], b"\xf0\x78\x04" * scale)
                    self.assertEqual(rgb[3 * scale : 3 * scale + 3], b"\x0a\x20\x00")
                    self.assertEqual(rgb[-3 * scale :], b"\x01\x90\xff" * scale)

    @unittest.skipUnless(hasattr(os, "O_NOFOLLOW"), "requires local file flags")
    def test_no_link_or_pipe_substitution(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sample.tga"
            path.write_bytes(tga())
            other = path.with_suffix(".alias")
            other.symlink_to(path)
            with self.assertRaises(OSError):
                read_tga(other)
            other.unlink()
            os.mkfifo(other)
            with self.assertRaises(ValueError):
                read_tga(other)

    def test_bad_frames_are_rejected(self):
        raw = tga()
        with tempfile.TemporaryDirectory() as folder:
            frame = Path(folder) / "bad.tga"
            with self.assertRaises(OSError):
                read_tga(frame)
            for sample in (
                b"",
                raw[:17],
                raw[:-1],
                raw + b"x",
                raw[:2] + b"\x0a" + raw[3:],  # RLE
                raw[:12] + b"\xff\xff\xff\xff" + raw[16:],  # oversize
                raw[:16] + b"\x20" + raw[17:],  # alpha
                raw[:17] + b"\x00" + raw[18:],  # bottom up
            ):
                with self.subTest(header=sample[:18], length=len(sample)):
                    frame.write_bytes(sample)
                    with self.assertRaises(ValueError):
                        read_tga(frame)


class PlaybackTests(unittest.TestCase):
    def test_seed_cycle_includes_every_scene_once(self):
        seed = 37
        visited = set()
        for _ in range(10000):
            visited.add(seed)
            seed = next_seed(seed)
        self.assertEqual(visited, set(range(10000)))
        self.assertEqual(seed, 37)

    def test_bounded_walk_requests_one_rerun_per_completed_image(self):
        session = Mock(done=False, status=0, generation=1, pid=99)
        session.read.side_effect = [
            {"event": "ready"}, {"event": "waiting", "run": 1},
            {"event": "rerun"}, probe(164), {"event": "waiting", "run": 2},
            {"event": "rerun"}, {"event": "waiting", "run": 3},
        ]
        session.stop.side_effect = lambda: setattr(session, "done", True)
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(io.StringIO()) as output:
            frame = Path(folder) / "live.tga"
            frame.write_bytes(tga(2))
            self.assertEqual(preview.headless(session, frame, 2, 3, tga(), play=(37, -42)), 0)
        events = [json.loads(line) for line in output.getvalue().splitlines()]
        frames = [e for e in events if e["event"] == "frame"]
        self.assertTrue(all("data_graph" not in e for e in frames))
        self.assertEqual([(e["seed"], e["camera"], e["comparison"]["changed_pixels"])
                          for e in frames], [(37, -42, 0), (4568, -42, 0), (9719, -42, 0)])
        self.assertEqual(session.request_rerun.call_args_list, [
            call(args=["--live", str(frame), seed, "-42", "2"]) for seed in ("4568", "9719")
        ])
        session.stop.assert_called_once()

    def test_headless_walk_needs_a_limit_and_fails_on_interruption(self):
        with redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit):
            preview.main(["--headless", "--play"])
        self.assertIn("requires --frames", err.getvalue())
        for kind in ("applied", "rejected", "rerun_rejected"):
            session = Mock(done=False)
            session.read.side_effect = [{"event": kind}]
            with redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, "interrupted"):
                preview.headless(session, Path("unused.tga"), 1, 2, play=(37, 0))
            session.request_rerun.assert_not_called()

    def test_graph_capture_validates_options_before_launch(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(preview, "launch") as launch:
            new = Path(folder) / "fresh"
            save = ["--headless", "--data-graphs", str(new)]
            for args, message in [
                (save[1:], "requires --headless"),
                (["--headless", "--pixel", "0", "0"], "requires --data-graphs"),
                (save + ["--pixel", "-1", "0"], "inside the scaled output"),
                (save + ["--pixel", str(WIDTH), "0"], "inside the scaled output"),
                (save + ["--scale", "3", "--pixel", "0", str(HEIGHT * 3)], "inside the scaled output"),
                (["--headless", "--data-graphs", folder], folder),
            ]:
                with self.subTest(args=args), redirect_stderr(io.StringIO()) as output:
                    with self.assertRaises(SystemExit):
                        preview.main(args)
                    self.assertIn(message, output.getvalue())
            self.assertFalse(new.exists())
            launch.assert_not_called()


class FrameGraphTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            sdk = str(preview.hive_path(preview.sdk_root()))
        except SystemExit as exc:
            if os.environ.get("NIL_SDK"):
                raise
            raise unittest.SkipTest(str(exc)) from exc
        sys.path.insert(0, sdk)
        cls.addClassCleanup(sys.path.remove, sdk)
        from hive.data import DataGraph
        cls.graph = DataGraph

    def test_headless_snapshots_the_checked_bytes_and_tracks_rows_across_runs(self):
        first = tga(2)
        second = bytearray(first)
        second[-1] ^= 1
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(io.StringIO()) as output:
            root = Path(folder)
            (root / "artifacts").mkdir()
            frame = root / "artifacts/live.tga"
            captures = root / "my graphs"
            session = Mock(done=False, status=0, generation=1, pid=99)
            session.read.side_effect = [{"event": "waiting", "run": i} for i in (1, 2)]
            session.stop.side_effect = lambda: setattr(session, "done", True)
            session.request_rerun.side_effect = lambda **_: frame.write_bytes(second)
            frame.write_bytes(first)
            with patch.object(preview, "ROOT", root), patch.object(preview.signal, "signal"), \
                    patch.object(preview, "launch") as launch:
                launch.return_value.__enter__.return_value = session
                self.assertEqual(preview.main([
                    "--headless", "--play", "--frames", "2", "--scale", "2",
                    "--data-graphs", str(captures), "--pixel", "1023", "575",
                ]), 0)
            events = [json.loads(line) for line in output.getvalue().splitlines()]
            a, b = [e["data_graph"] for e in events if e["event"] == "frame"]
            self.assertNotIn("diff", a)
            self.assertEqual(b["previous_sha256"], a["sha256"])
            self.assertEqual(b["diff"]["total"], 1)
            self.assertEqual(b["diff"]["changed"], [575])
            self.assertFalse(b["diff"]["truncated"])
            for run, record, data in [(1, a, first), (2, b, second)]:
                path = captures / f"g1-r{run}.hvd"
                self.assertEqual(Path(record["path"]), path)
                wire = path.read_bytes()
                self.assertEqual(record["wire_bytes"], len(wire))
                self.assertEqual(record["bytes"], len(data) - 18)
                self.assertEqual(record["spans"], 576)
                self.assertEqual(record["payloads"], 2 + run)
                self.assertEqual(record["sha256"], hashlib.sha256(wire).hexdigest())
                graph = self.graph.decode(wire, expected=record["sha256"])
                self.assertEqual(graph.raw(), data[18:])
                pixel = record["pixel"]
                self.assertEqual(pixel["span"], 575)
                self.assertEqual(pixel["offset"], len(data) - 21)
                self.assertEqual(pixel["rgb"], data[-3:][::-1].hex())
                offset = pixel["wire_offset"]
                self.assertEqual(wire[offset:offset + 3], data[-3:])

    def test_no_snapshot_on_rejection_incomplete_frame_or_collision(self):
        with tempfile.TemporaryDirectory() as folder:
            frame = Path(folder) / "live.tga"
            graphs = preview.FrameGraphs(Path(folder) / "snapshots")
            session = Mock(pid=99, generation=2)

            def observe(event):
                session.read.return_value = event
                return list(preview.observations(session, frame, 1, graphs=graphs))

            frame.write_bytes(b"partial")
            self.assertEqual(len(observe({"event": "rejected"})), 1)
            self.assertEqual(observe({"event": "waiting", "exitCode": 1})[-1]["event"], "error")
            with self.assertRaises(ValueError):
                observe({"event": "waiting"})
            self.assertEqual(list(graphs.directory.iterdir()), [])
            frame.write_bytes(tga())
            event = observe({"event": "waiting"})[-1]
            path = graphs.directory / "g2-r1.hvd"
            self.assertEqual(Path(event["data_graph"]["path"]), path)
            original = path.read_bytes()
            frame.write_bytes(tga()[:-1] + b"\x02")
            with self.assertRaises(FileExistsError):
                observe({"event": "waiting"})
            self.assertEqual(path.read_bytes(), original)
            session.generation = 3
            next_graph = observe({"event": "waiting"})[-1]["data_graph"]
            self.assertEqual(next_graph["diff"]["changed"], [HEIGHT - 1])
            self.assertEqual(Path(next_graph["path"]).name, "g3-r1.hvd")
            self.assertNotIn("pixel", next_graph)
            frame.write_bytes(tga()[:18] + bytes(WIDTH * HEIGHT * 3))
            diff = observe({"event": "waiting", "run": 2})[-1]["data_graph"]["diff"]
            self.assertEqual(diff, {"total": HEIGHT, "changed": list(range(16)), "truncated": True})


class SessionTests(unittest.TestCase):
    def test_generation_probe_rejection_and_recovery(self):
        session = Session()
        session.event({"event": "ready", "generation": 1, "pid": 321, "compile_ms": 72.4})
        session.event(probe(164))
        session.event({"event": "waiting", "elapsed_ms": 7421})
        self.assertEqual((session.status, session.pid, session.generation), ("Watching", 321, 1))
        self.assertEqual(session.probe, ("centerline", "node 6", "int 164"))
        self.assertEqual((session.compile_ms, session.elapsed_ms), (72.4, 7421))
        session.event({"event": "rejected", "diagnostics": [{"severity": "warning"}, ISSUE]})
        self.assertEqual(session.status, "Edit rejected")
        self.assertEqual(session.probe[-1], "int 164")
        title, message = session.diagnostic
        self.assertIn("erosion.matrix", title)
        self.assertIn("NIL0002", title)
        self.assertIn("byte 453", title)
        self.assertEqual(message, ISSUE["message"])
        session.event(
            {"event": "applied", "changes": ["src/trail.hvb", "src/main.hvb"], "generation": 2}
        )
        self.assertEqual(session.status, "Rendering")
        self.assertIsNone(session.diagnostic)
        self.assertIsNone(session.probe)
        self.assertIsNone(session.elapsed_ms)
        self.assertIn("trail.hvb", session.change)
        session.event(probe(180))
        session.event({"event": "waiting"})
        self.assertEqual(session.probe[-1], "int 180")
        session.event({"event": "stopped", "status": 0})
        self.assertEqual((session.status, session.pid, session.generation), ("Stopped", 321, 2))

    def test_binary_location_legacy_diagnostics_and_plain_error(self):
        session = Session()
        binary = dict(ISSUE, path="main.hvb", function="sail", node=8, start=0)
        session.event({"event": "rejected", "message": json.dumps([binary])})
        for detail in ("main.hvb", "sail", "node 8", "byte 0"):
            self.assertIn(detail, session.diagnostic[0])
        session.event({"event": "probe", "function": "ridges", "line": 18})
        self.assertEqual(session.probe, ("ridges", "line 18", ""))
        session.event({"event": "error", "message": "Could not start the VM"})
        self.assertEqual(session.diagnostic[1], "Could not start the VM")
        session.event({"event": "stopped", "status": 1})
        self.assertEqual(session.diagnostic[1], "Could not start the VM")


@unittest.skipUnless(os.environ.get("DISPLAY"), "requires a test display")
class PreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Keep one Tcl interpreter for key focus and window events across cases.
        cls.app = tk.Tk()
        cls.app.withdraw()
        cls.addClassCleanup(cls.app.destroy)

    def setUp(self):
        self.root = tk.Toplevel(self.app)
        self.addCleanup(self.root.destroy)
        self.view = Preview(self.root)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "stillwater.tga"

    def resize(self, scale):
        self.root.geometry(f"{WIDTH * scale}x{HEIGHT * scale + HEADER + FOOTER}")
        self.root.update()

    def text(self):
        canvas = self.view.canvas
        return " ".join(
            canvas.itemcget(item, "text")
            for item in canvas.find_withtag("ui")
            if canvas.type(item) == "text"
        )

    def test_pinned_image_is_a_snapshot_across_edits_and_resizes(self):
        self.resize(2)
        view = self.view
        view.pin_button.invoke()
        self.assertIsNone(view.delta)
        view.event({"event": "ready", "generation": 1, "run": 1})
        view.event({"event": "waiting"})
        self.path.write_bytes(tga(3))
        view.frame(self.path)
        view.pin_button.invoke()
        self.assertEqual(view.delta.changed, 0)
        view.event({"event": "applied", "generation": 2, "run": 1})
        self.assertIn("0 pixels changed", self.text())
        updated = bytearray(tga())
        updated[18:21] = b"\x03\x02\x01"
        self.path.write_bytes(updated)
        view.event({"event": "waiting"})
        view.frame(self.path)
        self.assertEqual(view.delta.bounds, (0, 0, 1, 1))
        self.assertEqual(view.image.get(0, 0), (1, 2, 3))
        self.assertEqual(view._overlay.get(0, 0), (240, 120, 4))
        self.assertEqual(view._overlay.width(), WIDTH)
        view.canvas.event_generate("<ButtonPress-1>", x=100, y=HEADER + 20)
        view.canvas.event_generate("<B1-Motion>", x=171, y=HEADER + 30)
        view.canvas.event_generate("<ButtonRelease-1>", x=171, y=HEADER + 30)
        self.assertEqual(view._overlay.width(), 170)
        self.resize(1)
        self.assertEqual(view._overlay.width(), 85)
        view.diff_button.invoke()
        self.assertEqual(view._overlay.get(0, 0), (255, 188, 120))
        self.assertNotEqual(view._overlay.get(1, 0), (255, 188, 120))
        view.event({"event": "rejected", "diagnostics": [ISSUE]})
        self.assertIn("Edit rejected", self.text())
        self.assertIn(ISSUE["message"], self.text())
        self.path.write_bytes(b"bad")
        with self.assertRaises(ValueError):
            view.frame(self.path)
        self.assertEqual(view.delta.changed, 1)
        view.pin_button.invoke()
        self.assertIsNone(view.delta)
        self.assertIsNone(view._reference)
        self.assertFalse(view.canvas.find_withtag("comparison"))
        self.assertEqual(view.image.get(0, 0), (1, 2, 3))

    def test_startup_reference_and_keyboard_comparison(self):
        self.resize(1)
        view = self.view
        view.pin(tga(), "original.tga")
        self.assertIsNone(view.delta)
        view.frame(self.path, data=tga(2))
        self.assertEqual(view.delta.changed, 0)
        self.root.update()
        self.root.focus_force()
        self.root.update()
        self.root.event_generate("<KeyPress-d>")
        self.assertTrue(view._changes_only)
        self.root.event_generate("<KeyPress-p>")
        self.assertIsNone(view.delta)
        self.assertFalse(view._changes_only)
        edge = 0
        for button in (view._camera_group[-1], view.pin_button, view.diff_button,
                       view.play_button, view.render_button):
            self.assertGreaterEqual(button.winfo_x(), edge)
            edge = button.winfo_x() + button.winfo_width()
            self.assertLessEqual(edge, WIDTH)

    def test_play_advances_only_after_frame_and_can_pause_in_flight(self):
        self.resize(1)
        view = self.view
        sent = []
        view.set_renderer(lambda *args: sent.append(args))
        view.event({"event": "ready", "generation": 1, "run": 1})
        view.play_button.invoke()
        self.assertFalse(view.playing)
        view.event({"event": "waiting"})
        view.frame(self.path, data=tga())
        self.root.focus_force()
        self.root.update()
        self.root.event_generate("<KeyPress-space>")
        self.assertEqual(sent, [(4568, 0)])
        self.assertTrue(view.playing)
        self.assertEqual(view.seed.get(), "37")
        view.event({"event": "rerun", "run": 2})
        self.assertEqual(view.seed.get(), "4568")
        view.event({"event": "waiting"})
        self.root.update()
        self.assertEqual(len(sent), 1)
        with patch.object(preview_ui, "HOLD_MS", 0):
            view.frame(self.path, data=tga())
            self.root.update()
        self.assertEqual(sent, [(4568, 0), (9719, 0)])
        self.assertFalse(view.editable)
        view.play_button.invoke()
        self.assertFalse(view.playing)
        view.event({"event": "rerun", "run": 3})
        view.event({"event": "waiting"})
        view.frame(self.path, data=tga())
        self.assertEqual(view.seed.get(), "9719")
        self.assertIsNone(view._play_timer)
        self.assertTrue(view.editable)

    def test_play_preserves_edits_and_pauses_on_rejection_or_hide(self):
        self.resize(2)
        view = self.view
        sent = []
        view.set_renderer(lambda *args: sent.append(args))
        view.event({"event": "ready", "generation": 1, "run": 1})
        view.event({"event": "waiting"})
        view.frame(self.path, data=tga())
        view.camera.set("-42")
        view.play_button.invoke()
        self.assertEqual(sent, [(37, -42)])
        view.event({"event": "rerun", "run": 2})
        view.event({"event": "waiting"})
        view.frame(self.path, data=tga())
        self.assertIsNotNone(view._play_timer)
        view.seed.set("81")
        self.assertFalse(view.playing)
        self.assertIsNone(view._play_timer)
        view.play_button.invoke()
        self.assertEqual(sent[-1], (81, -42))
        view.event({"event": "rerun", "run": 3})
        view.event({"event": "waiting"})
        view.frame(self.path, data=tga())
        self.root.withdraw()
        self.root.update()
        self.assertFalse(view.playing)
        self.assertIsNone(view._play_timer)
        self.root.deiconify()
        self.root.update()
        view.play_button.invoke()
        self.assertEqual(sent[-1], (next_seed(81), -42))
        view.event({"event": "rerun_rejected", "message": "edit in progress"})
        self.assertFalse(view.playing)
        self.assertEqual(view.seed.get(), "81")
        self.assertIn("edit in progress", self.text())
        view.play_button.invoke()
        view.event({"event": "rejected", "diagnostics": [ISSUE]})
        self.assertFalse(view.playing)
        self.assertIn(ISSUE["message"], self.text())

    def test_state_survives_rerun_and_rejected_edit(self):
        self.resize(2)
        slot = "relief::ridge_offset"
        receipt = {"preserved": 5, "added": [{"name": slot, "type": "i32"}]}
        self.view.event({"event": "applied", "generation": 2, "state": receipt})
        self.view.event(probe(164))
        self.assertIn("5 kept  + relief::ridge_offset (i32)", self.text())
        self.view.event({"event": "rerun", "run": 2})
        self.assertIn(slot, self.text())
        self.view.event({"event": "rejected", "slot": slot, "reason": "global_type_changed",
                         "message": "Cannot change i32 to i64"})
        self.assertIn("State  ·  relief::ridge_offset", self.text())
        self.assertIn("5 kept", self.text())
        self.resize(1)
        self.assertIn("5 kept  +1", self.text())
        self.view.event({"event": "applied", "generation": 3, "state": {"preserved": 6, "added": []}})
        self.assertIn("6 kept", self.text())
        self.assertNotIn(slot, self.text())

    def test_keyboard_render_and_acknowledgement(self):
        sent = []
        self.resize(1)
        self.view.set_renderer(lambda seed, camera: sent.append((seed, camera)))
        self.assertFalse(self.view.render())
        self.view.event({"event": "ready", "generation": 1, "run": 1, "pid": 99})
        self.assertFalse(self.view.editable)
        self.view.event(probe(164))
        self.view.event({"event": "waiting"})
        self.view.frame(self.path, data=tga())
        previous = self.view.image
        self.root.focus_force()
        self.root.update()
        for key in ("bracketright", "Left", "Return", "Return"):
            self.root.event_generate(f"<KeyPress-{key}>")
        self.root.update()
        self.assertEqual(sent, [(38, -8)])
        self.assertFalse(self.view.editable)
        self.assertFalse(self.view.render())
        self.view.event({"event": "rerun", "generation": 1, "run": 2, "pid": 99, "compile_ms": 0})
        self.assertEqual((self.view.frame_generation, self.view.frame_run), (1, 1))
        self.assertIn("Showing gen 1", self.text())
        self.assertIs(self.view.image, previous)
        self.assertIsNone(self.view.session.probe)
        self.assertEqual(self.view.session.compile_ms, 0)
        self.view.event(probe(180))
        self.assertFalse(self.view.editable)
        self.view.event({"event": "waiting", "elapsed_ms": 500})
        self.view.frame(self.path, data=tga())
        self.assertEqual((self.view.frame_generation, self.view.frame_run), (1, 2))
        self.assertEqual(self.view.session.pid, 99)
        self.assertIn("int 180", self.text())
        self.assertTrue(self.view.editable)
        self.view.event({"event": "applied", "generation": 2, "run": 1})
        self.assertFalse(self.view.editable)
        self.assertEqual(self.view.session.run, 1)
        self.view.event({"event": "waiting"})
        self.view.event({"event": "rejected", "diagnostics": [ISSUE]})
        self.assertFalse(self.view.render())

    def test_bounded_fields_and_rejected_rerun(self):
        sent = []
        self.resize(2)
        self.view.set_renderer(lambda seed, camera: sent.append((seed, camera)))
        self.view.event({"event": "ready", "generation": 1, "run": 1})
        self.view.event({"event": "waiting"})
        self.view.frame(self.path, data=tga())
        old = self.view.image
        for seed, camera in [("", "0"), ("-1", "0"), ("10000", "0"), ("7", "-129"),
                             ("7", "129"), ("7", "1.5"), ("7", "-")]:
            self.view.seed.set(seed)
            self.view.camera.set(camera)
            self.assertFalse(self.view.render())
            self.assertIn("0–9999", self.text())
        self.view.seed.set("9999")
        self.view.camera.set("-128")
        self.view._seed_group[3].invoke()
        self.view._camera_group[1].invoke()
        self.view.render_button.invoke()
        self.assertEqual(sent, [(9999, -128)])
        self.view.event({"event": "applied", "generation": 2, "run": 1})
        self.view.event({"event": "rerun_rejected", "message": "source changed before rerun"})
        self.assertFalse(self.view.editable)
        self.assertIs(self.view.image, old)
        self.assertIn("source changed before rerun", self.text())
        self.view.event({"event": "waiting"})
        self.view.frame(self.path, data=tga())
        self.assertTrue(self.view.render())
        self.assertEqual(sent, [(9999, -128), (9999, -128)])
        self.view.event({"event": "rerun_rejected"})
        self.assertTrue(self.view.editable)

        def busy(*_):
            raise RuntimeError("wait for a frame boundary")

        self.view.set_renderer(busy)
        self.assertFalse(self.view.render())
        self.assertIn("wait for a frame boundary", self.text())
        self.view.event({"event": "stopped", "status": 0})
        self.assertFalse(self.view.editable)

    def test_crisp_resize_and_missing_or_malformed_replacement(self):
        self.view.event({"event": "ready", "pid": 42, "generation": 1})
        self.view.event(probe(164))
        self.view.event({"event": "waiting"})
        for source_scale in (1, 2, 3):
            self.path.write_bytes(tga(source_scale))
            self.view.frame(self.path)
            for scale in (1, 2):
                self.resize(scale)
                image = self.view.image
                self.assertEqual((image.width(), image.height()), (WIDTH * scale, HEIGHT * scale))
                self.assertEqual(image.get(scale - 1, scale - 1), (240, 120, 4))
                self.assertEqual(image.get(scale, 0), (10, 32, 0))
                self.assertEqual(image.get(image.width() - 1, image.height() - 1), (1, 144, 255))
        previous = self.view.image
        for text in ("Watching", "42", "centerline", "node 6", "int 164"):
            self.assertIn(text, self.text())
        self.view.event({"event": "rejected", "diagnostics": [ISSUE]})
        self.resize(2)
        for text in ("Edit rejected", "erosion.matrix", "byte 453", "Showing gen 1", ISSUE["message"]):
            self.assertIn(text, self.text())
        self.assertIs(self.view.image, previous)
        self.view.event({"event": "applied", "generation": 2, "changes": ["terrain/trail.hvb"]})
        self.view.event(probe(180))
        self.view.event({"event": "waiting"})
        self.path.write_bytes(b"partial")
        with self.assertRaises(ValueError):
            self.view.frame(self.path)
        self.path.unlink()
        with self.assertRaises(OSError):
            self.view.frame(self.path)
        self.assertIs(self.view.image, previous)
        self.assertEqual(self.view.frame_generation, 1)
        self.assertIn("Showing gen 1", self.text())
        self.path.write_bytes(tga())
        self.view.frame(self.path)
        self.assertEqual(self.view.frame_generation, 2)
        self.assertIn("int 180", self.text())
        self.assertNotIn(ISSUE["message"], self.text())


if __name__ == "__main__":
    unittest.main()
