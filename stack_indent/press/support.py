from ..curves import Cycle, Window, support_report
from ..ledger import stored_report
from ..protocol import Invalid, name


def live_support(db, data):
    specimen = name(data['specimen'], 'invalid_specimen')
    window = Window.parse(data['window'])
    reading = db.read_specimen(specimen)
    return {'specimen': specimen, 'revision': reading['revision'], 'status': 'available',
            **support_report(Cycle.parse(reading['paths']), window)}


def archived_support(db, data):
    ticket = name(data['ticket'], 'invalid_ticket')
    window = Window.parse(data['window'])
    entry = db.ticket(ticket)
    manifest = stored_report(entry)
    evidence = entry['measurements']
    identity = {'ticket': ticket, **manifest['adopted']}
    if evidence is None:
        return {**identity, 'status': 'pending', 'window': window.as_json(),
                'support': None, 'sections': [], 'lengths': None}
    return {**identity, 'status': 'available', **support_report(Cycle.parse(evidence), window)}


def support(db, request):
    if ('specimen' in request) == ('ticket' in request):
        raise Invalid('specify_one_record')
    return live_support(db, request) if 'specimen' in request else archived_support(db, request)
