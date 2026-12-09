from fractions import Fraction
import json

from stack_indent.curves import Cycle, Window, support_report
from stack_indent.protocol import Invalid
from support import Station


class TestSupport(Station):
    def test_full_joint_coverage_is_one_maximal_section(self):
        self.load(press=[[0,3],[2,6],[4,5],[8,9]], release=[[0,4],[1,3],[3,2],[7,3],[8,0]])
        observed = self.call('support', specimen='left', window=['1/2','15/2'])
        self.assertEqual(observed['sections'], [{'window':['1/2','15/2'],'status':'supported'}])
        self.assertEqual(observed['lengths'], {'supported':'7','press_only':'0','release_only':'0','unsupported':'0'})
        self.assertEqual(observed['support'],'7')
        self.assertEqual(observed['revision'], 1)

    def test_all_disjoint_span_categories_match_support_length(self):
        press = [[0,8],[1,8],[3,None],[4,6],[5,6],[6,6]]
        release = [[1,2],[2,2],[4,2],[5,2],[6,None],[7,2],[8,2]]
        self.load(press=press,release=release)
        record = self.call('support',specimen='left',window=[0,8])
        states = [(item['window'],item['status']) for item in record['sections']]
        self.assertEqual(states,[(['0','1'],'press_only'),(['1','4'],'release_only'),(['4','5'],'supported'),
                                 (['5','6'],'press_only'),(['6','7'],'unsupported'),(['7','8'],'release_only')])
        self.assertEqual(record['lengths'],{'press_only':'2','release_only':'4','supported':'1','unsupported':'1'})
        self.assertEqual(sum(map(Fraction,record['lengths'].values())),8)
        expected = self.call('inspect',specimen='left',window=[0,8])
        self.assertEqual(record['support'],expected['support'])

    def test_unmeasured_boundaries_remain_missing_with_precise_clipping(self):
        cycle = Cycle.parse({'press':[[1,0],[6,1]],'release':[[2,0],[5,1]]})
        clipped = support_report(cycle,Window.parse(['3/2','11/2']))
        self.assertEqual(clipped['sections'], [
            {'window':['3/2','2'],'status':'press_only'},
            {'window':['2','5'],'status':'supported'},
            {'window':['5','11/2'],'status':'press_only'},
        ])
        self.assertEqual(clipped['lengths']['press_only'],'1')
        self.assertEqual(clipped['lengths']['supported'],'3')

    def test_support_command_requires_one_source(self):
        self.stage()
        for invalid in ({}, {'ticket':'shift','specimen':'left'}):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(Invalid,'specify_one_record'):
                self.call('support',window=[0,8],**invalid)
        with self.assertRaisesRegex(Invalid,'not_sealed'):
            self.call('support',ticket='shift',window=[0,8])

    def test_first_generation_support_is_readable_without_invented_sections(self):
        self.stage()
        issued = self.call('seal',ticket='shift')
        self.database.conn.execute('UPDATE ticket SET measurements=NULL')
        self.reopen()
        old = self.call('support',ticket='shift',window=[0,8])
        self.assertEqual(old['sections'], [])
        self.assertEqual(old['status'], 'pending')
        self.assertEqual(old['revision'], issued['adopted']['revision'])
        self.assertEqual(self.call('receipt',ticket='shift')['publication'],issued)

    def test_readback_uses_historical_preserved_supported_intervals(self):
        self.stage()
        original = self.call('seal',ticket='shift')
        measured = {'press':[[0,5],[8,5]],'release':[[0,3],[8,3]]}
        self.database.conn.execute('UPDATE ticket SET measurements=?',(json.dumps(measured),))
        self.load(press=[[0,5],[4,None],[8,5]])
        self.reopen()
        living = self.call('support',specimen='left',window=[0,8])
        cold = self.call('support',ticket='shift',window=[0,8])
        self.assertEqual((living['revision'],living['support']),(2,'0'))
        self.assertEqual((cold['revision'],cold['support']),(1,'8'))
        self.assertEqual(cold['anvil'],original['adopted']['anvil'])

    def test_support_has_exact_truncated_start_and_stop_through_cli(self):
        self.load()
        response = self.cli([{'op':'support','specimen':'left','window':['1/9','49/6']}, {'op':'ping'}])
        results = [json.loads(line) for line in response.stdout.splitlines()]
        before, final = results
        self.assertEqual(final, {'ok':True,'state':'ready'})
        self.assertEqual(before['window'],['1/9','49/6'])
        self.assertEqual(before['support'],'71/9')
        self.assertEqual(before['sections'][-1],{'window':['8','49/6'],'status':'unsupported'})

    def test_entirely_missing_traces_preserve_unmeasured_window(self):
        self.load(press=[[0,None],[8,None]],release=[[0,2],[8,2]])
        info = self.call('support',specimen='left',window=[0,8])
        self.assertEqual(info['sections'],[{'window':['0','8'],'status':'release_only'}])
        self.assertEqual(info['support'],'0')
        self.assertEqual(info['lengths']['release_only'],'8')

    def test_equal_fractional_windows_produce_identical_support_views(self):
        self.load()
        known = self.call('support',specimen='left',window=['3/4','9/2'])
        transformed = self.call('support',specimen='left',window=['0.75','4.5'])
        self.assertEqual(known,transformed)
        self.assertEqual(known['support'],'15/4')
        self.assertEqual(known['sections'][0]['window'],['3/4','9/2'])
