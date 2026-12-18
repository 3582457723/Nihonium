"""Pack Misaki Gothic BDF (2021-05-05) for a read-only ALTOS executable."""

import hashlib
import sys
from pathlib import Path
from zipfile import ZipFile

path = Path(sys.argv[1])
if (
    hashlib.sha256(path.read_bytes()).hexdigest()
    != "a275f173cf5935890f84d3e65d05b1bf73028e4d4bf41cb3de0ef3b5ebe8e217"
):
    raise SystemExit("Unexpected Misaki archive")
font = ZipFile(path).read("misaki_gothic.bdf").decode()
glyphs = {}
for block in font.split("STARTCHAR ")[1:]:
    code = int(block.split("ENCODING ")[1].splitlines()[0])
    width, height, x, y = map(int, block.split("BBX ")[1].splitlines()[0].split())
    pixels = [0] * 8
    for i, row in enumerate(
        block.split("BITMAP\n")[1].split("ENDCHAR")[0].splitlines()
    ):
        pixels[6 - y - height + i] = int(row, 16) >> x
    if 0 <= code <= 65535:
        glyphs[code] = pixels
with (Path(__file__).resolve().parents[1] / "NIHONIUM/misaki.inc").open("w") as out:
    out.write(
        "// Misaki Gothic, Copyright (C) 2002-2021 Num Kadoma. See docs/MISAKI.txt.\n"
    )
    for code, bits in sorted(glyphs.items()):
        row = ",".join(map(str, bits))
        out.write(f"{{{code},{{{row}}}}},\n")
