from ..curves import Cycle, Window
from ..ledger import archived_area, check_ticket, compare_reports, receipt, report_offset
from ..protocol import Invalid, name
from .balance import Balance
from .bulk import audit_windows
from .card import anvil_list, cards
from .planner import candidates, preferred, tie_mode
from .support import support


class Press:
    def __init__(self, database):
        self.database = database
        self.actions = {handler.__name__: handler for handler in (
            self.measure, self.anvil, self.take, self.inspect, self.order, self.preview,
            self.seal, self.receipt, self.audit, self.audit_many, self.verify, self.compare, self.inventory, self.support, self.ping,
        )}

    def run(self, request):
        if not isinstance(request, dict):
            raise Invalid('invalid_command')
        op = request.get('op')
        if not isinstance(op, str) or op not in self.actions:
            raise Invalid('unknown_command')
        if op in ('preview', 'seal'):
            tie_mode(request)
        with self.database.transaction():
            return self.actions[op](request)

    def measure(self, data):
        label = name(data['specimen'], 'invalid_specimen')
        cycle = Cycle.parse(data)
        revision = self.database.store_specimen(label, cycle.as_json())
        return {'specimen': label, 'revision': revision,
                'press_points': len(cycle.press.depths), 'release_points': len(cycle.release.depths)}

    def anvil(self, data):
        label = name(data['anvil'], 'invalid_anvil')
        specimen = name(data['specimen'], 'invalid_specimen')
        setup = Balance.parse(data['balance']).record() if 'balance' in data else None
        return self.database.add_anvil(label, specimen, setup)

    def inspect(self, data):
        label = name(data['specimen'], 'invalid_specimen')
        record = self.database.read_specimen(label)
        cycle = Cycle.parse(record['paths'])
        window = Window.parse(data['window']) if 'window' in data else cycle.full_window()
        return {'specimen': label, 'revision': record['revision'], 'window': window.as_json(),
                **cycle.calculate(window).as_json()}

    def take(self, data):
        key = name(data['anvil'], 'invalid_anvil')
        anvil = self.database.anvil(key)
        if anvil['state'] != 'ready':
            raise Invalid('anvil_unavailable')
        return self.database.move_anvil(key, 'external')

    def order(self, data):
        key = name(data['ticket'], 'invalid_ticket')
        selected = anvil_list(data['anvils'])
        for label in selected:
            self.database.anvil(label)
        contract = [card.as_json() for card in cards(data['checks'])]
        self.database.add_ticket(key, contract, selected)
        return {'ticket': key, 'anvils': selected, 'checks': len(contract)}

    def preference(self, data, ticket):
        if 'prefer' not in data:
            return None
        desire = name(data['prefer'], 'invalid_preference')
        if desire not in ticket['anvils']:
            raise Invalid('invalid_preference')
        return desire

    def preview(self, data):
        key = name(data['ticket'], 'invalid_ticket')
        ticket = self.database.ticket(key)
        if ticket['publication'] is not None:
            raise Invalid('already_sealed')
        options = list(candidates(self.database, ticket))
        choice = preferred(options, self.preference(data, ticket))
        attempted = choice.preview() if choice else None
        self.database.selection(key, attempted)
        return {'ticket': key, 'recommendation': attempted, 'options': [row.preview() for row in options]}

    def seal(self, data):
        key = name(data['ticket'], 'invalid_ticket')
        ticket = self.database.ticket(key)
        if ticket['publication'] is not None:
            return ticket['publication']
        preference = self.preference(data, ticket)
        initial = ticket['selected']
        if initial is not None and preference is None:
            decision = initial
            stock = self.database.read_specimen(decision['specimen'])
        else:
            candidate = preferred(candidates(self.database, ticket), preference)
            if candidate is None:
                return {'ticket': key, 'state': 'open', 'reason': 'no_qualified_specimen'}
            decision = candidate.preview()
            stock = {'paths': candidate.paths}
        cycle = Cycle.parse(stock['paths'])
        window = cycle.full_window()
        record = {field: decision[field] for field in ('anvil', 'specimen', 'revision')}
        if 'setting' in decision:
            record['setting'] = decision['setting']
        report = {'ticket': key, 'state': 'sealed', 'adopted': record, 'checks': decision['checks'],
                  'summary_window': window.as_json()}
        report['summary'] = cycle.calculate(window, report_offset(report)).as_json()
        self.database.move_anvil(record['anvil'], 'sealed')
        self.database.sign(key, decision, report, None)
        return report

    def receipt(self, data):
        return receipt(self.database.ticket(name(data['ticket'], 'invalid_ticket')))

    def audit(self, data):
        key = name(data['ticket'], 'invalid_ticket')
        return archived_area(self.database.ticket(key), Window.parse(data['window']))

    def audit_many(self, data):
        key = name(data['ticket'], 'invalid_ticket')
        return {'ticket': key, 'results': audit_windows(self.database.ticket(key), data['windows'])}

    def verify(self, data):
        key = name(data['ticket'], 'invalid_ticket')
        ticket = self.database.ticket(key)
        report = ticket['publication']
        anvil = self.database.anvil(report['adopted']['anvil']) if report else None
        return check_ticket(ticket, anvil)

    def compare(self, data):
        older = self.database.ticket(name(data['left'], 'invalid_ticket'))
        newer = self.database.ticket(name(data['right'], 'invalid_ticket'))
        return compare_reports(older, newer)

    def inventory(self, data):
        return {'anvils': self.database.inventory()}

    def support(self, data):
        return support(self.database, data)

    def ping(self, data):
        return {'state': 'ready'}
