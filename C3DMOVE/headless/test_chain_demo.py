"""Exercise the assembled R9 solver on synthetic sliding boxes without AutoCAD."""
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import Sym, TRUE, cons
from support import chain_core


def slide(tag, x, y=0., z=0., width=10.):
    box = [[x, y, z], [x + width, y + 10., z + 10.]]
    padded = [[v + p for v in corner] for corner, p in zip(box, (-1e-8, 1e-8))]
    return [box, padded, [tag]]


def wall(x, tag="D", width=10.):
    return [cons(Sym("box"), [[x, 0., 0.], [x + width, 10., 10.]]),
            cons(Sym("path"), [tag])]


class ChainDemoTests(TestCase):
    def setUp(self):
        self.vm = chain_core()
        self.g, self.call = self.vm.globals, self.vm.call
        self.row = [slide("A/1", 0.), slide("B/2", 20.), slide("C/3", 40.)]
        self.output = []

        def catch(name, args):
            try:
                return self.call(name, *(args or []))
            except ValueError as error:
                return error

        def abort():
            raise ValueError(self.vm._get(Sym("*dc-error*")))

        forbidden = Mock(side_effect=AssertionError("Unexpected host, modeler or motion access"))
        self.enterContext(patch.dict(self.g, {
            "princ": lambda s="": self.output.append(s),
            "vl-catch-all-apply": catch, "vl-catch-all-error-message": str, "exit": abort,
            "vl-catch-all-error-p": lambda e: TRUE if isinstance(e, Exception) else None,
            "*dc-error*": "existing", "*ci-hold*": "existing", "*ci-check*": "existing",
            "*c3d-ci-setting*": ["doc", "Off", 0.], "*r9-chain*": "existing",
            **{name: forbidden for name in (
                "getvar", "setvar", "entget", "entmod", "ssget", "tblobjname", "command-s",
                "c3d-ci-capture", "c3d-ci-probe", "c3d-ci22-preview-probe", "c3d-jm-native",
                "c3d-jm-permit", "c3d-g6-motion-transact", "c3d_ci22_box_6",
            )},
        }))

    def get(self, record, key):
        return self.call("c3d-get", Sym(key), record)

    def solve(self, length, *, slides=None, walls=None, gap=0., limits=None, vector=None, live=None):
        slides = self.row if slides is None else slides
        limits = [None] * len(slides) if limits is None else limits
        return self.call("c3d-r9-solve", slides, walls, vector or [1., 0., 0.],
                         length, gap, limits, live)

    def motion(self, record, status, distances, entries=None):
        self.assertEqual(self.get(record, "status"), status)
        self.assertAlmostEqual(self.get(record, "drive"), distances[0])
        actual = self.get(record, "distances")
        self.assertEqual(len(actual), len(distances))
        for left, right in zip(actual, distances):
            self.assertAlmostEqual(left, right)
        if entries is not None:
            self.assertEqual(self.get(record, "entries"), entries)
        if status != "STOP":
            self.assertIsNone(self.get(record, "bisection"))

    def test_virtual_command_and_failed_solver_leave_no_state(self):
        before = self.g.copy()
        self.call("c:c3dchaintest")
        self.assertEqual(self.g, before)
        self.assertIn("[C3DCHAINTEST] 가상 슬라이더 연쇄 밀기 검사 16/16 통과", "".join(self.output))
        for reply, expected in ((lambda *_: None, "0/16 통과"),
                                (lambda *_: self.call("c3d-d6c-fail", "TEST_ERROR"), "검사 중단 / TEST_ERROR")):
            self.output.clear()
            with patch.dict(self.g, {"c3d-r9-solve": reply}):
                self.call("c:c3dchaintest")
            self.assertIn(expected, "".join(self.output))
            self.assertEqual(self.g, before)

    def test_order_and_frame_reachability(self):
        a, b, c = self.row
        self.motion(self.solve(6.), "FREE", [6., 0., 0.], [0., None, None])
        self.motion(self.solve(10.), "CONTACT", [10., 0., 0.], [0., 10., None])
        self.motion(self.solve(15., slides=[a, c, b]), "PUSH", [15., 0., 5.], [0., None, 10.])
        self.motion(self.solve(35., slides=[a, c, b]), "PUSH", [35., 15., 25.], [0., 20., 10.])
        self.motion(self.solve(15., slides=[b, a, c]), "PUSH", [15., 0., 5.], [0., None, 10.])
        self.motion(self.solve(15., slides=[b, a, c], vector=[-1., 0., 0.]),
                    "PUSH", [15., 5., 0.], [0., 10., None])

    def test_two_slides_match_the_r8_contact_and_wall_results(self):
        a, b = self.row[:2]
        for length, gap, limit in ((6., 0., None), (10., 0., None), (15., 0., None),
                                   (35., 0., None), (15., 2., None), (15., 0., 3.)):
            with self.subTest(length=length, gap=gap, limit=limit):
                walls = [wall(40.)]
                old = self.call("c3d-r8-solve", a, b, walls, [1., 0., 0.], length, gap, limit, None)
                new = self.solve(length, slides=[a, b], walls=walls, gap=gap, limits=[None, limit])
                self.motion(new, self.get(old, "status"),
                            [self.get(old, "drive"), self.get(old, "follow")],
                            [0., self.get(old, "entry")])
                self.assertEqual(self.get(new, "bisection"), self.get(old, "bisection"))

    def test_sixteen_scrambled_sliders_and_simultaneous_contact(self):
        order = [0, 15, 3, 12, 8, 6, 10, 9, 1, 2, 13, 11, 4, 7, 14, 5]
        slides = [slide(f"{i+1:X}/A", 20. * i) for i in order]
        self.motion(self.solve(155., slides=slides), "PUSH",
                    [155. - 10. * i for i in order], [10. * i for i in order])
        touching = [slide(f"{i+1:X}/A", 10. * i) for i in order]
        self.motion(self.solve(2., slides=touching), "PUSH", [2.] * 16, [0.] * 16)
        self.motion(self.solve(2., slides=touching, vector=[-1., 0., 0.]),
                    "FREE", [2.] + [0.] * 15, [0.] + [None] * 15)

    def test_two_branches_rejoin_via_shortest_path(self):
        # Both front slides engage after 10. The wider one closes the last
        # gap in 11, beating the other path (25) and direct contact (35).
        a, d = self.row[0], slide("D", 45.)
        b, c = slide("B", 20., -5.), slide("C", 20., 5., width=14.)
        for first, second in ((b, c), (c, b)):
            group = [a, d, first, second]
            self.motion(self.solve(40., slides=group), "PUSH",
                        [40., 19., 30., 30.], [0., 21., 10., 10.])
            self.motion(self.solve(40., slides=group, limits=[30., 2., 15., None]),
                        "LIMIT", [23., 2., 13., 13.])

    def test_driver_middle_and_tail_limits_including_zero(self):
        for limits, expected in (([9., None, 0.], [9., 0., 0.]),
                                 ([None, 0., None], [10., 0., 0.]),
                                 ([None, None, 3.], [23., 13., 3.]),
                                 ([0., None, None], [0., 0., 0.])):
            with self.subTest(limits=limits):
                self.motion(self.solve(55., walls=[wall(60.)], limits=limits), "LIMIT", expected)
        fractional = self.solve(55., limits=[None, None, .1])
        self.motion(fractional, "LIMIT", [20.1, 10.1, .1])
        self.assertLessEqual(self.get(fractional, "distances")[2], .1)

    def test_axis_and_oblique_face_approach_without_side_drag(self):
        for vector in ([0., 1., 0.], [0., -1., 0.], [0., 0., 1.], [0., 0., -1.]):
            line = [slide(str(i), *(20. * i * v for v in vector)) for i in range(3)]
            self.motion(self.solve(25., slides=line, vector=vector), "PUSH", [25., 15., 5.])
        diagonal = [self.row[0], slide("B", 20., 7.5), slide("C", 40., 15.)]
        self.motion(self.solve(30., slides=diagonal, vector=[.8, .6, 0.]),
                    "PUSH", [30., 17.5, 5.], [0., 12.5, 25.])
        side = [self.row[0], slide("B", 20., 10.), self.row[2]]
        self.motion(self.solve(35., slides=side), "PUSH", [35., 0., 5.], [0., None, 30.])

    def test_delayed_wall_bisection_and_wcs_warning(self):
        for walls, stop, pair, plane in (([wall(60.)], 30., [["C/3"], ["D"]], 60.),
                                         ([wall(60.), wall(34., "E", .001)], 14., [["B/2"], ["E"]], 34.),
                                         ([wall(14., "F", .001), wall(60.)], 4., [["A/1"], ["F"]], 14.)):
            with self.subTest(pair=pair):
                report = self.solve(55., walls=walls)
                bracket = self.get(report, "bisection")
                safe = self.get(bracket, "safe")
                self.motion(report, "STOP", [safe, max(0., safe - 10.), max(0., safe - 20.)])
                self.assertEqual(self.get(bracket, "pair"), pair)
                self.assertLess(safe, stop)
                self.assertGreaterEqual(safe, stop - .001)
                self.assertGreaterEqual(self.get(bracket, "blocked"), stop - 1e-7)
                self.assertLessEqual(self.get(bracket, "width"), .001)
                bounds = self.get(self.get(bracket, "region"), "box")
                self.assertAlmostEqual(bounds[0][0], plane, places=6)
                self.assertLess(bounds[1][0], plane + .0011)

    def test_clearance_turns_followers_into_fixed_obstacles(self):
        report = self.solve(55., gap=2., walls=[wall(60.)])
        safe = self.get(report, "drive")
        self.motion(report, "STOP", [safe, 0., 0.], [0., None, None])
        self.assertTrue(7.999 <= safe < 8.)
        self.assertEqual(self.get(self.get(report, "bisection"), "pair"), [["A/1"], ["B/2"]])
        at_limit = self.solve(55., gap=10.)
        self.motion(at_limit, "STOP", [0., 0., 0.])
        self.assertEqual(self.get(self.get(at_limit, "bisection"), "status"), "AT_LIMIT")

    def test_invalid_scene_and_limits_hold_without_travel(self):
        for args in ({"slides": [self.row[0], slide("B", 9.), self.row[2]]},
                     {"slides": [self.row[0], slide("B", 20.), slide("B", 40.)]},
                     {"limits": [None]}, {"limits": [None, -1., None]},
                     {"gap": -1.}, {"vector": [1., 1., 0.]}, {"walls": [wall(60., "A/1")]}):
            with self.subTest(args=args):
                self.motion(self.solve(25., **args), "BLOCKED", [0., 0., 0.])
        too_many = [slide(str(i), i * 20.) for i in range(17)]
        self.assertEqual(self.get(self.solve(55., slides=too_many), "status"), "BLOCKED")

    def test_live_input_and_budget_fail_closed(self):
        with patch.dict(self.g, {"getvar": Mock(side_effect=[0, 155])}):
            self.motion(self.solve(25., live=TRUE), "BLOCKED", [0., 0., 0.])
        with patch.dict(self.g, {"getvar": lambda _: 0, "c3d-jm-permit": lambda: None}):
            self.motion(self.solve(55., walls=[wall(60.)], live=TRUE),
                        "INPUT_CHANGED", [0., 0., 0.])
        self.motion(self.solve(1e7, walls=[wall(60.)]), "BLOCKED", [0., 0., 0.])
