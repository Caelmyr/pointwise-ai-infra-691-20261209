from dataclasses import dataclass

from ..curves import Window, fraction
from ..protocol import Invalid, name

LIMIT = 10**18
MAX_CARDS = 64
MAX_ANVILS = 32


@dataclass(frozen=True)
class Card:
    name: str
    window: Window
    press_max: object
    release_max: object

    @classmethod
    def parse(cls, row):
        if not isinstance(row, dict):
            raise Invalid('invalid_card')
        return cls(name(row['check'], 'invalid_check'), Window.parse(row['window']),
                   fraction(row['press_max'], LIMIT, 'invalid_limit'), fraction(row['release_max'], LIMIT, 'invalid_limit'))

    def as_json(self):
        return {'check': self.name, 'window': self.window.as_json(), 'press_max': str(self.press_max),
                'release_max': str(self.release_max)}

    def read(self, cycle, offset=0):
        measured = cycle.calculate(self.window, offset)
        if measured.measured < measured.span:
            result = 'pending'
        elif measured.positive > self.press_max or measured.negative > self.release_max:
            result = 'held'
        else:
            result = 'eligible'
        return {**self.as_json(), **measured.as_json(), 'status': result}


def cards(rows):
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_CARDS:
        raise Invalid('invalid_cards')
    parsed = [Card.parse(row) for row in rows]
    if len({item.name for item in parsed}) != len(parsed):
        raise Invalid('duplicate_check')
    return parsed


def anvil_list(rows):
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_ANVILS:
        raise Invalid('invalid_anvils')
    accepted = [name(item, 'invalid_anvil') for item in rows]
    if len(set(accepted)) != len(accepted):
        raise Invalid('duplicate_anvil')
    return accepted
