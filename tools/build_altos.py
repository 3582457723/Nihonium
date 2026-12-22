"""Build the HTTPS edition and an optional import disk with the target OS toolchain."""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "NIHONIUM"
TLS_HEADER = Path("tools/app-sdk/tls/tls.h")
SDK_FILES = (
    TLS_HEADER,
    Path("tools/app-sdk/tls/build_tls_sdk.py"),
    Path("tools/build_alt_app.py"),
    Path("third_party/bearssl/inc/bearssl.h"),
    Path("third_party/mozilla_pkix/source.json"),
    Path("kernel/browser_roots.generated.h"),
)
DISK_FILES = (Path("build.py"),)
LLVM = ("clang", "clang++", "ld.lld", "llvm-ar")


def pick_build_file():
    try:
        from tkinter import TclError, filedialog
    except ImportError:
        raise ValueError(
            "Tk がありません。--pick の代わりに ALTOS のフォルダーを指定してください。"
        ) from None
    try:
        name = filedialog.askopenfilename(
            title="信頼できる ALTOS 本体の build.py を選択してください",
            filetypes=[("Python", "*.py")],
            initialfile="build.py",
            initialdir=str(ROOT),
        )
    except TclError:
        raise ValueError(
            "画面を開けません。--pick の代わりに ALTOS のフォルダーを指定してください。"
        ) from None
    if not name:
        raise ValueError("選択を取り消しました。")
    if Path(name).name.lower() != "build.py":
        raise ValueError("ALTOS 本体の build.py を選択してください。")
    return Path(name)


def source_root(path, needs_disk):
    path = path.expanduser().resolve()
    if path.name.lower() == "build.py":
        path = path.parent
    elif path.match(str(TLS_HEADER)):
        path = path.parents[3]
    if path.suffix.lower() in {".rar", ".zip", ".7z"} and not path.is_dir():
        raise ValueError(f"{path} をすべて展開し、中の build.py を指定してください。")
    required = SDK_FILES + (DISK_FILES if needs_disk else ())
    missing = [path / name for name in required if not (path / name).is_file()]
    if missing:
        detail = "\n".join(f"  {item}" for item in missing)
        if not path.is_dir():
            cause = "指定したフォルダーが見つかりません。"
        elif (path / "tools/app_engine.py").is_file() and not (
            path / TLS_HEADER
        ).is_file():
            cause = "この App Engine SDK には HTTPS 用の BearSSL SDK がありません。"
        else:
            cause = "ALTOS 本体の場所か、アーカイブの展開内容を確認してください。"
        raise ValueError(
            f"{cause}\n確認先  {path}\n見つからないファイル\n{detail}\n"
            "信頼できる ALTOS 本体をすべて展開し、build.py があるフォルダーを指定してください。"
            "\nWindows では --pick で build.py を選べます。"
        )
    return path


def compiler_environment(altos, *, windows):
    env = os.environ.copy()
    missing = [tool for tool in LLVM if not shutil.which(tool)]
    if windows and missing:
        # Only consider LLVM bundled with the explicitly selected ALTOS tree.
        downloads = altos / "build/downloads"
        for folder in sorted(downloads.glob("llvm-mingw-*/bin"), reverse=True):
            if all((folder / (tool + ".exe")).is_file() for tool in LLVM):
                env["PATH"] = str(folder) + os.pathsep + env.get("PATH", "")
                print(f"LLVM  {folder}", flush=True)
                return env
    if missing:
        raise ValueError(
            "LLVM の bin フォルダーを PATH に追加してください。"
            + "\n見つからないツール  "
            + ", ".join(missing)
        )
    return env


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
    header = altos / TLS_HEADER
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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    locations = parser.add_mutually_exclusive_group(required=True)
    locations.add_argument(
        "altos",
        nargs="?",
        type=Path,
        help="trusted ALTOS source directory or its build.py",
    )
    locations.add_argument(
        "--pick", action="store_true", help="select ALTOS build.py in a file dialog"
    )
    parser.add_argument(
        "--disk",
        type=Path,
        nargs="?",
        const=True,
        metavar="IMAGE",
        help="create a new FAT32 import disk (default: nihonium-setup.img under ALTOS)",
    )
    parser.add_argument(
        "--check", action="store_true", help="check SDK and LLVM paths without building"
    )
    parser.add_argument(
        "--output", type=Path, help="build the browser ELF into a new file"
    )
    args = parser.parse_args(argv)
    dest = ROOT / "dist/NIHONIUM.ELF"
    if args.output:
        dest = args.output.resolve()
        if dest.suffix.lower() != ".elf" or dest.exists():
            parser.error("--output には新しい .elf ファイルを指定してください。")
    elif dest.exists():
        with dest.open("rb") as stream:
            if stream.read(16)[8:16] == b"ALTINST2":
                parser.error(
                    f"{dest} は ALTINST2 です。別の場所に保存するか fix_img_windows.cmd を使ってください。"
                )
    try:
        selected = pick_build_file() if args.pick else args.altos
        altos = source_root(selected, args.disk is not None)
        if not (SOURCE / "main.c").is_file():
            raise ValueError(
                f"{SOURCE / 'main.c'} がありません。Nihonium の ZIP をすべて展開してください。"
            )
        disk = altos / "nihonium-setup.img" if args.disk is True else args.disk
        if disk is not None:
            disk = disk.resolve()
            if disk.suffix.lower() != ".img":
                raise ValueError(
                    "取り込み用ディスクには .img ファイルを指定してください。"
                )
            if disk.exists():
                raise ValueError(
                    f"{disk} は既にあります。--disk に別の新しいファイル名を指定してください。"
                )
        env = compiler_environment(altos, windows=os.name == "nt")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"ALTOS  {altos}\nTLS    {altos / TLS_HEADER}", flush=True)
    if args.check:
        print("OK  SDK / LLVM")
        return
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
            env=env,
            check=True,
        )
    if disk:
        subprocess.run(
            [sys.executable, ROOT / "tools/setup_image.py", dest, disk],
            cwd=altos,
            env=env,
            check=True,
        )
        print(f'python "{altos / "build.py"}" run --safe --volume-image "{disk}"')


if __name__ == "__main__":
    main()
