"""Nihonium Browser for ALTOS. Start the local Chromium host or its desktop preview."""

import argparse
import asyncio
from pathlib import Path

from playwright.async_api import Error, async_playwright

from host.browser import Profile, Session, launch
from host.server import Bridge


async def main(args):
    async with async_playwright() as runtime:
        browser = await launch(runtime)
        try:
            profile = Profile(args.profile)
            if args.preview:
                from host.preview import preview

                await preview(Session(browser, (args.width, args.height), profile))
            else:
                bridge = Bridge(browser, profile)
                server = await asyncio.start_server(bridge.handle, "127.0.0.1", 11130)
                async with server:
                    print(
                        f"Nihonium Browser  •  Chromium {browser.version}  •  127.0.0.1:11130"
                    )
                    print(
                        "ALTOS の NIHONIUM を起動してください。終了は Ctrl+C。",
                        flush=True,
                    )
                    await server.serve_forever()
        finally:
            await browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--preview", action="store_true", help="Tk でホスト上に直接表示"
    )
    parser.add_argument(
        "--profile", type=Path, default=Path.home() / ".nihonium" / "settings.json"
    )
    parser.add_argument("--width", type=int, default=1140, help="プレビューの幅")
    parser.add_argument("--height", type=int, default=740, help="プレビューの高さ")
    opts = parser.parse_args()
    if not 160 <= opts.width <= 1920 or not 120 <= opts.height <= 1200:
        parser.error("160×120 から 1920×1200 の範囲で指定してください")
    try:
        asyncio.run(main(opts))
    except KeyboardInterrupt:
        pass
    except (Error, OSError, ImportError) as exc:
        raise SystemExit(
            f"起動できませんでした。README の動作条件を確認してください。\n{exc}"
        )
