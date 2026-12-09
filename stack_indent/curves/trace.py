from bisect import bisect_right
from dataclasses import dataclass
from fractions import Fraction
import re

from ..protocol import Invalid, integer

DEPTH = 1_000_000
LOAD = 1_000_000_000
MAX_POINTS = 32_000
RATIONAL = re.compile(r'[0-9]{1,30}(?:/[0-9]{1,13}|\.[0-9]{1,12})?\Z')


def fraction(value, maximum, code):
    if type(value) is int:
        number = Fraction(value)
    elif isinstance(value, str) and RATIONAL.fullmatch(value):
        try:
            number = Fraction(value)
        except ZeroDivisionError:
            raise Invalid(code) from None
    else:
        raise Invalid(code)
    if not 0 <= number <= maximum:
        raise Invalid(code)
    return number


def depth(value):
    return fraction(value, DEPTH, 'invalid_depth')


@dataclass(frozen=True)
class Trace:
    depths: tuple
    loads: tuple

    @classmethod
    def parse(cls, rows):
        if not isinstance(rows, list) or not 2 <= len(rows) <= MAX_POINTS:
            raise Invalid('invalid_trace')
        known_depths, loads = [], []
        for row in rows:
            if not isinstance(row, list) or len(row) != 2:
                raise Invalid('invalid_reading')
            point = integer(row[0], 0, DEPTH, 'invalid_depth')
            if known_depths and point <= known_depths[-1]:
                raise Invalid('unordered_trace')
            value = None if row[1] is None else integer(row[1], 0, LOAD, 'invalid_load')
            known_depths.append(point)
            loads.append(value)
        return cls(tuple(known_depths), tuple(loads))

    def as_json(self):
        return [list(pair) for pair in zip(self.depths, self.loads)]

    def segment(self, lower):
        index = bisect_right(self.depths, lower) - 1
        if not 0 <= index < len(self.depths) - 1:
            return None
        x0, x1 = self.depths[index:index+2]
        y0, y1 = self.loads[index:index+2]
        return None if y0 is None or y1 is None else (x0, x1, y0, y1)


def at(segment, position):
    left, right, before, after = segment
    if position == left:
        return Fraction(before)
    if position == right:
        return Fraction(after)
    return before + Fraction(position - left, right - left) * (after - before)
