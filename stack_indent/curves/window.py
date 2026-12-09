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

    def differences(self, window):
        """Jointly supported sub-intervals with shared endpoint values.

        Equivalent to :meth:`sections` but uses walking indices so each trace
        is scanned once over the window, and caches the difference at every
        merged breakpoint instead of recomputing interpolations.
        """
        lo, hi = window.lo, window.hi
        merged = {lo, hi}
        for trace in (self.press, self.release):
            start = bisect_right(trace.depths, lo)
            stop = bisect_left(trace.depths, hi)
            merged.update(trace.depths[start:stop])
        points = sorted(merged)

        def segments(trace):
            depths, loads = trace.depths, trace.loads
            result = []
            index = bisect_right(depths, lo) - 1
            for position in points:
                while index + 1 < len(depths) and depths[index + 1] <= position:
                    index += 1
                if not 0 <= index < len(depths) - 1 or loads[index] is None or loads[index + 1] is None:
                    result.append(None)
                else:
                    result.append((depths[index], depths[index + 1], loads[index], loads[index + 1]))
            return result

        def load_at(segment, position):
            left, right, before, after = segment
            if position == left:
                return Fraction(before)
            if position == right:
                return Fraction(after)
            return before + Fraction(position - left, right - left) * (after - before)

        def readings(segments):
            return [None if segment is None else load_at(segment, position)
                    for segment, position in zip(segments, points)]

        press_segments = segments(self.press)
        release_segments = segments(self.release)
        press_values = readings(press_segments)
        release_values = readings(release_segments)
        for index in range(len(points) - 1):
            if press_segments[index] is None or release_segments[index] is None:
                continue
            left, right = points[index], points[index + 1]
            start_difference = press_values[index] - release_values[index]
            end_difference = (load_at(press_segments[index], right)
                              - load_at(release_segments[index], right))
            yield start_difference, end_difference, right - left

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
