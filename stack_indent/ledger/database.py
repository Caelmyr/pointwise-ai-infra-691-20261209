from contextlib import contextmanager
import json
import sqlite3

from ..protocol import Invalid

SCHEMA = '''
CREATE TABLE IF NOT EXISTS specimen (name TEXT PRIMARY KEY, revision INTEGER, paths TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS anvil (name TEXT PRIMARY KEY, specimen TEXT NOT NULL, state TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS balance (name TEXT PRIMARY KEY REFERENCES anvil(name), setup TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ticket (
    name TEXT PRIMARY KEY, cards TEXT NOT NULL, anvils TEXT NOT NULL, selected TEXT,
    publication TEXT, measurements TEXT
);
'''


def encode(value):
    return json.dumps(value, separators=(',', ':'), sort_keys=True)


def unpack(value):
    return json.loads(value) if value is not None else None


class Database:
    def __init__(self, path):
        self.conn = sqlite3.connect(path, isolation_level=None, timeout=5)
        self.conn.executescript(SCHEMA)

    def close(self):
        self.conn.close()

    @contextmanager
    def transaction(self):
        self.conn.execute('BEGIN IMMEDIATE')
        try:
            yield
            self.conn.commit()
        except BaseException:
            self.conn.rollback()
            raise

    def read_specimen(self, name):
        row = self.conn.execute('SELECT revision, paths FROM specimen WHERE name=?', (name,)).fetchone()
        if row is None:
            raise Invalid('unknown_specimen')
        return {'specimen': name, 'revision': row[0], 'paths': unpack(row[1])}

    def store_specimen(self, name, data):
        self.conn.execute('INSERT INTO specimen VALUES (?, 1, ?) ON CONFLICT(name) DO UPDATE SET '
                          'revision=revision+1, paths=excluded.paths', (name, encode(data)))
        return self.conn.execute('SELECT revision FROM specimen WHERE name=?', (name,)).fetchone()[0]

    def add_anvil(self, name, specimen, setup=None):
        self.read_specimen(specimen)
        try:
            self.conn.execute('INSERT INTO anvil VALUES (?, ?, ?)', (name, specimen, 'ready'))
        except sqlite3.IntegrityError:
            raise Invalid('duplicate_anvil') from None
        if setup is not None:
            self.conn.execute('INSERT INTO balance VALUES (?, ?)', (name, encode(setup)))
        return self.anvil(name)

    def anvil(self, name):
        row = self.conn.execute('SELECT specimen, state FROM anvil WHERE name=?', (name,)).fetchone()
        if row is None:
            raise Invalid('unknown_anvil')
        record = {'anvil': name, 'specimen': row[0], 'state': row[1]}
        setup = self.conn.execute('SELECT setup FROM balance WHERE name=?', (name,)).fetchone()
        if setup is not None:
            record['balance'] = unpack(setup[0])
        return record

    def move_anvil(self, name, state):
        self.conn.execute('UPDATE anvil SET state=? WHERE name=?', (state, name))
        return self.anvil(name)

    def add_ticket(self, name, cards, anvils):
        try:
            self.conn.execute('INSERT INTO ticket(name,cards,anvils) VALUES(?,?,?)', (name, encode(cards), encode(anvils)))
        except sqlite3.IntegrityError:
            raise Invalid('duplicate_ticket') from None

    def ticket(self, name):
        row = self.conn.execute('SELECT cards, anvils, selected, publication, measurements FROM ticket WHERE name=?', (name,)).fetchone()
        if row is None:
            raise Invalid('unknown_ticket')
        cards, anvils, selected, report, evidence = map(unpack, row)
        return {'ticket': name, 'cards': cards, 'anvils': anvils, 'selected': selected,
                'publication': report, 'measurements': evidence}

    def selection(self, name, selected):
        self.conn.execute('UPDATE ticket SET selected=? WHERE name=?', (encode(selected), name))

    def sign(self, name, selected, report, paths):
        recorded = encode(paths) if paths is not None else None
        self.conn.execute('UPDATE ticket SET selected=?, publication=?, measurements=? WHERE name=?',
                          (encode(selected), encode(report), recorded, name))

    def inventory(self):
        rows = self.conn.execute('SELECT a.name, a.specimen, a.state, b.setup FROM anvil a '
                                 'LEFT JOIN balance b USING(name) ORDER BY a.name')
        return [dict(anvil=name, specimen=specimen, state=state, **({'balance': unpack(setup)} if setup else {}))
                for name, specimen, state, setup in rows]
