import json

from stack_indent.protocol import Invalid
from support import Station


class TestCompare(Station):
    def release(self, key, height, checks):
        self.load(key,press=[[0,height],[8,height]])
        self.register(key,key)
        self.call('order',ticket=key,anvils=[key],checks=checks)
        return self.call('seal',ticket=key)

    def test_exact_delta_across_same_check_preserves_original_records(self):
        old = self.release('old',6,[self.card(press=100)])
        new = self.release('new',4,[self.card(press=100)])
        compared = self.call('compare',left='old',right='new')
        self.assertEqual(compared['counts'],{'changed':1})
        row, = compared['rows']
        self.assertEqual(row['before']['press'],'24')
        self.assertEqual(row['after']['press'],'8')
        self.assertEqual(self.call('receipt',ticket='old')['publication'],old)
        self.assertEqual(self.call('receipt',ticket='new')['publication'],new)

    def test_compare_distinguishes_same_name_different_window(self):
        self.release('old',5,[self.card(window=[0,4])])
        self.release('new',5,[self.card(window=[4,8])])
        data = self.call('compare',left='old',right='new')
        self.assertEqual(data['rows'][0]['result'],'different_scope')
        self.assertEqual(data['counts'],{'different_scope':1})

    def test_compare_keeps_old_order_and_adds_new_checks_at_end(self):
        self.release('old',5,[self.card('oldest'),self.card('in-common')])
        self.release('new',5,[self.card('in-common'),self.card('last')])
        response = self.call('compare',left='old',right='new')
        self.assertEqual([item['check'] for item in response['rows']],['oldest','in-common','last'])
        self.assertEqual([item['result'] for item in response['rows']],['removed','same','added'])
        self.assertIsNone(response['rows'][0]['after'])
        self.assertIsNone(response['rows'][-1]['before'])

    def test_unsealed_second_report_returns_a_query_error(self):
        self.release('old',5,[self.card()])
        self.stage(ticket='new',sample='live',inv='ready')
        with self.assertRaisesRegex(Invalid,'not_sealed'):
            self.call('compare',left='old',right='new')
        self.assertTrue(self.call('receipt',ticket='new')['publication'] is None)

    def test_fresh_process_returns_same_comparison(self):
        self.release('old',5,[self.card()])
        self.release('new',6,[self.card()])
        first = self.call('compare',left='old',right='new')
        actual = json.loads(self.cli([{'op':'compare','left':'old','right':'new'}]).stdout)
        self.assertEqual(actual,{'ok': True, **first})
        self.assertEqual(actual['rows'][0]['result'],'changed')
