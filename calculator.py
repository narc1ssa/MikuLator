"""Core calculator logic for MikuLator.

Pure Python, no GUI imports -- this module is unit-tested separately
(see tests/test_calculator.py) and reused by the Tkinter front end.
"""

from __future__ import annotations

MAX_DIGITS = 10          # max digits that can be typed (not counting sign/dot)
MAX_ABS = 1e13           # results beyond this are reported as an error


def _add_commas(number_text: str) -> str:
    """Add thousands separators to the integer part of a number string."""
    sign = ""
    if number_text.startswith("-"):
        sign, number_text = "-", number_text[1:]
    if "." in number_text:
        int_part, frac_part = number_text.split(".", 1)
        frac_part = "." + frac_part
    else:
        int_part, frac_part = number_text, ""
    if int_part.isdigit() and len(int_part) > 3:
        groups = []
        while int_part:
            groups.append(int_part[-3:])
            int_part = int_part[:-3]
        int_part = ",".join(reversed(groups))
    return sign + int_part + frac_part


def format_number(value: float) -> str:
    """Format a float the way the LCD shows it (commas, no trailing zeros)."""
    if value == 0:
        return "0"
    text = f"{value:.10f}".rstrip("0").rstrip(".")
    if text in ("", "-0"):
        return "0"
    return _add_commas(text)


class Calculator:
    """Immediate-execution four-function calculator with memory."""

    def __init__(self) -> None:
        self.memory: float = 0.0
        self.reset()

    # -- state ---------------------------------------------------------
    def reset(self) -> None:
        self._entry = "0"            # what is currently on the display
        self._acc: float | None = None   # accumulated left operand
        self._op: str | None = None      # pending operator
        self._fresh = True           # next digit starts a new entry
        self._error = False
        self._last_op: str | None = None  # for repeat "=" presses
        self._last_rhs: float | None = None

    @property
    def error(self) -> bool:
        return self._error

    @property
    def memory_active(self) -> bool:
        return self.memory != 0.0

    @property
    def display(self) -> str:
        if self._error:
            return "Error"
        return _add_commas(self._entry)

    # -- helpers -------------------------------------------------------
    def _fail(self) -> None:
        self._error = True

    def _value(self) -> float:
        try:
            return float(self._entry)
        except ValueError:
            return 0.0

    def _digit_count(self) -> int:
        return sum(ch.isdigit() for ch in self._entry)

    def _apply(self, left: float, op: str, right: float) -> float | None:
        """Return left <op> right, or None (and set error) on failure."""
        if op == "+":
            result = left + right
        elif op == "-":
            result = left - right
        elif op == "*":
            result = left * right
        elif op == "/":
            if right == 0:
                self._fail()
                return None
            result = left / right
        else:  # pragma: no cover - defensive
            return None
        if abs(result) >= MAX_ABS:
            self._fail()
            return None
        return result

    # -- input ---------------------------------------------------------
    def press_digit(self, digit: str) -> None:
        if self._error:
            self.reset()
        if self._fresh:
            self._entry = digit
            self._fresh = False
            return
        if self._digit_count() >= MAX_DIGITS:
            return
        if self._entry in ("0", "-0"):
            self._entry = ("-" if self._entry.startswith("-") else "") + digit
        else:
            self._entry += digit

    def press_dot(self) -> None:
        if self._error:
            self.reset()
        if self._fresh:
            self._entry = "0."
            self._fresh = False
        elif "." not in self._entry:
            self._entry += "."

    def press_double_zero(self) -> None:
        if self._error:
            self.reset()
        if self._fresh or self._entry in ("0", "-0"):
            self._entry = "0"
            self._fresh = True
            return
        if self._digit_count() + 2 <= MAX_DIGITS:
            self._entry += "00"

    def press_backspace(self) -> None:
        if self._error or self._fresh:
            return
        self._entry = self._entry[:-1]
        if self._entry in ("", "-"):
            self._entry = "0"
            self._fresh = True

    def press_op(self, op: str) -> None:
        if self._error:
            return
        if self._acc is None:
            self._acc = self._value()
        elif not self._fresh and self._op is not None:
            result = self._apply(self._acc, self._op, self._value())
            if result is None:
                return
            self._acc = result
        self._op = op
        self._last_op = None
        self._last_rhs = None
        self._entry = format_number(self._acc)
        self._fresh = True

    def press_equals(self) -> None:
        if self._error:
            return
        if self._op is not None and self._acc is not None:
            rhs = self._value()
            result = self._apply(self._acc, self._op, rhs)
            if result is None:
                return
            self._last_op, self._last_rhs = self._op, rhs
            self._acc, self._op = result, None
            self._entry = format_number(result)
            self._fresh = True
        elif self._last_op is not None and self._last_rhs is not None:
            result = self._apply(self._value(), self._last_op, self._last_rhs)
            if result is None:
                return
            self._acc = result
            self._entry = format_number(result)
            self._fresh = True

    def press_percent(self) -> None:
        if self._error:
            return
        self._entry = format_number(self._value() / 100.0)
        self._fresh = True

    def press_clear_entry(self) -> None:
        """C -- clear the current entry only."""
        self._error = False
        self._entry = "0"
        self._fresh = True

    def press_all_clear(self) -> None:
        """AC -- full reset (memory is kept, like on a real calculator)."""
        keep = self.memory
        self.reset()
        self.memory = keep

    # -- memory --------------------------------------------------------
    def memory_add(self) -> None:
        if not self._error:
            self.memory += self._value()

    def memory_subtract(self) -> None:
        if not self._error:
            self.memory -= self._value()

    def memory_recall(self) -> None:
        if self._error:
            return
        self._entry = format_number(self.memory)
        self._fresh = True

    def memory_clear(self) -> None:
        self.memory = 0.0
