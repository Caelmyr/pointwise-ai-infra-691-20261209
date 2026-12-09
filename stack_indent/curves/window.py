from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from fractions import Fraction
from itertools import pairwise

from ..protocol import Invalid
from .trace import Trace, at, depth


@dataclass(frozen=True)
class Window:
    lo: Fraction
    hi: Fraction

    @classmethod
    def parse(cls, row):
        if not isinstance(row, list) or len(row) != 2:
            raise Invalid('invalid_window')
        lo, hi = map(depth, row)
        if hi <= lo:
            raise Invalid('invalid_window')
        return cls(lo, hi)

    def as_json(self):
        return [str(self.lo), str(self.hi)]

    @property
    def span(self):
        return self.hi - self.lo


@dataclass(frozen=True)
class Result:
    positive: Fraction
    negative: Fraction
    measured: Fraction
    span: Fraction

    def as_json(self):
        return {'press': str(self.positive), 'release': str(self.negative),
                'signed': str(self.positive - self.negative),
                'support': str(self.measured), 'complete': self.measured == self.span}


def signed_parts(first, last, length):
    net = (first + last) * length / 2
    return max(0, net), max(0, -net)


@dataclass(frozen=True)
class Cycle:
    press: Trace
    release: Trace

    @classmethod
    def parse(cls, readings):
        return cls(Trace.parse(readings['press']), Trace.parse(readings['release']))

    def as_json(self):
        return {'press': self.press.as_json(), 'release': self.release.as_json()}

    def points(self, window):
        combined = {window.lo, window.hi}
        for trace in (self.press, self.release):
            start = bisect_right(trace.depths, window.lo)
            stop = bisect_left(trace.depths, window.hi)
            combined.update(trace.depths[start:stop])
        return sorted(combined)

    def sections(self, window):
        for start, end in pairwise(self.points(window)):
            forward, reverse = self.press.segment(start), self.release.segment(start)
            if forward is None or reverse is None:
                continue
            first = at(forward, start) - at(reverse, start)
            last = at(forward, end) - at(reverse, end)
            yield first, last, end - start

    def calculate(self, window, offset=0):
        pos = neg = covered = Fraction()
        for first, last, length in self.sections(window):
            positive, negative = signed_parts(first + offset, last + offset, length)
            pos += positive
            neg += negative
            covered += length
        return Result(pos, neg, covered, window.span)

    def full_window(self):
        return Window(Fraction(min(self.press.depths[0], self.release.depths[0])),
                      Fraction(max(self.press.depths[-1], self.release.depths[-1])))
