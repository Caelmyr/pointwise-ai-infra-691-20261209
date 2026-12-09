from dataclasses import dataclass
from fractions import Fraction

from ..curves import Cycle
from ..protocol import Invalid
from .area import MasterModel
from .balance import Balance
from .card import cards


@dataclass(frozen=True)
class Candidate:
    anvil: str
    specimen: str
    revision: int
    checks: list
    paths: dict
    tick: int
    offset: object
    balance: Balance | None

    @property
    def count(self):
        return sum(row['status'] == 'eligible' for row in self.checks)

    def setting(self):
        if self.balance is None:
            return None
        return self.balance.setting(self.tick)

    def identity(self):
        identity = {'anvil': self.anvil, 'specimen': self.specimen, 'revision': self.revision}
        setting = self.setting()
        if setting is not None:
            identity['setting'] = setting
        return identity

    def preview(self):
        return {**self.identity(), 'qualified': self.count, 'checks': self.checks}


def feasible_interval(model, card, balance):
    """Reachable tick interval that keeps a complete check within limits."""
    if not model.complete:
        return None
    offsets = model.feasible_offsets(card.press_max, card.release_max)
    if offsets is None:
        return None
    return balance.offset_bounds(*offsets)


def best_tick(balance, intervals):
    """Pick a tick maximizing the number of covered feasible intervals."""
    events = []
    for interval in intervals:
        if interval is not None:
            low, high = interval
            events.append((low, 1))
            events.append((high + 1, -1))
    if not events:
        return balance.nearest_nominal()
    events.sort()
    best_count = 0
    best_ranges = []
    count = 0
    index = 0
    while index < len(events):
        point = events[index][0]
        while index < len(events) and events[index][0] == point:
            count += events[index][1]
            index += 1
        end = events[index][0] - 1 if index < len(events) else balance.upper
        if count > best_count:
            best_count, best_ranges = count, [(point, end)]
        elif count == best_count and count:
            best_ranges.append((point, end))
    if not best_count:
        return balance.nearest_nominal()
    return nearest_tick(best_ranges, balance)


def nearest_tick(ranges, balance):
    nominal = balance.nearest_nominal()
    for low, high in ranges:
        if low <= nominal <= high:
            return nominal
    if all(high < nominal for low, high in ranges):
        return max(high for low, high in ranges)
    return min(low for low, high in ranges)


def classify(model, card, offset):
    if not model.complete:
        return 'pending'
    positive, negative = model.areas(offset)
    if positive > card.press_max or negative > card.release_max:
        return 'held'
    return 'eligible'


def assemble(machine, stock, models, criteria, tick, offset, setup):
    rows = []
    for card, model in zip(criteria, models):
        positive, negative = model.areas(offset)
        rows.append({**card.as_json(),
                     'press': str(positive), 'release': str(negative),
                     'signed': str(positive - negative), 'support': str(model.covered),
                     'complete': model.complete, 'status': classify(model, card, offset)})
    return Candidate(machine['anvil'], stock['specimen'], stock['revision'], rows,
                     stock['paths'], tick, offset, setup)


class ModelCache:
    """Builds one full-span MasterModel per specimen revision and shares it.

    Window models are derived cheaply from the master for every card, so a
    ticket with many anvils on the same specimen scans the traces only once.
    """

    def __init__(self, database):
        self.database = database
        self._stock = {}
        self._masters = {}
        self._windows = {}

    def stock(self, specimen):
        record = self._stock.get(specimen)
        if record is None:
            record = self.database.read_specimen(specimen)
            self._stock[specimen] = record
        return record

    def master(self, specimen):
        record = self.stock(specimen)
        key = (specimen, record['revision'])
        master = self._masters.get(key)
        if master is None:
            master = MasterModel(Cycle.parse(record['paths']))
            self._masters[key] = master
            self._windows[key] = {}
        return key, master

    def models(self, specimen, criteria):
        key, master = self.master(specimen)
        record = self._stock[specimen]
        window_cache = self._windows[key]
        result = []
        for card in criteria:
            window_key = (card.window.lo, card.window.hi)
            model = window_cache.get(window_key)
            if model is None:
                model = master.window(card.window)
                window_cache[window_key] = model
            result.append(model)
        return result, record


def evaluate(database, machine, criteria, cache=None):
    if cache is None:
        stock = database.read_specimen(machine['specimen'])
        master = MasterModel(Cycle.parse(stock['paths']))
        models = [master.window(card.window) for card in criteria]
    else:
        models, stock = cache.models(machine['specimen'], criteria)
    setup = Balance.parse(machine['balance']) if 'balance' in machine else None
    if setup is None:
        tick, offset = 0, Fraction(0)
    else:
        intervals = [feasible_interval(model, card, setup) for model, card in zip(models, criteria)]
        tick = best_tick(setup, intervals)
        offset = tick * setup.step
    return assemble(machine, stock, models, criteria, tick, offset, setup)


def candidates(database, ticket):
    criteria = cards(ticket['cards'])
    cache = ModelCache(database)
    for key in ticket['anvils']:
        machine = database.anvil(key)
        if machine['state'] != 'ready':
            continue
        yield evaluate(database, machine, criteria, cache)


def preferred(choices, preference):
    available = [row for row in choices if row.count]
    if not available:
        return None
    top = max(row.count for row in available)
    leaders = [row for row in available if row.count == top]
    if preference is not None:
        for row in leaders:
            if row.anvil == preference:
                return row
    return leaders[0]


def tie_mode(request):
    mode = request.get('tie', 'first')
    if mode not in ('first', 'any'):
        raise Invalid('invalid_tie_mode')
    return mode
