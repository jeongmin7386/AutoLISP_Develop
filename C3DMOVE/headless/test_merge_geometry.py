"""Exercise the assembled R13 motion graph, including all secondary edges."""
from math import sqrt
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import Sym, TRUE, nth
from support import merge_core
from test_branch_demo import LOWER, UPPER, scene as split
from test_relay_demo import DOWN, LEFT, SECOND, X, Y, scene as relay, slide, wall


AXES = [X, X, X, X, Y]
MERGED = [None, [0], [0], [1, 2], [3]]


def scene(a=0., b=0., c=0., d=0., e=0.):
    return [slide("A/1", [a, 0., 0.], [10.+a, 30., 10.]),
            slide("B/2", [14.+b, 20., 0.], [24.+b, 30., 10.]),
            slide("C/3", [14.+c, 0., 0.], [24.+c, 10., 10.]),
            slide("D/4", [30.+d, 0., 0.], [40.+d, 30., 10.]),
            slide("E/5", [42., 26.+e, 0.], [52., 39.+e, 10.], UPPER, [42., 31.+e, 0.])]


class MergeGeometryTests(TestCase):
    def setUp(self):
        vm = merge_core()
        self.call, self.g = vm.call, vm.globals
        self.wall = wall("F", [42., 42., 0.], [56., 46., 10.])

        def strict_nth(index, row):
            self.assertTrue(row, "AutoCAD consp nil")
            return nth(index, row)

        forbidden = Mock(side_effect=AssertionError("Unexpected host access"))
        self.enterContext(patch.dict(self.g, {
            "nth": strict_nth, "*ci-margin*": 0.,
            **{name: forbidden for name in (
                "getvar", "setvar", "command-s", "entget", "entmod", "ssget",
                "c3d-ci-capture", "c3d-ci-probe", "c3d-jm-permit", "c3d-jm-native",
            )},
        }))

    def get(self, result, name):
        return self.call("c3d-get", Sym(name), result)

    def solve(self, length, parts=None, axes=AXES, direction=X, *,
              gap=0., limits=None, walls=None, live=None):
        parts = scene() if parts is None else parts
        limits = [[None, None] for _ in parts] if limits is None else limits
        return self.call("c3d-r13-solve", parts, walls, axes, direction, length, gap, limits, live)

    def check(self, result, status, expected, sources):
        self.assertEqual(self.get(result, "status"), status, self.get(result, "block-reason"))
        self.assertEqual(self.get(result, "sources"), sources)
        self.assertEqual(self.get(result, "parents"), [s[0] if s else None for s in sources])
        self.assertEqual(self.get(result, "fanin"), max(len(s or []) for s in sources))
        self.assertEqual(self.get(result, "fanout"),
                         max(sum(i in (s or []) for s in sources) for i in range(len(sources))))
        order = self.get(result, "order") or []
        entries, ratios = self.get(result, "entries"), self.get(result, "ratios")
        if order:
            self.assertCountEqual(order, [0] + [i for i, src in enumerate(sources) if src])
            self.assertEqual([entries[i] for i in order], sorted(entries[i] for i in order))
        self.assertAlmostEqual(self.get(result, "drive"), expected[0])
        for i, (actual, want) in enumerate(zip(self.get(result, "distances"), expected, strict=True)):
            self.assertAlmostEqual(actual, want, places=8)
            if i in order:
                self.assertAlmostEqual(actual, ratios[i] * (expected[0] - entries[i]), places=8)
                for parent in sources[i] or []:
                    self.assertLess(order.index(parent), order.index(i))
            else:
                self.assertEqual((entries[i], ratios[i], actual), (None, 0., 0.))
        if status != "STOP":
            self.assertIsNone(self.get(result, "bisection"))

    def stop(self, result, at, pair):
        safe, bracket = self.get(result, "drive"), self.get(result, "bisection")
        self.assertTrue(at-.001001 <= safe < at)
        self.assertEqual(self.get(bracket, "pair"), pair)
        self.assertEqual(self.get(bracket, "safe"), safe)
        self.assertLessEqual(self.get(bracket, "width"), .001)
        self.assertTrue(self.get(bracket, "region"))
        return safe

    def test_split_merge_and_ramp_use_one_clock_and_one_target_displacement(self):
        answer = self.solve(20.)
        self.check(answer, "PUSH", [20., 16., 16., 10., 3.], MERGED)
        self.assertEqual(self.get(answer, "entries"), [0., 4., 4., 10., 14.])
        self.assertEqual(self.get(answer, "ratios"), [1., 1., 1., 1., .5])
        self.assertEqual(self.get(answer, "directions"), AXES)
        contact = self.solve(4.)
        self.check(contact, "CONTACT", [4., 0., 0., 0., 0.], [None, [0], [0], None, None])
        # A source that has just made contact counts only for the reached peak.
        for length, incoming, outgoing in ((4., 0, 0), (10., 1, 2), (11., 2, 2)):
            row = self.solve(length)
            args = self.get(row, "sources"), self.get(row, "distances")
            self.assertEqual(self.call("c3d-r13g-fanin", *args), incoming)
            self.assertEqual(self.call("c3d-r13g-fanout", *args), outgoing)

    def test_withdraw_reengage_and_reverse_from_the_ramp(self):
        a, b, c, d, e = parts = scene(18., 14., 14., 8., 2.)
        self.check(self.solve(5., parts, direction=LEFT), "FREE", [5.] + [0.] * 4, [None] * 5)
        self.check(self.solve(6., scene(13., 14., 14., 8., 2.)), "PUSH",
                   [6., 1., 1., 1., .5], MERGED)
        reverse = self.solve(2., [e, a, b, c, d], [Y, X, X, X, X], DOWN)
        self.check(reverse, "PUSH", [2., 4., 4., 4., 4.], [None, [2, 3], [4], [4], [0]])
        self.assertEqual(self.get(reverse, "directions"), [DOWN, LEFT, LEFT, LEFT, LEFT])
        self.assertEqual(self.get(reverse, "ratios"), [1., 2., 2., 2., 2.])

    def test_unequal_arrival_predictions_do_not_grant_a_late_source(self):
        a, b, _, d, e = scene()
        c = slide("C/3", [14., 0., 0.], [23., 10., 10.])
        # C would reach a stationary D at 11. D already moves from 10.
        result = self.solve(20., [a, c, d, b, e])
        self.check(result, "PUSH", [20., 16., 10., 16., 3.], [None, [0], [3], [0], [2]])
        self.assertEqual(self.get(result, "entries"), [0., 4., 10., 4., 14.])
        # Equal widths do reach D together, even with different starts.
        moved = self.solve(20., scene(c=2.))
        self.check(moved, "PUSH", [20., 16., 14., 10., 3.], MERGED)
        self.assertEqual(self.get(moved, "entries"), [0., 4., 6., 10., 14.])

    def test_same_time_zero_travel_link_discovered_after_its_target(self):
        parts = [slide("A", [0., 0., 0.], [10., 20., 10.]),
                 slide("D", [24., 0., 0.], [34., 20., 10.]),
                 slide("B", [14., 0., 0.], [24., 10., 10.]),
                 slide("C", [14., 10., 0.], [19., 20., 10.]),
                 slide("F", [19., 10., 0.], [24., 20., 10.])]
        result = self.solve(8., parts, [X]*5)
        self.check(result, "PUSH", [8., 4., 4., 4., 4.], [None, [2, 4], [0], [0], [3]])
        self.assertEqual(self.get(result, "entries"), [0., 4., 4., 4., 4.])
        self.assertEqual(self.get(result, "order"), [0, 2, 3, 4, 1])

    def test_wall_before_merge_and_after_the_lift_return_only_reached_claims(self):
        result = self.solve(30., walls=[self.wall])
        x = self.stop(result, 20., [["E/5"], ["F"]])
        self.check(result, "STOP", [x, x-4., x-4., x-10., .5*(x-14.)], MERGED)
        early = wall("A1", [27., 5., 0.], [27.2, 9., 10.])
        result = self.solve(30., walls=[self.wall, early])
        x = self.stop(result, 7., [["C/3"], ["A1"]])
        self.check(result, "STOP", [x, x-4., x-4., 0., 0.], [None, [0], [0], None, None])
        self.assertIsNone(self.get(result, "face-limit"))

    def test_signed_limits_stop_the_entire_graph(self):
        for index, limit, x in ((0, 18., 18.), (1, 14., 18.), (2, 12., 16.),
                                (3, 7., 17.), (4, 1.5, 17.)):
            limits = [[None, None] for _ in AXES]
            limits[index] = [0., limit]
            result = self.solve(30., axes=[LEFT]*4+[DOWN], limits=limits, walls=[self.wall])
            self.check(result, "LIMIT", [x, x-4., x-4., x-10., .5*(x-14.)], MERGED)
            self.assertIsNone(self.get(result, "face-limit"))

    def test_secondary_face_ends_first_whichever_source_is_primary(self):
        a, _, _, _, e = scene()
        # At driver travel 8 both corners reach x+2y=104. C has only
        # two units left on E's inclined face, while B has eight.
        b = slide("B", [14., 20., 0.], [40., 30., 4.])
        c = slide("C", [14., 23., 6.], [46., 27., 10.])
        for pair in ([b, c], [c, b]):
            result = self.solve(15., [a, *pair, e], [X, X, X, Y])
            x = self.get(result, "drive")
            self.assertTrue(9.999 <= x < 10.)
            self.assertTrue(self.get(result, "face-limit"))
            self.check(result, "LIMIT", [x, x-4., x-4., .5*(x-8.)], [None, [0], [0], [1, 2]])

    def test_rate_conflict_blocks_unless_a_wall_stops_the_approach_earlier(self):
        a = slide("A", [0., 0., 0.], [12., 10., 10.])
        b = slide("B", [16., 6., 0.], [30., 19., 4.], UPPER, [16., 13., 0.])
        c = slide("C", [16., 2., 6.], [30., 18., 10.], SECOND, [16., 16., 6.])
        d = slide("D", [16., 20., 0.], [30., 24., 10.])
        parts, axes = [a, b, c, d], [X, Y, Y, Y]
        for rows in (parts, [a, c, b, d]):
            result = self.solve(14., rows, axes)
            self.check(result, "BLOCKED", [0.] * 4, [None] * 4)
            self.assertEqual(self.get(result, "block-reason"), "CONFLICTING_CONTACT")
        earlier = wall("E", [18., 19.5, 1.], [25., 19.8, 3.])
        result = self.solve(14., parts, axes, walls=[earlier])
        x = self.stop(result, 11., [["B"], ["E"]])
        self.check(result, "STOP", [x, .5*(x-10.), x-10., 0.], [None, [0], [0], None])
        self.assertIsNone(self.get(result, "block-reason"))

    def test_opposed_directions_with_equal_rates_cannot_cancel(self):
        parts = [slide("A", [0., 0., 0.], [10., 40., 10.]),
                 slide("B", [14., 0., 0.], [24., 10., 10.]),
                 slide("C", [14., 30., 0.], [24., 40., 10.]),
                 slide("D", [28., 6., 0.], [42., 19., 10.], UPPER, [28., 13., 0.]),
                 slide("E", [28., 21., 0.], [42., 34., 10.], LOWER, [28., 27., 0.]),
                 slide("F", [29., 19.5, 0.], [41., 20.5, 10.])]
        axes = [X]*3+[Y]*3
        ok = self.solve(14.5, parts, axes)
        self.check(ok, "PUSH", [14.5, 10.5, 10.5, .25, .25, 0.], [None, [0], [0], [1], [2], None])
        self.assertEqual(self.get(ok, "directions")[3:5], [Y, DOWN])
        answer = self.solve(16., parts, axes)
        self.check(answer, "BLOCKED", [0.] * 6, [None] * 6)
        self.assertEqual(self.get(answer, "block-reason"), "CONFLICTING_CONTACT")

    def test_clearance_prevents_transmission_and_checks_the_physical_slope(self):
        result = self.solve(21., gap=1.)
        self.assertTrue(2.999 <= self.get(result, "drive") < 3.)
        self.check(result, "STOP", [self.get(result, "drive"), 0., 0., 0., 0.], [None]*5)
        slope = self.solve(14., split(), [X, Y, Y], gap=2.)
        x = self.get(slope, "drive")
        self.assertTrue(10.-2.*sqrt(5.)-.001 <= x < 10.-2.*sqrt(5.))
        self.check(slope, "STOP", [x, 0., 0.], [None]*3)
        self.assertEqual(self.get(self.get(slope, "bisection"), "method"), "SUPPORT_PLANE")

    def test_r11_serial_r12_split_and_non_edge_checks_are_preserved(self):
        self.check(self.solve(20., relay(), [X, Y, X]), "PUSH", [20., 5., 2.], [None, [0], [1]])
        self.check(self.solve(14., split(), [X, Y, Y]), "PUSH", [14., 2., 2.], [None, [0], [0]])
        u = 1./sqrt(10.)
        crossed = self.solve(12., split(), [X, [3.*u, -u, 0.], [3.*u, u, 0.]])
        self.check(crossed, "BLOCKED", [0., 0., 0.], [None]*3)
        self.assertEqual(self.get(crossed, "block-reason"), "CROSS_CONTACT_UNPROVEN")

    def test_fourteen_sources_at_the_sixteen_slider_bound(self):
        parts = [slide("A", [0., 0., 0.], [10., 14., 10.])]
        parts.extend(slide(f"{i+1:X}/1", [14., float(i), 0.], [24., i+1., 10.]) for i in range(14))
        parts.append(slide("F", [30., 0., 0.], [40., 14., 10.]))
        result = self.solve(16., parts, [X]*16)
        self.check(result, "PUSH", [16.]+[12.]*14+[6.], [None]+[[0]]*14+[list(range(1, 15))])
        parts.append(slide("F/2", [55., 0., 0.], [65., 14., 10.]))
        self.assertEqual(self.get(self.solve(16., parts, [X]*17), "status"), "BLOCKED")

    def test_cyclic_contact_order_and_tolerance_drift_are_rejected(self):
        a, b, c, *_ = scene()
        root = [0, 0., 1., X, a, None, None, None, None]
        n1 = [1, 4., 1., X, b, None, 0, None, [0, 2]]
        n2 = [2, 4., 1., X, c, None, 1, None, [1]]
        self.assertIsNone(self.call("c3d-r13g-ordered", [root, n1, n2], 5.))
        edge = [2, 4., 1.+5.e-11, X, c, None, 0, None]
        self.assertIsNone(self.call("c3d-r13g-join", n2, edge, 1.e6))

    def test_bad_inputs_elapsed_budget_and_withdrawal_never_advance(self):
        for args in ({"gap": -1.}, {"limits": [[None, None]]}, {"direction": Y}):
            result = self.solve(18., **args)
            self.check(result, "BLOCKED", [0.]*5, [None]*5)
            self.assertEqual(self.get(result, "block-reason"), "INVALID_GEOMETRY")
        with patch.dict(self.g, {"getvar": Mock(side_effect=[0, 10, 155])}):
            result = self.solve(18., live=TRUE)
            self.check(result, "BLOCKED", [0.]*5, [None]*5)
            self.assertEqual(self.get(result, "block-reason"), "TIME_BUDGET")
        with patch.dict(self.g, {"getvar": lambda _: 0, "c3d-jm-permit": lambda: None}):
            result = self.solve(22., walls=[self.wall], live=TRUE)
            self.check(result, "INPUT_CHANGED", [0.]*5, [None]*5)
