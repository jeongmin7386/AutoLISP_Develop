"""Count LISP evaluations from CMOVE to the first event on R19G and R19H. This is not a time.

    python -B headless/measure_start.py

Each part is given as a fixed number and a number per text row of the cam solid,
for the first and the second CMOVE after reopening. Four processes, about a minute.
"""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
import threading
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT.parent), str(ROOT)]

from lisp import Runtime
from test_profile_start_drawing import PreviousOpening, StartOpening

KINDS = {"R19G": PreviousOpening, "R19H": StartOpening}
PARTS = {"c3d-g6u-source": "source", "c3d-g6u-start": "open", "c3d-g6u-verify": "verify"}
ROWS = 34, 68


def drags(case):
    """Two CMOVEs with a commit; what each part of their starts evaluated."""
    case.follower_rows = 34
    case.open_drawing()
    plain_eval, plain_apply, out = Runtime._eval, Runtime._apply, []
    for angle in (.05, .1):
        count, stack = Counter(), ["before"]

        def evaluate(vm, form):
            count[stack[-1]] += 1
            return plain_eval(vm, form)

        def apply(vm, name, args):
            text = name if isinstance(name, str) else ""
            if text == "c3d-ik-core":
                stack[:] = ["rest"]
            elif text == "c3d-jm-events-run":
                stack[:] = ["after"]
            if text not in PARTS or stack[-1] == "after":
                return plain_apply(vm, name, args)
            stack.append(PARTS[text])
            try:
                return plain_apply(vm, name, args)
            finally:
                stack.pop()

        with patch.object(Runtime, "_eval", evaluate), patch.object(Runtime, "_apply", apply):
            case.run_drag((angle,))
        out.append(count)
    return out


def measure(job):
    """One release and one size, on a thread with room for deep recursion."""
    result, case = unittest.TestResult(), KINDS[job[0]]()
    case.cam_rows, case.play = job[1], drags
    sys.setrecursionlimit(100000)
    threading.stack_size(256*1024*1024)
    worker = threading.Thread(target=case.run, args=(result,))
    worker.start()
    worker.join()
    for _, trace in result.errors + result.failures:
        raise RuntimeError(trace)
    return case.output


def main():
    jobs = [(kind, rows) for kind in KINDS for rows in ROWS]
    with ProcessPoolExecutor(len(jobs)) as pool:
        found = dict(zip(jobs, pool.map(measure, jobs)))
    for kind in KINDS:
        for i, (small, large) in enumerate(zip(*(found[kind, rows] for rows in ROWS))):
            line, total = [], [0, 0]
            for part in ("source", "open", "verify", "rest"):
                slope = (large[part] - small[part]) / (ROWS[1] - ROWS[0])
                fixed = small[part] - ROWS[0]*slope
                total = [total[0] + fixed, total[1] + slope]
                line.append(f"{part} {fixed:,.0f} + {slope:,.0f} x rows")
            print(f"{kind} CMOVE {i+1}: {total[0]:,.0f} + {total[1]:,.0f} x rows = " + ", ".join(line))


if __name__ == "__main__":
    main()
