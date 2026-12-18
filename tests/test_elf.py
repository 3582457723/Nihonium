"""Run the real ALTOS ELF in Unicorn. Substitute only the documented int 0x82 calls."""

import asyncio
import socket
import struct
import tempfile
import time
import unittest
from collections import deque
from pathlib import Path

from PIL import Image
from playwright.async_api import async_playwright
from unicorn import UC_ARCH_X86, UC_HOOK_INTR, UC_MODE_64, Uc
from unicorn.x86_const import (
    UC_X86_REG_RAX,
    UC_X86_REG_RDI,
    UC_X86_REG_RDX,
    UC_X86_REG_RSI,
    UC_X86_REG_RSP,
)

from host.browser import Profile, launch
from host.server import Bridge

ELF = Path(__file__).resolve().parents[1] / "NIHONIUM/dist/NIHONIUM/APP.ELF"


class Guest:
    def __init__(self, bridge, endpoint, size, url, game):
        self.bridge = bridge
        self.endpoint = endpoint
        self.width, self.height = size
        self.screen = Image.new("RGB", size)
        self.url = url
        self.game = game
        self.keys = deque()
        self.stage = "boot"
        self.sock = None
        self.frames = 0
        self.sent_keys = False
        self.page_seen = False
        self.blits = 0

    def run(self):
        cpu = Uc(UC_ARCH_X86, UC_MODE_64)
        image = ELF.read_bytes()
        start, offset = struct.unpack_from("<QQ", image, 24)
        count = struct.unpack_from("<H", image, 56)[0]
        for n in range(count):
            kind, _, file_offset, va, _, filesz, memsz, _ = struct.unpack_from(
                "<IIQQQQQQ", image, offset + n * 56
            )
            if kind == 1:
                cpu.mem_map(va, (memsz + 4095) & ~4095)
                if filesz:
                    cpu.mem_write(va, image[file_offset : file_offset + filesz])
        cpu.mem_map(0x803FFF7000, 32768)
        cpu.reg_write(UC_X86_REG_RSP, 0x803FFFF000 - 8)
        cpu.hook_add(UC_HOOK_INTR, self.trap)
        self.start = time.monotonic()
        try:
            cpu.emu_start(start, 0, timeout=20_000_000)
        finally:
            if self.sock:
                self.sock.close()

    def trap(self, cpu, number, data):
        assert number == 0x82
        call, a, b, c = [
            cpu.reg_read(r)
            for r in [UC_X86_REG_RAX, UC_X86_REG_RDI, UC_X86_REG_RSI, UC_X86_REG_RDX]
        ]
        result = 0
        if call == 1:
            cpu.emu_stop()
        elif call == 5:
            result = int((time.monotonic() - self.start) * 100)
        elif call == 8:
            time.sleep(0.001)
        elif call == 17:
            assert (a, b) == (0x0A000202, 11130)
            self.sock = socket.create_connection(self.endpoint, timeout=5)
            result = 1
        elif call == 18:
            assert c <= 1200
            result = self.sock.send(cpu.mem_read(b, min(c, 17)))
        elif call == 19:
            assert c <= 1200
            buf = self.sock.recv(min(c, 257))
            if buf:
                cpu.mem_write(b, buf)
            result = len(buf)
            if self.stage == "boot" and buf == b"P":
                self.keys.extend(map(ord, self.bridge.pin))
                self.stage = "pair"
            elif self.stage == "pair" and buf == b"Y":
                self.stage = "running"
        elif call == 20:
            result = 10
        elif call == 21:
            self.sock.close()
        elif call == 80:
            if self.game:
                result = -13
            else:
                cpu.mem_write(a, struct.pack("<4I", self.width, self.height, 1, 128))
        elif call in (81, 83):
            if call == 81:
                x, y, w, h = struct.unpack("<4I", cpu.mem_read(a, 16))
                assert w * h <= 128 and x + w <= self.width and y + h <= self.height
                ptr = b
            else:
                x, y, w, h, ptr = 0, 0, 160, 120, a
            pixels = bytes(cpu.mem_read(ptr, w * h * 4))
            self.screen.paste(
                Image.frombytes("RGB", (w, h), pixels, "raw", "BGRX"), (x, y)
            )
            self.blits += 1
            if x + w == self.width and y + h == self.height and self.stage == "running":
                self.frames += 1
        elif call in (82, 84):
            if self.stage == "running" and self.frames >= 2 and not self.sent_keys:
                self.home = self.screen.copy()
                self.keys.extend([12, *map(ord, self.url), 13])
                self.sent_keys = True
            if self.sent_keys and self.screen.getpixel(
                (self.width // 2, self.height - 8)
            ) == (16, 85, 140):
                self.page_seen = True
                cpu.emu_stop()
            if self.keys:
                cpu.mem_write(a, struct.pack("<IIiii", 1, 0, 0, 0, self.keys.popleft()))
                result = 1
            else:
                result = -11
        else:
            raise AssertionError(f"unexpected syscall {call}")
        cpu.reg_write(UC_X86_REG_RAX, result)


@unittest.skipUnless(ELF.is_file(), "Build NIHONIUM with the ALTOS SDK first")
class Altos(unittest.IsolatedAsyncioTestCase):
    async def test_client_to_chromium(self):
        async def fixture(reader, writer):
            await reader.readuntil(b"\r\n\r\n")
            writer.write(
                b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nConnection: close\r\n\r\n"
                b'<body><script>document.body.style.background="#115588"</script>'
            )
            await writer.drain()
            writer.close()

        async with (
            async_playwright() as p,
            await asyncio.start_server(fixture, "127.0.0.1", 0) as site,
        ):
            browser = await launch(p)
            url = f"http://127.0.0.1:{site.sockets[0].getsockname()[1]}/"
            with tempfile.TemporaryDirectory() as tmp:
                for size, game in [((160, 120), True), ((352, 246), False)]:
                    with self.subTest(size=size):
                        bridge = Bridge(browser, Profile(Path(tmp) / "settings"))
                        async with await asyncio.start_server(
                            bridge.handle, "127.0.0.1", 0
                        ) as srv:
                            guest = Guest(
                                bridge, srv.sockets[0].getsockname(), size, url, game
                            )
                            await asyncio.to_thread(guest.run)
                            for _ in range(100):
                                if not bridge.busy:
                                    break
                                await asyncio.sleep(0.02)
                            self.assertEqual(guest.stage, "running")
                            self.assertTrue(guest.sent_keys)
                            self.assertTrue(
                                guest.page_seen,
                                "no JavaScript-rendered pixels received",
                            )
                            self.assertFalse(bridge.busy)
            await browser.close()
