from stack_indent.protocol import Invalid
from support import Station


class TestBalanceSelection(Station):
    def balanced_order(self, ticks, step, checks, anvil='bal', specimen='left'):
        self.load(specimen)
        self.call('anvil', anvil=anvil, specimen=specimen,
                  balance={'ticks': ticks, 'step': step})
        self.call('order', ticket='run', anvils=[anvil], checks=checks)

    def test_common_tick_maximizes_released_checks_nearest_zero(self):
        # press area is 16 at offset 0 over length 8, growing by 8 per unit.
        cards = [self.card('a', press=8, release=10**9),
                 self.card('b', press=24, release=10**9)]
        self.balanced_order([-10, 10], 1, cards)
        recommendation = self.call('preview', ticket='run')['recommendation']
        # a needs offset <= -1; with tick -1 both pass, nearest-to-zero wins.
        self.assertEqual(recommendation['setting'], {'tick': -1, 'offset': '-1'})
        self.assertEqual(recommendation['qualified'], 2)
        sealed = self.call('seal', ticket='run')
        self.assertEqual(sealed['adopted']['setting'], {'tick': -1, 'offset': '-1'})
        self.assertEqual([row['status'] for row in sealed['checks']], ['eligible', 'eligible'])

    def test_boundary_pass_versus_one_tick_short(self):
        # offset o makes press area 16 + 8o; press_max 10 needs o <= -3/4.
        # With step 1/3, tick -3 gives o=-1 (pass), tick -2 gives o=-2/3 (hold).
        self.balanced_order([-10**9, 10**9], '1/3', [self.card('edge', press=10, release=10**9)])
        report = self.call('seal', ticket='run')
        self.assertEqual(report['adopted']['setting']['tick'], -3)
        self.assertEqual(report['checks'][0]['status'], 'eligible')
        self.assertEqual(report['checks'][0]['press'], '8')

    def test_no_reachable_tick_leaves_order_open_and_anvil_ready(self):
        self.balanced_order([0, 10], 1, [self.card('hard', press=4, release=10**9)])
        result = self.call('seal', ticket='run')
        self.assertEqual(result, {'ticket': 'run', 'state': 'open',
                                  'reason': 'no_qualified_specimen'})
        self.assertEqual(self.call('inventory')['anvils'][0]['state'], 'ready')

    def test_recorded_setting_drives_reopened_window_audit(self):
        self.balanced_order([-5, 5], 1, [self.card('a', press=8, release=10**9)])
        sealed = self.call('seal', ticket='run')
        self.assertEqual(sealed['adopted']['setting'], {'tick': -1, 'offset': '-1'})
        self.reopen()
        audit = self.call('audit', ticket='run', window=[2, 6])
        self.assertEqual(audit['status'], 'measured')
        # offset -1 over supported length 4 subtracts 4 from the raw press area.
        self.assertEqual(audit['press'], '4')

    def test_take_after_preview_forces_fresh_selection_at_seal(self):
        self.stage()
        self.call('preview', ticket='shift')
        self.call('take', anvil='fixture')
        # The previewed anvil is gone, so no qualified specimen remains.
        self.assertEqual(self.call('seal', ticket='shift'),
                         {'ticket': 'shift', 'state': 'open',
                          'reason': 'no_qualified_specimen'})
        self.assertEqual(self.call('inventory')['anvils'][0]['state'], 'external')

    def test_revision_after_preview_is_adopted_fresh_at_seal(self):
        self.load()
        self.register()
        self.call('order', ticket='shift', anvils=['fixture'],
                  checks=[self.card(press=200, release=200)])
        self.call('preview', ticket='shift')
        # A revised specimen changes the evidence that seal must actually use.
        self.load(press=[[0, 20], [8, 20]])
        report = self.call('seal', ticket='shift')
        self.assertEqual(report['adopted']['revision'], 2)
        self.assertEqual(report['checks'][0]['press'], '136')


class TestColdEvidence(Station):
    def test_legacy_summary_only_supports_exact_window(self):
        self.stage()
        self.call('seal', ticket='shift')
        self.database.conn.execute('UPDATE ticket SET measurements=NULL')
        self.reopen()
        exact = self.call('audit', ticket='shift', window=[0, 8])
        other = self.call('audit', ticket='shift', window=[1, 7])
        self.assertEqual(exact['status'], 'measured')
        self.assertEqual(exact['press'], '16')
        self.assertEqual(other['status'], 'pending')
        self.assertIsNone(other['press'])
        self.assertIsNone(other['support'])

    def test_retained_evidence_allows_another_window_after_restart(self):
        self.stage()
        sealed = self.call('seal', ticket='shift')
        self.reopen()
        other = self.call('audit', ticket='shift', window=[2, 6])
        self.assertEqual(other['status'], 'measured')
        self.assertEqual(other['revision'], sealed['adopted']['revision'])
        self.assertEqual(other['support'], '4')
        # A later correction never overwrites the original publication.
        self.load(press=[[0, 50], [8, 50]])
        self.assertEqual(self.call('receipt', ticket='shift')['publication'], sealed)
        self.assertEqual(self.call('verify', ticket='shift')['state'], 'consistent')

    def test_seal_persists_measurements_for_cold_support(self):
        self.stage()
        self.call('seal', ticket='shift')
        entry = self.database.ticket('shift')
        self.assertIsNotNone(entry['measurements'])
        self.reopen()
        support = self.call('support', ticket='shift', window=[0, 8])
        self.assertEqual(support['status'], 'available')
        self.assertEqual(support['support'], '8')
