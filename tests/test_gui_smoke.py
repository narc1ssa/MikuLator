"""Smoke tests for the Tkinter front end.

No real window is created: the canvas is mocked, but all drawing code
(including the seven-segment display and the LCD sprite) is executed, so
runtime errors like NameError are caught before the exe is built.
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
    app.bg_photo = None
    return app


class TestButtons(unittest.TestCase):
    def test_every_button_of_the_artwork_exists(self):
        app = make_app()
        app._build_buttons()
        labels = [b.label for b in app.buttons]
        self.assertEqual(len(labels), 25)
        for expected in ["M+", "M−", "MR", "MC", "♪", "%", "0", "00", "•", "+", "−",
                         "×", "÷", "=", "C", "AC"]:
            self.assertIn(expected, labels)

    def test_buttons_fit_the_window_and_do_not_overlap(self):
        app = make_app()
        app._build_buttons()
        for b in app.buttons:
            self.assertGreaterEqual(b.x0, 0)
            self.assertGreaterEqual(b.y0, 0)
            self.assertLessEqual(b.x1, mikulator.WIDTH)
            self.assertLessEqual(b.y1, mikulator.HEIGHT)
        for i, a in enumerate(app.buttons):
            for b in app.buttons[i + 1:]:
                overlap_x = min(a.x1, b.x1) + 1 - max(a.x0, b.x0)
                overlap_y = min(a.y1, b.y1) + 1 - max(a.y0, b.y0)
                self.assertFalse(overlap_x > 2 and overlap_y > 2,
                                 f"{a.label} overlaps {b.label}")

    def test_tall_equals_button_spans_two_rows(self):
        app = make_app()
        app._build_buttons()
        eq = next(b for b in app.buttons if b.label == "=")
        zero = next(b for b in app.buttons if b.label == "0")
        self.assertAlmostEqual(eq.y1, zero.y1, places=1)

    def test_click_hits_the_right_button(self):
        app = make_app()
        app._build_buttons()
        seven = next(b for b in app.buttons if b.label == "7")
        cx, cy = (seven.x0 + seven.x1) / 2, (seven.y0 + seven.y1) / 2
        self.assertIs(app._button_at(cx, cy), seven)


class TestPixelMiku(unittest.TestCase):
    def test_sprite_is_rectangular_and_palette_complete(self):
        widths = {len(r) for r in mikulator.PIXEL_MIKU}
        self.assertEqual(len(widths), 1, f"ragged sprite: {widths}")
        used = set("".join(mikulator.PIXEL_MIKU)) - {"."}
        self.assertLessEqual(used, set(mikulator.PIXEL_COLORS))

    def test_sprite_has_twin_tails_and_bow(self):
        rows = mikulator.PIXEL_MIKU
        bottom = rows[-3:]
        self.assertTrue(all("H" in r[:2] for r in bottom), bottom)
        self.assertTrue(all("H" in r[-2:] for r in bottom), bottom)
        self.assertTrue(any("B" in r for r in rows[len(rows) // 2:]))

    def test_sprite_and_digits_stay_inside_the_lcd_glass(self):
        # the glass, in reference-artwork pixels
        glass = (82, 202, 931, 386)
        x0, y0, x1, y1 = mikulator.MIKU_BOX
        self.assertGreaterEqual(x0, glass[0])
        self.assertLessEqual(x1, glass[2])
        self.assertGreaterEqual(y0, glass[1])
        self.assertLessEqual(y1, glass[3])
        self.assertLess(mikulator.LCD_DIGIT_RIGHT, x0)     # digits end before Miku


class TestDrawing(unittest.TestCase):
    def test_draw_display_and_7seg(self):
        app = make_app()
        app._draw_display()
        app._draw_7seg("39,390,901", right_x=335, cy=133)
        app._draw_7seg("-1,234.5", right_x=335, cy=133)
        app._draw_digit("8", 0, 0, 28, 52, 5)
        self.assertTrue(app.cv.create_rectangle.called)
        self.assertTrue(app.cv.create_text.called)

    def test_draw_display_error_and_memory(self):
        app = make_app()
        app.calc.memory = 42.0
        for key in "1", "/", "0":  # 1 / 0 -> Error
            {"1": lambda: app.calc.press_digit("1"),
             "/": lambda: app.calc.press_op("/"),
             "0": lambda: app.calc.press_digit("0")}[key]()
        app.calc.press_equals()
        self.assertTrue(app.calc.error)
        app._draw_display()

    def test_draw_pixel_miku(self):
        app = make_app()
        app._draw_pixel_miku()
        expected = sum(ch != "." for row in mikulator.PIXEL_MIKU for ch in row)
        self.assertEqual(app.cv.create_rectangle.call_count, expected)

    def test_hover_overlay_only_for_active_buttons(self):
        app = make_app()
        app._build_buttons()
        for b in app.buttons:
            app._draw_button(b)
        idle_calls = app.cv.create_polygon.call_count
        seven = next(b for b in app.buttons if b.label == "7")
        seven.hover = True
        app._draw_button(seven)
        self.assertGreater(app.cv.create_polygon.call_count, idle_calls)

    def test_segments_defined_for_all_display_chars(self):
        for ch in "0123456789-":
            self.assertIn(ch, mikulator.SEGMENTS)


if __name__ == "__main__":
    unittest.main()
