"""The bounded, request/response ALTOS display protocol. All integers are little-endian."""

import struct

from PIL import Image

HELLO = struct.Struct("<4sHH")
EVENT = struct.Struct("<BBhHH")
COUNT = struct.Struct("<H")
TILE = struct.Struct("<HHBBH")
MAX_EVENTS = 24
MAX_WIDTH, MAX_HEIGHT = 1920, 1200
TILE_WIDTH, TILE_HEIGHT = 32, 16


def rgb565(image: Image.Image) -> bytes:
    """Use integer operations on packed byte lanes, with no Python per-pixel loop."""
    r, g, b = image.convert("RGB").split()
    red = r.tobytes().translate(bytes(n & 248 for n in range(256)))
    green = g.tobytes().translate(bytes(n >> 5 for n in range(256)))
    green_low = g.tobytes().translate(bytes((n & 28) << 3 for n in range(256)))
    blue = b.tobytes().translate(bytes(n >> 3 for n in range(256)))
    result = bytearray(2 * len(red))
    for i, a, b in ((0, green_low, blue), (1, red, green)):
        result[i::2] = (
            int.from_bytes(a, "little") | int.from_bytes(b, "little")
        ).to_bytes(len(a), "little")
    return bytes(result)


class Tiles:
    """Only send changed tiles. Each fits one ALTOS foreground widget blit."""

    def __init__(self):
        self.last = {}

    def encode(self, image: Image.Image) -> bytes:
        width, height = image.size
        pixels = Image.frombytes("LA", image.size, rgb565(image))
        packet = bytearray(2)
        count = 0
        for y in range(0, height, TILE_HEIGHT):
            for x in range(0, width, TILE_WIDTH):
                w, h = min(TILE_WIDTH, width - x), min(TILE_HEIGHT, height - y)
                block = pixels.crop((x, y, x + w, y + h)).tobytes()
                if block == self.last.get((x, y)):
                    continue
                self.last[x, y] = block
                if block[:2] * (w * h) == block:
                    block = block[:2]
                packet += TILE.pack(x, y, w, h, len(block))
                packet += block
                count += 1
        COUNT.pack_into(packet, 0, count)
        return packet
