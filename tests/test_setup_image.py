"""Regression tests for the old SDK disk and the new sector-zero volume."""

import contextlib
import hashlib
import io
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import setup_image as image


class SetupImage(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(tmp)
        self.app = self.root / "NIHONIUM.ELF"
        self.disk = self.root / "nihonium-setup.img"
        payload = b"nihonium://home" + bytes(range(256)) * 3
        base = 0x8000000000
        size = 120 + len(payload)
        header = struct.pack(
            "<16sHHIQQQI6H",
            b"\x7fELF\x02\x01\x01",
            2,
            62,
            1,
            base + 120,
            64,
            0,
            0,
            64,
            56,
            1,
            0,
            0,
            0,
        )
        segment = struct.pack("<II6Q", 1, 5, 0, base, base, size, size, 4096)
        self.data = header + segment + payload
        self.app.write_bytes(self.data)
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def legacy(self):
        # Mimic a previous SDK image. Use non-contiguous clusters so extraction
        # cannot assume that NIHONIUM.ELF occupies consecutive sectors.
        old = self.root / "旧 版.img"
        with old.open("xb") as stream:
            stream.truncate(65 << 20)
            stream.seek(450)
            stream.write(b"\xef")
            stream.seek(454)
            stream.write(struct.pack("<II", 2048, 131072))
            stream.seek(510)
            stream.write(b"\x55\xaa")
            start = 1 << 20
            boot = bytearray(512)
            struct.pack_into("<HBHB", boot, 11, 512, 1, 32, 2)
            struct.pack_into("<IIII", boot, 28, 2048, 131072, 1024, 0)
            struct.pack_into("<I", boot, 44, 2)
            boot[82:90] = b"FAT32   "
            boot[-2:] = b"\x55\xaa"
            stream.seek(start)
            stream.write(boot)
            for fat in (32, 1056):
                stream.seek(start + 512 * fat)
                stream.write(
                    struct.pack(
                        "<6I", 0x0FFFFFF8, image.END, image.END, 5, 0, image.END
                    )
                )
            stream.seek(start + 2080 * 512)
            stream.write(b"ALTOS TEST \x08".ljust(32, b"\0"))
            stream.write(b"NIHONIUMELF\x20".ljust(26, b"\0"))
            stream.write(struct.pack("<HI", 3, len(self.data)))
            for cluster, chunk in ((3, self.data[:512]), (5, self.data[512:])):
                stream.seek(start + (2080 + cluster - 2) * 512)
                stream.write(chunk)
        return old

    def test_migrate_old_disk_without_overwriting(self):
        old = self.legacy()
        image.package(old, self.disk)
        self.assertEqual(old.stat().st_size, 65 << 20)
        self.assertEqual(self.disk.stat().st_size, 64 << 20)
        self.assertEqual(image.read_program(old), self.data)
        with self.disk.open("rb") as stream:
            for name in (b"SETUP   ELF", b"NIHONIUMELF"):
                self.assertEqual(image.read_member(stream, name), self.data)

    def test_raw_fat32_distinct_files_and_backup(self):
        image.package(self.app, self.disk)
        with self.disk.open("rb") as stream:
            records = stream.read(1024)
            self.assertEqual(records[82:90], b"FAT32   ")
            self.assertEqual(records[28:32], bytes(4))
            self.assertEqual(records[510:512], b"\x55\xaa")
            stream.seek(6 * 512)
            self.assertEqual(records, stream.read(1024))
            stream.seek(32 * 512)
            table = stream.read(1024 * 512)
            self.assertEqual(table, stream.read(1024 * 512))
            directory = stream.read(512)
            self.assertEqual(directory[:11], b"SETUP   ELF")
            self.assertEqual(directory[32:43], b"NIHONIUMELF")
            self.assertEqual(
                struct.unpack_from("<4I", table, 12), (4, image.END, 6, image.END)
            )
            for pos in (0, 32):
                first, length = struct.unpack_from("<HI", directory, pos + 26)
                self.assertEqual(first, 3 if not pos else 5)
                stream.seek((2080 + first - 2) * 512)
                self.assertEqual(stream.read(length), self.data)

    def test_existing_output_is_protected(self):
        self.disk.write_bytes(b"existing")
        with self.assertRaises(ValueError):
            image.package(self.app, self.disk)
        self.assertEqual(self.disk.read_bytes(), b"existing")

    def test_invalid_input_and_broken_chain(self):
        self.app.write_bytes(b"not an ELF")
        with self.assertRaises(ValueError):
            image.package(self.app, self.disk)
        old = self.legacy()
        with old.open("r+b") as stream:
            for fat in (32, 1056):
                stream.seek((2048 + fat) * 512 + 12)
                stream.write(struct.pack("<I", 3))
        with self.assertRaises(ValueError):
            image.package(old, self.disk)
        self.assertFalse(self.disk.exists())

    def test_incomplete_output_is_removed(self):
        with (
            patch.object(image, "write_fat32", side_effect=OSError("disk full")),
            self.assertRaises(OSError),
        ):
            image.package(self.app, self.disk)
        self.assertFalse(self.disk.exists())

    def installer(self, files):
        # Synthetic single-part ALTSTRM2 fixture. It contains no working stub.
        raw = bytearray(1536)
        raw[:7] = b"\x7fELF\x02\x01\x01"
        raw[8:16] = b"ALTINST2"
        struct.pack_into("<HH", raw, 16, 2, 62)
        raw[48:52] = b"AIP2"
        raw[512:528] = b"ALTSTRM2NIHONIUM"
        payload = bytearray()
        for i, (name, blob) in enumerate(files):
            struct.pack_into(
                "<44sIQQ", raw, 1024 + 64 * i, name, 0, len(payload), len(blob)
            )
            payload += blob
        blocks = 3 + (len(payload) + 511) // 512
        struct.pack_into(
            "<HHIIQQ", raw, 532, len(files), 30, 1, 3, len(payload), blocks
        )
        struct.pack_into(
            "<Q32s", raw, 1024 + 64 * len(files), 3, hashlib.sha256(payload).digest()
        )
        raw[560:592] = hashlib.sha256(raw).digest()
        path = self.root / "transfer.elf"
        path.write_bytes((raw + payload).ljust(512 * blocks, b"\0"))
        return path

    def sources(self):
        return self.installer(
            [
                (b"SRC/NIHONIUM/BROWSER.CPP", b"nihonium://home" * 40000),
                (b"SRC/NIHONIUM/MAIN.C", b"main"),
            ]
        )

    def test_source_bundle_requires_real_program(self):
        path = self.sources()
        with self.assertRaisesRegex(ValueError, "--altos"):
            image.package(path, self.disk)
        self.assertFalse(self.disk.exists())
        image.package(path, self.disk, built_app=self.app)
        self.assertEqual(image.read_files(self.disk), (self.data, self.data))

    def test_interactive_rebuild_separates_input(self):
        path = self.sources()
        before = path.read_bytes()

        def build(command, check):
            self.assertTrue(check)
            self.assertEqual(command[1], image.ROOT / "tools/build_altos.py")
            self.assertEqual(command[2:4], ["--pick", "--output"])
            self.assertNotEqual(command[4], path)
            command[4].write_bytes(self.data)

        with patch.object(image.subprocess, "run", side_effect=build):
            image.package(path, self.disk, interactive=True)
        self.assertEqual(image.read_files(self.disk), (self.data, self.data))
        self.assertEqual(path.read_bytes(), before)

    def test_binary_installer_preserved_separately(self):
        path = self.installer(
            [(b"NIHONIUM.ELF", self.data), (b"NOTICE.TXT", bytes(550000))]
        )
        image.package(path, self.disk)
        self.assertEqual(image.read_files(self.disk), (self.data, path.read_bytes()))

    def test_bad_installer_never_starts_build(self):
        with patch.object(image.subprocess, "run") as run:
            for corrupt in (560, 1024, 1536):
                path = self.sources()
                data = bytearray(path.read_bytes())
                data[corrupt] ^= 1
                path.write_bytes(data)
                with self.assertRaisesRegex(ValueError, "整合性"):
                    image.package(path, self.disk, interactive=True)
            run.assert_not_called()
        self.assertFalse(self.disk.exists())

    def test_app_name_in_trailing_data_is_insufficient(self):
        self.app.write_bytes(
            self.data.replace(b"nihonium://home", bytes(15)) + b"nihonium://home"
        )
        with self.assertRaisesRegex(ValueError, "本体"):
            image.package(self.app, self.disk)

    def test_unsafe_bundle_names_not_accepted(self):
        path = self.installer([(b"../NIHONIUM.ELF", self.data)])
        with self.assertRaisesRegex(ValueError, "項目"):
            image.package(path, self.disk)

    def test_check_image_matches_volume_layout_and_copy_precedes_install(self):
        image.package(self.app, self.disk)
        for disk, index in [(self.disk, 0), (self.legacy(), 1)]:
            before = disk.stat().st_mtime_ns
            with contextlib.redirect_stdout(io.StringIO()) as log:
                image.check_input(disk)
            self.assertEqual(before, disk.stat().st_mtime_ns)
            text = log.getvalue()
            self.assertIn(f"volls {index} /", text)
            self.assertIn(f"NIHONIUM.ELF  {len(self.data)}", text)
            self.assertLess(
                text.index(f"volcopy {index} /nihonium.elf /nihonium.elf"),
                text.index("app install /nihonium.elf"),
            )
            self.assertNotIn("app install /setup.elf", text)

    def test_check_sources_only_never_starts_build(self):
        path = self.sources()
        with patch.object(image.subprocess, "run") as run:
            with self.assertRaisesRegex(ValueError, "fix_img_windows.cmd"):
                image.check_input(path)
            run.assert_not_called()
        self.assertFalse(self.disk.exists())
