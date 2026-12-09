from ..curves import Cycle, Window
from ..ledger import archived_area, stored_report, report_offset
from ..protocol import Invalid

MAX_WINDOWS = 128


def audit_windows(ticket, values):
    stored_report(ticket)
    if not isinstance(values, list) or not 1 <= len(values) <= MAX_WINDOWS:
        raise Invalid('invalid_windows')
    requested = [Window.parse(value) for value in values]
    if len(set(requested)) != len(requested):
        raise Invalid('duplicate_window')
    stored = ticket['measurements']
    cycle = Cycle.parse(stored) if stored is not None else None
    if cycle is None:
        return [archived_area(ticket, window) for window in requested]
    publication = ticket['publication']
    common = {'ticket': ticket['ticket'], **publication['adopted']}
    result = []
    for window in requested:
        reading = cycle.calculate(window, report_offset(publication)).as_json()
        result.append({**common, 'window': window.as_json(),
                       'status': 'measured' if reading['complete'] else 'pending', **reading})
    return result
