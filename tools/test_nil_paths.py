# Copyright (C) MMVIII - MMXXVI Execute Software.  All rights reserved.
"""Check checkout discovery without requiring a compiler or a network connection."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

if __package__:
    from . import nil_paths
else:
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
