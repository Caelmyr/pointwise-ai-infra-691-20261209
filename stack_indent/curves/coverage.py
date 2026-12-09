from dataclasses import dataclass
from fractions import Fraction
from itertools import pairwise


@dataclass(frozen=True)
class Span:
    start: Fraction
    stop: Fraction
    press: bool
    release: bool

    def section(self):
        return [str(self.start), str(self.stop)]


def cover(cycle, window):
    active = None
    for start, stop in pairwise(cycle.points(window)):
        first = cycle.press.segment(start) is not None
        second = cycle.release.segment(start) is not None
        if active and first == active.press and second == active.release:
            active = Span(active.start, stop, first, second)
        else:
            if active is not None:
                yield active
            active = Span(start, stop, first, second)
    if active is not None:
        yield active


def support_report(cycle, window):
    lengths = {'supported': Fraction(0), 'press_only': Fraction(0),
               'release_only': Fraction(0), 'unsupported': Fraction(0)}
    table = {(True, True): 'supported', (True, False): 'press_only',
             (False, True): 'release_only', (False, False): 'unsupported'}
    sections = []
    for span in cover(cycle, window):
        status = table[span.press, span.release]
        lengths[status] += span.stop - span.start
        sections.append({'window': span.section(), 'status': status})
    return {'window': window.as_json(), 'support': str(lengths['supported']),
            'lengths': {name: str(amount) for name, amount in lengths.items()}, 'sections': sections}
