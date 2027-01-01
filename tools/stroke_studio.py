# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Move a recorded stroke and inspect its live pixels, UTF-8 cue and stereo samples."""

import argparse
from pathlib import Path
import sys
import tkinter as tk
from tkinter import colorchooser, filedialog

sys.path.insert(0, str(Path(__file__).resolve().parent))
from frame_io import WIDTH, HEIGHT
from motion_tracks import FRAMES, RECORD, STEREO, load_library
from preview_ui import AMBER, MATTE, MINT, MUTED, PANEL, RULE, SALMON, TEXT, _rgb
from track_session import SOURCE, open_session, request

SANS = "DejaVu Sans"
MONO = "DejaVu Sans Mono"
HINT = "Click to move    ·    Shift-click to pick    ·    Arrows to nudge    ·    [ ] select stroke    ·    − + width"


class Studio:
    def __init__(self, root, live, *, record, output=None, scale=2):
        self.root, self.live, self.record = root, live, record
        self.output, self.scale = output, scale
        self.count = live.view(SOURCE).size // RECORD.size
        if not 0 <= record < self.count:
            raise ValueError(f"choose a record from 0 to {self.count - 1}")
        root.title("Stillwater  ·  Stroke editor")
        root.configure(bg=MATTE)
        root.resizable(False, False)
        width = WIDTH * scale
        header = tk.Frame(root, bg=PANEL)
        header.pack(fill="x")
        tk.Label(header, text="Stillwater", bg=PANEL, fg=TEXT, font=(SANS, -21, "bold")).pack(
            side="left", padx=(18, 10), pady=13)
        tk.Label(header, text="Stroke editor", bg=PANEL, fg=MUTED, font=(SANS, -14)).pack(side="left")
        actions = header if scale == 2 else tk.Frame(root, bg=PANEL)
        if actions != header:
            actions.pack(fill="x", pady=(0, 8))
        self.buttons = {}
        for op in ("freeze", "redo", "undo", "edited", "before"):
            btn = tk.Button(actions, text=op.capitalize(), cursor="hand2", font=(SANS, -13, "bold"),
                            command=lambda op=op: self.action(op), bd=0, highlightthickness=1,
                            highlightcolor=AMBER, highlightbackground=PANEL, padx=12, pady=6,
                            bg=MINT if op == "freeze" else RULE, fg=MATTE if op == "freeze" else TEXT,
                            activebackground=AMBER, activeforeground=MATTE, disabledforeground=MUTED)
            btn.pack(side="right", padx=(0, 16 if op in ("freeze", "undo") else 4))
            self.buttons[op] = btn
        self.revision = tk.Label(header, bg=PANEL, fg=MINT, font=(MONO, -12, "bold"))
        self.revision.pack(side="right", padx=18)
        self.canvas = tk.Canvas(root, width=width, height=HEIGHT * scale, bg=MATTE,
                                highlightthickness=0, cursor="crosshair")
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self.place)
        self.canvas.bind("<Shift-Button-1>", self.pick)
        self.panel = tk.Canvas(root, width=width, height=136 if scale == 2 else 246,
                               bg=PANEL, highlightthickness=0)
        self.panel.pack()
        self.panel.tag_bind("color", "<Button-1>", self.color)
        self.panel.tag_bind("color", "<Enter>", lambda e: self.panel.configure(cursor="hand2"))
        self.panel.tag_bind("color", "<Leave>", lambda e: self.panel.configure(cursor=""))

        self.help = HINT if scale == 2 else ("Click to move    ·    Shift-click to pick    ·    Arrows to nudge\n"
                                             "[ ] select stroke    ·    − + width")
        self.hint = tk.Label(root, bg=MATTE, fg=MUTED, font=(SANS, -12), pady=9, wraplength=width - 20)
        self.hint.pack(fill="x")
        for key, dx, dy in (("Up", 0, -1), ("Down", 0, 1), ("Left", -1, 0), ("Right", 1, 0)):
            root.bind("<" + key + ">", lambda e, a=dx, b=dy: self.move(self.x + a, self.y + b))
        for key, delta in (("bracketleft", -1), ("bracketright", 1)):
            root.bind("<" + key + ">", lambda e, d=delta: self.select((self.record + d) % self.count))
        for key, delta in (("minus", -1), ("plus", 1), ("equal", 1)):
            root.bind("<" + key + ">", lambda e, d=delta: self.resize(d))
        for key, op in (("z", "undo"), ("y", "redo"), ("s", "freeze")):
            root.bind("<Control-" + key + ">", lambda e, op=op: self.buttons[op].invoke())
        self.buttons["undo"].configure(state="disabled")
        self.buttons["redo"].configure(state="disabled")
        self.draw()

    def action(self, op, **fields):
        path = self.output
        if op in ("before", "edited"):
            fields["source"], op = op, "bind"
        if op == "freeze" and path is None:
            path = filedialog.asksaveasfilename(parent=self.root, title="Freeze to a new file", confirmoverwrite=False,
                                                defaultextension=".hva", filetypes=[("Capture", "*.hva")])
            if not path:
                return
        try:
            result = request(self.live, dict(op=op, revision=self.live.revision, **fields), path)
        except FileExistsError:
            self.hint.configure(text="File exists. Freeze requires a new file.", fg=SALMON)
            return
        except (OSError, RuntimeError, ValueError) as error:
            self.hint.configure(text=str(error), fg=SALMON)
            return
        if op == "freeze":
            self.hint.configure(text=f"Saved {Path(path).name}   ·   {result['root_sha256'][:16]}", fg=MINT)
            if self.output:
                self.buttons["freeze"].configure(state="disabled")
            return
        for key in ("undo", "redo"):
            self.buttons[key].configure(state="normal" if result[key] else "disabled")
        self.draw()

    def select(self, index):
        self.record = index
        self.draw()

    def pick(self, event):
        result = request(self.live, dict(op="pixel", x=event.x // self.scale, y=event.y // self.scale))
        if result["record"] is None:
            self.hint.configure(text="Background pixel. Shift-click a visible stroke to select it.", fg=AMBER)
        else:
            self.select(result["record"])

    def place(self, event):
        self.move(event.x // self.scale, event.y // self.scale)

    def move(self, x, y):
        x, y = min(max(x, 0), WIDTH - self.width), min(max(y, 0), HEIGHT - 1)
        if (x, y) != (self.x, self.y):
            self.action("edit", record=self.record, x=x, y=y)

    def resize(self, delta):
        if 1 <= self.width + delta <= WIDTH - self.x:
            self.action("edit", record=self.record, width=self.width + delta)

    def color(self, event):
        _, value = colorchooser.askcolor(f"#{self.rgb:06x}", parent=self.root, title="Stroke color")
        if value and int(value[1:], 16) != self.rgb:
            self.action("edit", record=self.record, rgb=int(value[1:], 16))

    def draw(self):
        info = request(self.live, dict(op="inspect", record=self.record))
        raw = self.live.view(SOURCE).read(self.record * RECORD.size, RECORD.size)
        self.x, self.y, self.width, self.rgb = RECORD.unpack(raw)
        x, y, scale = self.x, self.y, self.scale
        first = request(self.live, dict(op="pixel", x=x, y=y))
        self.hint.configure(text=self.help, fg=MUTED)
        self.revision.configure(text=f"REV {self.live.revision:03}")
        self.canvas.delete("all")
        self.panel.delete("all")
        frame = self.live.view("before-frame").frame(0).raw()
        source = tk.PhotoImage(master=self.root, data=_rgb(WIDTH, HEIGHT, frame), format="ppm")
        self.picture = source.zoom(scale) if scale > 1 else source
        self.canvas.create_image(0, 0, anchor="nw", image=self.picture)
        # Center the reticle on the first pixel without painting over the selection.
        cx, cy = x * scale + scale // 2, y * scale + scale // 2
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            for weight, paint in ((4, MATTE), (2, TEXT)):
                self.canvas.create_line(cx + 5 * dx, cy + 5 * dy, cx + 14 * dx, cy + 14 * dy,
                                        fill=paint, width=weight)
        left, top = min(max(0, x - 6), WIDTH - 13), min(max(0, y - 4), HEIGHT - 9)
        crop = tk.PhotoImage(master=self.root)
        crop.tk.call(crop, "copy", source, "-from", left, top, left + 13, top + 9, "-zoom", 12, 12)
        self.zoom = crop
        self.panel.create_image(16, 14, anchor="nw", image=crop)
        px, py = 16 + (x - left) * 12, 14 + (y - top) * 12
        self.panel.create_rectangle(px - 1, py - 1, px + 13, py + 13, outline=TEXT, width=2)
        self.details(info, first)
        self.samples(info)

    def label(self, x, y, value, color=MUTED, size=13, *, bold=False, mono=False):
        self.panel.create_text(x, y, text=value, anchor="w", fill=color,
                               font=(MONO if mono else SANS, -size, "bold" if bold else "normal"))

    def details(self, info, first):
        self.label(192, 25, f"STROKE  {self.record:03}", MINT, 13, bold=True, mono=True)
        owner = first["record"]
        visibility = "First pixel visible" if owner == self.record else f"Under stroke {owner}"
        self.label(315, 25, visibility, MUTED, 12)
        self.label(192, 53, info["cue"], TEXT, 16, mono=True)
        writer = info["writer"]
        evidence = (f"{writer['visits'].capitalize()} recording   ·   Visit {writer['hit']}"
                    if writer else "Scratch edit   ·   No recorded writer")
        self.label(192, 80, evidence, MUTED if writer else AMBER)
        self.panel.create_rectangle(192, 99, 213, 116, fill=f"#{self.rgb:06x}", outline=RULE, tags="color")
        self.panel.create_text(222, 108, text="Change color", anchor="w", fill=TEXT,
                               font=(SANS, -12), tags="color")

    def samples(self, info):
        audio = self.live.view("before-audio")
        start = audio.sample(self.record * FRAMES, 0).offset
        samples = list(STEREO.iter_unpack(audio.read(start, FRAMES * STEREO.size)))
        left, top = (544, 25) if self.scale == 2 else (16, 147)
        self.label(left, top, "STEREO   /   64 SAMPLES", MUTED, 12, bold=True, mono=True)
        for c, (channel, color) in enumerate((("left", MINT), ("right", AMBER))):
            y = top + 37 + c * 39
            self.label(left, y, f"{channel[0].upper()}  {info[channel]:4}", color, 15, bold=True, mono=True)
            self.panel.create_line(left + 95, y, left + 453, y, fill=RULE)
            self.panel.create_line([(left + 95 + i * 358 / (FRAMES - 1), y - 16 * v[c] / 8192)
                                    for i, v in enumerate(samples)], fill=color, width=2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--expect-root", required=True, help="trusted capture root SHA-256")
    parser.add_argument("--hive", type=Path, help="SDK hive.zip")
    parser.add_argument("--record", type=int, default=166, help="initial zero-based stroke index")
    parser.add_argument("-o", "--output", type=Path, help="optional new path for one explicit freeze")
    args = parser.parse_args()
    try:
        load_library(args.hive)
        with open_session(args.capture, expected=args.expect_root, pixels=True) as live:
            root = tk.Tk()
            scale = 2 if root.winfo_screenwidth() >= 1040 and root.winfo_screenheight() >= 880 else 1
            Studio(root, live, record=args.record, output=args.output, scale=scale)
            root.mainloop()
    except (ImportError, OSError, RuntimeError, ValueError, tk.TclError) as error:
        parser.exit(1, f"stroke_studio: {error}\n")


if __name__ == "__main__":
    main()
