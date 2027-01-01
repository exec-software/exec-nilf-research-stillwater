# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Drive the stroke studio through Tk and check the resulting graph and capture."""

import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_pixel_session
from test_pixel_session import pixel
from track_session import open_session, request

if __package__:
    from . import tk_test_support
else:
    import tk_test_support


@unittest.skipUnless(os.environ.get("DISPLAY"), "requires a test display")
class StudioTests(unittest.TestCase):
    fixture = test_pixel_session.PixelSession.fixture
    with_background = test_pixel_session.PixelSession.with_background

    @classmethod
    def setUpClass(cls):
        try:
            cls.app = tk_test_support.application()
        except ImportError as error:
            raise unittest.SkipTest("requires Tk") from error

    def setUp(self):
        import tkinter as tk
        from stroke_studio import Studio

        test_pixel_session.PixelSession.setUp(self)
        pin = self.with_background()
        self.live = self.enterContext(open_session(self.capture, expected=pin, pixels=True))
        self.root = tk.Toplevel(self.app)
        self.addCleanup(self.root.destroy)
        self.ui = Studio(self.root, self.live, record=1, output=self.output, scale=1)
        self.root.update()

    def test_click_reveals_hidden_stroke_and_shift_click_selects_it(self):
        canvas = self.ui.canvas
        canvas.event_generate("<Button-1>", x=12, y=34)
        self.assertEqual(pixel(self.live, 12, 34)["record"], 1)
        self.assertEqual(pixel(self.live)["record"], 0)
        self.assertEqual(self.ui.picture.get(12, 34), (189, 152, 144))
        self.assertEqual(self.ui.picture.get(378, 170), (17, 17, 17))
        canvas.event_generate("<Shift-Button-1>", x=378, y=170)
        self.assertEqual((self.ui.record, self.live.revision), (0, 1))
        canvas.focus_force()
        self.root.update()
        canvas.event_generate("<KeyPress-Down>")
        self.assertIsNone(pixel(self.live)["record"])
        self.assertEqual(pixel(self.live, 378, 171)["record"], 0)
        row = request(self.live, dict(op="inspect", record=0))
        self.assertEqual((row["cue"], row["right"], row["writer"]), ("x=378 y=171 ×001 #111111", 2736, None))
        panel = self.ui.panel
        self.assertIn(row["cue"], [panel.itemcget(item, "text") for item in panel.find_all()
                                   if panel.type(item) == "text"])

    def test_reference_buttons_and_history_restore_recorded_writer(self):
        original = pixel(self.live)
        self.ui.buttons["edited"].invoke()
        edited = pixel(self.live, 378, 171)
        self.assertEqual(edited["writer"]["visits"], "edited")
        self.assertIsNone(pixel(self.live)["record"])
        self.ui.buttons["undo"].invoke()
        self.assertEqual(pixel(self.live), original)
        self.ui.buttons["redo"].invoke()
        self.assertEqual(pixel(self.live, 378, 171), edited)
        self.ui.buttons["before"].invoke()
        self.assertEqual(pixel(self.live), original)
        self.assertFalse(self.output.exists())

    def test_redraws_reuse_the_color_picker_binding(self):
        panel = self.ui.panel
        binding = panel.tag_bind("color", "<Button-1>")
        self.assertTrue(binding)
        for op in ("edited", "undo", "redo", "before"):
            self.ui.buttons[op].invoke()
        self.assertEqual(panel.tag_bind("color", "<Button-1>"), binding)
        left, top, _, _ = panel.bbox("color")
        with patch("stroke_studio.colorchooser.askcolor", return_value=((18, 52, 86), "#123456")) as choose:
            panel.event_generate("<Motion>", x=left + 8, y=top + 8)
            panel.event_generate("<Button-1>", x=left + 8, y=top + 8)
            choose.assert_called_once()
        self.assertEqual(self.ui.picture.get(378, 170), (18, 52, 86))
        self.assertEqual(pixel(self.live)["rgb"], "123456")
        self.assertEqual(request(self.live, dict(op="inspect", record=1))["cue"], "x=378 y=170 ×001 #123456")

    def test_freeze_publishes_the_displayed_revision(self):
        from hive.provenance import Provenance

        self.ui.canvas.event_generate("<Button-1>", x=0, y=287)
        self.assertEqual(pixel(self.live, 0, 287)["rgb"], "bd9890")
        self.assertEqual(self.ui.picture.get(0, 287), (189, 152, 144))
        self.assertEqual(self.ui.zoom.get(0, self.ui.zoom.height() - 1), (189, 152, 144))
        self.assertLessEqual(self.ui.panel.bbox("all")[3], self.ui.panel.winfo_height())
        self.assertFalse(self.output.exists())
        expected = self.folder / "expected.hva"
        receipt = self.live.freeze(expected, expected_revision=1)
        self.ui.buttons["freeze"].invoke()
        self.assertEqual(self.live.revision, 1)
        self.assertEqual(self.ui.buttons["freeze"].cget("state"), "disabled")
        self.assertEqual(self.output.read_bytes(), expected.read_bytes())
        with Provenance.open(self.output, expected=receipt["root_sha256"]) as book:
            view = book.view("preview-frame")
            moved = view.pixel(0, 0, 287)
            self.assertEqual((moved.value, view.pixel(0, 378, 170).value), ("bd9890", "111111"))
            self.assertEqual(book.trace("preview-frame", moved)["status"], "unknown")
            self.assertEqual(book.view("edited-cues").text(1, 0, 24).value, "x=000 y=287 ×001 #bd9890")
            self.assertEqual(book.view("edited-audio").sample(64, 1).value, 287*16)


if __name__ == "__main__":
    unittest.main()
