"""Verify contact certificates, including all incoming edges of a merge."""
from unittest import TestCase
from unittest.mock import patch
from lisp import BUILTINS, Sym, TRUE
from support import merge_core
from test_branch_hotfix import strict_nth
from test_collision import record
from test_relay_demo import X, Y, slide


class MergeGraphTests(TestCase):
    def setUp(self):
        self.enterContext(patch.dict(BUILTINS, {"nth": strict_nth}))
        self.vm = merge_core()
        self.call = self.vm.call
        self.enterContext(patch.dict(self.vm.globals, {"*ci-margin*": 0.}))
        self.parts = self.call("c3d-merge-demo-parts", 0., 0., 0., 0., 0.)
        self.axes = [X, X, X, X, Y]
        self.bounds = [[None, None] for _ in self.parts]

    def get(self, step, key):
        return self.call("c3d-get", Sym(key), step)

    def edit(self, step, **fields):
        for name, value in fields.items():
            step = self.call("c3d-put", Sym(name), value, step)
        return step

    def make(self, distance):
        step = self.call("c3d-r13-solve", self.parts, None, self.axes, X, distance, 0., self.bounds, None)
        self.assertTrue(self.valid(step, distance), step)
        return step

    def valid(self, step, distance):
        return self.call("c3d-r13-valid-graph", step, self.parts, self.axes, X, distance, self.bounds)

    def test_stages_and_non_contact_rows_under_strict_nth(self):
        for x in (0., 1., 4., 4.00001, 9.999, 10., 14., 16.25, 19.9999):
            with self.subTest(x=x):
                s = self.make(x)
                self.assertEqual(self.get(s, "fanin"), 0 if x < 4. else 1 if x < 10. else 2)
                self.assertEqual(self.get(s, "fanout"), 0 if x < 4. else 2)

    def test_reject_lost_duplicate_invented_reversed_and_cyclic_parents(self):
        step = self.make(18.)
        for row in ([1], [2], [0, 1], [1, 1], [2, 1], [1, 2, 3], [1, 4], [1, 5], [-1, 1], [None], None):
            with self.subTest(row=row):
                edited = self.edit(step, sources=[None, [0], [0], row, [3]],
                                   parents=[None, 0, 0, row[0] if row else None, 3],
                                   fanin=max(1, len(row or [])))
                self.assertFalse(self.valid(edited, 18.))
        for changes in (dict(fanin=1), dict(fanout=1), dict(order=[0, 1, 3, 2, 4]),
                        dict(order=[0, 1, 2, 3, 3]), dict(parents=[None, 0, 0, 2, 3]),
                        dict(sources=None), dict(sources=[None, [0], [0], [1, 2]]),
                        dict(ratios=[1., 1., 1., 2., .5], distances=[18., 14., 14., 16., 2.]),
                        dict(entries=[0., 4., 4., 11., 14.], distances=[18., 14., 14., 7., 2.])):
            with self.subTest(changes=changes):
                self.assertFalse(self.valid(self.edit(step, **changes), 18.))

    def test_second_source_is_verified_from_geometry_not_just_first_index(self):
        step = self.make(18.)
        # Shorten C. The claimed C -> D edge is now a unit too early.
        self.parts[2] = slide("C/3", [14., 0., 0.], [23., 10., 10.])
        self.assertFalse(self.valid(step, 18.))
        self.assertEqual(self.get(self.make(18.), "sources")[3], [1])

    def test_replay_mismatched_session_clearance(self):
        step = self.make(18.)
        self.vm.globals["*ci-margin*"] = 1.
        self.assertFalse(self.valid(step, 18.))

    def test_parallel_box_group_uses_graph_without_a_ramp(self):
        self.parts.pop()
        self.axes.pop()
        self.bounds.pop()
        rows = [record(axis=axis) for axis in self.axes]
        with patch.dict(self.vm.globals, {"*r9-chain*": [rows, None]}):
            self.assertTrue(self.call("c3d-r13-parallel-p"))
            s = self.make(18.)
            self.assertEqual(self.get(s, "sources"), [None, [0], [0], [1, 2]])
            self.assertEqual(self.get(s, "distances"), [18., 14., 14., 8.])
            self.vm.globals["*ci-margin*"] = 1.
            self.assertFalse(self.call("c3d-r13-parallel-p"))

    def test_longest_path_trim_keeps_both_clearances_and_never_increases_motion(self):
        # Two routes 0 -> 1 -> 4 and 0 -> 2 -> 3 -> 4.
        step = record(sources=[None, [0], [0], [2], [1, 3]], order=[0, 1, 2, 3, 4],
                      ratios=[1.]*5, distances=[20., 16., 16., 14., 10.], drive=20.)
        order = self.get(step, "order")
        self.assertEqual([self.call("c3d-r13-level", i, order, step) for i in order], [0, 1, 1, 2, 3])
        self.assertIsNone(self.call("c3d-r13-level", 5, order, step))
        cuts = self.get(self.call("c3d-r11-trim", step), "roundoff-backoff")
        for i, links in enumerate(self.get(step, "sources")):
            self.assertGreater(cuts[i], 0.)
            for parent in links or []:
                self.assertGreater(cuts[parent], cuts[i])
