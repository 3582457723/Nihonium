"""Create a FAT32 import disk from Nihonium, a legacy IMG or an ALTINST2 bundle.

A source-only bundle needs a local build. Never run code from the input package.
"""

import argparse
import hashlib
import os
import struct
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

BLOCK = 512
SECTORS = 131072  # 64 MiB, one sector per cluster
RESERVED = 32
FAT_SIZE = 1024
DATA = RESERVED + 2 * FAT_SIZE
COUNT = SECTORS - DATA
END = 0x0FFFFFFF
LIMIT = 512 * 1024  # Applies to the loaded app, not its streaming installer.
INSTALLER_LIMIT = 16 * 1024 * 1024
ROOT = Path(__file__).resolve().parents[1]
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
        if not 64 <= size <= (INSTALLER_LIMIT if name == SETUP else LIMIT):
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


class SourcesOnly(ValueError):
    """The archive contains the Nihonium project but no native browser."""


def check_elf(data):
    if len(data) < 64 or data[:4] != b"\x7fELF":
        raise ValueError("ELF ヘッダーがありません。")
    if data[4:7] != b"\x02\x01\x01" or struct.unpack_from("<HH", data, 16) != (2, 62):
        raise ValueError("ALTOS 用のリトルエンディアン x86-64 実行ファイルが必要です。")


def check_browser(data):
    check_elf(data)
    if data[8:16] == b"ALTINST2":
        raise ValueError("ブラウザ本体の場所に ALTINST2 が指定されています。")
    if len(data) > LIMIT:
        raise ValueError("通常アプリの ELF が 512 KiB を超えています。")
    entry, table = struct.unpack_from("<QQ", data, 24)
    ehsize, stride, count = struct.unpack_from("<HHH", data, 52)
    if (
        ehsize != 64
        or stride != 56
        or not 1 <= count <= 16
        or table < 64
        or table + count * stride > len(data)
    ):
        raise ValueError("ELF のプログラムヘッダーが不正です。")
    executable = False
    marker = False
    for i in range(count):
        kind, flags, offset, base, _, length, memory, _ = struct.unpack_from(
            "<II6Q", data, table + i * stride
        )
        if kind in (2, 3):
            raise ValueError("ALTOS 用の静的 ELF が必要です。")
        if kind != 1:
            continue
        if length > memory or offset + length > len(data):
            raise ValueError("ELF の読み込み範囲が不正です。")
        if flags & 1 and base <= entry < base + length:
            executable = True
        if b"nihonium://home" in data[offset : offset + length]:
            marker = True
    if not executable or not marker:
        raise ValueError(
            "Nihonium のブラウザ本体が見つかりません。dist/NIHONIUM.ELF を選択してください。"
        )
    return data


def installer_browser(data):
    """Read a single-part ALTSTRM2 table without extracting paths or running its stub."""
    check_elf(data)
    if (
        len(data) < 3 * BLOCK
        or len(data) > INSTALLER_LIMIT
        or data[8:16] != b"ALTINST2"
        or data[48:52] != b"AIP2"
        or data[512:520] != b"ALTSTRM2"
        or data[520:532].rstrip(b"\0").upper() != b"NIHONIUM"
    ):
        raise ValueError("対応する Nihonium ALTINST2 パッケージを確認できません。")
    count = struct.unpack_from("<H", data, 532)[0]
    parts, first, size, sectors = struct.unpack_from("<IIQQ", data, 536)
    if parts != 1:
        raise ValueError("単一パートの ALTINST2 のみ対応しています。")
    table_end = 1024 + count * 64
    start = first * BLOCK
    if (
        not count
        or table_end + 40 > start
        or not size
        or start + size > len(data)
        or (start + size + BLOCK - 1) // BLOCK != sectors
        or len(data) != sectors * BLOCK
        or struct.unpack_from("<Q", data, table_end)[0] != first
    ):
        raise ValueError("ALTINST2 のファイル一覧またはサイズが不正です。")
    manifest = data[:560] + bytes(32) + data[592:start]
    payload = memoryview(data)[start : start + size]
    if (
        hashlib.sha256(manifest).digest() != data[560:592]
        or hashlib.sha256(payload).digest() != data[table_end + 8 : table_end + 40]
    ):
        raise ValueError(
            "ALTINST2 の整合性検査に失敗しました。元データを確認してください。"
        )
    entries = set()
    programs = []
    cursor = 0
    for i in range(count):
        raw, kind, offset, length = struct.unpack_from("<44sIQQ", data, 1024 + 64 * i)
        name = raw.rstrip(b"\0").upper()
        components = name.split(b"/")
        if (
            not name
            or name in entries
            or b"\0" in name
            or b"\\" in name
            or b":" in name
            or any(part in {b"", b".", b".."} for part in components)
            or kind not in (0, 1)
            or (kind and length)
            or offset != cursor
            or length > size - offset
        ):
            raise ValueError("ALTINST2 の項目が不正です。")
        entries.add(name)
        cursor += length
        if not kind and name.endswith(b".ELF"):
            if length > LIMIT:
                raise ValueError("ALTINST2 内の通常アプリが 512 KiB を超えています。")
            programs.append(check_browser(bytes(payload[offset:cursor])))
    if cursor != size or len(programs) > 1:
        raise ValueError("ALTINST2 のブラウザ本体を一意に特定できません。")
    if programs:
        return programs[0]
    if any(
        n.split(b"/")[-2:] == [b"NIHONIUM", b"BROWSER.CPP"]
        and n.removesuffix(b"BROWSER.CPP") + b"MAIN.C" in entries
        for n in entries
    ):
        raise SourcesOnly(
            "ALTINST2 にソース一式だけが入っています。ブラウザ本体のビルドが必要です。"
        )
    raise ValueError("ALTINST2 にブラウザの実行ファイルがありません。")


def read_files(source):
    """Return the browser and the original installer, if one was supplied."""
    with source.open("rb") as stream:
        if source.suffix.lower() == ".img":
            app = check_browser(read_member(stream, APP))
            # The old SDK disk contains just NIHONIUM.ELF.
            if stream.seek(0, 2) == SECTORS * BLOCK:
                setup = read_member(stream, SETUP)
                if setup != app:
                    if installer_browser(setup) != app:
                        raise ValueError(
                            "SETUP.ELF と NIHONIUM.ELF の内容が一致しません。"
                        )
                    return app, setup
            return app, app
        if source.suffix.lower() != ".elf":
            raise ValueError("Nihonium の IMG または ELF を選択してください。")
        header = stream.read(64)
        check_elf(header)
        stream.seek(0)
        if header[8:16] == b"ALTINST2":
            setup = stream.read(INSTALLER_LIMIT + 1)
            return installer_browser(setup), setup
        app = check_browser(stream.read(LIMIT + 1))
        return app, app


def read_program(source):
    return read_files(source)[0]


def write_fat32(stream, program, setup):
    """Write a sector-zero FAT32 volume with independent chains for both names."""
    files = ((SETUP, setup), (APP, program))
    next_free = 3 + sum((len(blob) + BLOCK - 1) // BLOCK for _, blob in files)
    if next_free > COUNT + 2:
        raise ValueError("FAT32 の空き容量が不足しています。")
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
    first = 3
    for i, (name, blob) in enumerate(files):
        blocks = (len(blob) + BLOCK - 1) // BLOCK
        for cluster in range(first, first + blocks):
            link = END if cluster == first + blocks - 1 else cluster + 1
            struct.pack_into("<I", table, cluster * 4, link)
        pos = 32 * i
        struct.pack_into("<11sB", directory, pos, name, 0x20)
        for offset in (16, 18, 24):  # 1980-01-01, the FAT epoch
            struct.pack_into("<H", directory, pos + offset, 0x21)
        struct.pack_into("<HI", directory, pos + 26, first, len(blob))
        stream.seek((DATA + first - 2) * BLOCK)
        stream.write(blob)
        first += blocks
    struct.pack_into("<11sB", directory, 64, LABEL, 0x08)
    stream.seek(RESERVED * BLOCK)
    stream.write(table)
    stream.write(table)
    stream.write(directory)


def package(source, destination, *, built_app=None, altos=None, interactive=False):
    """Build only from this checkout and an explicitly selected, trusted SDK."""
    if destination.exists():
        raise ValueError(
            f"{destination} は既にあります。別の出力名を指定してください。"
        )
    if destination.suffix.lower() != ".img":
        raise ValueError("出力名には .img を指定してください。")
    try:
        program, setup = read_files(source)
    except SourcesOnly as exc:
        print(str(exc), flush=True)
        if built_app is not None:
            program = read_program(built_app)
            print(f"ビルド済みの本体を使用します  {built_app}", flush=True)
        elif altos is not None or interactive:
            print("同梱の Nihonium ソースからビルドします。", flush=True)
            if altos is None:
                print("ALTOS 本体の build.py を選んでください。", flush=True)
            # A Windows user may have selected dist/Nihonium.elf itself.
            # A temporary build must never replace the selected input.
            with TemporaryDirectory() as tmp:
                target = Path(tmp) / "NIHONIUM.ELF"
                subprocess.run(
                    [
                        sys.executable,
                        ROOT / "tools/build_altos.py",
                        altos or "--pick",
                        "--output",
                        target,
                    ],
                    check=True,
                )
                program = read_program(target)
        else:
            raise ValueError(
                "build_windows.cmd を実行するか、--altos で ALTOS 本体の場所、"
                "または --app でビルド済みの dist/NIHONIUM.ELF を指定してください。"
            ) from None
        setup = program
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        output = destination.open("x+b")
    except FileExistsError:
        raise ValueError(
            f"{destination} は既にあります。別の出力名を指定してください。"
        ) from None
    try:
        with output:
            write_fat32(output, program, setup)
            for name, expected in ((SETUP, setup), (APP, program)):
                if read_member(output, name) != expected:
                    raise ValueError("書き込み結果が元の ELF と一致しません。")
    except BaseException:
        destination.unlink(missing_ok=True)
        raise
    show_install_steps(destination, program, setup)


def show_install_steps(disk, program, setup):
    # The ALTOS IDE importer assigns 0 to a raw volume and 1 to the first MBR partition.
    index = 0 if disk.stat().st_size == SECTORS * BLOCK else 1
    path = str(disk.resolve()).replace("'", "''")
    print(f"FAT32  {disk.resolve()}")
    print(f"/NIHONIUM.ELF  {len(program):,} bytes  (上限 {LIMIT:,} bytes)")
    print(f"ELF SHA-256  {hashlib.sha256(program).hexdigest()}")
    if not index and setup != program:
        print("/SETUP.ELF は ALTINST2 配布用です。端末では NIHONIUM.ELF を使います。")
    print("\n1. ALTOS 本体のフォルダーで PowerShell から起動")
    print(f"python build.py run --safe --volume-image '{path}'")
    print("\n2. ALTOS に管理者としてサインインし、端末で確認")
    print("app list")
    print("登録済みなら通常起動後に app run nihonium を使ってください。")
    print("未登録なら volumes で FAT32 の番号を確認します。")
    print("volumes")
    print(
        f"FAT32 の番号が {index} と異なる場合は、以下のコマンドの {index} をその番号に置き換えます。"
    )
    print(f"volls {index} /")
    print(f"NIHONIUM.ELF  {len(program)} が見えたら、内蔵ディスクにコピーします。")
    print(f"volcopy {index} /nihonium.elf /nihonium.elf")
    print("\n3. Copied to the ALTOS data volume. が出た場合だけ登録")
    print("app install /nihonium.elf")
    print("Installed. を確認し、自分でビルドした本体なら承認します。")
    print("app approve nihonium")
    print("shutdown -i")
    print("\n4. PowerShell で python build.py run を実行し、ALTOS の端末で起動")
    print("app run nihonium")
    print(
        "\n手順 2 で同名ファイルのためコピーできなかった場合のみ、別のフォルダーを使います。"
    )
    print("mkdir /nh")
    print(f"volcopy {index} /nh/nihonium.elf /nihonium.elf")
    print(
        "コピーに成功した場合だけ app install /nh/nihonium.elf で登録し、手順 3 の承認に進みます。"
    )


def check_input(source):
    """Read the chosen file without modifying or launching it."""
    try:
        program, setup = read_files(source)
    except SourcesOnly as exc:
        raise ValueError(
            f"{source.name} はソースのみの ALTINST2 です。"
            "直接起動できません。fix_img_windows.cmd でこのファイルと ALTOS の build.py を選んでください。"
        ) from exc
    if source.suffix.lower() == ".img":
        show_install_steps(source, program, setup)
    else:
        print(f"ブラウザ本体  {len(program):,} bytes  (上限 {LIMIT:,} bytes)")
        if setup != program:
            print("選択したファイルは本体を含む ALTINST2 です。")
        print(
            "fix_img_windows.cmd でこのファイルを選び、取り込み用 IMG を作成してください。"
        )


def pick_source():
    try:
        from tkinter import TclError, filedialog
    except ImportError:
        raise ValueError(
            "Tk がありません。引数に元の IMG の場所を指定してください。"
        ) from None
    try:
        filename = filedialog.askopenfilename(
            title="Nihonium の IMG、ブラウザ本体または ALTINST2 を選択",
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
    recovery = parser.add_mutually_exclusive_group()
    recovery.add_argument(
        "--altos",
        type=Path,
        help="trusted ALTOS directory or build.py to rebuild a source-only package",
    )
    recovery.add_argument(
        "--app", type=Path, help="local browser ELF to use for a source-only package"
    )
    recovery.add_argument(
        "--check",
        action="store_true",
        help="inspect a local IMG or ELF and show instructions without writing or launching anything",
    )
    args = parser.parse_args()
    if args.check and args.output is not None:
        parser.error("--check では出力ファイルを指定できません。")
    try:
        source = args.source or pick_source()
        if args.check:
            check_input(source)
            return
        output = args.output or source.with_name(DEFAULT_NAME)
        if (
            not args.output
            and output.exists()
            and (args.source is None or os.name == "nt")
        ):
            for index in range(2, 1000):
                candidate = output.with_name(f"{output.stem}-{index}.img")
                if not candidate.exists():
                    output = candidate
                    break
        package(
            source,
            output,
            built_app=args.app,
            altos=args.altos,
            interactive=args.source is None or os.name == "nt",
        )
    except subprocess.CalledProcessError:
        parser.error(
            "ALTOS 用のビルドに失敗しました。上のメッセージを確認してください。"
        )
    except (ValueError, OSError) as exc:
        if args.check:
            parser.exit(1, f"確認結果  {exc}\n")
        parser.error(str(exc))


if __name__ == "__main__":
    main()
