"""Smoke-test the real ALTOS kernel and an isolated TLS origin, without external access."""

import argparse
import json
import struct
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from check_tls import REPO, Endpoint, build_test, certificates, html


def origin_class(network):
    class Origin(network.Network):
        """Feed the SDK's isolated network with ciphertext produced by a real TLS server."""

        tcp_port = 443

        def tcp(self, packet):
            port, dest, sequence = struct.unpack_from("!HHI", packet)
            if dest != 443:
                return
            flags = packet[13]
            data = packet[(packet[12] >> 4) * 4 :]
            if flags & 2:
                page = '<h1>Nihonium Browser</h1><p style="color:#257048">HTTPS / ALTOS</p><a href="/next">次のページ</a>'
                if self.requests:
                    page = "<h2>リンク先</h2><p>日本語のページ</p>"
                peer = Endpoint(None, self.ssl_context, html(page))
                peer.connect(network.GW, dest)
                state = {
                    "sequence": 2000000 + port,
                    "ack": (sequence + 1) & 0xFFFFFFFF,
                    "peer": peer,
                }
                self.connections[port] = state
                self.tcp_send(port, state, 0x12)
                return
            state = self.connections.get(port)
            if not state or flags & 4:
                return
            if data or flags & 1:
                if sequence != state["ack"]:
                    self.tcp_send(port, state, 0x10)
                    return
                state["ack"] = (sequence + len(data) + bool(flags & 1)) & 0xFFFFFFFF
                self.tcp_send(port, state, 0x10)
                if data:
                    peer = state["peer"]
                    peer.send(data)
                    if peer.plain:
                        path = peer.plain.pop().split()[1]
                        self.requests.append(path)
                        print("HTTPS", path.decode(), flush=True)
                    while block := peer.receive(780):
                        self.tcp_send(port, state, 0x18, block)
                        time.sleep(0.006)

    return Origin


class VM:
    def __init__(self, args, folder, network, install):
        self.folder = folder
        boot = folder / "boot"
        self.log = folder / ("install.log" if install else "desktop.log")
        config = boot / "ALTOS.CFG"
        config.write_text(
            "safe=1\n" if install else "resolution=1280x800\n", encoding="ascii"
        )
        executable = ["qemu-system-x86_64"]
        if args.roms:
            executable += ["-L", str(args.roms)]
        disks = [
            "-drive",
            f"file=fat:ro:{boot.as_posix()},format=raw,if=ide,index=0,snapshot=on",
            "-drive",
            f"file={folder.as_posix()}/data.img,format=raw,if=none,id=data",
            "-device",
            "ide-hd,drive=data,bus=ide.0,unit=1,serial=ALTOS-DATA",
        ]
        if install:
            disks += [
                "-drive",
                f"file={folder.as_posix()}/apps.img,format=raw,if=none,id=apps,snapshot=on",
                "-device",
                "ide-hd,drive=apps,bus=ide.1,unit=0,serial=ALTOS-IMPORT",
            ]
        cmd = executable + [
            "-display",
            "none",
            "-bios",
            str(args.altos / "OVMF.fd"),
            "-m",
            "256M",
            "-cpu",
            "max",
            "-no-reboot",
            "-qmp",
            "stdio",
            "-serial",
            f"file:{self.log.as_posix()}",
            *disks,
            *network.arguments(),
        ]
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.cursor = 0
        self.proc.stdout.readline()
        self.qmp("qmp_capabilities")

    def qmp(self, method, **arguments):
        self.proc.stdin.write(
            json.dumps({"execute": method, "arguments": arguments}).encode() + b"\n"
        )
        self.proc.stdin.flush()
        while line := self.proc.stdout.readline():
            item = json.loads(line)
            if "error" in item:
                raise RuntimeError(item["error"])
            if "return" in item:
                return
        raise RuntimeError("QEMU stopped")

    def wait(self, text, timeout=40):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            data = self.log.read_bytes() if self.log.exists() else b""
            pos = data.find(text, self.cursor)
            if pos >= 0:
                self.cursor = pos + len(text)
                return
            if self.proc.poll() is not None:
                break
            time.sleep(0.1)
        raise AssertionError((text, data[-420:]))

    def key(self, key):
        self.qmp(
            "send-key",
            keys=[{"type": "qcode", "data": k} for k in key.split("+")],
            **{"hold-time": 20},
        )
        time.sleep(0.08)

    def command(self, text):
        for c in text + "\n":
            self.key(
                {
                    " ": "spc",
                    "/": "slash",
                    ":": "shift+semicolon",
                    ".": "dot",
                    "-": "minus",
                    "\n": "ret",
                }.get(c, c)
            )

    def close(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            self.proc.wait(timeout=10)


def check(args, tmp):
    root = args.altos
    sys.path.insert(0, str(root / "tests"))
    sys.path.insert(0, str(root))
    import qemu_arc_network as network
    from qemu_login import sign_in
    from tools.boot_layout import EFI_BOOT_RELATIVE, kernel_path, stage_boot

    if args.release:
        program = REPO / "dist/NIHONIUM.ELF"
        scenario = [("first", "/http://reader.test/", "/"), ("second", "n", "/next")]
    else:
        ctx = certificates(tmp)
        program = build_test(root, tmp).rename(tmp / "NIHONIUM.ELF")
        scenario = [("first", "/https://reader.test/", b"/"), ("second", "n", b"/next")]
    subprocess.run(
        [sys.executable, REPO / "tools/setup_image.py", program, tmp / "apps.img"],
        check=True,
    )
    # The IMG is separate from the internal filesystem used by app install.
    member = "nihonium" if args.release else "setup"
    local = "/nihonium.elf" if args.release else "/nh/nihonium.elf"
    stage_boot(
        tmp / "boot", kernel_path(root / "iso"), root / "iso" / EFI_BOOT_RELATIVE
    )
    (tmp / "data.img").write_bytes(bytes(1048576))
    for install in [True, False]:
        origin = network.Network() if args.release else origin_class(network)()
        if not args.release:
            origin.ssl_context = ctx
        vm = VM(args, tmp, origin, install)
        try:
            sign_in(vm.wait, vm.key, reboot=not install, timezone="japan")
            if install:
                vm.wait(b"altos> ")
                for command, expected in [
                    ("volumes", b"0  FAT32  read-only"),
                    ("volls 0 /", b"SETUP.ELF  "),
                    (None, b"NIHONIUM.ELF  "),
                    (
                        "app install /nihonium.elf",
                        b"Application unavailable or too large",
                    ),
                    ("runelf /nihonium.elf", b"Application unavailable or too large"),
                    *([] if args.release else [("mkdir /nh", b"Directory created.")]),
                    (f"volcopy 0 {local} /{member}.elf", b"Copied to the ALTOS"),
                    (f"app install {local}", b"Installed."),
                    ("app list", b"/PROGFILE/NIHONIUM.ELF"),
                    ("app approve nihonium", b"Executable hash approved"),
                    ("shutdown -i", b"invoking UEFI shutdown"),
                ]:
                    if command:
                        vm.command(command)
                    vm.wait(expected, timeout=20)
                assert vm.proc.wait(timeout=15) == 0
                print(
                    f"Installed from /{member.upper()}.ELF on an empty guest disk. Detaching installation media.",
                    flush=True,
                )
            else:
                vm.wait(b"Session ready")
                time.sleep(1)
                vm.key("tab")
                time.sleep(0.45)
                vm.command("terminal")
                vm.wait(b"App: 4")
                time.sleep(0.7)
                vm.command("app run nihonium")
                vm.wait(b"Application started")
                time.sleep(1)
                for label, cmd, path in scenario:
                    vm.command(cmd)
                    end = time.monotonic() + 22
                    while (
                        path not in origin.requests
                        and time.monotonic() < end
                        and not origin.errors
                    ):
                        time.sleep(0.15)
                    time.sleep(0.8)
                    if args.captures:
                        args.captures.mkdir(parents=True, exist_ok=True)
                        vm.qmp(
                            "screendump",
                            filename=str(args.captures.resolve() / (label + ".ppm")),
                        )
                    assert path in origin.requests, (
                        origin.requests,
                        origin.errors,
                        vm.log.read_bytes()[-260:],
                    )
                vm.key("q")
                vm.wait(b"Application finished.")
                print(
                    "PASS:",
                    "release HTTP" if args.release else "test HTTPS",
                    "and link navigation on the ALTOS kernel",
                )
        finally:
            vm.close()
            origin.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("altos", type=Path)
    parser.add_argument("--roms", type=Path)
    parser.add_argument("--captures", type=Path)
    parser.add_argument(
        "--release",
        action="store_true",
        help="test the production binary with the local HTTP origin",
    )
    opts = parser.parse_args()
    opts.altos = opts.altos.resolve()
    with TemporaryDirectory() as temp:
        check(opts, Path(temp).resolve())
