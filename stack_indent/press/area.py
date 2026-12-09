from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from fractions import Fraction

from ..curves.trace import at


def _curve_from_aggregation(aggregation, positive):
    if not aggregation:
        return AreaCurve((), (), (Fraction(),), not positive)
    points = tuple(sorted(aggregation))
    slopes = [Fraction()]
    for point in points:
        slopes.append(slopes[-1] + aggregation[point])
    values = [Fraction()] * len(points)
    for i in range(len(points) - 1):
        values[i + 1] = values[i] + slopes[i + 1] * (points[i + 1] - points[i])
    return AreaCurve(points, tuple(values), tuple(slopes), not positive)


def _positive_curve(sections):
    """Build the positive-part area curve for offset differences.

    Each linear section contributes a trapezoid whose signed net area is
    ``length * ((offset + first) + (offset + last)) / 2``. Its positive part
    has one kink at ``-(first + last) / 2`` where the slope rises from zero to
    ``length``; coincident kinks add their slope jumps.
    """
    aggregation = {}
    for first, last, length in sections:
        kink = -(first + last) / 2
        aggregation[kink] = aggregation.get(kink, Fraction()) + length
    points = tuple(sorted(aggregation))
    slopes = [Fraction()]
    for kink in points:
        slopes.append(slopes[-1] + aggregation[kink])
    values = [Fraction()] * len(points)
    for i in range(len(points) - 1):
        values[i + 1] = values[i] + slopes[i + 1] * (points[i + 1] - points[i])
    return points, tuple(values), tuple(slopes)


@dataclass(frozen=True)
class AreaCurve:
    """Piecewise linear area of one direction as a function of the offset.

    Stored as a nondecreasing positive-part curve. For the release (negative
    part) direction, evaluation mirrors the offset: ``neg(o) == pos(-o)`` over
    the negated intercepts.
    """

    points: tuple
    values: tuple
    slopes: tuple
    mirrored: bool

    @classmethod
    def build(cls, sections, positive):
        if positive:
            points, values, slopes = _positive_curve(sections)
            mirrored = False
        else:
            points, values, slopes = _positive_curve(
                [(-last, -first, length) for first, last, length in sections])
            mirrored = True
        return cls(points, values, slopes, mirrored)

    def at(self, offset):
        if self.mirrored:
            offset = -offset
        if not self.points:
            return Fraction()
        index = bisect_right(self.points, offset) - 1
        if index < 0:
            return Fraction()  # leading region is identically zero
        return self.values[index] + self.slopes[index + 1] * (offset - self.points[index])

    def minimum(self):
        """Smallest reachable area value (attained at some breakpoint)."""
        if not self.points:
            return Fraction()
        return min(self.values)

    def _crossings(self, limit):
        """Feasible curve-argument interval where the area <= ``limit``.

        The stored curve is nondecreasing. Returns ``(low, high)`` with
        ``None`` for an unbounded side. Raises ``ValueError`` when the limit
        is below the minimum area.
        """
        if not self.points:
            return None, None
        if self.minimum() > limit:
            raise ValueError('limit below minimum area')
        points, values, slopes = self.points, self.values, self.slopes
        # Leading segment bounds the low side only when it is already rising.
        low = None if slopes[0] == 0 else (
            points[0] + (limit - values[0]) / slopes[0])
        # Locate the first breakpoint whose value is above the limit.
        above = next((i for i, value in enumerate(values) if value > limit), None)
        if above is None:
            # No breakpoint exceeds the limit; only the terminal segment can.
            last = len(points) - 1
            high = None if slopes[last + 1] == 0 else (
                points[last] + (limit - values[last]) / slopes[last + 1])
        else:
            # The crossing sits on segment (points[above-1], points[above]),
            # whose active slope is slopes[above].
            high = points[above] + (limit - values[above]) / slopes[above]
        return low, high

    def upper_edge(self, limit):
        """Greatest offset with area <= limit, or None if unbounded above."""
        low, high = self._crossings(limit)
        if not self.mirrored:
            return high
        return None if low is None else -low

    def lower_edge(self, limit):
        """Smallest offset with area <= limit, or None if unbounded below."""
        low, high = self._crossings(limit)
        if not self.mirrored:
            return low
        return None if high is None else -high


class CheckModel:
    """Joint press/release burden geometry for one card on one cycle."""

    def __init__(self, cycle, window):
        sections = list(cycle.differences(window))
        self.span = window.span
        self.covered = sum((length for _, _, length in sections), Fraction())
        self.press_curve = AreaCurve.build(sections, True)
        self.release_curve = AreaCurve.build(sections, False)

    @property
    def complete(self):
        return self.covered == self.span

    def areas(self, offset):
        return self.press_curve.at(offset), self.release_curve.at(offset)

    def feasible_offsets(self, press_max, release_max):
        """Inclusive offset interval, with None for an unbounded side."""
        try:
            low = self.release_curve.lower_edge(release_max)
            high = self.press_curve.upper_edge(press_max)
        except ValueError:
            return None
        if low is not None and high is not None and low > high:
            return None
        return low, high


class MasterModel:
    """Full-span difference sweep shared by every window of one cycle.

    Stores each jointly supported run as parallel arrays of start/end depth
    and start/end difference. Window models then slice these runs with binary
    search and aggregate kinks without re-interpolating the raw traces.
    """

    def __init__(self, cycle):
        full = cycle.full_window()
        merged = {full.lo, full.hi}
        for trace in (cycle.press, cycle.release):
            merged.update(trace.depths)
        points = sorted(merged)

        def segments(trace):
            depths, loads = trace.depths, trace.loads
            result = []
            index = -1
            for position in points:
                while index + 1 < len(depths) and depths[index + 1] <= position:
                    index += 1
                if not 0 <= index < len(depths) - 1 or loads[index] is None or loads[index + 1] is None:
                    result.append(None)
                else:
                    result.append((depths[index], depths[index + 1], loads[index], loads[index + 1]))
            return result

        press_segments = segments(cycle.press)
        release_segments = segments(cycle.release)
        self.starts = []
        self.ends = []
        self.d_start = []
        self.d_end = []
        for index in range(len(points) - 1):
            forward, reverse = press_segments[index], release_segments[index]
            if forward is None or reverse is None:
                continue
            left, right = points[index], points[index + 1]
            self.starts.append(left)
            self.ends.append(right)
            self.d_start.append(at(forward, left) - at(reverse, left))
            self.d_end.append(at(forward, right) - at(reverse, right))

    def window(self, window):
        return WindowModel(self, window)


class WindowModel:
    """Area geometry for one window derived from a :class:`MasterModel`."""

    def __init__(self, master, window):
        self.master = master
        self.span = window.span
        lo, hi = window.lo, window.hi
        first = bisect_right(master.ends, lo)
        last = bisect_left(master.starts, hi)
        press_jumps = {}
        release_jumps = {}
        covered = Fraction()
        starts, ends, d_starts, d_ends = (master.starts, master.ends,
                                          master.d_start, master.d_end)
        for index in range(first, last):
            start, end = starts[index], ends[index]
            d0, d1 = d_starts[index], d_ends[index]
            lower = start if start > lo else lo
            upper = end if end < hi else hi
            if upper <= lower:
                continue
            if start < lo:
                s0 = d0 + (d1 - d0) * (lo - start) / (end - start)
            else:
                s0 = d0
            if end > hi:
                s1 = d0 + (d1 - d0) * (hi - start) / (end - start)
            else:
                s1 = d1
            length = upper - lower
            covered += length
            midpoint = (s0 + s1) / 2
            press_key = -midpoint
            press_jumps[press_key] = press_jumps.get(press_key, Fraction()) + length
            release_jumps[midpoint] = release_jumps.get(midpoint, Fraction()) + length
        self.covered = covered
        self.press_curve = _curve_from_aggregation(press_jumps, True)
        self.release_curve = _curve_from_aggregation(release_jumps, False)

    @property
    def complete(self):
        return self.covered == self.span

    def areas(self, offset):
        return self.press_curve.at(offset), self.release_curve.at(offset)

    def feasible_offsets(self, press_max, release_max):
        try:
            low = self.release_curve.lower_edge(release_max)
            high = self.press_curve.upper_edge(press_max)
        except ValueError:
            return None
        if low is not None and high is not None and low > high:
            return None
        return low, high
