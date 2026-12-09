from stack_indent.protocol import Invalid
from support import Station


class TestBalance(Station):
    def test_single_allowed_tick_is_material_to_the_report(self):
        self.load()
        setup = {'ticks':[-2,-2], 'step':'1/2'}
        self.call('anvil',anvil='balanced',specimen='left',balance=setup)
        self.call('order',ticket='shift',anvils=['balanced'],checks=[self.card(press=8)])
        report=self.call('seal',ticket='shift')
        self.assertEqual(report['adopted']['setting'],{'tick':-2,'offset':'-1'})
        self.assertEqual(report['checks'][0]['press'],'8')
        self.assertEqual(self.call('inventory')['anvils'][0]['balance'],setup)
        self.assertEqual(self.call('verify',ticket='shift')['state'],'consistent')

    def test_invalid_setup_leaves_the_anvil_registry_intact(self):
        self.load()
        invalid=(({'ticks':[1,0],'step':1},'invalid_balance_ticks'),
                 ({'ticks':[0,1],'step':0},'invalid_balance_step'),
                 ({'ticks':[0,10**9+1],'step':'1/3'},'invalid_balance_ticks'))
        for setup, code in invalid:
            with self.subTest(setup=setup), self.assertRaisesRegex(Invalid,code):
                self.call('anvil',anvil='one',specimen='left',balance=setup)
        self.assertEqual(self.call('inventory')['anvils'],[])

    def test_setting_does_not_rewrite_nominal_unissued_reads(self):
        self.load()
        self.call('anvil',anvil='shifted',specimen='left',balance={'ticks':[1,1],'step':1})
        raw=self.call('inspect',specimen='left')
        self.assertEqual(raw['press'],'16')
        self.call('take',anvil='shifted')
        self.assertEqual(self.call('inventory')['anvils'][0]['balance']['ticks'],[1,1])

    def test_signed_setting_stays_present_when_base_loaded_again(self):
        self.load()
        self.call('anvil',anvil='shifted',specimen='left',balance={'ticks':[-2,-2],'step':'1/2'})
        self.call('order',ticket='shift',anvils=['shifted'],checks=[self.card(press=8)])
        old=self.call('seal',ticket='shift')
        self.load(press=[[0,9],[8,9]])
        self.assertEqual(self.call('receipt',ticket='shift')['publication'],old)
        self.assertEqual(self.call('audit',ticket='shift',window=[0,8])['press'],'8')
