"""A direct host preview with exactly the same browser session as the ALTOS client."""

import asyncio
import tkinter as tk
from collections import deque

from PIL import ImageTk

KEYS = {
    "BackSpace": "Backspace",
    "Return": "Enter",
    "KP_Enter": "Enter",
    "Tab": "Tab",
    "Escape": "Escape",
    "Up": "ArrowUp",
    "Down": "ArrowDown",
    "Left": "ArrowLeft",
    "Right": "ArrowRight",
    "Delete": "Delete",
    "Home": "Home",
    "End": "End",
    "Prior": "PageUp",
    "Next": "PageDown",
    "F5": "Control+r",
}


async def preview(session):
    root = tk.Tk()
    root.title("Nihonium Browser  •  ALTOS")
    root.geometry(f"{session.width}x{session.height}")
    root.resizable(False, False)
    canvas = tk.Canvas(root, bd=0, highlightthickness=0, bg="#fff4e4")
    canvas.pack(fill=tk.BOTH, expand=True)
    canvas.focus_set()
    frame = canvas.create_image(0, 0, anchor=tk.NW)
    events = deque(maxlen=512)

    def quit_window():
        session.closed = True

    root.protocol("WM_DELETE_WINDOW", quit_window)

    def key(e):
        k = KEYS.get(e.keysym)
        if e.state & 4 and e.keysym.lower() in ("a", "r", "l", "w", "t", "d"):
            k = "Control+" + e.keysym.lower()
        elif e.state & 8 and k in ("ArrowLeft", "ArrowRight", "Home"):
            k = "Alt+" + k.removeprefix("Arrow")
        elif e.char and e.char.isprintable():
            k = e.char
        if k:
            events.append(("key", k))

    def pointer(e, pressed, wheel=0):
        item = ("pointer", e.x, e.y, pressed, wheel)
        if (
            events
            and events[-1][0] == "pointer"
            and events[-1][3:] == (pressed, 0)
            and not wheel
        ):
            events.pop()
        events.append(item)

    root.bind("<KeyPress>", key)
    canvas.bind("<Motion>", lambda e: pointer(e, int(bool(e.state & 256))))
    canvas.bind("<ButtonPress-1>", lambda e: pointer(e, 1))
    canvas.bind("<ButtonRelease-1>", lambda e: pointer(e, 0))
    canvas.bind("<Button-4>", lambda e: pointer(e, 0, 1))
    canvas.bind("<Button-5>", lambda e: pointer(e, 0, -1))
    canvas.bind("<MouseWheel>", lambda e: pointer(e, 0, 1 if e.delta > 0 else -1))

    async def pump():
        while not session.closed:
            root.update()
            await asyncio.sleep(0.01)

    pump_task = asyncio.create_task(pump())
    try:
        await session.start()
        while not session.closed:
            for _ in range(min(len(events), 32)):
                kind, *args = events.popleft()
                if kind == "key":
                    await session.press(*args)
                else:
                    await session.pointer(*args)
                if session.closed:
                    break
            if session.closed:
                break
            screen = await session.frame()
            bitmap = ImageTk.PhotoImage(screen)
            canvas.itemconfigure(frame, image=bitmap)
            canvas.image = bitmap
            if not events:
                await asyncio.sleep(0.035)
    finally:
        pump_task.cancel()
        await asyncio.gather(pump_task, return_exceptions=True)
        root.destroy()
        await session.close()
