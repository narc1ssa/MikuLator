"""MikuLator -- a Hatsune Miku themed calculator for Windows.

The window is the reference artwork itself: the calculator body, LCD glass,
buttons, leek "=" key and Miku banner all come from assets/calculator.png.
Only the LCD content is drawn live (seven-segment digits, memory flag and the
pixel Miku), so the desktop app looks exactly like the web version.

Run from source:  python mikulator.py
Build a single .exe:  see build.bat / .github/workflows/build-exe.yml
"""

from __future__ import annotations

import os
import sys
import threading

try:
    import tkinter as tk
except ImportError:  # pragma: no cover - non-GUI environments
    tk = None

from calculator import Calculator

# ---------------------------------------------------------------- colors
TEAL_DARK = "#1F8A96"
LCD_TEXT = "#1E2A1E"
MUTED_INK = "#2A3B34"

WIDTH, HEIGHT = 470, 700
REF_W, REF_H = 1024, 1536          # reference artwork size
SX, SY = WIDTH / REF_W, HEIGHT / REF_H

# pixel Miku shown on the LCD
# (H=hair, S=skin, E=eye, W=eye highlight, M=mouth, B=bow, G=bow knot)
PIXEL_MIKU = [
    "........HHHHHHH........",
    "......HHHHHHHHHHH......",
    ".....HHHHHHHHHHHHH.....",
    "....HHHHHHHHHHHHHHH....",
    "...HHHHHHHHHHHHHHHHH...",
    "...HHHSSSSSSSSSSSHHH...",
    "HH.HHSSSSSSSSSSSSSHH.HH",
    "HH.HHSWESSSSSSSWESHH.HH",
    "HH.HHSEESSSSSSSEESHH.HH",
    "HH.HHSEESSSSSSSEESHH.HH",
    "HH.HHSSSSSSSSSSSSSHH.HH",
    "HH.HHSSSMMMSSSSSSSHH.HH",
    "HH.HHSSSSSSSSSSSSSHH.HH",
    "HH..HHSSSSSSSSSSSHH..HH",
    "HH..HHHHSSSSSSSHHHH..HH",
    "HH...HHHHSSSSSHHHH...HH",
    "HH.......BBBBB.......HH",
    "HH.......BBGBB.......HH",
    "HH........BBB........HH",
    ".H.........B.........H.",
    ".H...................H.",
]
PIXEL_COLORS = {"H": "#2E6B66", "S": "#EDE8DC", "E": "#1E2A1E", "W": "#FFFFFF",
                "M": "#1E2A1E", "B": "#E86A9A", "G": "#7FD4DE"}

# geometry of the LCD content, in reference-artwork coordinates
LCD_DIGIT_LEFT, LCD_DIGIT_RIGHT = 150, 730
LCD_CENTER_Y, LCD_DIGIT_H = 292, 150
MIKU_BOX = (752, 205, 929, 382)     # left, top, right, bottom
MEM_ORIGIN = (100, 220)             # "M" indicator
NOTE_ORIGIN = (900, 200)            # ♪ next to Miku

# a tiny "39" melody for the music button (C5 E5 G5 E5 A5 G5 E5 C5)
MELODY = [523, 659, 784, 659, 880, 784, 659, 523]

# seven-segment display glyphs (segments a-g)
SEGMENTS = {
    "0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc",
    "5": "afgcd", "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcdfg",
    "-": "g",
}


def resource_path(relative: str) -> str:
    """Path to a bundled resource (works both from source and PyInstaller)."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, relative)


class Button:
    """A clickable area laid over a button printed in the artwork."""

    BORDER = 1.0        # px inset so the cursor in a gap hits nothing

    def __init__(self, x0, y0, x1, y1, label, action, style="", font_size=20):
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1
        self.label = label
        self.action = action
        self.style = style
        self.font_size = font_size
        self.hover = False
        self.pressed = False

    def contains(self, x, y) -> bool:
        pad = self.BORDER
        return (self.x0 + pad <= x <= self.x1 - pad
                and self.y0 + pad <= y <= self.y1 - pad)


class MikuLatorApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.calc = Calculator()
        self.buttons: list[Button] = []
        self._images = {}
        self.bg_photo = None

        root.title("MikuLator — Hatsune Miku Calculator")
        root.geometry(f"{WIDTH}x{HEIGHT}")
        root.resizable(False, False)
        try:
            root.iconbitmap(resource_path(os.path.join("assets", "icon.ico")))
        except Exception:
            pass

        self.cv = tk.Canvas(root, width=WIDTH, height=HEIGHT,
                            highlightthickness=0, bg=TEAL_DARK)
        self.cv.pack()
        self._load_base_image()
        self._build_buttons()

        self.cv.bind("<ButtonPress-1>", self._on_press)
        self.cv.bind("<ButtonRelease-1>", self._on_release)
        self.cv.bind("<Motion>", self._on_motion)
        self._bind_keys()
        self.draw()

    # ------------------------------------------------------------ assets
    def _load_base_image(self) -> None:
        """The calculator artwork with an empty LCD screen."""
        try:
            from PIL import Image, ImageTk
            path = resource_path(os.path.join("assets", "calculator.png"))
            img = Image.open(path).convert("RGB").resize((WIDTH, HEIGHT), Image.LANCZOS)
            self.bg_photo = ImageTk.PhotoImage(img)
        except Exception:
            self.bg_photo = None

    # ------------------------------------------------------------ layout
    def _px(self, x, y):
        """Reference-artwork coordinates -> canvas coordinates."""
        return x * SX, y * SY

    def _build_buttons(self) -> None:
        c = self.calc
        B = self.buttons

        # button rectangles measured on the artwork (reference coordinates)
        MEM_ROW = (461, 549)
        DIG_ROWS = [(549, 687), (687, 817), (817, 948), (948, 1081)]
        COLS = [(211, 350), (365, 504), (519, 660), (678, 817), (833, 966)]
        MEM_COLS = [(214, 314), (337, 432), (458, 553), (579, 674), (701, 817), (833, 959)]

        def add(label, action, xr, yr):
            x0, y0 = self._px(xr[0], yr[0])
            x1, y1 = self._px(xr[1], yr[1])
            B.append(Button(x0, y0, x1, y1, label, action))

        memory = [("M+", c.memory_add), ("M−", c.memory_subtract),
                  ("MR", c.memory_recall), ("MC", c.memory_clear),
                  ("♪", self._play_melody), ("%", c.press_percent)]
        for (label, action), col in zip(memory, MEM_COLS):
            add(label, action, col, MEM_ROW)

        rows = [
            [("7", lambda: c.press_digit("7")), ("8", lambda: c.press_digit("8")),
             ("9", lambda: c.press_digit("9")), ("÷", lambda: c.press_op("/")),
             ("C", c.press_clear_entry)],
            [("4", lambda: c.press_digit("4")), ("5", lambda: c.press_digit("5")),
             ("6", lambda: c.press_digit("6")), ("×", lambda: c.press_op("*")),
             ("AC", c.press_all_clear)],
            [("1", lambda: c.press_digit("1")), ("2", lambda: c.press_digit("2")),
             ("3", lambda: c.press_digit("3")), ("−", lambda: c.press_op("-"))],
            [("0", lambda: c.press_digit("0")), ("00", c.press_double_zero),
             ("•", c.press_dot), ("+", lambda: c.press_op("+"))],
        ]
        for r, row in enumerate(rows):
            for i, (label, action) in enumerate(row):
                add(label, action, COLS[i], DIG_ROWS[r])

        # tall "=" button spans the last two rows
        add("=", c.press_equals, COLS[4], (DIG_ROWS[2][0], DIG_ROWS[3][1]))

    # ------------------------------------------------------------ drawing
    def _rrect(self, x0, y0, x1, y1, r, **kw):
        pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r,
               x1, y1, x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r,
               x0, y0 + r, x0, y0]
        return self.cv.create_polygon(pts, smooth=True, **kw)

    def draw(self) -> None:
        cv = self.cv
        cv.delete("all")

        if self.bg_photo is not None:
            cv.create_image(0, 0, image=self.bg_photo, anchor="nw")
        else:  # pragma: no cover - only when Pillow/art is missing
            cv.create_rectangle(0, 0, WIDTH, HEIGHT, fill="#DFF2F2", outline="")
            cv.create_rectangle(*self._px(82, 202), *self._px(931, 386),
                                fill="#8A9B93", outline="")

        self._draw_display()
        for btn in self.buttons:
            if btn.hover or btn.pressed:
                self._draw_button(btn)

    def _draw_display(self) -> None:
        cv = self.cv
        right_x, cy = LCD_DIGIT_RIGHT * SX, LCD_CENTER_Y * SY
        digit_h = LCD_DIGIT_H * SY

        if self.calc.memory_active:
            mx, my = self._px(*MEM_ORIGIN)
            cv.create_text(mx, my, text="M", font=("Consolas", 15, "bold"),
                           fill=LCD_TEXT, anchor="nw")

        if self.calc.error:
            cx = (LCD_DIGIT_LEFT * SX + right_x) / 2
            cv.create_text(cx, cy, text="Error",
                           font=("Consolas", 24, "bold"), fill=LCD_TEXT, anchor="center")
        else:
            self._draw_7seg(self.calc.display, right_x=right_x, cy=cy, max_h=digit_h)

        self._draw_pixel_miku()

        nx, ny = self._px(*NOTE_ORIGIN)
        cv.create_text(nx, ny, text="♪", font=("Segoe UI", 12, "bold"),
                       fill=MUTED_INK, anchor="ne")

    def _draw_pixel_miku(self) -> None:
        x0, y0, x1, y1 = MIKU_BOX
        left, top = x0 * SX, y0 * SY
        cols, rows = len(PIXEL_MIKU[0]), len(PIXEL_MIKU)
        cell = min((x1 - x0) * SX / cols, (y1 - y0) * SY / rows)
        for r, line in enumerate(PIXEL_MIKU):
            for c, ch in enumerate(line):
                if ch != ".":
                    gx, gy = left + c * cell, top + r * cell
                    self.cv.create_rectangle(gx, gy, gx + cell, gy + cell,
                                             fill=PIXEL_COLORS[ch], outline="")

    def _draw_7seg(self, text: str, right_x: float, cy: float,
                   max_h: float = None) -> None:
        if max_h is None:
            max_h = LCD_DIGIT_H * SY
        h = max_h
        w = h * 0.55
        spacing = max(1.5, h * 0.09)
        widths = [w / 2 if ch in ",." else w for ch in text]
        avail = right_x - LCD_DIGIT_LEFT * SX
        total = sum(widths) + spacing * (len(text) - 1)
        if total > avail and total > 0:
            scale = avail / total
            h, w, spacing = h * scale, w * scale, spacing * scale
            widths = [wd * scale for wd in widths]
            total = avail
        x = right_x - total
        y0 = cy - h / 2
        t = max(1.5, h * 0.11)
        for ch, cw in zip(text, widths):
            if ch in SEGMENTS:
                self._draw_digit(ch, x, y0, cw, h, t)
            elif ch in ",.":
                self.cv.create_rectangle(x + cw - t, y0 + h - t, x + cw, y0 + h,
                                         fill=LCD_TEXT, outline="")
            x += cw + spacing

    def _draw_digit(self, ch: str, x: float, y0: float, w: float, h: float,
                    t: float) -> None:
        mid = y0 + h / 2
        rects = {
            "a": (x, y0, x + w, y0 + t),
            "b": (x + w - t, y0, x + w, mid),
            "c": (x + w - t, mid, x + w, y0 + h),
            "d": (x, y0 + h - t, x + w, y0 + h),
            "e": (x, mid, x + t, y0 + h),
            "f": (x, y0, x + t, mid),
            "g": (x, mid - t / 2, x + w, mid + t / 2),
        }
        for name in SEGMENTS[ch]:
            self.cv.create_rectangle(*rects[name], fill=LCD_TEXT, outline="")

    def _draw_button(self, btn: Button) -> None:
        """Translucent highlight drawn on top of the printed button."""
        inset = 1.5
        fill, stipple = ("#000000", "gray50") if btn.pressed else ("#FFFFFF", "gray25")
        self._rrect(btn.x0 + inset, btn.y0 + inset, btn.x1 - inset, btn.y1 - inset,
                    14, fill=fill, outline="", stipple=stipple)

    # ------------------------------------------------------------ events
    def _button_at(self, x, y):
        for btn in self.buttons:
            if btn.contains(x, y):
                return btn
        return None

    def _on_press(self, event) -> None:
        btn = self._button_at(event.x, event.y)
        if btn:
            btn.pressed = True
            self.draw()

    def _on_release(self, event) -> None:
        btn = self._button_at(event.x, event.y)
        was_pressed = btn is not None and btn.pressed
        for b in self.buttons:
            b.pressed = False
        if was_pressed:
            btn.action()
        self.draw()

    def _on_motion(self, event) -> None:
        changed = False
        for b in self.buttons:
            hover = b.contains(event.x, event.y)
            if hover != b.hover:
                b.hover = hover
                changed = True
        if changed:
            self.draw()

    def _bind_keys(self) -> None:
        c = self.calc
        for d in "0123456789":
            self.root.bind(d, lambda _e, d=d: self._key(lambda: c.press_digit(d)))
        self.root.bind(".", lambda _e: self._key(c.press_dot))
        self.root.bind("+", lambda _e: self._key(lambda: c.press_op("+")))
        self.root.bind("-", lambda _e: self._key(lambda: c.press_op("-")))
        self.root.bind("*", lambda _e: self._key(lambda: c.press_op("*")))
        self.root.bind("/", lambda _e: self._key(lambda: c.press_op("/")))
        self.root.bind("%", lambda _e: self._key(c.press_percent))
        self.root.bind("<Return>", lambda _e: self._key(c.press_equals))
        self.root.bind("=", lambda _e: self._key(c.press_equals))
        self.root.bind("<Escape>", lambda _e: self._key(c.press_all_clear))
        self.root.bind("<BackSpace>", lambda _e: self._key(c.press_backspace))

    def _key(self, action) -> None:
        action()
        self.draw()

    # ------------------------------------------------------------ music
    def _play_melody(self) -> None:
        def play():
            try:
                import winsound
                for freq in MELODY:
                    winsound.Beep(freq, 160)
            except Exception:
                try:
                    self.root.bell()
                except Exception:
                    pass
        threading.Thread(target=play, daemon=True).start()


def main() -> None:
    if tk is None:
        raise SystemExit("Tkinter is not available in this Python build.")
    root = tk.Tk()
    MikuLatorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
