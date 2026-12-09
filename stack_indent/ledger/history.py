from collections import Counter
from fractions import Fraction

from ..curves import Cycle, Window
from ..protocol import Invalid


def receipt(data):
    return {'ticket': data['ticket'], 'publication': data['publication']}


def stored_report(data):
    report = data['publication']
    if report is None:
        raise Invalid('not_sealed')
    return report


def report_offset(report):
    setting = report['adopted'].get('setting')
    return Fraction(setting['offset']) if setting is not None else 0


def identity(report, ticket):
    return {'ticket': ticket, **report['adopted']}


def pending_reading(span):
    return {'press': None, 'release': None, 'signed': None,
            'support': None, 'complete': False}


def archived_area(data, window):
    report = stored_report(data)
    base = identity(report, data['ticket'])
    archived = data['measurements']
    if archived is not None:
        cycle = Cycle.parse(archived)
        numbers = cycle.calculate(window, report_offset(report)).as_json()
        status = 'measured' if numbers['complete'] else 'pending'
        return {**base, 'window': window.as_json(), 'status': status, **numbers}
    # Legacy summary-only archive: the stored summary window alone is exact.
    stored_window = Window.parse(report['summary_window'])
    if stored_window == window:
        return {**base, 'window': window.as_json(),
                'status': 'measured' if report['summary']['complete'] else 'pending',
                **report['summary']}
    return {**base, 'window': window.as_json(), 'status': 'pending', **pending_reading(window.span)}


def compare_reports(older, newer):
    original, followup = stored_report(older), stored_report(newer)
    old = {row['check']: row for row in original['checks']}
    new = {row['check']: row for row in followup['checks']}
    rows = []
    for key in dict.fromkeys([*old, *new]):
        before, after = old.get(key), new.get(key)
        if before is None:
            flag = 'added'
        elif after is None:
            flag = 'removed'
        elif any(before[field] != after[field] for field in ('window', 'press_max', 'release_max')):
            flag = 'different_scope'
        elif any(before[field] != after[field] for field in ('press', 'release', 'status', 'support')):
            flag = 'changed'
        else:
            flag = 'same'
        rows.append({'check': key, 'result': flag, 'before': before, 'after': after})
    return {'left': older['ticket'], 'right': newer['ticket'], 'rows': rows,
            'counts': dict(Counter(row['result'] for row in rows))}
