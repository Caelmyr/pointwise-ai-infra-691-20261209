from stack_indent.press.card import cards
from stack_indent.protocol import Invalid
from support import Station


class TestPress(Station):
    def test_retried_seal_returns_same_original_ticket(self):
        # TRAP-57
        self.stage()
        release = self.call('seal', ticket='shift')
        self.assertEqual(release['state'], 'sealed')
        self.assertEqual(release['checks'][0]['press'], '16')
        self.assertEqual(self.call('seal', ticket='shift'), release)
        self.assertEqual(self.call('inventory')['anvils'], [{'anvil':'fixture','specimen':'left','state':'sealed'}])

    def test_exact_equality_releases_available_stock(self):
        self.stage(checks=[self.card(press=16, release=0), self.card('closer-limit', press='159/10')])
        result = self.call('seal', ticket='shift')['checks']
        self.assertEqual([entry['status'] for entry in result], ['eligible','held'])
        self.assertEqual([entry['press'] for entry in result], ['16','16'])

    def test_no_stock_with_a_qualifying_window_preserves_open_order(self):
        self.stage(checks=[self.card(press=4)])
        failed = self.call('seal', ticket='shift')
        self.assertEqual(failed, {'ticket':'shift','state':'open','reason':'no_qualified_specimen'})
        self.assertEqual(self.call('inventory')['anvils'][0]['state'], 'ready')
        self.load(press=[[0,3],[8,4]])
        self.assertEqual(self.call('seal',ticket='shift')['checks'][0]['press'], '4')

    def test_order_can_favor_an_actually_equal_cardinality_anvil(self):
        self.stage()
        self.load('right')
        self.register('rest','right')
        self.call('order',ticket='other', anvils=['fixture','rest'], checks=[self.card()])
        preferred = self.call('preview',ticket='other',prefer='rest')['recommendation']
        self.assertEqual(preferred['anvil'], 'rest')
        final = self.call('seal',ticket='other',prefer='rest')
        self.assertEqual(final['adopted']['anvil'], 'rest')
        self.assertEqual(self.call('inventory')['anvils'][0]['state'], 'ready')

    def test_taking_for_another_shift_excludes_anvil_from_later_preview(self):
        self.stage()
        self.assertEqual(self.call('take',anvil='fixture')['state'], 'external')
        with self.assertRaisesRegex(Invalid,'anvil_unavailable'):
            self.call('take',anvil='fixture')
        plan = self.call('preview',ticket='shift')
        self.assertIsNone(plan['recommendation'])
        self.assertEqual(plan['options'], [])

    def test_duplicate_or_malformed_cards_are_rejected(self):
        for value, error in (([], 'invalid_cards'), ([self.card(),self.card()], 'duplicate_check'),
                             ([self.card(press=-1)], 'invalid_limit'), ([self.card(window=[3,1])], 'invalid_window')):
            with self.subTest(value=value), self.assertRaisesRegex(Invalid,error):
                cards(value)

    def test_invalid_measurement_and_duplicate_fixture_leave_original_revision(self):
        self.stage()
        with self.assertRaisesRegex(Invalid,'duplicate_anvil'):
            self.register()
        with self.assertRaisesRegex(Invalid,'invalid_load'):
            self.load(press=[[0,1],[1,-1]])
        retained = self.call('inspect',specimen='left')
        self.assertEqual((retained['revision'],retained['press']), (1,'16'))

    def test_wire_option_order_follows_contract_when_equal(self):
        for label in ('b','a'):
            self.load(label)
            self.register(label,label)
        self.call('order',ticket='run',anvils=['b','a'],checks=[self.card()])
        answer = self.call('preview',ticket='run')
        self.assertEqual([row['anvil'] for row in answer['options']], ['b','a'])
        self.assertEqual(answer['recommendation']['anvil'], 'b')
        self.assertIsNone(self.call('receipt',ticket='run')['publication'])

    def test_missing_confirmation_is_not_issued_by_preview(self):
        self.stage()
        tentative = self.call('preview',ticket='shift')['recommendation']
        self.assertEqual(tentative['qualified'],1)
        self.reopen()
        self.assertIsNone(self.call('receipt',ticket='shift')['publication'])
        self.assertEqual(self.call('inventory')['anvils'][0]['state'],'ready')
        with self.assertRaisesRegex(Invalid,'not_sealed'):
            self.call('audit',ticket='shift',window=[0,8])

    def test_unrecognized_tie_mode_leaves_real_stock_available(self):
        self.stage()
        for mode in (None, False, 'least', []):
            with self.subTest(mode=mode), self.assertRaisesRegex(Invalid,'invalid_tie_mode'):
                self.call('seal',ticket='shift',tie=mode)
        self.assertEqual(self.call('inventory')['anvils'][0]['state'],'ready')
