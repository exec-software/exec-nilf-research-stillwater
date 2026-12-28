# Copyright (C) MMVIII - MMXXVI Execute Software.  All rights reserved.
"""Tk view of a Stillwater session. All methods run on the Tk thread."""

from __future__ import annotations

import json
import struct
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from tkinter import font

if __package__:
    from .frame_io import HEIGHT, WIDTH, compare_frames, read_frame
    from .playback import next_seed
else:
    from frame_io import HEIGHT, WIDTH, compare_frames, read_frame
    from playback import next_seed

HEADER, CONTROLS = 48, 50
FOOTER = CONTROLS + 84
HOLD_MS = 750
PANEL, MATTE, RULE = "#151c29", "#0c111c", "#30394a"
TEXT, MUTED, AMBER, MINT, SALMON = "#f1f4fa", "#a5b2c8", "#ffbc78", "#75dcc4", "#ff9986"


def read_tga(path: Path) -> tuple[int, int, bytes]:
    """Read only the bounded, uncompressed, top-left 24-bit TGA written by Stillwater."""
    return _ppm(read_frame(path))


def _ppm(data):
    width, height = struct.unpack_from("<HH", data, 12)
    return width, height, _rgb(width, height, data[18:])


def _rgb(width, height, bgr):
    pixels = bytearray(bgr)
    # Tk's binary PPM reader expects RGB instead of TGA's BGR.
    pixels[0::3], pixels[2::3] = pixels[2::3], pixels[0::3]
    return f"P6\n{width} {height}\n255\n".encode("ascii") + pixels


def _text(value):
    return " ".join(str(value).split())


def _probe(event):
    name = _text(event.get("function") or "Source")
    key = event.get("root")
    if key is None:
        return name, f"line {event.get('line', '—')}", ""
    node = next((n for n in event.get("nodes", ()) if len(n) >= 2 and n[0] == key), None)
    detail = _text(" ".join(map(str, node[1:]))) if node else ""
    return name, f"node {key}", detail


def _diagnostic(event):
    """Prefer structured compiler diagnostics, including binary node locations."""
    message = event.get("message") or "The session could not continue."
    if event.get("slot"):
        return f"State  ·  {_text(event['slot'])}", _text(message)
    diagnostics = event.get("diagnostics")
    if not diagnostics and isinstance(message, str) and message.lstrip().startswith("["):
        try:
            diagnostics = json.loads(message)
        except ValueError:
            pass
    issues = [d for d in diagnostics or () if isinstance(d, dict)]
    issue = next((d for d in issues if d.get("severity") == "error"), issues[0] if issues else event)
    parts = []
    if issue.get("code"):
        parts.append(_text(issue["code"]))
    if issue.get("path"):
        parts.append(Path(issue["path"]).name)
    if issue.get("function"):
        parts.append(_text(issue["function"]))
    if issue.get("node") is not None:
        parts.append(f"node {issue['node']}")
    if issue.get("line") is not None:
        location = f"line {issue['line']}"
        if issue.get("column") is not None:
            location += f", column {issue['column']}"
        parts.append(location)
    elif issue.get("start") is not None:
        parts.append(f"byte {issue['start']}")
    return "  ·  ".join(parts) or "Session diagnostic", _text(issue.get("message") or message)


def _duration(value):
    return f"{value:.0f} ms" if value < 1000 else f"{value / 1000:.2f} s"


def _state_summary(receipt, compact=False):
    kept = receipt["preserved"]
    added = receipt["added"]
    count = receipt.get("added_count", len(added))
    summary = f"{kept} kept"
    if not count:
        return summary
    if compact or not added:
        return f"{summary}  +{count}"
    first = added[0]
    extra = f"  +{count - 1} more" if count > 1 else ""
    return f"{summary}  + {_text(first['name'])} ({_text(first['type'])}){extra}"


@dataclass
class Session:
    status: str = "Starting"
    color: str = AMBER
    generation: int | None = None
    run: int | None = None
    pid: int | None = None
    probe: tuple[str, str, str] | None = None
    state: dict | None = None
    diagnostic: tuple[str, str] | None = None
    change: str = ""
    compile_ms: float | None = None
    elapsed_ms: float | None = None

    def event(self, event):
        kind = event.get("event")
        self.generation = event.get("generation", self.generation)
        self.pid = event.get("pid", self.pid)
        if kind in ("ready", "applied", "rerun"):
            if kind != "rerun":
                self.state = event.get("state")
            self.run = event.get("run", 1)
            self.status, self.color = "Rendering", AMBER
            self.probe = self.diagnostic = None
            self.elapsed_ms = self.compile_ms = None
            self.change = ""
        elif kind == "probe":
            self.probe = _probe(event)
        elif kind == "waiting" and not self.diagnostic:
            self.status, self.color = "Watching", MINT
        elif kind in ("rejected", "error"):
            self.status = "Edit rejected" if kind == "rejected" else "Error"
            self.color = SALMON
            self.diagnostic = _diagnostic(event)
        elif kind == "stopped":
            self.status, self.color = "Stopped", MUTED
            if event.get("status"):
                self.status, self.color = f"Exit {event['status']}", SALMON
        if changes := event.get("changes"):
            self.change = Path(changes[0]).name
            if len(changes) > 1:
                self.change += f"  +{len(changes) - 1}"
        self.compile_ms = event.get("compile_ms", self.compile_ms)
        self.elapsed_ms = event.get("elapsed_ms", self.elapsed_ms)


class Preview:
    """A resizable, nearest-neighbour preview with a persistent runtime inspector."""

    def __init__(self, root: tk.Tk, status="Starting", *, seed=37, camera=0, play=False):
        self.root = root
        self.session = Session(status=status)
        self.image = self._source = None
        self._frame = self._reference = self.delta = None
        self._pinned_image = self._highlight = self._overlay = None
        self._split = WIDTH // 2
        self._changes_only = self._dragging = False
        self.playing = play
        self._play_timer = None
        self._scale = 0
        self._size = None
        self.frame_generation = self.frame_run = None
        self.filename = ""
        root.title("Stillwater")
        root.configure(background=MATTE)
        root.minsize(WIDTH, HEIGHT + HEADER + FOOTER)
        # Use the same pixel sizes at any Tk DPI setting. The default window
        # doubles the base grid if there is room for window decorations.
        scale = 2 if root.winfo_screenwidth() >= 1024 and root.winfo_screenheight() >= 760 else 1
        self.canvas = tk.Canvas(
            root,
            width=WIDTH * scale,
            height=HEIGHT * scale + HEADER + FOOTER,
            bg=MATTE,
            highlightthickness=0,
            borderwidth=0,
        )
        self.canvas.pack(fill="both", expand=True)
        self._image_id = self.canvas.create_image(0, 0)
        self._fonts = {}
        for role, base, size, weight in (
            ("title", "TkDefaultFont", 18, "bold"),
            ("step", "TkDefaultFont", 17, "normal"),
            ("body", "TkDefaultFont", 13, "normal"),
            ("label", "TkDefaultFont", 12, "bold"),
            ("mono", "TkFixedFont", 13, "normal"),
            ("code", "TkFixedFont", 14, "bold"),
        ):
            family = font.nametofont(base, root=root).actual("family")
            self._fonts[role] = font.Font(root=root, family=family, size=-size, weight=weight)
        self._make_controls(seed, camera)
        self.canvas.bind("<Configure>", self._resize)
        root.bind("<Unmap>", lambda e: self.pause() if e.widget is root else None)

    def _make_controls(self, seed, camera):
        self.seed = tk.StringVar(self.root, str(seed))
        self.camera = tk.StringVar(self.root, str(camera))
        self._renderer = self._pending = None
        self._active = (seed, camera)
        self._boundary = False
        self._notice = ""
        self._bar = tk.Frame(self.canvas, bg=PANEL)
        self._controls = []

        def button(text, command, *, primary=False):
            widget = tk.Button(
                self._bar, text=text, command=command, font=self._fonts["label" if primary else "step"],
                bg=MINT if primary else "#29364a", fg=MATTE if primary else TEXT,
                activebackground="#9aefdc" if primary else "#3a4e64",
                activeforeground=MATTE if primary else TEXT, disabledforeground="#8191a8",
                relief="flat", borderwidth=0, cursor="hand2", padx=0, pady=0,
                highlightthickness=1, highlightcolor=AMBER, highlightbackground=PANEL,
            )
            self._controls.append(widget)
            return widget

        def stepper(name, value, step, left, right):
            label = tk.Label(self._bar, text=name, font=self._fonts["label"], bg=PANEL, fg=MUTED)
            entry = tk.Entry(
                self._bar, textvariable=value, font=self._fonts["code"], justify="center",
                bg=MATTE, fg=TEXT, insertbackground=TEXT, disabledbackground=MATTE,
                disabledforeground=MUTED, relief="flat", borderwidth=0, highlightthickness=1,
                highlightcolor=MINT, highlightbackground=RULE, selectbackground="#31556a",
            )

            def select(_event):
                self.pause()
                entry.selection_range(0, "end")

            entry.bind("<FocusIn>", select)
            self._controls.append(entry)
            return (label, button(left, lambda: self._step(value, -step)), entry,
                    button(right, lambda: self._step(value, step)))

        self._seed_group = stepper("SEED", self.seed, 1, "−", "+")
        self._camera_group = stepper("CAMERA", self.camera, 8, "←", "→")
        self.render_button = button("Render  ↵", self.render, primary=True)
        self.play_button = button("Play seeds", self.toggle_play, primary=True)
        self.pin_button = button("Pin frame", self.toggle_pin, primary=True)
        self.diff_button = button("Changes", self.toggle_changes, primary=True)
        self._hint = tk.Label(self._bar, font=self._fonts["body"], bg=PANEL, fg=MUTED, anchor="e")
        for value in (self.seed, self.camera):
            value.trace_add("write", self._edit)
        for key, value, step in (("bracketleft", self.seed, -1), ("bracketright", self.seed, 1),
                                 ("Left", self.camera, -8), ("Right", self.camera, 8)):
            self.root.bind(f"<{key}>", lambda e, v=value, n=step: self._key(e, v, n))
        for key in ("Return", "KP_Enter"):
            self.root.bind(f"<{key}>", lambda _: self.render())
        for key, action in (("p", self.toggle_pin), ("d", self.toggle_changes),
                            ("space", self.toggle_play)):
            self.root.bind(f"<{key}>", lambda e, fn=action: self._shortcut(e, fn))
        self.canvas.bind("<Button-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._release)
        self._sync_controls()

    def _place_controls(self, width, top):
        self._bar.place(x=0, y=top, width=width, height=CONTROLS - 1)
        compact = width < 890
        x = 8 if compact else 16
        for group, label in ((self._seed_group, 38), (self._camera_group, 60)):
            for widget, size in zip(group, (label, 22, 42, 22) if compact else (label + 9, 32, 64, 32)):
                widget.place(x=x, y=9, width=size, height=32)
                x += size
            x += 6 if compact else 20
        right = width - (70 if compact else 126)
        self.render_button.configure(text="Render" if compact else "Render  ↵")
        self.render_button.place(x=right, y=8, width=62 if compact else 110, height=34)
        right -= 54 if compact else 120
        self.play_button.place(x=right, y=8, width=50 if compact else 112, height=34)
        self._compact = compact
        self._sync_comparison()
        self._sync_play()
        for widget in (self.pin_button, self.diff_button):
            size = 45 if compact else 93
            widget.place(x=x, y=8, width=size, height=34)
            x += size + (4 if compact else 8)
        available = right - x - 12
        if available >= 115:
            hint = "[ ]  Seed ±1       ← →  Camera ±8" if available >= 225 else "Space  Play / pause"
            self._hint.configure(text=hint)
            self._hint.place(x=x, y=9, width=available, height=32, anchor="nw")
        else:
            self._hint.place_forget()

    def set_renderer(self, request):
        self._renderer = request
        self._sync_controls()

    def _sync_play(self):
        compact = getattr(self, "_compact", False)
        enabled = self.playing or (self.editable and None not in self._values())
        self.play_button.configure(
            text="Pause" if self.playing else ("Play" if compact else "▶  Play seeds"),
            state="normal" if enabled else "disabled",
            bg=AMBER if self.playing else "#243246", fg=MATTE if self.playing else MINT,
            activebackground="#ffd096" if self.playing else "#31556a",
            activeforeground=MATTE if self.playing else MINT,
        )

    def _cancel_tick(self):
        if self._play_timer is not None:
            self.root.after_cancel(self._play_timer)
            self._play_timer = None

    def pause(self):
        self._cancel_tick()
        if self.playing:
            self.playing = False
            self._sync_play()

    def toggle_play(self):
        if self.playing:
            self.pause()
        elif self.editable and None not in self._values():
            self.playing = True
            self._advance()

    def _advance(self):
        # A user-supplied seed or camera gets its own frame before the walk.
        self._play_timer = None
        if self.playing and self.editable:
            values = self._values()
            if values == self._active:
                values = (next_seed(values[0]), values[1])
            self._request(values)

    def _sync_comparison(self):
        pinned = self._reference is not None
        compact = getattr(self, "_compact", False)
        for widget, enabled, active, label in (
            (self.pin_button, pinned or self._frame is not None, pinned,
             "Unpin" if pinned else ("Pin" if compact else "Pin frame")),
            (self.diff_button, self.delta is not None, self._changes_only,
             ("Split" if self._changes_only else ("Diff" if compact else "Changes"))),
        ):
            widget.configure(text=label, state="normal" if enabled else "disabled",
                             bg="#31556a" if active else "#243246", fg=MINT if active else TEXT,
                             activebackground="#3a4e64", activeforeground=TEXT)

    def _shortcut(self, event, action):
        if event.keysym == "space" and isinstance(event.widget, tk.Button):
            # The focused button's Tk class binding already handled Space.
            return
        if not isinstance(event.widget, tk.Entry):
            action()
            return "break"

    def pin(self, data, label):
        """Retain one immutable frame, independent of the renderer's output path."""
        self._pinned_image = tk.PhotoImage(master=self.root, data=_ppm(data)[2], format="ppm")
        self._reference, self._pin_label = data, _text(label)
        self._split = WIDTH // 2
        self._changes_only = False
        self._compare()
        self._draw()

    def toggle_pin(self):
        if self._reference is not None:
            self._reference = self._pinned_image = self._highlight = self.delta = None
            self._dragging = self._changes_only = False
            self._draw()
        elif self._frame is not None:
            self.pin(self._frame, self._frame_label)

    def toggle_changes(self):
        if self.delta is not None:
            self._dragging = False
            self._changes_only = not self._changes_only
            self._draw()

    def _compare(self):
        if self._reference is None or self._frame is None:
            return
        self.delta = compare_frames(self._reference, self._frame, highlight=True)
        self._highlight = tk.PhotoImage(master=self.root, format="ppm",
                                        data=_rgb(WIDTH, HEIGHT, self.delta.highlight))

    def _origin(self):
        return ((self.canvas.winfo_width() - WIDTH * self._scale) // 2,
                HEADER + (self.canvas.winfo_height() - HEADER - FOOTER - HEIGHT * self._scale) // 2)

    def _press(self, event):
        self.canvas.focus_set()
        if self.delta is not None and not self._changes_only:
            x, y = self._origin()
            self._dragging = (x <= event.x <= x + WIDTH * self._scale
                              and y <= event.y < y + HEIGHT * self._scale)
            self._drag(event)

    def _drag(self, event):
        if self._dragging:
            self._split = max(0, min(WIDTH, (event.x - self._origin()[0]) // self._scale))
            self._draw_comparison()

    def _release(self, event):
        self._drag(event)
        self._dragging = False

    @property
    def editable(self):
        return (self._renderer is not None and self._boundary and self._pending is None
                and self.session.diagnostic is None)

    def _key(self, event, value, step):
        if not isinstance(event.widget, tk.Entry):
            self._step(value, step)
            return "break"

    def _step(self, value, step):
        if not self.editable:
            return
        self.canvas.focus_set()
        index = 0 if value is self.seed else 1
        lo, hi = (0, 9999) if not index else (-128, 128)
        current = self._values()[index]
        value.set(str(max(lo, min(hi, (self._active[index] if current is None else current) + step))))

    def _values(self):
        def number(field, lo, hi):
            text = field.get()
            digits = text[1:] if lo < 0 and text.startswith("-") else text
            if 0 < len(digits) <= 4 and digits.isascii() and digits.isdecimal():
                value = int(text)
                if lo <= value <= hi:
                    return value
            return None
        return number(self.seed, 0, 9999), number(self.camera, -128, 128)

    def _edit(self, *_):
        if self._values() != self._active:
            self.pause()
        self._notice = ""
        self._sync_controls()
        self._draw()

    def _sync_controls(self):
        enabled = self.editable
        for widget in self._controls:
            widget.configure(state="normal" if enabled else "disabled")
        values = self._values()
        for group, value in zip((self._seed_group, self._camera_group), values):
            group[2].configure(highlightbackground=SALMON if value is None else RULE,
                               highlightcolor=SALMON if value is None else MINT)
        valid = None not in values
        if not valid:
            self._notice = "Seed 0–9999   ·   Camera −128 to 128"
        self.render_button.configure(
            state="normal" if enabled and valid else "disabled",
            bg=MINT if enabled and valid else "#243246",
        )
        self._sync_comparison()
        self._sync_play()

    def render(self):
        """Send one validated request. The watcher acknowledges it asynchronously."""
        self.pause()
        return self._request(self._values())

    def _request(self, values):
        if not self.editable or None in values:
            return False
        self.canvas.focus_set()
        try:
            self._renderer(*values)
        except (RuntimeError, ValueError, OSError) as error:
            self.event({"event": "rerun_rejected", "message": str(error)})
            return False
        self._pending = values
        self._notice = ""
        self._sync_controls()
        self._draw()
        return True

    def event(self, event: dict):
        kind = event["event"]
        self.session.event(event)
        if kind in ("ready", "applied", "rerun", "error", "stopped"):
            self._boundary = False
            self._cancel_tick()
        if kind in ("rejected", "rerun_rejected", "error", "stopped") or "exitCode" in event:
            self.pause()
        if kind == "waiting":
            self._boundary = "exitCode" not in event
        elif kind == "rerun":
            if self._pending is not None:
                self._active = self._pending
                # Publish the new seed only when the VM accepted it. A rejected
                # advance leaves both the displayed value and the image intact.
                if self._values()[0] != self._active[0]:
                    self.seed.set(str(self._active[0]))
            self._pending = None
            self._notice = ""
        elif kind == "rerun_rejected":
            self._pending = None
            reason = _text(event.get("message") or "Try again when the scene is ready.")
            self._notice = f"Render skipped  ·  {reason}"
        elif kind in ("error", "stopped"):
            self._pending = None
        self._sync_controls()
        self._draw()

    def frame(self, path: Path, *, data=None):
        """Replace the image only after decoding and scaling have both succeeded."""
        if data is None:
            data = read_frame(path)
        width, height, ppm = _ppm(data)
        try:
            source = tk.PhotoImage(master=self.root, data=ppm, format="ppm")
            scale = self._fit()
            image = self._scaled(source, scale)
        except tk.TclError as error:
            raise ValueError(f"Cannot display {path}: {error}") from error
        self.canvas.itemconfigure(self._image_id, image=image)
        self._source, self.image, self._scale = source, image, scale
        self.filename = Path(path).name
        self.frame_generation = self.session.generation
        self.frame_run = self.session.run
        self._frame = data
        self._frame_label = f"G{self.frame_generation} R{self.frame_run}  ·  {self._active[0]} / {self._active[1]}"
        self._size = (width, height)
        self._compare()
        self._draw()
        # Only a completed image schedules another request. Compilation and
        # rendering time never accumulate a queue of missed ticks.
        self._cancel_tick()
        if self.playing and self.editable:
            self._play_timer = self.root.after(HOLD_MS, self._advance)

    def _fit(self):
        width = self.canvas.winfo_width()
        height = self.canvas.winfo_height() - HEADER - FOOTER
        return max(1, min(3, width // WIDTH, height // HEIGHT))

    @staticmethod
    def _scaled(source, scale):
        # All three output sizes repeat samples of the same 512 × 288 grid.
        # Sampling the first pixel in each square preserves the exact palette.
        step = source.width() // WIDTH
        if step == scale:
            return source
        base = source if step == 1 else source.subsample(step)
        return base if scale == 1 else base.zoom(scale)

    def _resize(self, _event):
        scale = self._fit()
        if self._source is not None and self._scale != scale:
            image = self._scaled(self._source, scale)
            self.canvas.itemconfigure(self._image_id, image=image)
            self.image, self._scale = image, scale
        self._draw()

    def _label(self, x, y, text, role="body", color=TEXT, *, right=False, limit=None):
        face = self._fonts[role]
        text = str(text)
        if limit is not None and face.measure(text) > limit:
            if limit < face.measure("…"):
                return x
            lo, hi = 0, len(text)
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if face.measure(text[:mid] + "…") <= limit:
                    lo = mid
                else:
                    hi = mid - 1
            text = text[:lo] + "…"
        self.canvas.create_text(
            x, y, text=text, font=face, fill=color, anchor="e" if right else "w", tags="ui"
        )
        return x + (-1 if right else 1) * face.measure(text)

    def _draw_comparison(self):
        c = self.canvas
        c.delete("comparison")
        self._overlay = None
        if self.delta is None:
            return
        x, y = self._origin()
        w, h = WIDTH * self._scale, HEIGHT * self._scale
        cut = self._split * self._scale
        if self._changes_only:
            self._overlay = self._scaled(self._highlight, self._scale)
        elif cut:
            # Keep the original live image intact. Copy just the visible part of the pin.
            self._overlay = tk.PhotoImage(master=self.root)
            step = self._pinned_image.width() // WIDTH
            c.tk.call(self._overlay, "copy", self._pinned_image, "-from", 0, 0,
                      self._split * step, HEIGHT * step, "-subsample", step, "-zoom", self._scale)
        if self._overlay is not None:
            c.create_image(x, y, image=self._overlay, anchor="nw", tags="comparison")

        def badge(left, text, color, space):
            face = self._fonts["label"]
            if face.measure(text) + 34 > space:
                text = text.split("  ")[0]
            width = face.measure(text) + 20
            if width + 20 > space:
                return
            start = x + 10 if left else x + w - 10 - width
            c.create_rectangle(start, y + 10, start + width, y + 36,
                               fill=PANEL, outline="", tags="comparison")
            c.create_text(start + 10, y + 23, text=text, font=face, fill=color,
                          anchor="w", tags="comparison")

        if self._changes_only:
            return
        badge(True, "PINNED  " + self._pin_label, AMBER, cut)
        badge(False, "LIVE  " + self._frame_label, MINT, w - cut)
        mid = y + h // 2
        u = x + cut
        c.create_line(u, y, u, y + h, width=2, fill=TEXT, tags="comparison")
        c.create_oval(u - 14, mid - 14, u + 14, mid + 14, fill=PANEL, outline=TEXT, tags="comparison")
        for sign in (-1, 1):
            c.create_line(u + sign * 4, mid - 4, u + sign * 8, mid, u + sign * 4, mid + 4,
                          width=2, fill=TEXT, tags="comparison")

    def _draw(self):
        c, session = self.canvas, self.session
        w, h = c.winfo_width(), c.winfo_height()
        if w < WIDTH or h < HEADER + FOOTER:
            return
        c.delete("ui")
        bottom = h - FOOTER
        c.coords(self._image_id, w // 2, (HEADER + bottom) // 2)
        self._draw_comparison()
        if self.image is None:
            notice = "Waiting for the first frame" if not session.diagnostic else "No frame available"
            c.create_text(
                w // 2,
                (HEADER + bottom) // 2,
                text=notice,
                font=self._fonts["body"],
                fill=MUTED,
                tags="ui",
            )
        c.create_rectangle(0, 0, w, HEADER, fill=PANEL, outline="", tags="ui")
        c.create_rectangle(0, bottom, w, h, fill=PANEL, outline="", tags="ui")
        # Pixel sun, two ridges and their reflection.
        c.create_oval(29, 13, 40, 24, fill=AMBER, outline="", tags="ui")
        c.create_polygon(15, 30, 25, 17, 31, 25, 35, 21, 43, 30, fill=MINT, tags="ui")
        c.create_line(19, 34, 38, 34, fill=MINT, width=2, tags="ui")
        title = self._label(53, 24, "Stillwater", "title")
        x = w - 16
        for key, value in (("PID", session.pid), ("RUN", session.run), ("GEN", session.generation)):
            if value is not None:
                x = self._label(x, 24, value, "mono", right=True)
                x = self._label(x - 7, 24, key, "label", MUTED, right=True) - (12 if w < 650 else 20)
        status, color = ("Sending", AMBER) if self._pending is not None else (session.status, session.color)
        x = self._label(x, 24, status, "label", color, right=True, limit=x - title - 40)
        c.create_oval(x - 15, 20, x - 7, 28, fill=color, outline="", tags="ui")

        self._place_controls(w, bottom)
        bottom += CONTROLS
        c.create_line(0, bottom - 1, w, bottom - 1, fill=RULE, tags="ui")
        y = bottom + 18
        x = self._label(16, y, "PROBE", "label", MUTED) + 16
        edge = w - 16
        if self._size and (not session.state or w >= 740):
            width, height = self._size
            edge = self._label(edge, y, f"{width} × {height}", "mono", MUTED, right=True) - 16
        if session.probe:
            name, key, value = session.probe
            x = self._label(x, y, name, "code", limit=(edge - x) // 2) + 15
            x = self._label(x, y, key, "mono", MINT, limit=edge - x) + 15
            x = self._label(x, y, value, "code", AMBER, limit=edge - x)
        else:
            x = self._label(x, y, "No sample yet", "body", MUTED, limit=edge - x)
        if session.state and edge - x >= 150:
            x = self._label(x + 28, y, "STATE", "label", MUTED) + 12
            summary = _state_summary(session.state, compact=edge - x < 300)
            self._label(x, y, summary, "mono", MINT, limit=edge - x)

        top = bottom + 36
        c.create_line(0, top, w, top, fill=RULE, tags="ui")
        if session.diagnostic:
            heading, detail = session.diagnostic
            c.create_rectangle(0, top + 1, w, h, fill="#30232c", outline="", tags="ui")
            edge = w - 16
            if self.frame_generation is not None:
                edge = (
                    self._label(
                        edge,
                        top + 15,
                        f"Showing gen {self.frame_generation}",
                        "label",
                        MUTED,
                        right=True,
                    )
                    - 12
                )
            self._label(16, top + 15, heading, "mono", SALMON, limit=edge - 16)
            self._label(16, top + 35, detail, "body", limit=w - 32)
        elif self._notice:
            self._label(16, top + 24, self._notice, "body", SALMON, limit=w - 32)
        else:
            edge = w - 16
            for name, value in (("Frame", session.elapsed_ms), ("Compile", session.compile_ms)):
                if value is not None:
                    edge = self._label(edge, top + 24, _duration(value), "mono", right=True)
                    edge = self._label(edge - 7, top + 24, name, "body", MUTED, right=True) - 20
            line = session.change or self.filename or "Waiting for scene data"
            if self.frame_generation is not None and (self.frame_generation, self.frame_run) != (
                session.generation, session.run
            ):
                line = f"Showing gen {self.frame_generation}  ·  run {self.frame_run}"
            elif self._values() != self._active:
                line = f"Showing seed {self._active[0]}  ·  camera {self._active[1]}"
            if self.delta is not None:
                count = self.delta.changed
                unit = "pixel" if count == 1 else "pixels"
                detail = f"{count:,} {unit} changed  ·  {count / (WIDTH * HEIGHT):.2%}"
                x = self._label(16, top + 24, detail, "mono", AMBER, limit=edge - 16)
                if edge - x > 170:
                    hint = "Drag to compare"
                    if self._changes_only:
                        hint = "No difference"
                        if self.delta.bounds:
                            left, upper, right, lower = self.delta.bounds
                            hint = f"Bounds  {left}, {upper}  ·  {right - left} × {lower - upper}"
                    self._label(x + 20, top + 24, hint, "body", MUTED, limit=edge - x - 20)
            else:
                self._label(16, top + 24, line, "mono", MUTED, limit=edge - 16)
