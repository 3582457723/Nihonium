import asyncio
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from playwright.async_api import async_playwright

from host.browser import Profile, Session, destination, launch
from host.protocol import Tiles, rgb565
from host.server import Bridge


class Core(unittest.TestCase):
    def test_address(self):
        self.assertEqual(
            destination("example.com/path", "Bing"), "https://example.com/path"
        )
        self.assertEqual(
            destination("http://localhost:5252/a", "Google"), "http://localhost:5252/a"
        )
        self.assertEqual(
            destination("検索 テスト", "DuckDuckGo"),
            "https://duckduckgo.com/?q=%E6%A4%9C%E7%B4%A2+%E3%83%86%E3%82%B9%E3%83%88",
        )
        for bad in (
            "file:///tmp/test",
            "javascript:alert(1)",
            "data:,x",
            "chrome://settings",
            "https://foo:bar@example.org",
            "http://a:66666/",
            "https://[::",
            "https://evil\\example.org",
            "a" * 4097,
        ):
            with self.assertRaises(ValueError):
                destination(bad, "Google")

    def test_delta(self):
        image = Image.new("RGB", (35, 17), "red")
        self.assertEqual(rgb565(image), b"\x00\xf8" * (35 * 17))
        t = Tiles()
        self.assertEqual(len(t.encode(image)), 2 + 4 * 10)
        self.assertEqual(t.encode(image), b"\0\0")
        image.putpixel((34, 16), (0, 255, 255))
        self.assertEqual(
            t.encode(image), bytes.fromhex("0100 2000 1000 03 01 0600 00f8 00f8 ff07")
        )

    def test_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "p"
            path.write_text('{"links": [["a","file:///etc"],null,0],"theme":"bad"}')
            p = Profile(path)
            self.assertEqual((p.links, p.theme), ([], "sunset"))
            p.theme = "night"
            p.save()
            self.assertEqual(Profile(path).theme, "night")


class Client(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_handshake(self):
        b = Bridge(None, None)
        srv = await asyncio.start_server(b.handle, "127.0.0.1", 0)
        async with srv:
            for header in [b"GET / HT", b"NH01\0\0\0\0", b"NH01\x80\x02\xe0\x01"]:
                r, w = await asyncio.open_connection(*srv.sockets[0].getsockname())
                w.write(header)
                if header.endswith(b"\x01"):
                    self.assertEqual(await r.readexactly(1), b"P")
                    w.write(b"!!!!!!")
                    self.assertEqual(await r.readexactly(1), b"N")
                self.assertEqual(await r.read(), b"")
                w.close()
                await w.wait_closed()

    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.profile = Profile(Path(self.tmp.name) / "settings")
        self.pw = await async_playwright().start()
        self.browser = await launch(self.pw)
        self.s = Session(self.browser, (900, 660), self.profile)
        await self.s.start()

        async def sample(route):
            if route.request.url.endswith("/fail"):
                await route.abort("connectionfailed")
                return
            html = """<!doctype html><title>One</title>
            <body style="margin:0;background:rgb(17, 85, 136);height:2000px">
            <a href="/two" style="display:block;width:150px;height:45px">Second</a>
            <input id="text"><a target="_blank" href="/popup">Popup</a>
            <script>document.body.dataset.js="yes"</script>"""
            if route.request.url.endswith("/two"):
                html = "<title>Two</title>2"
            await route.fulfill(content_type="text/html", body=html)

        await self.s.web.route("**/*", sample)
        self.errors = []
        self.s.shell.on("pageerror", lambda e: self.errors.append(str(e)))

    async def asyncTearDown(self):
        await self.s.close()
        await self.browser.close()
        await self.pw.stop()
        self.tmp.cleanup()
        self.assertEqual(self.errors, [])

    async def click(self, selector):
        box = await self.s.shell.locator(selector).first.bounding_box()
        self.assertTrue(box, selector)
        x = box["x"] + box["width"] / 2
        y = box["y"] + box["height"] / 2
        await self.s.pointer(x, y, 1)
        await self.s.pointer(x, y, 0)

    async def open(self, text):
        await self.s.press("Control+l")
        for ch in text:
            await self.s.press(ch)
        await self.s.press("Enter")
        await self.s.tab.job
        await self.s.sync()

    async def test_navigation(self):
        s = self.s
        await self.open("example.com")
        self.assertEqual(s.tab.page.url, "https://example.com/")
        self.assertEqual(
            await s.tab.page.locator("body").get_attribute("data-js"), "yes"
        )
        self.assertEqual(await s.tab.page.evaluate("typeof takeActions"), "undefined")
        frame = await s.frame()
        self.assertEqual(frame.getpixel((300, 400)), (17, 85, 136))
        self.assertEqual(s.tab.title, "One")
        await s.pointer(34, s.bar + 19, 1)
        await s.pointer(34, s.bar + 19, 0)
        await s.tab.page.wait_for_url("**/two")
        await s.sync()
        self.assertEqual(s.tab.title, "Two")
        await self.click("#back")
        await s.tab.page.wait_for_url("https://example.com/")
        await s.sync()
        self.assertTrue(s.tab.forward)
        await self.click("#forward")
        await s.tab.page.wait_for_url("**/two")
        await s.sync()
        await self.click("#star")
        self.assertEqual(
            Profile(self.profile.path).bookmarks, [["Two", "https://example.com/two"]]
        )
        await self.click("#bookmarks")
        self.assertTrue(s.panel)
        await s.frame()
        await self.click("#dismiss")
        await self.click("#new")
        self.assertEqual((s.index, len(s.tabs)), (1, 2))
        await self.click(".tab .caption")
        self.assertEqual(s.index, 0)
        await s.press("Control+w")
        self.assertEqual(len(s.tabs), 1)
        await self.click("#history")
        self.assertEqual(len(s.history), 2)
        await self.click("#contents>.item")
        self.assertEqual(s.history, [])
        await s.press("Escape")
        await self.open("https://example.com/fail")
        self.assertTrue(s.tab.error)
        await self.click("#goHome")
        await s.tab.job
        self.assertTrue(await s.shell.locator("main").is_visible())

    async def test_search_and_settings(self):
        s = self.s
        await self.click("#customize")
        await self.click('button:text-is("月夜")')
        await self.click('button:text-is("Bing")')
        self.assertEqual(self.profile.engine, "Bing")
        self.assertEqual(self.profile.theme, "night")
        await self.click("#dismiss")
        await self.click(".tile:last-child")
        for ch in "Sample":
            await s.press(ch)
        await s.press("Tab")
        for ch in "example.org":
            await s.press(ch)
        await s.press("Enter")
        self.assertEqual(self.profile.links[-1], ["Sample", "https://example.org/"])
        await self.click("#query")
        for ch in "日本 123":
            await s.press(ch)
        await s.press("Enter")
        await s.tab.job
        await s.sync()
        self.assertEqual(
            s.tab.page.url, "https://www.bing.com/search?q=%E6%97%A5%E6%9C%AC+123"
        )
        await self.click("#home")
        await s.tab.job
        await s.sync()
        self.assertEqual(s.tab.url, "about:blank")
        self.assertFalse(await s.shell.locator("#query").input_value())

    async def test_first_page_navigation_input_popup(self):
        s = self.s
        await self.open("example.com")
        await self.click("#back")
        await s.tab.page.wait_for_url("about:blank")
        await s.sync()
        self.assertTrue(s.tab.forward)
        await self.click("#forward")
        await s.tab.page.wait_for_url("https://example.com/")
        await s.sync()
        await s.pointer(26, s.bar + 51, 1)
        await s.pointer(26, s.bar + 51, 0)
        for k in "ALTOS":
            await s.press(k)
        self.assertEqual(await s.tab.page.locator("#text").input_value(), "ALTOS")
        await s.pointer(26, s.bar + 81, 0, -2)
        await s.tab.page.wait_for_function("window.scrollY>0")
        await s.tab.page.locator("a[target]").click()
        for _ in range(40):
            if len(s.tabs) > 1:
                break
            await asyncio.sleep(0.05)
        self.assertEqual(len(s.tabs), 2)
        await s.tab.job
        self.assertEqual(s.tab.page.url, "https://example.com/popup")
