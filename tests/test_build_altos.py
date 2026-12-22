"""Test SDK selection without invoking any SDK code or changing the user's PATH."""

import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import build_altos as builder


class BuildPaths(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve() / "日本語 ALTOS"
        for filename in builder.SDK_FILES + builder.DISK_FILES:
            target = self.root / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            target.touch()
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def test_explicit_paths(self):
        for path in [self.root, self.root / "build.py", self.root / builder.TLS_HEADER]:
            with self.subTest(path=path):
                self.assertEqual(builder.source_root(path, True), self.root)

    def test_incomplete_install_prints_header_path_without_traceback(self):
        header = self.root / builder.TLS_HEADER
        header.unlink()
        with (
            patch.object(builder.subprocess, "run") as run,
            contextlib.redirect_stderr(io.StringIO()) as errors,
            self.assertRaises(SystemExit) as caught,
        ):
            builder.main([str(self.root)])
        run.assert_not_called()
        self.assertEqual(caught.exception.code, 2)
        self.assertIn(str(header), errors.getvalue())
        self.assertNotIn("Traceback", errors.getvalue())

    def test_missing_root_and_compressed_input(self):
        with self.assertRaisesRegex(ValueError, "確認先"):
            builder.source_root(self.root / "missing", False)
        with self.assertRaisesRegex(ValueError, "展開"):
            builder.source_root(self.root / "archive.rar", False)

    def test_public_sdk_is_not_a_tls_sdk(self):
        (self.root / "tools/app_engine.py").touch()
        (self.root / builder.TLS_HEADER).unlink()
        with self.assertRaisesRegex(ValueError, "App Engine SDK"):
            builder.source_root(self.root, False)

    def test_pick_uses_selected_root_and_default_disk(self):
        self.enterContext(
            patch.object(
                builder, "pick_build_file", return_value=self.root / "build.py"
            )
        )
        self.enterContext(patch.object(builder.shutil, "which", return_value="tool"))
        self.enterContext(patch.object(builder, "stage"))
        run = self.enterContext(patch.object(builder.subprocess, "run"))
        builder.main(["--pick", "--disk"])
        self.assertEqual(run.call_count, 2)
        compile_cmd, disk_cmd = [call.args[0] for call in run.call_args_list]
        self.assertEqual(compile_cmd[1], self.root / "tools/build_alt_app.py")
        self.assertEqual(compile_cmd[-2:], ["--sdk", "bearssl"])
        self.assertEqual(disk_cmd[1], builder.ROOT / "tools/setup_image.py")
        self.assertEqual(disk_cmd[3], self.root / "nihonium-setup.img")
        self.assertEqual(disk_cmd[2], compile_cmd[3])

    def test_check_only_and_existing_disk(self):
        run = self.enterContext(patch.object(builder.subprocess, "run"))
        self.enterContext(patch.object(builder.shutil, "which", return_value="tool"))
        builder.main([str(self.root), "--check", "--disk"])
        disk = self.root / "nihonium-setup.img"
        self.assertFalse(disk.exists())
        disk.write_bytes(b"existing")
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            builder.main([str(self.root), "--disk"])
        self.assertEqual(disk.read_bytes(), b"existing")
        run.assert_not_called()

    def test_portable_windows_llvm_is_local_to_build(self):
        old = os.environ.get("PATH", "")
        folder = self.root / "build/downloads/llvm-mingw-1/bin"
        folder.mkdir(parents=True)
        with patch.object(builder.shutil, "which", return_value=None):
            with self.assertRaisesRegex(ValueError, "clang"):
                builder.compiler_environment(self.root, windows=True)
            for name in builder.LLVM:
                (folder / (name + ".exe")).touch()
            env = builder.compiler_environment(self.root, windows=True)
            self.assertEqual(env["PATH"], str(folder) + os.pathsep + old)
            self.assertEqual(os.environ.get("PATH", ""), old)
            with self.assertRaisesRegex(ValueError, "clang"):
                builder.compiler_environment(self.root, windows=False)
