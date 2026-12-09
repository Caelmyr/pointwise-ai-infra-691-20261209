from fractions import Fraction
import random
import unittest

from stack_indent.curves import Cycle, Window
from stack_indent.curves.trace import Trace, at, depth
from stack_indent.press.card import Card
from stack_indent.protocol import Invalid


class TestCurves(unittest.TestCase):
    def test_inserting_linear_steps_preserves_exact_window_values(self):
        # TRAP-60
        before = {'press': [[0, 2], [10, 22]], 'release': [[0, 1], [10, 11]]}
        after = {'press': [[0, 2], [3, 8], [6, 14], [10, 22]], 'release': [[0, 1], [4, 5], [10, 11]]}
        windows = [[0, 10], ['4/5', '37/4'], ['1/2', 7]]
        for spec in windows:
            with self.subTest(spec=spec):
                window = Window.parse(spec)
                original = Cycle.parse(before).calculate(window)
                amended = Cycle.parse(after).calculate(window)
                self.assertEqual(original, amended)
                self.assertEqual(original.measured, window.span)

    def test_exact_depths_and_limits_round_trip(self):
        # TRAP-31
        first = Card.parse({'check': 'fine', 'window': ['0.000000000001', '999999.999999999999'],
                            'press_max': '999999999999999999.999999999999', 'release_max': '0.25'})
        self.assertEqual(Card.parse(first.as_json()), first)
        self.assertEqual(first.window.lo, Fraction(1, 10**12))
        self.assertEqual(first.window.hi, Fraction(10**18-1, 10**12))
        self.assertEqual(first.release_max, Fraction(1, 4))

    def test_segments_can_end_at_support_boundary_without_extension(self):
        trace = Trace.parse([[2, 4], [8, 5], [10, None], [12, 8], [14, 1]])
        self.assertIsNone(trace.segment(Fraction(3, 2)))
        self.assertEqual(at(trace.segment(2), Fraction(5)), Fraction(9, 2))
        self.assertIsNone(trace.segment(8))
        self.assertIsNone(trace.segment(10))
        self.assertEqual(at(trace.segment(12), Fraction(14)), 1)
        self.assertIsNone(trace.segment(14))

    def test_gap_never_combines_one_supported_side_with_other(self):
        cycle = Cycle.parse({'press': [[0, 10], [2, 10], [3, None], [4, 10], [7, 10]],
                             'release': [[1, 2], [5, 2], [6, None], [7, 2], [8, 2]]})
        result = cycle.calculate(Window.parse([0, 8])).as_json()
        self.assertEqual(result, {'press': '16', 'release': '0', 'signed': '16', 'support': '2', 'complete': False})

    def test_later_window_can_be_independently_supported(self):
        cycle = Cycle.parse({'press': [[0, 6], [4, None], [7, 6], [9, 6]], 'release': [[0, 3], [8, 3]]})
        result = cycle.calculate(Window.parse([7, '15/2'])).as_json()
        self.assertEqual(result['press'], '3/2')
        self.assertEqual(result['support'], '1/2')
        self.assertTrue(result['complete'])
        partial = cycle.calculate(Window.parse([7, '17/2'])).as_json()
        self.assertEqual(partial['press'], '3')
        self.assertFalse(partial['complete'])

    def test_constant_positive_path_matches_independent_trapezoids(self):
        chooser = random.Random(303)
        for take in range(2, 35):
            x = sorted(chooser.sample(range(1, 90), take))
            y = [chooser.randint(15, 30) for _ in x]
            expected = sum(Fraction((b-a)*(p+q-10),2) for a,b,p,q in zip(x,x[1:],y,y[1:]))
            rise = [list(pair) for pair in zip(x,y)]
            model = Cycle.parse({'press': rise, 'release': [[0,5],[90,5]]})
            value = model.calculate(Window.parse([x[0], x[-1]]))
            self.assertEqual(value.positive, expected)
            self.assertEqual(value.negative, 0)

    def test_path_validation_rejects_nonmonotonic_ticks_and_invalid_loads(self):
        for rows, error in (([], 'invalid_trace'), ([[1,2],[1,3]], 'unordered_trace'),
                            ([[2,3],[1,3]], 'unordered_trace'), ([[0,True],[1,3]], 'invalid_load'),
                            ([[0,1],[True,3]], 'invalid_depth'), ([[0,1],[1]], 'invalid_reading')):
            with self.subTest(rows=rows), self.assertRaisesRegex(Invalid, error):
                Trace.parse(rows)

    def test_depth_and_window_reject_noncontract_numbers(self):
        for value in (-1, 1.2, '1/0', '1e3', True, '1000001'):
            with self.subTest(value=value), self.assertRaisesRegex(Invalid, 'invalid_depth'):
                depth(value)
        for value in (None, [1,1], [4,2]):
            with self.subTest(value=value), self.assertRaisesRegex(Invalid, 'invalid_window'):
                Window.parse(value)

    def test_exchange_cycle_preserves_null_and_separate_coordinates(self):
        source = {'press': [[1,1],[3,None],[4,4]], 'release': [[0,2],[2,3],[6,2]]}
        incoming = Cycle.parse(source)
        self.assertEqual(incoming.as_json(), source)
        self.assertEqual(incoming.full_window(), Window.parse([0,6]))
        self.assertEqual(incoming, Cycle.parse(incoming.as_json()))
