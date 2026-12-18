"""One Nihonium session. Chromium renders the UI and web content in separate contexts."""

from __future__ import annotations

import asyncio
import base64
import copy
import io
import json
import os
import re
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote_plus, urlsplit

from PIL import Image
from playwright.async_api import Browser, CDPSession, Error, Page

UI = Path(__file__).parent / "ui"
HOME = "about:blank"
ENGINES = {
    "Google": "https://www.google.com/search?q=",
    "DuckDuckGo": "https://duckduckgo.com/?q=",
    "Bing": "https://www.bing.com/search?q=",
}
DEFAULT_LINKS = [
    ["Google", "https://www.google.com/"],
    ["YouTube", "https://www.youtube.com/"],
    ["GitHub", "https://github.com/"],
    ["Wikipedia", "https://ja.wikipedia.org/"],
    ["ALTOS SDK", "https://github.com/Altice-kun/ALTOS-App_Engine"],
]
MAX_TABS = 12


def web_url(value: str) -> bool:
    if not value or len(value) > 4096 or re.search(r"[\x00-\x20\\\x7f]", value):
        return False
    try:
        u = urlsplit(value)
        return (
            u.scheme in ("http", "https")
            and bool(u.hostname)
            and u.username is None
            and u.password is None
            and u.port != 0
        )
    except ValueError:
        return False


def destination(value: str, engine: str) -> str:
    value = value.strip()
    if not value or value == "nihonium://home":
        return HOME
    if len(value) > 4096:
        raise ValueError("入力が長すぎます")
    if web_url(value):
        return value
    if re.match(r"^[a-zA-Z][a-zA-Z\d+.-]*:", value) and not re.match(
        r"^(?:localhost|[\w-]+(?:\.[\w-]+)+):\d+(?:/|$)", value
    ):
        raise ValueError("http または https の URL を入力してください")
    host = re.split(r"[/#?]", value)[0]
    if not re.search(r"\s", value) and (
        "." in host or host.startswith("[") or host.split(":")[0] == "localhost"
    ):
        url = "https://" + value
        if not web_url(url):
            raise ValueError("URL を確認してください")
        return url
    url = ENGINES[engine] + quote_plus(value)
    if not web_url(url):
        raise ValueError("検索語が長すぎます")
    return url


class Profile:
    """Explicitly saved preferences only. Cookies and browsing history are transient."""

    def __init__(self, path: Path):
        self.path = path
        self.engine = "Google"
        self.theme = "sunset"
        self.links = list(DEFAULT_LINKS)
        self.bookmarks = []
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(saved, dict):
                return
            if saved.get("engine") in list(ENGINES):
                self.engine = saved["engine"]
            if saved.get("theme") in ("sunset", "morning", "night"):
                self.theme = saved["theme"]
            for key, limit in [("links", 8), ("bookmarks", 200)]:
                rows = saved.get(key)
                if isinstance(rows, list):
                    setattr(
                        self,
                        key,
                        [
                            [item[0][:128], item[1]]
                            for item in rows
                            if isinstance(item, list)
                            and len(item) == 2
                            and all(isinstance(v, str) for v in item)
                            and web_url(item[1])
                        ][:limit],
                    )
        except (OSError, ValueError):
            pass

    def data(self):
        return {
            "engine": self.engine,
            "theme": self.theme,
            "links": self.links,
            "bookmarks": self.bookmarks,
        }

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with tempfile.NamedTemporaryFile(
            dir=self.path.parent, mode="w", encoding="utf8", delete=False
        ) as out:
            json.dump(self.data(), out, ensure_ascii=False)
        os.replace(out.name, self.path)


@dataclass
class Tab:
    page: Page
    cdp: CDPSession
    title: str = "新しいタブ"
    url: str = HOME
    back: bool = False
    forward: bool = False
    loading: bool = False
    error: str = ""
    job: asyncio.Task | None = None
    last_recorded: str = ""


class Session:
    def __init__(self, browser: Browser, size: tuple[int, int], profile: Profile):
        self.browser = browser
        self.width, self.height = size
        self.profile = profile
        self.tabs: list[Tab] = []
        self.index = 0
        self.history = []
        self.focus_web = False
        self.panel = False
        self.notice = False
        self.mouse_down = None
        self.closed = False
        self.toast = ""
        self.last_state = None
        self.handlers = set()

    @property
    def tab(self):
        return self.tabs[self.index]

    def background(self, coro):
        task = asyncio.create_task(coro)
        self.handlers.add(task)
        task.add_done_callback(self.handlers.discard)
        return task

    async def start(self):
        self.chrome = await self.browser.new_context(
            viewport={"width": self.width, "height": self.height},
            locale="ja-JP",
            accept_downloads=False,
        )
        self.shell = await self.chrome.new_page()
        html = (UI / "shell.html").read_text(encoding="utf8")
        for name in ["style.css", "landscape.js", "shell.js"]:
            html = html.replace(
                "/*" + name + "*/", (UI / name).read_text(encoding="utf8")
            )
        await self.shell.set_content(html)
        self.bar = await self.shell.locator("header").evaluate("el=>el.offsetHeight")
        self.web = await self.browser.new_context(
            viewport={"width": self.width, "height": self.height - self.bar},
            locale="ja-JP",
            accept_downloads=False,
            service_workers="block",
        )
        await self.web.route("**/*", self.route)
        await self.new_tab()
        await self.sync()

    async def route(self, route):
        req = route.request
        if not req.url.startswith(("https://", "http://")):
            await route.abort()
        else:
            await route.continue_()

    async def close(self):
        self.closed = True
        tasks = list(self.handlers)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        for context in [getattr(self, "web", None), getattr(self, "chrome", None)]:
            if context:
                await context.close()

    async def popup(self, page):
        try:
            url = page.url
            await page.close()
            if not self.closed and web_url(url):
                await self.new_tab(url)
        except Error:
            pass

    async def new_tab(self, url=HOME):
        if len(self.tabs) >= MAX_TABS:
            self.toast = "タブは12個まで開けます"
            return
        page = await self.web.new_page()
        # Give the start page a real history entry, including on first navigation.
        await page.goto(HOME)
        page.set_default_timeout(2500)
        cdp = await self.web.new_cdp_session(page)
        tab = Tab(page, cdp)
        page.on("popup", lambda p: self.background(self.popup(p)))
        page.on("filechooser", lambda _: None)
        page.on("crash", lambda _: setattr(tab, "error", "タブが停止しました"))
        page.on("load", lambda _: setattr(tab, "loading", False))

        def failed(req):
            if (
                req.is_navigation_request()
                and not page.is_closed()
                and req.frame == page.main_frame
                and req.failure != "net::ERR_ABORTED"
            ):
                tab.error = "ページを読み込めませんでした"
                tab.loading = False
                if web_url(req.url):
                    tab.url = req.url

        page.on("requestfailed", failed)

        def committed(frame):
            if frame == page.main_frame and (frame.url == HOME or web_url(frame.url)):
                tab.url = frame.url
                tab.error = ""

        page.on("framenavigated", committed)
        self.tabs.append(tab)
        self.index = len(self.tabs) - 1
        self.focus_web = False
        if url != HOME:
            self.navigate(url)

    async def close_tab(self, i):
        if i not in range(len(self.tabs)):
            return
        old = self.tabs.pop(i)
        if old.job:
            old.job.cancel()
        if i < self.index or self.index >= len(self.tabs):
            self.index -= 1
        if not self.tabs:
            await self.new_tab()
        await old.page.close()
        self.focus_web = False

    def navigate(self, url):
        if url != HOME and not web_url(url):
            self.toast = "対応していない URL です"
            return
        tab = self.tab
        if tab.job:
            tab.job.cancel()
        tab.loading = True
        tab.error = ""
        tab.url = url
        tab.title = "新しいタブ" if url == HOME else urlsplit(url).hostname
        self.focus_web = url != HOME

        async def go():
            try:
                await tab.page.goto(url, wait_until="domcontentloaded", timeout=18000)
            except Error as exc:
                if "ERR_ABORTED" not in str(exc) and not tab.page.is_closed():
                    tab.error = "ページを読み込めませんでした"
            finally:
                if tab.job == asyncio.current_task():
                    tab.loading = False

        tab.job = self.background(go())

    async def travel(self, step):
        t = self.tab
        hist = await t.cdp.send("Page.getNavigationHistory")
        idx = hist["currentIndex"] + step
        if 0 <= idx < len(hist["entries"]):
            if t.job:
                t.job.cancel()
            t.loading = False
            t.error = ""
            await t.cdp.send(
                "Page.navigateToHistoryEntry", {"entryId": hist["entries"][idx]["id"]}
            )
        elif step < 0 and t.url != HOME:
            self.navigate(HOME)
        self.focus_web = False

    async def inspect_tab(self):
        t = self.tab
        if t.page.is_closed():
            await self.close_tab(self.index)
            return
        try:
            hist = await t.cdp.send("Page.getNavigationHistory")
            idx = hist["currentIndex"]
            t.back = idx > 0 or t.url != HOME
            t.forward = idx < len(hist["entries"]) - 1
            if t.error:
                t.title = "読み込みエラー"
                return
            if t.loading and t.url != t.page.url:
                return
            url = t.page.url
            if url == HOME:
                t.url = HOME
                t.title = "新しいタブ"
                t.last_recorded = ""
            elif web_url(url):
                t.url = url
                title = hist["entries"][idx]["title"].strip() or urlsplit(url).hostname
                t.title = title[:128]
                if url != t.last_recorded:
                    self.history = (
                        [[t.title, url]] + [v for v in self.history if v[1] != url]
                    )[:100]
                    t.last_recorded = url
                elif self.history and self.history[0][1] == url:
                    self.history[0][0] = t.title
            else:
                t.error = "このアドレスには移動できません"
        except Error:
            t.error = "タブを表示できません"

    async def change(self, op, arg=None):
        p = self.profile
        t = self.tab
        if op == "new":
            await self.new_tab()
        elif op == "close":
            await self.close_tab(arg)
        elif op == "tab" and arg in range(len(self.tabs)):
            self.index = arg
            self.focus_web = False
        elif op == "go":
            try:
                self.navigate(destination(arg, p.engine))
            except ValueError as exc:
                self.toast = str(exc)
        elif op == "home":
            self.navigate(HOME)
        elif op == "back":
            await self.travel(-1)
        elif op == "forward":
            await self.travel(1)
        elif op == "reload":
            if t.loading:
                if t.job:
                    t.job.cancel()
                await t.cdp.send("Page.stopLoading")
                t.loading = False
                t.url = t.page.url
            elif t.error:
                self.navigate(t.url)
            elif t.url != HOME:
                await t.cdp.send("Page.reload")
            else:
                await self.shell.evaluate("paint()")
        elif op == "clear":
            self.history.clear()
        elif op == "exit":
            self.closed = True
        else:
            if op == "star" and web_url(t.url) and not t.error:
                if any(url == t.url for _, url in p.bookmarks):
                    p.bookmarks = [row for row in p.bookmarks if row[1] != t.url]
                    self.toast = "ブックマークを削除しました"
                elif len(p.bookmarks) < 200:
                    p.bookmarks.insert(0, [t.title, t.url])
                    self.toast = "ブックマークに追加しました"
                else:
                    self.toast = "ブックマークの上限は200件です"
            elif op == "remove" and arg in range(len(p.bookmarks)):
                p.bookmarks.pop(arg)
            elif op == "unlink" and arg in range(len(p.links)):
                p.links.pop(arg)
            elif op == "add" and len(p.links) < 8:
                name, url = arg
                if "://" not in url:
                    url = "https://" + url
                if not name.strip() or not web_url(url):
                    self.toast = "名前と有効な URL を入力してください"
                    return
                p.links.append([name.strip()[:24], url])
            elif op == "engine" and arg in ENGINES:
                p.engine = arg
            elif op == "theme" and arg in ("sunset", "morning", "night"):
                p.theme = arg
            else:
                return
            try:
                p.save()
            except OSError:
                self.toast = "設定を保存できませんでした"

    async def drain(self):
        pending, self.panel = await self.shell.evaluate("takeActions()")
        for op, arg in pending:
            await self.change(op, arg)
        if pending:
            await self.sync()

    def on_web(self):
        return (
            self.tab.url != HOME
            and self.tab.url == self.tab.page.url
            and not self.tab.error
            and not self.panel
        )

    async def sync(self):
        await self.inspect_tab()
        t = self.tab
        state = dict(
            self.profile.data(),
            index=self.index,
            tabs=[v.title for v in self.tabs],
            url=t.url,
            back=t.back,
            forward=t.forward,
            loading=t.loading,
            pending=t.loading and t.url != t.page.url,
            error=t.error,
            history=self.history,
            toast=self.toast,
        )
        if self.last_state != state:
            self.panel = await self.shell.evaluate("s=>render(s)", state)
            self.last_state = copy.deepcopy(state)
        self.toast = ""

    async def press(self, key):
        if key == "Control+l":
            self.focus_web = False
            await self.shell.evaluate("focusAddress()")
            self.panel = False
            return
        shortcuts = {
            "Control+t": ("new", None),
            "Control+w": ("close", self.index),
            "Control+d": ("star", None),
            "Control+r": ("reload", None),
            "Alt+Left": ("back", None),
            "Alt+Right": ("forward", None),
            "Alt+Home": ("home", None),
        }
        if key in shortcuts:
            await self.shell.evaluate("dismiss()")
            self.panel = False
            await self.change(*shortcuts[key])
            await self.sync()
            return
        target = self.tab.page if self.focus_web and self.on_web() else self.shell
        if len(key) == 1 and ord(key) > 126:
            await target.keyboard.insert_text(key)
        else:
            await target.keyboard.press(key)
        if target == self.shell:
            await self.drain()

    async def pointer(self, x, y, buttons, wheel=0):
        if not (0 <= x < self.width and 0 <= y < self.height):
            return
        target = self.mouse_down or (
            self.tab.page if self.on_web() and y >= self.bar else self.shell
        )
        if target != self.shell:
            y -= self.bar
        await target.mouse.move(x, y)
        if wheel:
            await target.mouse.wheel(0, -max(-12, min(wheel, 12)) * 90)
        elif (buttons & 1) and self.mouse_down is None:
            self.mouse_down = target
            self.focus_web = target != self.shell
            if self.focus_web:
                await self.shell.evaluate("blurInputs()")
            await target.mouse.down()
        elif not (buttons & 1) and self.mouse_down is not None:
            self.mouse_down = None
            await target.mouse.up()
            if target == self.shell:
                await self.drain()

    async def frame(self):
        await self.sync()
        t = self.tab
        if t.url == HOME or t.error or self.last_state["pending"]:
            return await capture(self.shell)
        # Never combine a new address with pixels from the previous document.
        visible_url = self.last_state["url"]
        self.notice = await self.shell.evaluate(
            '!document.getElementById("notice").hidden'
        )
        if self.panel or self.notice:
            shell = capture(self.shell, omit_background=True)
        else:
            shell = capture(
                self.shell,
                clip={"x": 0, "y": 0, "width": self.width, "height": self.bar},
            )
        top, web = await asyncio.gather(shell, capture_web(t))
        image = Image.new("RGB", (self.width, self.height), "white")
        if web is not None and visible_url == t.page.url and t is self.tab:
            image.paste(web, (0, self.bar))
        image.paste(top, (0, 0), top.getchannel("A") if "A" in top.getbands() else None)
        return image


async def capture_web(tab: Tab):
    # Capture the compositor surface without waiting on third-party fonts or scripts.
    try:
        data = await asyncio.wait_for(
            tab.cdp.send(
                "Page.captureScreenshot", {"format": "png", "optimizeForSpeed": True}
            ),
            3,
        )
        return Image.open(io.BytesIO(base64.b64decode(data["data"])))
    except (Error, TimeoutError):
        return None


async def capture(page, **kwargs):
    data = await page.screenshot(timeout=4000, caret="initial", **kwargs)
    return Image.open(io.BytesIO(data))


async def launch(playwright):
    binary = (
        os.environ.get("NIHONIUM_CHROMIUM")
        or shutil.which("chromium")
        or shutil.which("chromium-browser")
    )
    return await playwright.chromium.launch(
        executable_path=binary,
        headless=True,
        chromium_sandbox=True,
        ignore_default_args=["--disable-popup-blocking"],
    )
