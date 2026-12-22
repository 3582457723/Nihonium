"""Regression tests for the old SDK disk and the new sector-zero volume."""

import contextlib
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
        self.data = (
            b"\x7fELF\x02\x01\x01".ljust(16, b"\0")
            + struct.pack("<HH", 2, 62)
            + b"nihonium://home"
            + bytes(range(256)) * 3
        )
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
