import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from stack_indent.ledger import Database
from stack_indent.press import Press


class Station(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'shift.sqlite'
        self.database = Database(self.path)
        self.terminal = Press(self.database)
        self.addCleanup(self.close)

    def close(self):
        self.database.close()

    def reopen(self):
        self.close()
        self.database = Database(self.path)
        self.terminal = Press(self.database)

    def call(self, op, **params):
        return self.terminal.run({'op': op, **params})

    def load(self, sample='left', press=None, release=None):
        return self.call('measure', specimen=sample,
                         press=[[0, 5], [8, 5]] if press is None else press,
                         release=[[0, 3], [8, 3]] if release is None else release)

    def register(self, label='fixture', sample='left'):
        return self.call('anvil', anvil=label, specimen=sample)

    @staticmethod
    def card(key='load-grade', window=None, press=100, release=100):
        return {'check': key, 'window': [0, 8] if window is None else window,
                'press_max': press, 'release_max': release}

    def stage(self, inv='fixture', sample='left', ticket='shift', checks=None):
        self.load(sample)
        self.register(inv, sample)
        return self.call('order', ticket=ticket, anvils=[inv], checks=checks or [self.card()])

    def cli(self, data):
        incoming = data if isinstance(data, bytes) else b''.join(json.dumps(item).encode() + b'\n' for item in data)
        return subprocess.run([sys.executable, '-B', '-m', 'stack_indent', '--archive', str(self.path)],
                              input=incoming, capture_output=True, timeout=20, check=True)
