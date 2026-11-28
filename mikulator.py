"""MikuLator -- a Hatsune Miku themed calculator for Windows.

The window is drawn to look like the Miku calculator from the reference
image: teal body, LCD display with a pixel Miku, white/teal/pink buttons,
a tall "=" button with a leek, and the Miku artwork banner at the bottom.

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
TEAL = "#33AAB8"
TEAL_TEXT = "#1B7F8C"
PANEL = "#E3F5F5"
LCD = "#B9C6B4"
LCD_LIGHT = "#C9D5C2"
LCD_TEXT = "#1E2A1E"
PINK = "#F49AC1"
PINK_DARK = "#D16B96"
WHITE_BTN = "#FAF6EF"
WHITE_SHADOW = "#C9BFB2"
LIGHT_BTN = "#CDEFF0"
LIGHT_SHADOW = "#9CCFD2"

WIDTH, HEIGHT = 470, 700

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
# where the sprite sits inside the LCD (x 24..446, y 70..156)
MIKU_CELL, MIKU_RIGHT, MIKU_TOP = 3.2, 438, 84
PIXEL_COLORS = {"H": "#2E6B66", "S": "#EDE8DC", "E": "#1E2A1E", "W": "#FFFFFF",
                "M": "#1E2A1E", "B": "#E86A9A", "G": "#7FD4DE"}

# seven-segment display glyphs (segments a-g)
SEGMENTS = {
    "0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc",
    "5": "afgcd", "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcdfg",
    "-": "g",
}

# a tiny "39" melody for the music button (C5 E5 G5 E5 A5 G5 E5 C5)
MELODY = [523, 659, 784, 659, 880, 784, 659, 523]


def resource_path(relative: str) -> str:
    """Path to a bundled resource (works both from source and PyInstaller)."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, relative)


class Button:
    def __init__(self, x0, y0, x1, y1, label, action, style, font_size=20):
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1
        self.label = label
        self.action = action
        self.style = style
        self.font_size = font_size
        self.pressed = False
        self.hover = False

    def contains(self, x, y) -> bool:
        return self.x0 <= x <= self.x1 and self.y0 <= y <= self.y1


class MikuLatorApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.calc = Calculator()
        self.buttons: list[Button] = []
        self._images = {}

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
        self._load_images()
        self._build_buttons()

        self.cv.bind("<ButtonPress-1>", self._on_press)
        self.cv.bind("<ButtonRelease-1>", self._on_release)
        self.cv.bind("<Motion>", self._on_motion)
        self._bind_keys()
        self.draw()

    # ------------------------------------------------------------ assets
    def _load_images(self) -> None:
        try:
            from PIL import Image, ImageTk
            for name, size in (("bottom_art.png", (430, 130)),
                               ("sidebar.png", (72, 150))):
                path = resource_path(os.path.join("assets", name))
                img = Image.open(path).resize(size, Image.LANCZOS)
                self._images[name] = ImageTk.PhotoImage(img)
        except Exception:
            self._images = {}

    # ------------------------------------------------------------ layout
    def _build_buttons(self) -> None:
        x0, x1 = 100, 446
        y0, row_h, gap = 182, 64, 7

        def grid(n_cols, row):
            w = (x1 - x0 - (n_cols - 1) * gap) / n_cols
            y = y0 + row * (row_h + gap)
            return [(x0 + i * (w + gap), y, x0 + i * (w + gap) + w, y + row_h)
                    for i in range(n_cols)]

        c = self.calc
        B = self.buttons
        # row 1: memory + music + percent (6 buttons)
        mem = [("M+", c.memory_add, "teal"), ("M−", c.memory_subtract, "teal"),
               ("MR", c.memory_recall, "teal"), ("MC", c.memory_clear, "teal"),
               ("♪", self._play_melody, "light"), ("%", c.press_percent, "teal")]
        for (label, action, style), (bx0, by0, bx1, by1) in zip(mem, grid(6, 0)):
            B.append(Button(bx0, by0, bx1, by1, label, action, style, 14))

        rows = [
            [("7", lambda: c.press_digit("7"), "white"),
             ("8", lambda: c.press_digit("8"), "white"),
             ("9", lambda: c.press_digit("9"), "white"),
             ("÷", lambda: c.press_op("/"), "teal"),
             ("C", c.press_clear_entry, "pink")],
            [("4", lambda: c.press_digit("4"), "white"),
             ("5", lambda: c.press_digit("5"), "white"),
             ("6", lambda: c.press_digit("6"), "white"),
             ("×", lambda: c.press_op("*"), "teal"),
             ("AC", c.press_all_clear, "pink")],
            [("1", lambda: c.press_digit("1"), "white"),
             ("2", lambda: c.press_digit("2"), "white"),
             ("3", lambda: c.press_digit("3"), "white"),
             ("−", lambda: c.press_op("-"), "teal")],
            [("0", lambda: c.press_digit("0"), "white"),
             ("00", c.press_double_zero, "white"),
             ("•", c.press_dot, "white"),
             ("+", lambda: c.press_op("+"), "teal")],
        ]
        for r, row in enumerate(rows, start=1):
            for (label, action, style), (bx0, by0, bx1, by1) in zip(row, grid(5, r)):
                B.append(Button(bx0, by0, bx1, by1, label, action, style))

        # tall "=" button spanning rows 3-4 in the last column
        eq = grid(5, 3)[4]
        B.append(Button(eq[0], eq[1], eq[2], eq[3] + row_h + gap,
                        "=", c.press_equals, "teal"))

    # ------------------------------------------------------------ drawing
    def _rrect(self, x0, y0, x1, y1, r, **kw):
        pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r,
               x1, y1, x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r,
               x0, y0 + r, x0, y0]
        return self.cv.create_polygon(pts, smooth=True, **kw)

    def draw(self) -> None:
        cv = self.cv
        cv.delete("all")

        # body: dark teal rim + light inner panel
        self._rrect(4, 4, WIDTH - 4, HEIGHT - 4, 30, fill=TEAL_DARK, outline="#14626C", width=2)
        self._rrect(12, 12, WIDTH - 12, HEIGHT - 12, 24, fill=PANEL)

        self._draw_header()
        self._draw_display()
        cv.create_text(WIDTH // 2, 170, text="///  A BRIGHTER TOMORROW TOGETHER  ///",
                       font=("Segoe UI", 10, "bold"), fill=TEAL_TEXT)
        self._draw_sidebar()
        for btn in self.buttons:
            self._draw_button(btn)
        self._draw_bottom_banner()

    def _draw_header(self) -> None:
        cv = self.cv
        cv.create_text(22, 18, text="01", font=("Segoe UI", 26, "bold"),
                       fill=PINK, anchor="nw")
        cv.create_text(22, 50, text="HATSUNE MIKU", font=("Segoe UI", 7, "bold"),
                       fill=PINK, anchor="nw")
        cv.create_text(80, 16, text="初音ミク", font=("Segoe UI", 22, "bold"),
                       fill=TEAL, anchor="nw")
        cv.create_text(82, 50, text="H A T S U N E   M I K U", font=("Segoe UI", 7, "bold"),
                       fill=TEAL_TEXT, anchor="nw")

        # solar panel
        self._rrect(268, 20, 358, 56, 6, fill="#4A3B32", outline="#33291F", width=1)
        for i in range(1, 3):
            x = 268 + i * 30
            cv.create_line(x, 22, x, 54, fill="#33291F", width=1)
        cv.create_polygon([276, 54, 300, 22, 314, 22, 290, 54],
                          fill="#6B5A4C", outline="")

        cv.create_text(366, 24, text="MUSIC\nCONNECTS\nPEOPLE", font=("Segoe UI", 7, "bold"),
                       fill=TEAL_TEXT, anchor="nw", justify="left")
        self._draw_eq(424, 30, [8, 14, 20, 12, 24, 16, 10])

    def _draw_eq(self, x, y, heights) -> None:
        for i, h in enumerate(heights):
            self.cv.create_rectangle(x + i * 4, y + 26 - h, x + i * 4 + 2, y + 26,
                                     fill=TEAL, outline="")

    def _draw_display(self) -> None:
        cv = self.cv
        self._rrect(24, 70, 446, 156, 12, fill=LCD, outline="#8FA08C", width=2)
        cv.create_polygon([36, 74, 434, 74, 434, 100, 36, 100], fill=LCD_LIGHT, outline="")
        if self.calc.memory_active:
            cv.create_text(38, 80, text="M", font=("Segoe UI", 16, "bold"),
                           fill=LCD_TEXT, anchor="nw")
        text = self.calc.display
        if self.calc.error:
            cv.create_text(188, 113, text="Error", font=("Consolas", 28, "bold"),
                           fill=LCD_TEXT, anchor="center")
        else:
            self._draw_7seg(text, right_x=340, cy=113)
        # pixel Miku + music note on the right of the LCD
        cell = MIKU_CELL
        ox = MIKU_RIGHT - len(PIXEL_MIKU[0]) * cell
        oy = MIKU_TOP
        for row, line in enumerate(PIXEL_MIKU):
            for col, ch in enumerate(line):
                if ch != ".":
                    cv.create_rectangle(ox + col * cell, oy + row * cell,
                                        ox + (col + 1) * cell, oy + (row + 1) * cell,
                                        fill=PIXEL_COLORS[ch], outline="")
        cv.create_text(442, 80, text="♪", font=("Segoe UI", 16, "bold"),
                       fill=LCD_TEXT, anchor="ne")

    def _draw_7seg(self, text: str, right_x: int, cy: int) -> None:
        """Draw text as seven-segment digits, right-aligned at right_x."""
        for h in (52, 46, 40, 34):
            w = int(h * 0.55)
            spacing = max(3, h // 10)
            widths = [w // 2 if ch in ",." else w for ch in text]
            total = sum(widths) + spacing * (len(text) - 1)
            if total <= right_x - 36 or h == 34:
                break
        x = right_x - total
        y0 = cy - h // 2
        t = max(3, h // 9)
        for ch, cw in zip(text, widths):
            if ch in SEGMENTS:
                self._draw_digit(ch, x, y0, cw, h, t)
            elif ch == ",":
                self.cv.create_rectangle(x + cw - t, y0 + h - t, x + cw, y0 + h,
                                         fill=LCD_TEXT, outline="")
            elif ch == ".":
                self.cv.create_rectangle(x + cw - t, y0 + h - t, x + cw, y0 + h,
                                         fill=LCD_TEXT, outline="")
            x += cw + spacing

    def _draw_digit(self, ch: str, x: int, y0: int, w: int, h: int, t: int) -> None:
        segs = SEGMENTS[ch]
        mid = y0 + h // 2
        rects = {
            "a": (x, y0, x + w, y0 + t),
            "b": (x + w - t, y0, x + w, mid),
            "c": (x + w - t, mid, x + w, y0 + h),
            "d": (x, y0 + h - t, x + w, y0 + h),
            "e": (x, mid, x + t, y0 + h),
            "f": (x, y0, x + t, mid),
            "g": (x, mid - t // 2, x + w, mid + t // 2),
        }
        for name in segs:
            x0, yy0, x1, y1 = rects[name]
            self.cv.create_rectangle(x0, yy0, x1, y1, fill=LCD_TEXT, outline="")

    def _draw_sidebar(self) -> None:
        cv = self.cv
        img = self._images.get("sidebar.png")
        if img:
            cv.create_image(20, 182, image=img, anchor="nw")
        cv.create_text(24, 340, text="01", font=("Segoe UI", 16, "bold"),
                       fill=TEAL_TEXT, anchor="nw")
        cv.create_text(24, 372, text="SING\nCREATE\nA BRIGHTER\nTOMORROW",
                       font=("Segoe UI", 9, "bold"), fill=TEAL_TEXT, anchor="nw")
        self._draw_eq(24, 460, [6, 12, 18, 10, 16, 8, 14])

    def _draw_bottom_banner(self) -> None:
        cv = self.cv
        img = self._images.get("bottom_art.png")
        if img:
            cv.create_image(20, 548, image=img, anchor="nw")
        self._rrect(18, 546, 452, 680, 16, fill="", outline=TEAL, width=2)

    def _draw_button(self, btn: Button) -> None:
        cv = self.cv
        styles = {
            "white": (WHITE_BTN, WHITE_SHADOW, TEAL_TEXT),
            "teal": (TEAL, "#1F7A86", "white"),
            "pink": (PINK, PINK_DARK, "white"),
            "light": (LIGHT_BTN, LIGHT_SHADOW, TEAL_TEXT),
        }
        fill, shadow, fg = styles[btn.style]
        if btn.hover and not btn.pressed:
            fill = "#FFFFFF" if btn.style == "white" else fill
        dy = 3 if btn.pressed else 0
        r = 12
        self._rrect(btn.x0, btn.y0 + 4 - dy, btn.x1, btn.y1 + 4 - dy, r,
                    fill=shadow, outline="")
        self._rrect(btn.x0, btn.y0 + dy, btn.x1, btn.y1 + dy, r,
                    fill=fill, outline=shadow, width=1)
        cx, cy = (btn.x0 + btn.x1) / 2, (btn.y0 + btn.y1) / 2 + dy
        if btn.label == "=":
            # leek (ねぎ) above "=" like on the original calculator
            cv.create_line(cx - 11, cy - 16, cx - 1, cy + 2, fill="white", width=6, capstyle="round")
            cv.create_line(cx + 11, cy - 16, cx + 1, cy + 2, fill="white", width=6, capstyle="round")
            cv.create_line(cx, cy + 2, cx, cy + 14, fill="white", width=6, capstyle="round")
            cv.create_text(cx, cy + 32, text="=", font=("Segoe UI", 16, "bold"), fill="white")
        else:
            cv.create_text(cx, cy, text=btn.label,
                           font=("Segoe UI", btn.font_size, "bold"), fill=fg)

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
                self.root.bell()
        threading.Thread(target=play, daemon=True).start()


def main() -> None:
    if tk is None:
        raise SystemExit("Tkinter is not available in this Python build.")
    root = tk.Tk()
    MikuLatorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
