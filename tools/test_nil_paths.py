# Copyright (C) MMVIII - MMXXVI Execute Software.  All rights reserved.
"""Check checkout discovery without requiring a compiler or a network connection."""

import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

if __package__:
    from . import nil_paths
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import nil_paths


class ToolchainPaths(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.parent = Path(temp.name).resolve()
        root = patch.object(nil_paths, "ROOT", self.parent / "Stillwater")
        root.start()
        self.addCleanup(root.stop)
        env = patch.dict(os.environ, NIL_SDK="", NIL_MOBILE="")
        env.start()
        self.addCleanup(env.stop)

    def test_lookup_order(self):
        for locate, variable, preferred, older in (
            (nil_paths.sdk_root, "NIL_SDK", "exec-nilf", "exec-nil-framework"),
            (nil_paths.mobile_root, "NIL_MOBILE", "exec-nilf-mobile", "exec-nil-framework-mobile"),
        ):
            with self.subTest(variable=variable):
                self.assertEqual(locate(), self.parent / preferred)
                (self.parent / older).mkdir()
                self.assertEqual(locate(), self.parent / older)
                (self.parent / preferred).mkdir()
                self.assertEqual(locate(), self.parent / preferred)
                os.environ[variable] = str(self.parent / "custom location")
                self.assertEqual(locate(), self.parent / "custom location")

    def test_previous_setup_directory(self):
        (self.parent / "stillwater-nil").mkdir()
        self.assertEqual(nil_paths.sdk_root(), self.parent / "stillwater-nil")

    def checkout(self):
        root = self.parent / "exec-nilf"
        (root / "build/bin").mkdir(parents=True)
        (root / "djinn.nilf.nildata").touch()
        (root / "nilf.units.json").write_text("{}")
        (root / "VERSION").write_text("1.2.3\n")
        return root

    def package(self, folder):
        (folder / "nilstd").mkdir(parents=True)
        (folder / "nilstd/prelude.ny").touch()
        (folder / "hive.zip").touch()
        for tool in nil_paths.HOST_TOOLS:
            (folder / tool).touch(mode=0o755)
        return folder

    def test_djinn_prefers_exact_release_over_old_build_and_other_versions(self):
        root = self.checkout()
        packages = root / ".execute/djinn-void/packages"
        self.package(packages / "nilf-v1.2.30")
        with self.assertRaisesRegex(SystemExit, "djinn.an package --project"):
            nil_paths.sdk_root()
        old = self.package(packages / "nil-framework-v1.2.3")
        self.assertEqual(nil_paths.sdk_root(), old)
        current = self.package(packages / "nilf-v1.2.3")
        self.assertEqual(nil_paths.sdk_root(), current)
        self.assertEqual(nil_paths.hive_path(current), current / "hive.zip")

    def test_partial_package_does_not_borrow_checkout_or_installed_tools(self):
        root = self.checkout()
        self.package(root / "sdk")
        package = self.package(root / ".execute/djinn-void/packages/nilf-v1.2.3")
        (package / "nilassembler").chmod(0o644)
        (package / "hive.zip").unlink()
        with self.assertRaisesRegex(SystemExit, "nilassembler.*hive.zip.*djinn.an package"):
            nil_paths.sdk_root()

    def test_sdk_argument_wins_over_environment_and_sibling(self):
        root = self.checkout()
        linked = self.package(root / ".execute/djinn-void/sdk")
        installed = self.package(self.parent / "other SDK")
        os.environ["NIL_SDK"] = str(installed)
        self.assertEqual(nil_paths.sdk_root(), installed)
        self.assertEqual(nil_paths.sdk_root(root), linked)
        os.environ["NIL_SDK"] = str(root)
        self.assertEqual(nil_paths.sdk_root(installed), installed)
        self.assertEqual(nil_paths.sdk_root(), linked)

    def test_exported_package_requires_the_same_tools_as_checkout_lookup(self):
        root = self.checkout()
        package = self.package(root / ".execute/djinn-void/packages/nilf-v1.2.3")
        (package / "build/bin").mkdir(parents=True)
        os.environ["NIL_SDK"] = str(package)
        self.assertEqual(nil_paths.host_bin(nil_paths.sdk_root()), package)
        (package / "nilcompiler").unlink()
        with self.assertRaisesRegex(SystemExit, "nilcompiler.*djinn.an package"):
            nil_paths.sdk_root()

    def test_invalid_framework_version(self):
        root = self.checkout()
        self.package(root / ".execute/djinn-void/packages/nilf-v1.2.3")
        for value in (b"1.2.3-edge\n", b"1.2.3\xff", b" " * 256 + b"1.2.3"):
            (root / "VERSION").write_bytes(value)
            with self.subTest(value=value), self.assertRaisesRegex(SystemExit, "Invalid framework version"):
                nil_paths.sdk_root()

    def test_uninitialized_source_tree_and_installed_sdk(self):
        sdk = self.parent / "exec-nilf"
        (sdk / "hive").mkdir(parents=True)
        (sdk / "nilf.units.json").write_text("{}")
        with self.assertRaisesRegex(SystemExit, "git submodule update --init --recursive"):
            nil_paths.hive_path(sdk)
        (sdk / "hive/__init__.py").touch()
        self.assertEqual(nil_paths.hive_path(sdk), sdk)
        archive = self.parent / "installed/hive.zip"
        archive.parent.mkdir()
        archive.touch()
        self.assertEqual(nil_paths.hive_path(archive.parent), archive)


if __name__ == "__main__":
    unittest.main()
