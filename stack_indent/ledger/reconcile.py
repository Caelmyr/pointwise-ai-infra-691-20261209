from fractions import Fraction

from ..curves import Cycle, Window
from .history import report_offset


def check_ticket(entry, anvil=None):
    report = entry['publication']
    if report is None:
        return {'ticket': entry['ticket'], 'state': 'open', 'issues': []}
    checks = {record['check']: record for record in entry['cards']}
    issues = []
    linked = report['adopted']
    if report['ticket'] != entry['ticket']:
        issues.append('wrong_ticket')
    if linked['anvil'] not in entry['anvils']:
        issues.append('anvil_not_on_order')
    if anvil is None or anvil['state'] != 'sealed' or anvil['specimen'] != linked['specimen']:
        issues.append('different_physical_receipt')
    setup = anvil.get('balance') if anvil else None
    setting = linked.get('setting')
    if setup is not None or setting is not None:
        if (setup is None or setting is None or not setup['ticks'][0] <= setting['tick'] <= setup['ticks'][1]
                or report_offset(report) != setting['tick'] * Fraction(setup['step'])):
            issues.append('different_balance_setting')
    if list(checks) != [item['check'] for item in report['checks']]:
        issues.append('wrong_card_list')
    if any(checks.get(item['check'], {}).get(field) != item[field]
           for item in report['checks'] for field in ('press_max', 'release_max', 'window')):
        issues.append('changed_card')
    if entry['measurements'] is not None:
        cycle = Cycle.parse(entry['measurements'])
        for item in report['checks']:
            actual = cycle.calculate(Window.parse(item['window']), report_offset(report)).as_json()
            if any(item[field] != value for field, value in actual.items()):
                issues.append('record_disagrees_with_measurements')
                break
    evidence = 'structural' if entry['measurements'] is None else 'measured'
    return {'ticket': entry['ticket'], 'state': 'inconsistent' if issues else 'consistent',
            'evidence': evidence, 'issues': issues}
