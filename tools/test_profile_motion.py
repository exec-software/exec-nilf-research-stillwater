# Copyright (C) MMVIII - MMXXVI Execute Software. All rights reserved.
"""Exercise generator attribution against Stillwater's real builder and SDK."""

import ast
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nil_paths import ROOT, host_bin, sdk_root
from benchmark_motion import summarize


BUILDER = Path("tools/sculpt.py")
TERRAIN = ROOT / "code/terrain"
LANDSCAPE = "landscape.hvb"


class MotionTiming(unittest.TestCase):
    def test_recover_order_across_both_layouts(self):
        report = summarize("10 20\n6 12\n12 24\n20 40\n", "18 36\n30 60\n40 80\n24 48\n", 4)
        self.assertEqual(report["thread_cpu"]["batches_ns"], [(10, 6), (20, 12), (30, 18), (40, 24)])
        self.assertEqual(report["wall"]["faster_pairs"], 4)
        self.assertEqual(report["wall"]["median_reduction_percent"], 40)

    def test_refuse_partial_or_invalid_batches(self):
        normal = "10 20\n" * 4
        for broken in ("", "1 2\n" * 3, "0 4\n" * 4, "1 2 3\n" * 4):
            with self.assertRaises(ValueError):
                summarize(normal, broken, 4)

    def test_vm_reports_wall_milliseconds_without_cpu_samples(self):
        report = summarize("120\n60\n60\n120\n", "60\n120\n120\n60\n", 4, vm=True)
        self.assertEqual(report["backend"], "vm")
        self.assertEqual(report["clock_unit_ns"], 1_000_000)
        self.assertNotIn("thread_cpu", report)
        self.assertEqual(report["wall"]["batches_ns"], [(120_000_000, 60_000_000)] * 4)
        self.assertEqual(report["wall"]["before_us"], 1000)
        self.assertEqual(report["wall"]["median_reduction_percent"], 50)
        with self.assertRaises(ValueError):
            summarize("1 2\n" * 4, "3 4\n" * 4, 4, vm=True)


class MotionOrigins(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.assembler = host_bin(sdk_root()) / "nilassembler"
        except SystemExit as error:
            if os.environ.get("NIL_SDK"):
                raise
            raise unittest.SkipTest(str(error)) from error
        if not cls.assembler.is_file():
            raise unittest.SkipTest("Build the Stillwater SDK before testing motion profiles")
        import profile_motion
        cls.profile = profile_motion

        # Make a real second revision without Git history. The renamed helper
        # lets us distinguish two maps even where both builders use the same IDs.
        temporary = tempfile.TemporaryDirectory(prefix="motion baseline ")
        cls.addClassCleanup(temporary.cleanup)
        root = Path(temporary.name)
        cls.builder = (ROOT / BUILDER).read_text(encoding="utf-8")
        older = cls.builder.replace("current()(340)", "current()(339)", 1)
        older = older.replace("scatter_value(", "previous_scatter(")
        (root / BUILDER).parent.mkdir()
        (root / BUILDER).write_text(older, encoding="utf-8")
        with profile_motion.trace_origins(root=root) as trace:
            sources = runpy.run_path(str(root / BUILDER))["sources"]
        cls.baseline = root / LANDSCAPE
        cls.baseline.write_bytes(sources[LANDSCAPE])
        cls.sidecar = root / "before.json"
        trace.bind(cls.source(cls.baseline)).save(cls.sidecar)
        (root / BUILDER).unlink()  # The comparison must work without the old Python.

    @classmethod
    def source(cls, path):
        return cls.profile.Source(path, assembler=cls.assembler)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="motion maps ")
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.output = self.work / "current"

    def cli(self, *args, status=0, frames=1):
        result = subprocess.run(
            [sys.executable, "-I", "-B", ROOT / "tools/profile_motion.py",
             "--counts-only", "--frames", str(frames), *args],
            cwd=self.work, env=dict(os.environ, NIL_SDK=str(self.profile.SDK)),
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        if status:
            self.assertEqual(result.stdout, "")
            self.assertFalse(self.output.exists())
        return result

    def test_span_origins(self):
        files = {p.name: p.read_bytes() for p in TERRAIN.glob("*.hvb")}
        maps = self.profile.generator_maps(TERRAIN, files)
        tree = ast.parse(self.builder)
        fleck = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "fleck")
        named = maps[LANDSCAPE].find(BUILDER.as_posix(), fleck.body[0].lineno,
                                    function="motion", helper="fleck")
        self.assertGreater(named["total"], 0)

        # The shipped writer loops only over the header. Its six-argument
        # pack call must point to the helper line that emitted it.
        helper = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "write_tga")
        header = next(n for n in helper.body if isinstance(n, ast.With))
        pack = next(n for n in ast.walk(helper) if isinstance(n, ast.Constant)
                    and n.value == "nil::std::image::try_pack_bgr24")
        main = self.source(TERRAIN / "main.hvb")
        origins = maps["main.hvb"]

        def locations(source, mapping, opcode, arity=None):
            result = []
            for node in source.nodes("save"):
                if node["name"] != opcode or (arity is not None and len(node["inputs"]) != arity):
                    continue
                point = mapping.locate("save", node["id"])
                result.append((point["path"], point["helper"], point["line"]))
            return result

        def location(node):
            return BUILDER.as_posix(), helper.name, node.lineno

        self.assertEqual(locations(main, origins, "g_loop"), [location(header)])
        self.assertEqual(locations(main, origins, "g_call", 6), [location(pack)])

        # Trace the old graph too. Each nested loop must keep its own line.
        with self.profile.trace_origins(root=ROOT) as trace:
            reference = runpy.run_path(str(ROOT / BUILDER))["scalar_writer"]()
        scalar = main.replace_graph("save", reference)
        lines = [location(n) for n in ast.walk(helper) if isinstance(n, ast.With)]
        self.assertEqual(len(lines), 3)
        self.assertCountEqual(locations(scalar, trace.bind(scalar), "g_loop"), lines)

    def test_live_comparison_joins_each_revision_to_its_builder(self):
        report = json.loads(self.cli(
            "--by-origin", "--baseline", self.baseline, "--baseline-origins", self.sidecar,
            "--save-origins", self.output, "--focus-run", "peak",
        ).stdout)
        self.assertEqual((report["group"], report["metric"]), ("origin", "instructions"))
        paired = report["paired"]
        self.assertEqual(paired["frames"], 1)
        focus = report["focus"]
        self.assertEqual((focus["run"], focus["group"], focus["metric"]), (2, "helper", "instructions"))
        self.assertEqual(focus["changes"], report["helper_changes"])
        self.assertEqual(focus["after"] - focus["before"], focus["delta"])
        self.assertEqual(focus["delta"], paired["metrics"]["instructions"]["max"])
        self.assertEqual(sum(paired["budget"].values()), 1)
        for metric in ("instructions", "calls", "elapsed_ns"):
            delta = paired["metrics"][metric]
            self.assertEqual(delta["p50"], report["mean_delta"][metric])
            self.assertEqual(delta["lower"] + delta["equal"] + delta["higher"], 1)
        for generation, window in enumerate((report["previous"], report), 1):
            self.assertEqual((window["generation"], window["first_run"], window["last_run"]),
                             (generation, 2, 2))
            self.assertEqual(window["total"], focus["before" if generation == 1 else "after"])
            self.assertEqual(window["total"], window["remainder"] + window["unattributed"] +
                             sum(row["total"] for row in window["hotspots"]))
        helpers = {row["helper"]: row for row in report["helper_changes"]
                   if row["file"] == LANDSCAPE and row["function"] == "motion"}
        self.assertGreater(helpers["previous_scatter"]["before"], 0)
        self.assertEqual(helpers["previous_scatter"]["after"], 0)
        self.assertEqual(helpers["scatter_value"]["before"], 0)
        self.assertGreater(helpers["scatter_value"]["after"], 0)
        for key in ("groups", "helpers"):
            movement = paired[key]
            for side in ("added", "saved"):
                ranked = movement[side]
                self.assertEqual(ranked["total"], ranked["remainder"] +
                                 sum(row["total"] for row in ranked["hotspots"]))
            other = movement["unattributed"]
            net = (movement["added"]["total"] + other["added"]
                   - movement["saved"]["total"] - other["saved"])
            self.assertEqual(net, paired["metrics"]["instructions"]["mean"])
        for side, name in (("added", "scatter_value"), ("saved", "previous_scatter")):
            moved = next(row for row in paired["helpers"][side]["hotspots"] if row["helper"] == name)
            self.assertEqual((moved["runs"], moved["max_run"]), (1, 2))
            self.assertEqual(moved["total"], abs(helpers[name]["delta"]))

        names = {LANDSCAPE, "contours.hvb", "fold.hvb", "trail.hvb"}
        self.assertEqual({p.name for p in self.output.iterdir()},
                         {name + ".origins.json" for name in names})
        maps = {}
        for name in names:
            path = self.output / (name + ".origins.json")
            maps[name] = self.profile.OriginMap.load(path, self.source(TERRAIN / name))
            if os.name == "posix":
                self.assertEqual((path.stat().st_mode | self.output.stat().st_mode) & 0o077, 0)

        # Resolve a measured line back to an actual nested call in this checkout.
        helper = next(node for node in ast.parse(self.builder).body
                      if isinstance(node, ast.FunctionDef) and node.name == "scatter_value")
        row = next(row for row in report["hotspots"]
                   if row["function"] == "motion" and row["helper"] == helper.name)
        self.assertEqual(row["path"], BUILDER.as_posix())
        self.assertIn(row["line"], range(helper.lineno, helper.end_lineno + 1))
        self.assertTrue(1 <= len(row["example_ids"]) <= 3)
        for item in report["hotspots"]:
            nodes = item["nodes"]
            self.assertEqual(item["example_ids"], [n["id"] for n in nodes])
            self.assertEqual(nodes, sorted(nodes, key=lambda n: (-n["total"], n["id"])))
            self.assertEqual(item["total"], item["remainder"] + sum(n["total"] for n in nodes))
            groups = item["operations"]
            self.assertTrue(1 <= len(groups) <= 3)
            self.assertEqual(item["total"], item["operation_remainder"] + sum(g["total"] for g in groups))
            self.assertEqual(len(groups), len({(g["op"], g.get("operator")) for g in groups}))
            self.assertGreaterEqual(groups[0]["total"], nodes[0]["total"])
            for group in groups:
                self.assertGreater(group["nodes"], 0)
                self.assertEqual(group["mean"], group["total"] / report["frames"])
            for node in nodes:
                self.assertGreater(node["total"], 0)
                self.assertEqual(node["mean"], node["total"] / report["frames"])
                location = maps[item["file"]].locate(item["function"], node["id"])
                self.assertEqual((location["line"], location["helper"]), (item["line"], item["helper"]))
                self.assertTrue(node["op"])
        self.assertTrue(any(group["nodes"] > 1 for item in report["hotspots"]
                            for group in item["operations"]))
        for key in row["example_ids"]:
            point = maps[row["file"]].locate("motion", key)
            self.assertEqual((point["path"], point["line"], point["helper"]),
                             (row["path"], row["line"], helper.name))
            self.assertIn("sample", [frame["helper"] for frame in point["via"]])

    def test_focus_is_the_requested_warm_run(self):
        result = self.cli("--by-target", "--flecks", "0", "--focus-run", "3", frames=4)
        report = json.loads(result.stdout)
        self.assertEqual((report["first_run"], report["last_run"]), (2, 5))
        focus = report["focus"]
        self.assertEqual((focus["run"], focus["group"], focus["metric"]), (3, "target", "calls"))
        self.assertLess(focus["delta"], 0)
        self.assertEqual(focus["delta"], focus["after"] - focus["before"])
        self.assertEqual(focus["changed_groups"], len(focus["changes"]))
        self.assertEqual(focus["delta"], focus["unattributed_delta"] +
                         sum(row["delta"] for row in focus["changes"]))
        self.assertTrue(any(row["target"].endswith("stroke") for row in focus["changes"]))

    def test_invalid_focus_fails_before_creating_maps(self):
        for args in (("--focus-run", "peak"), ("--flecks", "0", "--focus-run", "1"),
                     ("--flecks", "10", "--focus-run", "3"), ("--flecks", "10", "--focus-run", "bad")):
            with self.subTest(args=args):
                result = self.cli(*args, status=2)
                self.assertIn("--focus-run", result.stderr)

    def test_invalid_cli_combinations_do_not_create_maps(self):
        for args in ((), ("--by-origin", "--by-target"), ("--by-origin", "--flecks", "1"),
                     ("--by-origin", "--baseline", self.baseline),
                     ("--by-origin", "--baseline-origins", self.sidecar)):
            with self.subTest(args=args):
                self.cli("--save-origins", self.output, *args, status=2)

    def test_current_map_cannot_describe_the_baseline(self):
        current = self.profile.generator_maps(TERRAIN, {LANDSCAPE: (TERRAIN / LANDSCAPE).read_bytes()})
        wrong = self.work / "wrong.json"
        current[LANDSCAPE].save(wrong)
        result = self.cli("--by-origin", "--baseline", self.baseline, "--baseline-origins", wrong,
                          "--save-origins", self.output, status=1)
        self.assertIn("does not match this graph snapshot", result.stderr)

    def test_stale_generated_graph_fails_before_output_or_startup(self):
        (self.work / BUILDER).parent.mkdir()
        (self.work / BUILDER).write_text(self.builder, encoding="utf-8")
        terrain = self.work / "code/terrain"
        terrain.mkdir(parents=True)
        (terrain / LANDSCAPE).write_bytes(self.baseline.read_bytes())
        with patch.object(self.profile, "ROOT", self.work), patch.object(self.profile, "LiveBuffer") as vm:
            with self.assertRaisesRegex(ValueError, "does not match tools/sculpt.py"):
                self.profile.measure(1, 40, True, None, None, by_origin=True, save_origins=self.output)
            vm.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_existing_directory_is_never_reused(self):
        self.output.mkdir()
        marker = self.output / (LANDSCAPE + ".origins.json")
        marker.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            self.profile.measure(1, 40, True, None, None, by_origin=True, save_origins=self.output)
        self.assertEqual(list(self.output.iterdir()), [marker])
        self.assertEqual(marker.read_bytes(), b"keep")


if __name__ == "__main__":
    unittest.main()
