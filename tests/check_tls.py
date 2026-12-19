"""Exercise the actual TLS ELF against a private offline HTTPS origin.

The ephemeral trust root only goes into a temporary test binary built using
the OS SDK's isolated test support. The release ELF must reject that root.
"""

import importlib.util
import os
import ssl
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from test_native import Altos, html, keys
from unicorn.x86_const import UC_X86_REG_RAX, UC_X86_REG_RDI, UC_X86_REG_RSI

REPO = Path(__file__).resolve().parents[1]


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Endpoint(Altos):
    def __init__(self, elf, server, page=None):
        super().__init__()
        self.elf = elf
        self.server = server
        self.page = page
        self.plain = []
        self.now = int(time.time() * 1_000_000)
        self.entropy = True

    def system(self, cpu, vector, data):
        op = cpu.reg_read(UC_X86_REG_RAX)
        if op == 92:
            cpu.reg_write(UC_X86_REG_RAX, self.now)
        elif op == 31:
            ptr = cpu.reg_read(UC_X86_REG_RDI)
            n = cpu.reg_read(UC_X86_REG_RSI)
            assert n == 32
            if self.entropy:
                cpu.mem_write(ptr, os.urandom(n))
            cpu.reg_write(UC_X86_REG_RAX, n if self.entropy else -5)
        else:
            super().system(cpu, vector, data)

    def connect(self, ip, port):
        assert port == 443
        self.client_data = ssl.MemoryBIO()
        self.server_data = ssl.MemoryBIO()
        self.conn = self.server.wrap_bio(
            self.client_data, self.server_data, server_side=True
        )
        self.request = b""
        self.replied = False

    def send(self, block):
        self.client_data.write(block)
        if not self.replied:
            try:
                self.conn.do_handshake()
                self.request += self.conn.read()
                if self.request.endswith(b"\r\n\r\n"):
                    self.plain.append(self.request)
                    self.replied = True
                    self.conn.write(
                        self.page or html('<h1>HTTPS</h1><a href="../next">next</a>')
                    )
                    self.conn.unwrap()
            except ssl.SSLWantReadError:
                pass
            except ssl.SSLError as exc:
                if "ALERT" not in str(exc):
                    raise
        return len(block)

    def receive(self, limit):
        return self.server_data.read(min(229, limit))


def certificates(tmp):
    root = tmp / "third_party/browser-roots.pem"
    root.parent.mkdir()
    (tmp / "kernel").mkdir()

    def openssl(*args):
        subprocess.run(["openssl", *args], cwd=tmp, check=True, stderr=subprocess.PIPE)

    openssl(
        "req",
        "-x509",
        "-nodes",
        "-newkey",
        "rsa:2048",
        "-keyout",
        "ca.key",
        "-out",
        root,
        "-days",
        "1",
        "-subj",
        "/CN=Local test CA",
        "-addext",
        "basicConstraints=critical,CA:TRUE",
    )
    openssl(
        "req",
        "-new",
        "-nodes",
        "-newkey",
        "rsa:2048",
        "-keyout",
        "leaf.key",
        "-out",
        "leaf.csr",
        "-subj",
        "/CN=reader.test",
    )
    (tmp / "ext").write_text(
        "subjectAltName=DNS:reader.test\nbasicConstraints=CA:FALSE\nkeyUsage=digitalSignature\nextendedKeyUsage=serverAuth\n"
    )
    openssl(
        "x509",
        "-req",
        "-in",
        "leaf.csr",
        "-CA",
        root,
        "-CAkey",
        "ca.key",
        "-CAcreateserial",
        "-days",
        "1",
        "-extfile",
        "ext",
        "-out",
        "leaf.pem",
    )
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(tmp / "leaf.pem", tmp / "leaf.key")
    return ctx


def build_test(altos, tmp):
    sys.path.insert(0, str(altos / "tools"))
    sdk = load(altos / "tools/app-sdk/tls/build_tls_sdk.py")
    roots = load(altos / "tools/generate_browser_roots.py")
    roots.ROOT = tmp
    roots.generate()
    archive = sdk._build(tmp / "sdk", tmp / "kernel/browser_roots.generated.h")
    builder = load(REPO / "tools/build_altos.py")
    folder = tmp / "app"
    builder.stage(folder, altos)
    native = load(altos / "tools/alang_native.py")
    native.compile_object(folder / "main.c", tmp / "main.o")
    native.compile_object(folder / "browser.cpp", tmp / "browser.o")
    dest = tmp / "test.ELF"
    native.link_objects([tmp / "main.o", tmp / "browser.o", archive], dest)
    load(altos / "tools/build_alt_app.py").validate_elf(dest.read_bytes())
    return dest


def check(altos, tmp):
    ctx = certificates(tmp)
    test = build_test(altos, tmp)
    navigate = keys("/https://reader.test/doc/start\r")
    ok = Endpoint(test, ctx).run([navigate, keys("n\r")])
    assert len(ok.plain) == 2, (ok.sockets, ok.closed, len(ok.plain))
    assert ok.plain[0].startswith(b"GET /doc/start HTTP/1.1\r\nHost: reader.test\r\n")
    assert ok.plain[1].startswith(b"GET /next HTTP/1.1\r\n")
    assert (25, 72, 171) in ok.images[-1].get_flattened_data()
    print("Verified HTTPS and relative navigation")
    redirect = Endpoint(
        test,
        ctx,
        b"HTTP/1.1 302 Found\r\nLocation: http://reader.test/\r\nContent-Length: 0\r\n\r\n",
    )
    redirect.run([navigate])
    assert len(redirect.sockets) == len(redirect.plain) == 1
    print("Blocked redirect to plaintext")
    for failure in ["hostname", "untrusted", "clock", "expired", "entropy"]:
        endpoint = Endpoint(
            REPO / "dist/NIHONIUM.ELF" if failure == "untrusted" else test, ctx
        )
        if failure == "clock":
            endpoint.now = -5
        if failure == "expired":
            endpoint.now += 3 * 86400 * 1000000
        if failure == "entropy":
            endpoint.entropy = False
        endpoint.run(
            [keys("/https://other.test/\r") if failure == "hostname" else navigate]
        )
        assert (
            len(endpoint.sockets) == 1 and endpoint.closed == [9] and not endpoint.plain
        )
        print("Rejected", failure)


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        check(Path(sys.argv[1]).resolve(), Path(temp))
