import json

from stack_indent.protocol import Invalid
from support import Station


class TestArchive(Station):
    def test_receipt_keeps_original_measurement_revision_after_correction(self):
        self.stage()
        first = self.call('seal',ticket='shift')
        self.load(press=[[0,20],[8,20]])
        self.reopen()
        cold = self.call('receipt',ticket='shift')
        stock = self.call('inspect',specimen='left')
        self.assertEqual(cold['publication'],first)
        self.assertEqual(cold['publication']['adopted']['revision'],1)
        self.assertEqual(stock['revision'],2)
        self.assertEqual(stock['press'],'136')

    def test_original_full_window_reads_through_audit(self):
        self.stage()
        original = self.call('seal',ticket='shift')
        self.reopen()
        current = self.call('audit',ticket='shift',window=[0,8])
        for field,val in original['summary'].items():
            self.assertEqual(current[field],val)
        self.assertEqual(current['window'],['0','8'])
        self.assertEqual(current['status'],'measured')

    def test_duplicate_bulk_windows_are_rejected_in_exact_units(self):
        self.stage()
        original = self.call('seal',ticket='shift')
        with self.assertRaisesRegex(Invalid,'duplicate_window'):
            self.call('audit_many',ticket='shift',windows=[['1/2',4],['0.5',4]])
        self.assertEqual(self.call('receipt',ticket='shift')['publication'],original)
        with self.assertRaisesRegex(Invalid,'invalid_windows'):
            self.call('audit_many',ticket='shift',windows=[])

    def test_bulk_reads_match_individual_reads_in_input_order(self):
        self.stage()
        self.call('seal',ticket='shift')
        windows = [['1/3',3],[1,8],[0,1]]
        expected = [self.call('audit',ticket='shift',window=w) for w in windows]
        actual = self.call('audit_many',ticket='shift',windows=windows)
        self.assertEqual(actual['results'],expected)
        self.assertEqual([row['window'][0] for row in actual['results']],['1/3','1','0'])

    def test_verify_reconciles_physical_anvil_and_signed_fields(self):
        self.stage()
        self.call('seal',ticket='shift')
        first = self.call('verify',ticket='shift')
        self.assertEqual(first['state'],'consistent')
        self.database.conn.execute("UPDATE anvil SET state='external'")
        self.reopen()
        read = self.call('verify',ticket='shift')
        self.assertEqual(read['state'],'inconsistent')
        self.assertEqual(read['issues'],['different_physical_receipt'])

    def test_verification_distinguishes_id_mismatch_and_changed_window(self):
        self.stage()
        self.call('seal',ticket='shift')
        record = self.database.ticket('shift')['publication']
        record['ticket'] = 'other'
        record['checks'][0]['window'] = ['0','6']
        self.database.conn.execute('UPDATE ticket SET publication=?',(json.dumps(record),))
        verification = self.call('verify',ticket='shift')
        self.assertIn('wrong_ticket',verification['issues'])
        self.assertIn('changed_card',verification['issues'])

    def test_rollback_preserves_live_availability_and_revision(self):
        self.stage()
        with self.assertRaisesRegex(RuntimeError,'interrupted'):
            with self.database.transaction():
                self.database.move_anvil('fixture','external')
                self.database.store_specimen('left',{'press':[],'release':[]})
                raise RuntimeError('interrupted shift')
        self.assertEqual(self.call('inventory')['anvils'][0]['state'],'ready')
        self.assertEqual(self.call('inspect',specimen='left')['revision'],1)

    def test_unsealed_ticket_is_not_auditable(self):
        self.stage()
        result = self.call('verify',ticket='shift')
        self.assertEqual(result,{'ticket':'shift','state':'open','issues':[]})
        with self.assertRaisesRegex(Invalid,'not_sealed'):
            self.call('audit_many',ticket='shift',windows=[[0,1]])

    def test_second_connection_sees_committed_anvil_state(self):
        self.stage()
        independent = self.cli([{'op':'take','anvil':'fixture'}])
        self.assertEqual(json.loads(independent.stdout)['state'],'external')
        self.assertEqual(self.call('inventory')['anvils'][0]['state'],'external')
