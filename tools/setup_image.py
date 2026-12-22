"""Package a local Nihonium build or previous import image as a raw FAT32 IMG.

No disk mounting, compiler, external libraries or access to ALTOS sources required.
Only the two fixed Nihonium disk layouts are supported as inputs.
"""

import argparse
import hashlib
import struct
from pathlib import Path

BLOCK = 512
SECTORS = 131072  # 64 MiB, one sector per cluster
RESERVED = 32
FAT_SIZE = 1024
DATA = RESERVED + 2 * FAT_SIZE
COUNT = SECTORS - DATA
END = 0x0FFFFFFF
LIMIT = 512 * 1024
LABEL = b"NIHONIUM   "
SETUP = b"SETUP   ELF"
APP = b"NIHONIUMELF"
DEFAULT_NAME = "nihonium-setup.img"


def read_member(stream, name):
    """Read a short-name file from an ALTOS SDK disk or this tool's raw volume."""
    length = stream.seek(0, 2)
    start = 0
    if length == (2048 + SECTORS) * BLOCK:
        stream.seek(0)
        mbr = stream.read(BLOCK)
        start, sectors = struct.unpack_from("<II", mbr, 454)
        if (start, sectors) != (2048, SECTORS) or mbr[510:] != b"\x55\xaa":
            raise ValueError("旧 IMG のパーティション情報が不正です。")
    elif length != SECTORS * BLOCK:
        raise ValueError("Nihonium の旧 IMG または NIHONIUM.ELF を指定してください。")

    def sector(number):
        stream.seek((start + number) * BLOCK)
        block = stream.read(BLOCK)
        if len(block) != BLOCK:
            raise ValueError("IMG が途中で切れています。")
        return block

    boot = sector(0)
    if (
        boot[510:] != b"\x55\xaa"
        or boot[82:90] != b"FAT32   "
        or struct.unpack_from("<HBHB", boot, 11) != (BLOCK, 1, RESERVED, 2)
        or struct.unpack_from("<III", boot, 28) != (start, SECTORS, FAT_SIZE)
        or struct.unpack_from("<I", boot, 44)[0] != 2
    ):
        raise ValueError("対応する Nihonium FAT32 IMG を選択してください。")

    # Both formats store the entire root directory in cluster 2.
    directory = sector(DATA)
    for pos in range(0, BLOCK, 32):
        row = directory[pos : pos + 32]
        if not row[0]:
            break
        if row[:11] != name or row[11] & 0x18:
            continue
        high = struct.unpack_from("<H", row, 20)[0]
        low, size = struct.unpack_from("<HI", row, 26)
        cluster = (high << 16) | low
        if not 64 <= size <= LIMIT:
            raise ValueError("ELF のサイズが不正です。")
        data = bytearray()
        visited = set()
        while len(data) < size:
            if not 3 <= cluster < COUNT + 2 or cluster in visited:
                raise ValueError("FAT32 のクラスターチェーンが不正です。")
            visited.add(cluster)
            data.extend(sector(DATA + cluster - 2))
            index, offset = divmod(cluster * 4, BLOCK)
            table = sector(RESERVED + index)
            if table != sector(RESERVED + FAT_SIZE + index):
                raise ValueError("FAT のコピーが一致しません。")
            cluster = struct.unpack_from("<I", table, offset)[0] & END
        if cluster < 0x0FFFFFF8:
            raise ValueError("FAT32 の終端が不正です。")
        return bytes(data[:size])
    raise ValueError(f"IMG に {name[:8].decode().strip()}.ELF がありません。")


def read_program(source):
    with source.open("rb") as stream:
        if source.suffix.lower() == ".img":
            program = read_member(stream, APP)
        elif source.name.upper() == "NIHONIUM.ELF":
            program = stream.read(LIMIT + 1)
        else:
            raise ValueError("Nihonium の IMG または NIHONIUM.ELF を選択してください。")
    if (
        not 64 <= len(program) <= LIMIT
        or program[:7] != b"\x7fELF\x02\x01\x01"
        or struct.unpack_from("<HH", program, 16) != (2, 62)
        or b"nihonium://home" not in program
    ):
        raise ValueError("Nihonium の x86-64 ELF を確認できません。")
    return program


def write_fat32(stream, program):
    """Write a sector-zero FAT32 volume with independent chains for both names."""
    blocks = (len(program) + BLOCK - 1) // BLOCK
    next_free = 3 + 2 * blocks
    boot = bytearray(BLOCK)
    boot[:11] = b"\xeb\x58\x90NIHONIUM"
    struct.pack_into("<HBHB", boot, 11, BLOCK, 1, RESERVED, 2)
    boot[21] = 0xF8
    struct.pack_into("<HH", boot, 24, 63, 255)
    struct.pack_into("<II", boot, 32, SECTORS, FAT_SIZE)
    struct.pack_into("<IHH", boot, 44, 2, 1, 6)
    boot[64] = 0x80
    boot[66] = 0x29
    boot[67:71] = hashlib.sha256(program).digest()[:4]
    boot[71:90] = LABEL + b"FAT32   "
    boot[90:92] = b"\xeb\xfe"
    boot[510:] = b"\x55\xaa"

    info = bytearray(BLOCK)
    info[:4] = b"RRaA"
    info[484:488] = b"rrAa"
    struct.pack_into("<II", info, 488, COUNT - (next_free - 2), next_free)
    info[510:] = b"\x55\xaa"
    stream.truncate(BLOCK * SECTORS)
    for reserved in (0, 6):
        stream.seek(BLOCK * reserved)
        stream.write(boot)
        stream.write(info)

    table = bytearray(FAT_SIZE * BLOCK)
    struct.pack_into("<III", table, 0, 0x0FFFFFF8, END, END)
    directory = bytearray(BLOCK)
    for i, name in enumerate((SETUP, APP)):
        first = 3 + i * blocks
        for cluster in range(first, first + blocks):
            link = END if cluster == first + blocks - 1 else cluster + 1
            struct.pack_into("<I", table, cluster * 4, link)
        pos = 32 * i
        struct.pack_into("<11sB", directory, pos, name, 0x20)
        for offset in (16, 18, 24):  # 1980-01-01, the FAT epoch
            struct.pack_into("<H", directory, pos + offset, 0x21)
        struct.pack_into("<HI", directory, pos + 26, first, len(program))
        stream.seek((DATA + first - 2) * BLOCK)
        stream.write(program)
    struct.pack_into("<11sB", directory, 64, LABEL, 0x08)
    stream.seek(RESERVED * BLOCK)
    stream.write(table)
    stream.write(table)
    stream.write(directory)


def package(source, destination):
    if destination.suffix.lower() != ".img":
        raise ValueError("出力名には .img を指定してください。")
    program = read_program(source)
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        output = destination.open("x+b")
    except FileExistsError:
        raise ValueError(
            f"{destination} は既にあります。別の出力名を指定してください。"
        ) from None
    try:
        with output:
            write_fat32(output, program)
            for name in (SETUP, APP):
                if read_member(output, name) != program:
                    raise ValueError("書き込み結果が元の ELF と一致しません。")
    except BaseException:
        destination.unlink(missing_ok=True)
        raise
    print(f"FAT32  {destination}")
    print(f"/SETUP.ELF  /NIHONIUM.ELF  ({len(program)} bytes each)")
    print(f"ELF SHA-256  {hashlib.sha256(program).hexdigest()}")


def pick_source():
    try:
        from tkinter import TclError, filedialog
    except ImportError:
        raise ValueError(
            "Tk がありません。引数に元の IMG の場所を指定してください。"
        ) from None
    try:
        filename = filedialog.askopenfilename(
            title="自分でビルドした Nihonium の旧 IMG または NIHONIUM.ELF を選択",
            filetypes=[("Nihonium", ("*.img", "*.elf", "*.ELF"))],
        )
    except TclError:
        raise ValueError("引数に元の IMG の場所を指定してください。") from None
    if not filename:
        raise ValueError("選択を取り消しました。")
    return Path(filename)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "source", nargs="?", type=Path, help="nihonium.img or NIHONIUM.ELF"
    )
    parser.add_argument("output", nargs="?", type=Path, help="new .img path")
    args = parser.parse_args()
    try:
        source = args.source or pick_source()
        package(source, args.output or source.with_name(DEFAULT_NAME))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
