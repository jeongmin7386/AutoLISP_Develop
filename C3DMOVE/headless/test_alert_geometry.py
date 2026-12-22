"""Exercise WCS display bounds without host graphics or solid operations."""
from copy import deepcopy
from unittest import TestCase

from lisp import Sym, TRUE, cons
from support import orbit_core


def record(**fields):
    return [cons(Sym(k), v) for k, v in fields.items()]


def row(path, box, sweep=None):
    return [record(path=path, box=box), TRUE if sweep else None, sweep or box]


class AlertGeometryTests(TestCase):
    def setUp(self):
        self.call = orbit_core().call
        self.a, self.b = ["A", "B", "1"], ["W"]
        self.rows = [row(self.a, [[0, 0, 0], [3, 4, 5]], [[-8, 0, 0], [3, 4, 5]]),
                     row(self.b, [[2, 1, 2], [4, 7, 3]])]

    def report(self, status="BOUND_HOLD", margin=0.):
        return record(status=status, clearance=margin, pair=[self.b, self.a])

    def check(self, report, rows, kind, box):
        before = deepcopy((report, rows))
        marker = self.call("c3d-alert-region", report, rows)
        self.assertEqual(self.call("c3d-get", Sym("kind"), marker), kind)
        self.assertEqual(self.call("c3d-get", Sym("box"), marker), box)
        self.assertEqual((report, rows), before)

    def test_full_path_and_endpoint_overlap_not_swept_volume(self):
        other = row(["A", "C", "1"], [[-2, 0, 0], [1, 1, 1]])
        self.rows[1] = row(self.b, [[-4, 1, 2], [1, 7, 3]])
        self.check(self.report("INTERFERENCE"), [other, *self.rows], "OVERLAP", [[0, 1, 2], [1, 4, 3]])
        self.check(self.report(), self.rows, "GAP", [[0, 1, 2], [1, 4, 3]])

    def test_diagonal_margin_and_zero_width_contacts(self):
        self.rows[1] = row(self.b, [[6, -6, 1], [8, -4, 4]])
        self.check(self.report(margin=5.), self.rows, "GAP", [[3, -4, 1], [6, 0, 4]])
        self.assertIsNone(self.call("c3d-alert-region", self.report(margin=4.9), self.rows))
        self.rows[1] = row(self.b, [[3, 4, 5], [8, 6, 9]])
        self.check(self.report(), self.rows, "GAP", [[3, 4, 5], [3, 4, 5]])

    def test_real_rows_and_assessment_cross_wall_in_both_directions(self):
        origin = self.call("c3d-g6-world-pose")
        target = self.call("c3d-put", Sym("position"), [32., 0., 0.], origin)
        bodies = [record(owner="A", path=["A/2/3"], part="slider", base=origin, chain=None,
                         box=[[0., 0., 0.], [10., 10., 10.]]),
                  record(owner="W", path=["W"], box=[[20., 1., 2.], [20.1, 9., 8.]])]
        for start, end, face in ((origin, target, 20.), (target, origin, 20.1)):
            rows = self.call("c3d-ci-rows", bodies, [cons("slider", start)], [cons("slider", end)], TRUE)
            report = self.call("c3d-ci-assess", "On", 2., rows, "PREVIEW")
            self.check(report, rows[::-1], "SWEEP", [[face, 1., 2.], [face, 9., 8.]])

    def test_two_moving_rows_and_ambiguous_sweep_keep_shared_extent(self):
        self.rows[1] = row(self.b, [[-5, 1, 1], [-4, 6, 3]], [[-5, 1, 1], [10, 6, 3]])
        self.check(self.report(), self.rows, "SWEEP", [[-5, 1, 1], [3, 4, 3]])
        self.rows[0][2] = [[-8, -2, -2], [4, 6, 7]]
        self.rows[1] = row(self.b, [[-5, 1, 1], [-4, 8, 3]])
        self.check(self.report(), self.rows, "SWEEP", [[-5, 1, 1], [-4, 6, 3]])

    def test_missing_ambiguous_or_invalid_data_does_not_mark(self):
        valid = self.report()
        for report in (None, self.report("PASS"), self.report("SOLID_UNRESOLVED"),
                       self.report(margin=-1), valid + [cons(Sym("pair"), [self.a, self.b])],
                       record(status="INTERFERENCE", pair=[self.a, self.a]),
                       record(status="INTERFERENCE", pair=[self.b])):
            self.assertIsNone(self.call("c3d-alert-region", report, self.rows))
        for rows in (None, self.rows[:1], [*self.rows, self.rows[0]], [None, *self.rows],
                     [row(self.a, [[0], [1]]), self.rows[1]],
                     [row(self.a, [[8, 8, 8], [9, 9, 9]], self.rows[0][2]), self.rows[1]]):
            self.assertIsNone(self.call("c3d-alert-region", valid, rows))
