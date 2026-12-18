"""Loopback-only renderer for a trusted QEMU user-mode network."""

import asyncio
import hmac
import secrets
import socket
import time

from playwright.async_api import Error

from .browser import Session
from .protocol import COUNT, EVENT, HELLO, MAX_EVENTS, MAX_HEIGHT, MAX_WIDTH, Tiles

KEYS = {
    1: "Control+a",
    4: "Control+d",
    8: "Backspace",
    9: "Tab",
    10: "Enter",
    12: "Control+l",
    13: "Enter",
    18: "Control+r",
    20: "Control+t",
    23: "Control+w",
    27: "Escape",
    127: "Delete",
    0x101: "ArrowUp",
    0x102: "ArrowDown",
    0x103: "ArrowLeft",
    0x104: "ArrowRight",
}


class Bridge:
    def __init__(self, browser, profile):
        self.browser, self.profile = browser, profile
        self.busy = False
        self.next_attempt = 0
        self.pin = None

    async def handle(self, reader, writer):
        session = None
        owns = False
        try:
            header = await asyncio.wait_for(reader.readexactly(HELLO.size), 5)
            sig, w, h = HELLO.unpack(header)
            if (
                sig != b"NH01"
                or not 160 <= w <= MAX_WIDTH
                or not 120 <= h <= MAX_HEIGHT
                or self.busy
                or time.monotonic() < self.next_attempt
            ):
                return
            self.busy = owns = True
            writer.get_extra_info("socket").setsockopt(
                socket.IPPROTO_TCP, socket.TCP_NODELAY, 1
            )
            self.pin = f"{secrets.randbelow(1000000):06d}"
            print(f"ALTOS 接続用 PIN  {self.pin}   （2分間・1回限り）", flush=True)
            writer.write(b"P")
            await writer.drain()
            code = await asyncio.wait_for(reader.readexactly(6), 120)
            passed = hmac.compare_digest(code, self.pin.encode("ascii"))
            self.pin = None
            if not passed:
                self.next_attempt = time.monotonic() + 2
                writer.write(b"N")
                await writer.drain()
                return
            writer.write(b"Y")
            await writer.drain()
            session = Session(self.browser, (w, h), self.profile)
            await session.start()
            tiles = Tiles()
            while not session.closed:
                size = (await asyncio.wait_for(reader.readexactly(1), 45))[0]
                if size > MAX_EVENTS:
                    break
                payload = await asyncio.wait_for(
                    reader.readexactly(size * EVENT.size), 5
                )
                for kind, buttons, value, x, y in EVENT.iter_unpack(payload):
                    if kind == 1:
                        key = KEYS.get(
                            value, chr(value) if 32 <= value <= 126 else None
                        )
                        if key:
                            await session.press(key)
                    elif kind in (2, 3):
                        await session.pointer(x, y, buttons, value if kind == 3 else 0)
                    if session.closed:
                        break
                if session.closed:
                    writer.write(COUNT.pack(65535))
                else:
                    if not size:
                        await asyncio.sleep(0.055)
                    image = await session.frame()
                    writer.write(tiles.encode(image))
                await asyncio.wait_for(writer.drain(), 15)
        except (EOFError, ConnectionError, TimeoutError):
            pass
        except Error as exc:
            print(f"Chromium エラー  {type(exc).__name__}", flush=True)
        finally:
            writer.close()
            if owns:
                self.pin = None
                try:
                    if session:
                        await session.close()
                finally:
                    self.busy = False
                    print("接続を終了しました。次の接続を待っています。", flush=True)
