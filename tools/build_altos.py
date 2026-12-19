"""Build the HTTPS edition and an optional import disk with the target OS toolchain."""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "NIHONIUM"


def include_glyph(code, ui):
    # The full font is kept for the smaller HTTP build. Include JIS level 1,
    # kana, punctuation and all user interface strings in the TLS build.
    if code < 256 or chr(code) in ui:
        return True
    try:
        b = chr(code).encode("euc_jp")
    except UnicodeEncodeError:
        return False
    return len(b) == 2 and b[0] <= 0xCF


def stage(folder, altos):
    header = altos / "tools/app-sdk/tls/tls.h"
    if not header.is_file():
        raise FileNotFoundError(
            "The ALTOS source tree with the BearSSL app SDK is required"
        )
    shutil.copytree(SOURCE, folder, ignore=shutil.ignore_patterns("dist"))
    shutil.copyfile(header, folder / "tls.h")
    for name in ("main.c", "browser.cpp"):
        unit = folder / name
        unit.write_bytes(b"#define NH_TLS 1\n" + unit.read_bytes())
    ui = set(
        "".join(
            path.read_text(encoding="utf8")
            for path in folder.iterdir()
            if path.suffix in (".c", ".cpp", ".h")
        )
    )
    font = folder / "misaki.inc"
    rows = font.read_text(encoding="utf8").splitlines(keepends=True)
    font.write_text(
        "".join(
            row
            for row in rows
            if not row.startswith("{") or include_glyph(int(row[1:].split(",")[0]), ui)
        ),
        encoding="utf8",
    )
    with (folder / "app.toml").open("a", encoding="utf8") as out:
        out.write('sdk = ["bearssl"]\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "altos", type=Path, help="trusted ALTOS source directory containing build.py"
    )
    parser.add_argument(
        "--disk", type=Path, help="also create a new FAT application import disk"
    )
    args = parser.parse_args()
    altos = args.altos.resolve()
    dest = ROOT / "dist/NIHONIUM.ELF"
    if args.disk and args.disk.exists():
        parser.error("use a new disk filename")
    with TemporaryDirectory() as tmp:
        folder = Path(tmp) / "NIHONIUM"
        stage(folder, altos)
        subprocess.run(
            [
                sys.executable,
                altos / "tools/build_alt_app.py",
                folder / "main.c",
                dest,
                "--link",
                folder / "browser.cpp",
                "--sdk",
                "bearssl",
            ],
            check=True,
        )
    if args.disk:
        subprocess.run(
            [sys.executable, altos / "tools/app_disk.py", args.disk.resolve(), dest],
            cwd=altos,
            check=True,
        )


if __name__ == "__main__":
    main()
