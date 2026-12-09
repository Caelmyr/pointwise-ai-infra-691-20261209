from dataclasses import dataclass

from ..curves import Cycle
from ..protocol import Invalid
from .balance import Balance
from .card import cards


@dataclass(frozen=True)
class Candidate:
    anvil: str
    specimen: str
    revision: int
    checks: list
    paths: dict
    setting: dict | None = None

    @property
    def count(self):
        return sum(row['status'] == 'eligible' for row in self.checks)

    def identity(self):
        identity = {'anvil': self.anvil, 'specimen': self.specimen, 'revision': self.revision}
        if self.setting is not None:
            identity['setting'] = self.setting
        return identity

    def preview(self):
        return {**self.identity(), 'qualified': self.count, 'checks': self.checks}


def candidates(database, ticket):
    criteria = cards(ticket['cards'])
    for key in ticket['anvils']:
        machine = database.anvil(key)
        if machine['state'] != 'ready':
            continue
        stock = database.read_specimen(machine['specimen'])
        cycle = Cycle.parse(stock['paths'])
        setup = Balance.parse(machine['balance']) if 'balance' in machine else None
        tick = setup.nearest_nominal() if setup is not None else 0
        offset = tick * setup.step if setup is not None else 0
        realized = setup.setting(tick) if setup is not None else None
        yield Candidate(key, stock['specimen'], stock['revision'],
                        [criterion.read(cycle, offset) for criterion in criteria], stock['paths'], realized)


def preferred(choices, preference):
    available = [row for row in choices if row.count]
    return max(available, default=None, key=lambda row: (row.count, row.anvil == preference))


def tie_mode(request):
    mode = request.get('tie', 'first')
    if mode not in ('first', 'any'):
        raise Invalid('invalid_tie_mode')
    return mode
