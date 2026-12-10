"""Unit tests for the MikuLator calculator core. Run: python -m unittest discover tests"""

import unittest

from calculator import Calculator, format_number


MULTI = ("M+", "M-", "MR", "MC", "AC", "BS", "00")


def run(calc, keys):
    tokens = []
    i = 0
    while i < len(keys):
        for multi in MULTI:
            if keys.startswith(multi, i):
                tokens.append(multi)
                i += len(multi)
                break
        else:
            tokens.append(keys[i])
            i += 1
    for key in tokens:
        if key.isdigit() and len(key) == 1:
            calc.press_digit(key)
        elif key == ".":
            calc.press_dot()
        elif key == "00":
            calc.press_double_zero()
        elif key in "+-*/":
            calc.press_op(key)
        elif key == "=":
            calc.press_equals()
        elif key == "%":
            calc.press_percent()
        elif key == "C":
            calc.press_clear_entry()
        elif key == "AC":
            calc.press_all_clear()
        elif key == "M+":
            calc.memory_add()
        elif key == "M-":
            calc.memory_subtract()
        elif key == "MR":
            calc.memory_recall()
        elif key == "MC":
            calc.memory_clear()
        elif key == "BS":
            calc.press_backspace()
        else:  # pragma: no cover
            raise AssertionError(f"unknown key {key!r}")
    return calc.display


class TestFormat(unittest.TestCase):
    def test_commas(self):
        self.assertEqual(format_number(39390901), "39,390,901")
        self.assertEqual(format_number(-1234.5), "-1,234.5")
        self.assertEqual(format_number(0.5), "0.5")
        self.assertEqual(format_number(100), "100")
        self.assertEqual(format_number(-0.0), "0")


class TestArithmetic(unittest.TestCase):
    def setUp(self):
        self.c = Calculator()

    def test_add(self):
        self.assertEqual(run(self.c, "12+7="), "19")

    def test_chain(self):
        self.assertEqual(run(self.c, "2+3*4="), "20")

    def test_repeat_equals(self):
        self.assertEqual(run(self.c, "5+3=="), "11")

    def test_division(self):
        self.assertEqual(run(self.c, "1/4="), "0.25")

    def test_division_by_zero(self):
        self.assertEqual(run(self.c, "1/0="), "Error")

    def test_decimal(self):
        self.assertEqual(run(self.c, "1.5+2.25="), "3.75")

    def test_double_dot_ignored(self):
        self.assertEqual(run(self.c, "1..5"), "1.5")

    def test_double_zero(self):
        self.assertEqual(run(self.c, "5" + "00"), "500")
        self.assertEqual(run(Calculator(), "00"), "0")

    def test_percent(self):
        self.assertEqual(run(self.c, "50%"), "0.5")

    def test_clear_entry_keeps_pending_op(self):
        self.assertEqual(run(self.c, "9+5C3="), "12")

    def test_all_clear(self):
        run(self.c, "9+5")
        self.c.press_all_clear()
        self.assertEqual(self.c.display, "0")

    def test_backspace(self):
        self.assertEqual(run(self.c, "123BS"), "12")

    def test_digit_limit(self):
        run(self.c, "1234567890123")
        self.assertEqual(self.c.display, "1,234,567,890")

    def test_new_entry_after_equals(self):
        self.assertEqual(run(self.c, "2+2=7"), "7")

    def test_error_recovery(self):
        run(self.c, "1/0=")
        self.assertEqual(run(self.c, "7"), "7")


class TestMemory(unittest.TestCase):
    def setUp(self):
        self.c = Calculator()

    def test_memory_flow(self):
        run(self.c, "10M+")
        self.assertTrue(self.c.memory_active)
        run(self.c, "C5M+")
        self.assertEqual(run(self.c, "ACMR"), "15")
        run(self.c, "C5M-")
        self.assertEqual(run(self.c, "ACMR"), "10")
        run(self.c, "MC")
        self.assertFalse(self.c.memory_active)
        self.assertEqual(run(self.c, "ACMR"), "0")


if __name__ == "__main__":
    unittest.main()
