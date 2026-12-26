"""Exercise a real NIL desktop app while editing its caption graph in one VM."""
from argparse import ArgumentParser
import json
from pathlib import Path
import time

from hive import LiveBuffer, LiveError


def exercise(destination=None, *, sdk=None, observe=None):
    here = Path(__file__).resolve().parent
    files = {name: (here / name).read_bytes()
             for name in ("main.matrix", "caption.hvb", "nil.project.nildata")}
    with LiveBuffer("main.matrix", files, sdk=sdk, source="caption.hvb",
                    probe=("postcard", 17)) as live:
        pid = live.wait()["pid"]
        vm, ui = live.vm, live.vm.ui
        entry = ui.find("entry")
        apply = ui.find("button", "Apply")
        light = ui.find("checkbox", "At sunset")
        preview = ui.find("label", "Greetings from Stillwater at sunrise, Mira!")

        def record(edition, place, recipient, sunset):
            text = f"Greetings from {place} at {'sunset' if sunset else 'sunrise'}, {recipient}!"
            card = ui.wait_for("label", text, advance=True, timeout=10)
            ui.find("label", f"Edition {edition}")
            if (vm.pid != pid or card.id != preview.id or ui.read(entry).text != recipient
                    or ui.read(light).checked != sunset or not vm.probe
                    or vm.probe["values"].get("16") != text):
                raise RuntimeError("widget, process or graph value disagrees with the expected card")
            print(json.dumps({"pid": pid, "generation": vm.generation, "run": vm.run,
                              "node": 17, "edition": edition, "text": text}, ensure_ascii=False),
                  flush=True)
            if observe:
                observe(live, edition)

        record(1, "Stillwater", "Mira", False)
        ui.focus(entry)
        ui.fill(entry, "Zoë")
        ui.type(entry, " 雪")
        ui.click(light)
        ui.click(apply)
        record(2, "Stillwater", "Zoë 雪", True)

        edit = live.source("caption.hvb").edit("postcard", {3: "Windfall"})
        chosen = live.push("caption.hvb", edit)["generation"]
        ui.click(apply)
        record(3, "Windfall", "Zoë 雪", True)

        # Rewind the sources without undoing the form's text, selection or edition.
        live.restore(1)
        ui.click(apply)
        record(4, "Stillwater", "Zoë 雪", True)
        if destination is not None:
            live.freeze(destination, snapshot=chosen)

        ui.click(ui.find("button", "Close"))
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            try:
                vm.rerun(timeout=10)
            except LiveError as error:
                if error.event["event"] == "stopped" and error.event["status"] == 0:
                    return
                raise
            time.sleep(0.025)
        raise TimeoutError("Close did not end the application")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", type=Path, help="create a new folder with the Windfall sources")
    exercise(parser.parse_args().freeze)
