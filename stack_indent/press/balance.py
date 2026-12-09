from dataclasses import dataclass
from fractions import Fraction

from ..curves import fraction
from ..protocol import Invalid, integer


TICK_CAP = 1_000_000_000


@dataclass(frozen=True)
class Balance:
    lower: int
    upper: int
    step: Fraction

    @classmethod
    def parse(cls, data):
        if not isinstance(data, dict) or set(data) != {'ticks', 'step'}:
            raise Invalid('invalid_balance')
        ticks = data['ticks']
        if not isinstance(ticks, list) or len(ticks) != 2:
            raise Invalid('invalid_balance_ticks')
        lower, upper = (integer(value, -TICK_CAP, TICK_CAP, 'invalid_balance_ticks') for value in ticks)
        step = fraction(data['step'], 1, 'invalid_balance_step')
        if lower > upper:
            raise Invalid('invalid_balance_ticks')
        if not step:
            raise Invalid('invalid_balance_step')
        return cls(lower, upper, step)

    def record(self):
        return {'ticks': [self.lower, self.upper], 'step': str(self.step)}

    def nearest_nominal(self):
        return max(self.lower, min(0, self.upper))

    def setting(self, tick):
        return {'tick': tick, 'offset': str(tick * self.step)}
