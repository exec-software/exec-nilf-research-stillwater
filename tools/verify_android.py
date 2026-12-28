# Copyright (C) MMVIII - MMXXVI Execute Software.  All rights reserved.
"""Drive an installed Stillwater debug APK on a disposable Android emulator.

Requires Pillow. Unlock the emulator and dismiss the first fullscreen hint.
This test changes the scene, then leaves the app running at seed 37, camera 0.
It never installs, clears or removes a package.
"""

import argparse
from io import BytesIO
import os
from pathlib import Path
import re
import struct
import subprocess
import time

from PIL import Image, ImageChops


APP = "software.exec.stillwater"
ACTIVITY = APP + "/software.exec.nilmobile.HostActivity"
REFERENCE = Path(__file__).resolve().parents[1] / "artifacts/stillwater.png"
DEFAULT = (37, 0)
SEED_INTERVAL = 2.5


def wait_for(description, check):
    deadline = time.monotonic() + 15
    while True:
        result = check()
        if result:
            return result
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out waiting for {description}")
        time.sleep(0.12)


class Emulator:
    def __init__(self, serial):
        if not re.fullmatch(r"emulator-[0-9]{4,5}", serial):
            raise ValueError("Use an explicit Android emulator serial, e.g. emulator-5554")
        sdk = Path(os.environ.get("ANDROID_HOME") or Path.home() / "Android/Sdk")
        self.adb = (sdk / "platform-tools/adb", "-s", serial)
        if self.shell("getprop ro.kernel.qemu") != "1":
            raise RuntimeError("Refusing input on a non-emulator device")
        self.shell(f"run-as {APP} true")  # Requires the installed debug build.

    def call(self, *args):
        return subprocess.check_output([*self.adb, *args], timeout=30)

    def shell(self, command):
        return self.call("shell", command).decode().strip()

    def focused(self):
        return f" {ACTIVITY}" in self.shell("dumpsys window | grep mCurrentFocus || true")

    def require_focus(self):
        if not self.focused():
            raise RuntimeError("Stillwater lost focus, stopping input")

    def start(self):
        self.shell(f"am start -W -n {ACTIVITY}")
        wait_for("Stillwater focus (dismiss Android’s fullscreen hint)", self.focused)

    def input(self, *args):
        self.require_focus()
        self.call("shell", "input", *map(str, args))

    def screen(self):
        self.require_focus()
        data = self.call("exec-out", "screencap", "-p")
        self.require_focus()
        return Image.open(BytesIO(data)).convert("RGB")

    def view(self):
        # A new installation has no settings file until the first scene change.
        raw = self.call("shell", f"run-as {APP} sh -c "
                        "'if [ -f files/data/view.bin ]; then cat files/data/view.bin; fi'")
        if not raw:
            return None
        if len(raw) != 6 or raw[:2] != b"S\x01":
            raise RuntimeError("Invalid saved view")
        seed, offset = struct.unpack_from("<HH", raw, 2)
        if seed > 9999 or offset > 256:
            raise RuntimeError("Saved view outside the renderer’s bounds")
        return seed, offset - 128

    def frame(self):
        data = self.call("exec-out", "run-as", APP, "cat", "files/data/stillwater.png")
        image = Image.open(BytesIO(data))
        if image.format != "PNG" or image.size != (512, 288) or image.mode != "RGB":
            raise RuntimeError("Expected a 512 × 288 RGB PNG")
        image.load()
        return image


def bounds(image, rgb):
    # Canvas controls have no UIAutomator nodes. Locate their painted fills.
    r, g, b = (band.point([255 if i == value else 0 for i in range(256)])
               for band, value in zip(image.split(), rgb))
    return ImageChops.darker(ImageChops.darker(r, g), b).getbbox()


def center(box):
    left, top, right, bottom = box
    return (left + right) // 2, (top + bottom) // 2


def controls(screen):
    rail = bounds(screen, (32, 32, 57))
    if not rail or rail[0] < screen.width // 2:
        return None
    panel = screen.crop(rail)
    shuffle = bounds(panel, (255, 188, 125))
    play = bounds(panel, (112, 217, 193))
    enabled = bounds(panel, (119, 186, 233))
    cycle = enabled or bounds(panel, (84, 80, 120))
    arrows = bounds(panel, (59, 57, 91))
    reset = bounds(panel, (214, 208, 230))
    if not all((shuffle, play, cycle, arrows, reset)) or not shuffle[3] < arrows[1] < arrows[3] < reset[1]:
        return None

    def point(box):
        x, y = center(box)
        return rail[0] + x, rail[1] + y

    x, y = point(arrows)
    offset = (arrows[2] - arrows[0]) // 4
    return {"shuffle": point(shuffle), "left": (x - offset, y), "right": (x + offset, y),
            "play": point(play), "cycle": point(cycle), "cycling": enabled is not None,
            "reset": point(reset), "edge": rail[0]}


def visible(screen, frame, edge):
    # Android can pad both sides around the camera cutout. Reconstruct the
    # centered cover crop and compare source pixel centers, away from borders.
    left, top, _, bottom = screen.getbbox()
    width, height = edge - left, bottom - top
    scale = max(width / 512, height / 288)
    matches = samples = 0
    for y in range(5, 288, 9):
        for x in range(5, 512, 11):
            u = int(left + width / 2 + (x + 0.5 - 256) * scale)
            v = int(top + height / 2 + (y + 0.5 - 144) * scale)
            if left <= u < edge and top <= v < bottom:
                samples += 1
                matches += screen.getpixel((u, v)) == frame.getpixel((x, y))
    return samples > 100 and matches >= 0.96 * samples


def check_playback(device, buttons, expect):
    # Start at a nonzero camera so that an accidental reset is observable.
    if not buttons["cycling"]:
        raise RuntimeError("Cycle seeds should be on after startup")
    device.input("tap", *buttons["right"])
    buttons, _, initial = expect((37, 24))

    def landscape():
        # Exclude the control rail and the screen edges from motion checks.
        image = device.screen()
        return image.crop((16, 16, buttons["edge"] - 16, image.height - 16))

    view = (4568, 24)
    device.input("tap", *buttons["play"])
    wait_for("first automatic seed with camera preserved", lambda: device.view() == view)
    device.input("tap", *buttons["play"])
    buttons, _, pixels = expect(view, initial)
    paused = landscape()
    time.sleep(SEED_INTERVAL + 0.6)
    if device.view() != view or ImageChops.difference(paused, landscape()).getbbox():
        raise RuntimeError("Pause did not freeze the selected landscape")
    print("Playback advanced the seed, preserved the camera and froze on Pause")

    device.input("tap", *buttons["cycle"])

    def disabled():
        panel = controls(device.screen())
        return panel if panel and not panel["cycling"] else None

    buttons = wait_for("Cycle seeds off", disabled)
    device.input("tap", *buttons["play"])
    wait_for("motion on the current scene", lambda: ImageChops.difference(paused, landscape()).getbbox())
    moving = landscape()
    time.sleep(SEED_INTERVAL + 0.6)
    wait_for("continued motion", lambda: ImageChops.difference(moving, landscape()).getbbox())
    if device.view() != view or device.frame().tobytes() != pixels:
        raise RuntimeError("Motion with Cycle seeds off changed the saved landscape")
    device.input("tap", *buttons["cycle"])
    print("Motion continued on a single seed without altering the saved image")

    def advancing():
        image = device.screen()
        rail = image.crop((buttons["edge"], 0, image.width, image.height))
        return bounds(rail, (44, 121, 111))  # Progress bar below Pause.

    wait_for("seed cycling in progress", advancing)
    pid = device.shell(f"pidof {APP}")
    device.input("keyevent", "KEYCODE_HOME")
    # During the Home transition the window can lose focus before the host
    # gets its last visible frame. Only count time after Android stops it.
    wait_for("backgrounded activity", lambda: "mStopped=true" in device.shell(f"dumpsys activity {APP}"))
    held = device.view()
    time.sleep(SEED_INTERVAL + 0.6)
    if device.view() != held:
        raise RuntimeError("A hidden activity advanced the seed")
    device.start()
    buttons, _, _ = expect(held)
    paused = landscape()
    time.sleep(SEED_INTERVAL + 0.6)
    if (device.shell(f"pidof {APP}") != pid or device.view() != held
            or ImageChops.difference(paused, landscape()).getbbox()):
        raise RuntimeError("Returning from the background restarted or advanced playback")
    print("Backgrounding during playback paused the scene without a jump on return")


def exercise(device):
    if not device.focused():
        device.start()
    with Image.open(REFERENCE) as image:
        reference = image.convert("RGB").tobytes()

    def expect(view, previous=None, immersive=False, fresh=False):
        def ready():
            current = device.view()
            if current != view and not (fresh and current is None):
                return None
            screen = device.screen()
            buttons = controls(screen)
            if bool(buttons) == immersive or not screen.getbbox():
                return None
            edge = screen.getbbox()[2] if immersive else buttons["edge"]
            frame = device.frame()
            if not visible(screen, frame, edge):
                return None
            if previous is not None and frame.tobytes() == previous:
                raise RuntimeError(f"View {view} did not change the landscape")
            if view == DEFAULT and frame.resize((1024, 576), Image.Resampling.NEAREST).tobytes() != reference:
                raise RuntimeError("Default PNG differs from the desktop reference")
            left, top, _, bottom = screen.getbbox()
            return buttons, center((left, top, edge, bottom)), frame.tobytes()
        return wait_for(f"visible view {view}, immersive={immersive}", ready)

    buttons = wait_for("Stillwater controls", lambda: controls(device.screen()))
    device.input("tap", *buttons["reset"])
    buttons, _, pixels = expect(DEFAULT, fresh=True)
    print("Default image matches the desktop reference")
    device.input("tap", *buttons["shuffle"])
    buttons, _, shuffled = expect((4568, 0), pixels)
    device.input("tap", *buttons["right"])
    buttons, _, pixels = expect((4568, 24), shuffled)
    device.input("tap", *buttons["left"])
    buttons, (x, y), pixels = expect((4568, 0), pixels)
    if pixels != shuffled:
        raise RuntimeError("Returning the camera to zero changed the landscape")
    device.input("swipe", x, y, x - buttons["edge"] // 3, y, 360)
    view = (4568, 128)  # A one-third-width drag reaches the camera stop.
    _, point, pixels = expect(view, pixels)
    print("Shuffle, both camera buttons and drag updated the image and saved view")

    device.input("tap", *point)
    _, point, hidden = expect(view, immersive=True)
    device.input("tap", *point)
    _, _, restored = expect(view)
    if hidden != pixels or restored != pixels:
        raise RuntimeError("Hiding the controls changed the scene")
    print("Tapping the landscape hides and restores the controls")

    pid = device.shell(f"pidof {APP}")
    device.input("keyevent", "KEYCODE_HOME")
    wait_for("Stillwater to lose focus", lambda: not device.focused())
    device.start()
    if expect(view)[2] != pixels or device.shell(f"pidof {APP}") != pid:
        raise RuntimeError("Stillwater lost the scene or restarted on resume")
    device.require_focus()
    device.shell(f"am force-stop {APP}")
    wait_for("the previous process to terminate", lambda: not device.shell(f"pidof {APP} || true"))
    device.start()
    buttons, _, cold = expect(view)
    if cold != pixels or device.shell(f"pidof {APP}") == pid:
        raise RuntimeError("Cold restart failed to reproduce the saved scene")
    device.input("tap", *buttons["reset"])
    buttons, _, _ = expect(DEFAULT, cold)
    print("Resume and cold restart recovered the scene. Reset restored seed 37, camera 0.")
    check_playback(device, buttons, expect)
    device.input("tap", *buttons["reset"])
    expect(DEFAULT)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--device", required=True, help="Serial of a disposable Android emulator")
    try:
        exercise(Emulator(parser.parse_args().device))
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"verify_android: {error}\n")
