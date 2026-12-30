"""Count LISP evaluations of R19C and R19D on the test doubles. This is not a time.

    python -B headless/measure_quick.py preview
    python -B headless/measure_quick.py commit
"""
from pathlib import Path
import sys
import threading
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT.parent), str(ROOT)]

import cells
import test_profile_fast as fast
from full_drawing import FullDrawing
from lisp import Runtime
from quick import OnQuickCore
from test_profile_loop import FLAT, turn


class Count:
    value, on = 0, False


def counted(plain=Runtime._eval):
    def evaluate(self, form):
        Count.value += Count.on
        return plain(self, form)
    return evaluate


class Preview(fast.SinglePublishTests):
    """16 steady frames of the 360-face plate cam."""
    arrow = True

    def runTest(self):
        self.begin(FLAT, n=360)
        start = self.rebase[3]

        def ticks():
            yield self.rebase
            self.permit = 2 if self.arrow else 0
            if self.arrow:
                yield ["TICK", "tok", 30., start, 2]
            for i in range(24):
                self.permit = 2 if self.arrow else 0
                if i in (4, 20):
                    Count.on = i == 4
                yield ["TICK", "tok", 70.+40*i, start, 2] if self.arrow else turn(70+40*i, .24+.02*(i+1))
            yield ["TICK", "tok", 1030., start, 0] if self.arrow else turn(1030, .72)
            yield ["CLICK", "tok", 1070.]

        self.poll.side_effect = ticks()
        self.call("c3d-ik-events")


class QuickPreview(OnQuickCore, Preview):
    pass


class Commit(FullDrawing):
    """From the confirming click to the closed Undo group."""
    def runTest(self):
        with cells.shared():
            self.open_drawing()
            end = self.g["c3d_jog_end_25"]

            def closed(token):
                Count.on = True
                return end(token)

            self.g["c3d_jog_end_25"] = closed
            result = self.drag((.05,))
            Count.on = False
            self.assertEqual(self.field(result, "status"), "DRAG_COMMITTED")


class QuickCommit(OnQuickCore, Commit):
    pass


def count(case):
    Count.value, Count.on = 0, False
    result = unittest.TestResult()
    with patch.object(Runtime, "_eval", counted()):
        case.run(result)
    for _, trace in result.errors + result.failures:
        raise SystemExit(trace)
    return Count.value


def main():
    if sys.argv[1:] == ["preview"]:
        for name, arrow in (("arrow", True), ("mouse", False)):
            values = []
            for case in (Preview(), QuickPreview()):
                case.arrow = arrow
                values.append(count(case) / 16)
            print(f"{name} frame: R19C {values[0]:,.0f}  R19D {values[1]:,.0f}  ({values[1]/values[0]-1:+.1%})")
    elif sys.argv[1:] == ["commit"]:
        for name, kind in (("R19C", Commit), ("R19D", QuickCommit)):
            points = []
            for cam_rows in (24, 80):
                case = kind()
                case.cam_rows, case.follower_rows = cam_rows, cam_rows // 8
                points.append((cam_rows + cam_rows // 8, count(case)))
            (n0, v0), (n1, v1) = points
            slope = (v1 - v0) / (n1 - n0)
            print(f"{name} commit: {v0 - n0*slope:,.0f} + {slope:,.1f} per SAT row")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    # A wide solid needs deep recursion in the Python reader of nested lists.
    sys.setrecursionlimit(100000)
    threading.stack_size(256*1024*1024)
    worker = threading.Thread(target=main)
    worker.start()
    worker.join()
