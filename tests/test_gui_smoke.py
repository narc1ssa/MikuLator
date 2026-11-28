"""Smoke tests for the Tkinter front end.

No real window is created: the canvas is mocked, but all drawing code
(including the seven-segment display) is executed, so runtime errors
like NameError are caught before the exe is built.
"""

import unittest
from unittest.mock import MagicMock

import mikulator
from calculator import Calculator
from mikulator import MikuLatorApp


def make_app():
    app = object.__new__(MikuLatorApp)
    app.calc = Calculator()
    app.cv = MagicMock()
    app.buttons = []
    app._images = {}
    return app


class TestButtons(unittest.TestCase):
    def test_button_count_and_equal_widths(self):
        app = make_app()
        app._build_buttons()
        self.assertEqual(len(app.buttons), 25)
        # every row must have equal-width buttons ending at the same right edge
        rows = {}
        for b in app.buttons:
            rows.setdefault(round(b.y0), []).append(b)
        for y0, row in rows.items():
            widths = {round(b.x1 - b.x0, 2) for b in row}
            self.assertEqual(len(widths), 1, f"row y={y0}: widths {widths}")
            # buttons are contiguous with 7px gaps, starting at x=100
            row.sort(key=lambda b: b.x0)
            self.assertAlmostEqual(row[0].x0, 100.0, places=1)
            for prev, cur in zip(row, row[1:]):
                self.assertAlmostEqual(cur.x0 - prev.x1, 7.0, places=1)


class TestPixelMiku(unittest.TestCase):
    def test_sprite_is_rectangular_and_palette_complete(self):
        widths = {len(r) for r in mikulator.PIXEL_MIKU}
        self.assertEqual(len(widths), 1, f"ragged sprite: {widths}")
        used = set("".join(mikulator.PIXEL_MIKU)) - {"."}
        self.assertLessEqual(used, set(mikulator.PIXEL_COLORS))

    def test_sprite_has_twin_tails_and_bow(self):
        rows = mikulator.PIXEL_MIKU
        # twin tails reach the bottom rows on both edges
        bottom = rows[-3:]
        self.assertTrue(all("H" in r[:2] for r in bottom), bottom)
        self.assertTrue(all("H" in r[-2:] for r in bottom), bottom)
        # a pink bow somewhere in the lower half
        self.assertTrue(any("B" in r for r in rows[len(rows) // 2:]))

    def test_sprite_fits_inside_lcd(self):
        w = len(mikulator.PIXEL_MIKU[0]) * mikulator.MIKU_CELL
        h = len(mikulator.PIXEL_MIKU) * mikulator.MIKU_CELL
        left = mikulator.MIKU_RIGHT - w
        self.assertGreater(left, 340)          # digits end at x=340
        self.assertLessEqual(mikulator.MIKU_RIGHT, 446)
        self.assertLessEqual(mikulator.MIKU_TOP + h, 156)


class TestDrawing(unittest.TestCase):
    def test_draw_display_and_7seg(self):
        app = make_app()
        app._draw_display()
        app._draw_7seg("39,390,901", right_x=340, cy=113)
        app._draw_7seg("-1,234.5", right_x=340, cy=113)
        app._draw_digit("8", 0, 0, 28, 52, 5)
        self.assertTrue(app.cv.create_rectangle.called)
        self.assertTrue(app.cv.create_text.called)

    def test_draw_display_error_and_memory(self):
        app = make_app()
        app.calc.memory = 42.0
        app.calc.press_digit("1")
        app.calc.press_op("/")
        app.calc.press_digit("0")
        app.calc.press_equals()
        self.assertTrue(app.calc.error)
        app._draw_display()

    def test_draw_button_all_styles(self):
        app = make_app()
        app._build_buttons()
        for b in app.buttons:
            app._draw_button(b)
        self.assertTrue(app.cv.create_polygon.called)

    def test_segments_defined_for_all_display_chars(self):
        for ch in "0123456789-":
            self.assertIn(ch, mikulator.SEGMENTS)


if __name__ == "__main__":
    unittest.main()
