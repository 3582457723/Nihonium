"""Execute the app with a simulated ALTOS ABI, fixture responses and a loopback HTTP test."""

import socket
import struct
import threading
import unittest
from collections import deque
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from PIL import Image
from unicorn import UC_ARCH_X86, UC_HOOK_INTR, UC_MODE_64, Uc
from unicorn.x86_const import (
    UC_X86_REG_RAX,
    UC_X86_REG_RDI,
    UC_X86_REG_RDX,
    UC_X86_REG_RSI,
    UC_X86_REG_RSP,
)

ELF = Path(__file__).resolve().parents[1] / "NIHONIUM/dist/NIHONIUM/APP.ELF"


def html(data):
    raw = data.encode("utf8")
    return (
        b"HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=UTF-8\r\nTransfer-Encoding: chunked\r\n\r\n"
        + f"{len(raw):x};name=test\r\n".encode()
        + raw
        + b"\r\n0\r\nX-Final: ok\r\n\r\n"
    )


def keys(text):
    return [(1, 0, 0, 0, ord(c)) for c in text]


def click(x, y):
    return [(2, 1, x, y, 0), (2, 0, x, y, 0)]


class Altos:
    elf = ELF

    def __init__(self, size=(160, 120), game=True):
        self.size = size
        self.game = game
        self.images = []
        self.surface = Image.new("RGB", size)
        self.ticks = 0
        self.requests = []
        self.dns = []
        self.sockets = []
        self.closed = []
        self.events = deque()
        self.pending = False
        self.completed = False
        self.reply = b""
        self.did_wait = False
        self.drawn = False

    def run(self, actions=(), replies=()):
        self.batches = deque([*actions, keys("q")])
        self.replies = deque(replies)
        raw = self.elf.read_bytes()
        assert raw[:6] == b"\x7fELF\x02\x01"
        cpu = Uc(UC_ARCH_X86, UC_MODE_64)
        entry, ph = struct.unpack_from("<QQ", raw, 24)
        count = struct.unpack_from("<H", raw, 56)[0]
        for i in range(count):
            kind, flags, offset, va, _, length, memsz, _ = struct.unpack_from(
                "<II6Q", raw, ph + i * 56
            )
            assert kind not in (2, 3)
            if kind == 1:
                cpu.mem_map(va, (memsz + 4095) & ~4095)
                cpu.mem_write(va, raw[offset : offset + length])
                cpu.mem_protect(
                    va, (memsz + 4095) & ~4095, 1 | (flags & 2) | ((flags & 1) << 2)
                )
        cpu.mem_map(0x803FFF7000, 32768)
        cpu.reg_write(UC_X86_REG_RSP, 0x803FFFF000 - 8)
        cpu.hook_add(UC_HOOK_INTR, self.system)
        cpu.emu_start(entry, 0, timeout=30_000_000)
        assert self.completed, "ELF did not exit cleanly"
        return self

    def connect(self, ip, port):
        self.reply = self.replies.popleft()

    def send(self, block):
        return min(len(block), 19)

    def receive(self, limit):
        data = self.reply[: min(limit, 7)]
        self.reply = self.reply[len(data) :]
        return data

    def disconnect(self):
        pass

    def system(self, cpu, vector, _):
        assert vector == 0x82
        op, a, b, c = [
            cpu.reg_read(r)
            for r in (UC_X86_REG_RAX, UC_X86_REG_RDI, UC_X86_REG_RSI, UC_X86_REG_RDX)
        ]
        result = 0
        if op == 1:
            self.completed = a == 0
            cpu.emu_stop()
        elif op == 5:
            result = self.ticks
        elif op == 8:
            self.ticks += a
            if not self.pending and not self.events and self.batches:
                if self.drawn:
                    self.images.append(self.surface.copy())
                    self.drawn = False
                self.events.extend(self.batches.popleft())
        elif op == 23:
            self.dns.append(bytes(cpu.mem_read(a, b)).decode("ascii"))
            self.pending = True
            self.did_wait = False
            result = 7
        elif op == 24:
            if not self.did_wait:
                result = -11
                self.did_wait = True
            else:
                assert a == 7 and b != 0
                cpu.mem_write(b, struct.pack("<II", 1, 0xC0000201))
                self.pending = False
        elif op == 17:
            self.sockets.append((a, b))
            self.requests.append(bytearray())
            self.connect(a, b)
            self.pending = True
            self.did_wait = False
            result = 9
        elif op == 20:
            assert a == 9
            result = 10
        elif op == 18:
            assert a == 9 and 0 < c <= 1200
            result = self.send(bytes(cpu.mem_read(b, c)))
            self.requests[-1].extend(cpu.mem_read(b, result))
        elif op == 19:
            assert a == 9 and 0 < c <= 1200
            if not self.did_wait:
                result = -11
                self.did_wait = True
            else:
                data = self.receive(c)
                result = len(data)
                if result:
                    cpu.mem_write(b, data)
        elif op == 21:
            self.disconnect()
            self.closed.append(a)
            self.pending = False
        elif op == 80:
            if self.game:
                result = -13
            else:
                cpu.mem_write(a, struct.pack("<4I", *self.size, 1, 512))
        elif op in (81, 83):
            if op == 83:
                assert self.game
                x, y, w, h, ptr = 0, 0, 160, 120, a
            else:
                assert not self.game
                x, y, w, h = struct.unpack("<4I", cpu.mem_read(a, 16))
                assert w * h <= 512 and x + w <= self.size[0] and y + h <= self.size[1]
                ptr = b
            pixels = bytes(cpu.mem_read(ptr, w * h * 4))
            self.surface.paste(
                Image.frombytes("RGB", (w, h), pixels, "raw", "BGRX"), (x, y)
            )
            self.drawn = True
        elif op in (82, 84):
            if self.events:
                cpu.mem_write(a, struct.pack("<IIiii", *self.events.popleft()))
                result = 1
            else:
                result = -11
        else:
            raise AssertionError(f"unexpected kernel service {op}")
        cpu.reg_write(UC_X86_REG_RAX, result)


class LoopbackAltos(Altos):
    """Forward only the four TCP primitives to a temporary test origin."""

    def __init__(self, endpoint):
        super().__init__()
        self.endpoint = endpoint
        self.connection = None

    def connect(self, ip, port):
        if (socket.inet_ntoa(struct.pack(">I", ip)), port) != self.endpoint:
            raise AssertionError("unexpected destination")
        self.connection = socket.create_connection(self.endpoint, timeout=3)

    def send(self, block):
        return self.connection.send(block)

    def receive(self, limit):
        return self.connection.recv(limit)

    def disconnect(self):
        self.connection.close()


class TestNative(unittest.TestCase):
    def test_loopback_http(self):
        paths = []

        class Origin(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                paths.append(
                    (self.path, self.headers["Host"], self.headers["User-Agent"])
                )
                page = (
                    '<h1>日本語</h1><a href="/next">読む</a>'
                    if self.path == "/start"
                    else "<p>2</p>"
                )
                raw = page.encode("utf8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        with HTTPServer(("127.0.0.1", 0), Origin) as server:
            host = f"127.0.0.1:{server.server_port}"
            os = LoopbackAltos(server.server_address)
            worker = threading.Thread(
                target=server.serve_forever, args=(0.05,), daemon=True
            )
            worker.start()
            try:
                os.run([keys(f"/http://{host}/start\r"), keys("\t\r")])
            finally:
                if os.connection:
                    os.connection.close()
                server.shutdown()
                worker.join()
        self.assertEqual(
            paths, [(path, host, "Nihonium-ALTOS/0.1") for path in ("/start", "/next")]
        )
        self.assertEqual(os.closed, [9, 9])
        self.assertIn((25, 72, 171), os.images[-2].get_flattened_data())
        self.assertNotIn((25, 72, 171), os.images[-1].get_flattened_data())

    def test_offline(self):
        os = Altos().run([keys("?"), keys("\t\r"), keys("h")])
        self.assertEqual((os.sockets, os.dns), ([], []))
        self.assertNotEqual(os.images[0].tobytes(), os.images[1].tobytes())
        self.assertNotEqual(os.images[1].tobytes(), os.images[2].tobytes())
        # Back is now active in the toolbar. The page itself must be identical.
        page = (0, 23, 160, 120)
        self.assertEqual(
            os.images[0].crop(page).tobytes(), os.images[-1].crop(page).tobytes()
        )

    def test_inline_color(self):
        def colors(body):
            os = Altos().run([keys("/http://test.example/\r")], [html(body)])
            return set(os.images[-1].crop((0, 23, 160, 104)).get_flattened_data())

        palette = colors(
            '<p style="color: #123">A<span style="COLOR: #abcdef">B</span>C</p>'
        )
        self.assertIn((17, 34, 51), palette)
        self.assertIn((171, 205, 239), palette)
        self.assertEqual(
            colors('<b style="color:#3c74">X</b>'),
            colors('<i style="color:#33cc7744">X</i>'),
        )
        self.assertEqual(colors('<span style="color: #z12">X</span>'), colors("X"))
        self.assertEqual(colors('<span style="color:#a11"></span>B'), colors("B"))

    def test_link_key_on_desktop(self):
        os = Altos().run(
            [keys("/http://192.0.2.4/index\r"), keys("n\r")],
            [html('<a href="/first">Next</a>'), html("OK")],
        )
        self.assertEqual([x.split()[1] for x in os.requests], [b"/index", b"/first"])

    def test_widget(self):
        os = Altos((320, 224), False).run([click(130, 118)])
        self.assertEqual(os.sockets, [])
        self.assertNotEqual(os.images[0].tobytes(), os.images[-1].tobytes())

    def test_pointer_navigation(self):
        os = Altos().run(
            [
                click(35, 60),
                keys("http://docs.example/"),
                click(133, 60),
                click(10, 33),
            ],
            [html('<a href="/next">Next</a>'), html("Page 2")],
        )
        self.assertEqual([x.split()[1] for x in os.requests], [b"/", b"/next"])
        self.assertEqual(os.closed, [9, 9])

    def test_redirect_limit(self):
        redirect = b"HTTP/1.1 302 Found\r\nLocation: /loop\r\nContent-Length: 0\r\n\r\n"
        os = Altos().run([keys("/http://192.0.2.9/loop\r")], [redirect] * 5)
        self.assertEqual(len(os.requests), 5)
        self.assertEqual(os.closed, [9] * 5)

    def test_navigation(self):
        os = Altos().run(
            [keys("/http://docs.example:8080/a/b?q=2#skip\r"), keys("\t\r")],
            [
                html(
                    '<title>Not displayed</title><h1>HTML</h1><a href="../next?x=1&amp;y=2">Next</a>'
                ),
                html("<p>Hello</p>"),
            ],
        )
        self.assertEqual(os.sockets, [(0xC0000201, 8080)] * 2)
        self.assertEqual(os.closed, [9, 9])
        self.assertEqual(os.dns, ["docs.example"] * 2)
        self.assertTrue(
            os.requests[0].startswith(
                b"GET /a/b?q=2 HTTP/1.1\r\nHost: docs.example:8080\r\n"
            )
        )
        self.assertTrue(os.requests[1].startswith(b"GET /next?x=1&y=2 HTTP/1.1\r\n"))
        self.assertIn((25, 72, 171), os.images[-2].get_flattened_data())
        self.assertNotIn((25, 72, 171), os.images[-1].get_flattened_data())

    def test_https_never_downgraded(self):
        os = Altos().run([keys("/https://example.org/\r")])
        self.assertEqual((os.dns, os.sockets), ([], []))
        os = Altos().run(
            [keys("/http://192.0.2.3/\r")],
            [
                b"HTTP/1.1 301 Moved\r\nLocation: https://example.org/\r\nContent-Length: 0\r\n\r\n"
            ],
        )
        self.assertEqual(os.sockets, [(0xC0000203, 80)])
        self.assertEqual(os.closed, [9])

    def test_hidden_html(self):
        def render(page):
            os = Altos().run([keys("/http://test.example/\r")], [html(page)])
            return os.images[-1].tobytes()

        self.assertEqual(
            render(
                "<head><title>test</title></head><!--note--><script>foo()</script><style>h1{}</style><p>HTML &amp; 日本語</p>"
            ),
            render("<p>HTML &#38; 日本語</p>"),
        )
        self.assertNotEqual(render("<p>日本語</p>"), render("<p>ABC</p>"))

    def test_entities(self):
        def render(data):
            return (
                Altos()
                .run([keys("http://test.example/\r")], [html(data)])
                .images[-1]
                .tobytes()
            )

        self.assertEqual(
            render("&lpar;A&rpar; &sol; &#x65E5;&#26412; &colon; &bsol;"),
            render("(A) / 日本 : " + chr(92)),
        )
        self.assertEqual(
            render("&#xZZ; &#no; &unrecognized;"),
            render("&amp;#xZZ; &amp;#no; &amp;unrecognized;"),
        )
        self.assertNotEqual(render("&lpar;A&rpar;"), render("&amp;lpar;A&amp;rpar;"))

    def test_bad_framing(self):
        base = b"HTTP/1.1 200 OK\r\n"
        chunks = b"Transfer-Encoding: chunked\r\n"
        for response in [
            base + chunks + b"\r\nzz\r\n",
            base + chunks + b"\r\n8\r\nshort",
            base + b"Content-Length: 32769\r\n\r\n",
            base + chunks + b"Content-Length: 0\r\n\r\n",
            base + b"Content-Length: 5\r\n\r\nabc",
            base + b"Content-Type: text/htmlxyz\r\n\r\nabc",
        ]:
            with self.subTest(response=response):
                os = Altos().run([keys("/http://192.0.2.7/\r")], [response])
                self.assertEqual(os.closed, [9])
                self.assertIn(
                    (233, 84, 52),
                    os.images[-1].crop((0, 23, 160, 100)).get_flattened_data(),
                )

    def test_unsafe_urls(self):
        for spec in (
            "http://u:p@localhost/",
            "http://test:65536/",
            "http:///test",
            "file:///etc/hosts",
            "http://abc..def",
            "javascript:void(0)",
        ):
            with self.subTest(url=spec):
                os = Altos().run([keys("/" + spec + "\r")])
                self.assertEqual((os.sockets, os.dns), ([], []))

    def test_http_redirect(self):
        os = Altos().run(
            [keys("/http://192.0.2.7/a/b\r")],
            [
                b"HTTP/1.1 302 Found\r\nLocation: ../new?q=a\r\nContent-Length: 0\r\n\r\n",
                b'HTTP/1.0 200 OK\r\nContent-Type: text/plain\r\n\r\n<a href="/a">No link</a>',
            ],
        )
        self.assertEqual(os.closed, [9, 9])
        self.assertTrue(os.requests[-1].startswith(b"GET /new?q=a HTTP/1.1"))
        self.assertNotIn((25, 72, 171), os.images[-1].get_flattened_data())

    def test_history_case_sensitive_path(self):
        os = Altos().run(
            [
                keys("/http://192.0.2.4/A\r"),
                keys("/http://192.0.2.4/a\r"),
                keys(chr(0x103)),
                keys(chr(0x104)),
            ],
            [html("text")] * 4,
        )
        self.assertEqual(
            [x.split()[1] for x in os.requests], [b"/A", b"/a", b"/A", b"/a"]
        )


if __name__ == "__main__":
    unittest.main()
