"""C3DTIMING on a complete prepared drawing: it measures and changes nothing."""
from pathlib import Path
import re
from unittest import TestCase, TestResult
from unittest.mock import patch

import cells
from lisp import Runtime, Sym, TRUE, cons
from test_profile_quick import exact
from test_profile_steady_drawing import SteadyDrawing

ADDON = Path(__file__).resolve().parents[1] / "samples/C3D_Timing_L27.lsp"
SOURCE = ADDON.read_text(encoding="utf-8-sig")
KEYS = re.findall(r"^\s+'?\(+([A-Z][A-Z0-9-]*) c3d-tm-", SOURCE, re.M)
WRITERS = ("entmod", "entupd", "entmake", "entdel", "command-s", "vl-cmdf", "setvar", "dictadd", "dictremove", "open",
           "vla-setxrecorddata", "c3d_jog_start_25", "c3d_jog_end_25", "c3d_pv_begin_25", "c3d_pv_show_25",
           "c3d_ci22_scan_13", "c3d_ci22_prime_13")


def logand(*values):
    """AutoLISP refuses a real number here, even a whole one."""
    if any(type(v) is not int for v in values):
        raise ValueError("bad argument type: fixnump")
    out = values[0]
    for v in values[1:]:
        out &= v
    return out


class Timing(SteadyDrawing):
    """The shipped R19F core with the add-on loaded after C3DPROFILEPREP."""
    step = 300

    def open_drawing(self, **kind):
        super().open_drawing(**kind)
        self.enterContext(patch.dict(self.vm.functions, Runtime(ADDON).functions))
        self.output, self.now, plain = [], 0, self.g["getvar"]

        def clock(name):
            if name == "MILLISECS":
                self.now += self.step
                return self.now
            return {"ACADVER": "24.1s (LMS Tech)", "DWGNAME": "TEST.dxf"}.get(name) or plain(name)

        self.timed = {"getvar": clock, "gc": lambda: None, "logand": logand,
                      "princ": lambda text="": self.output.append(str(text)),
                      "vl-princ-to-string": lambda v: v.upper() if isinstance(v, Sym) else str(v),
                      "vl-list->string": lambda codes: "".join(map(chr, codes)),
                      "rtos": lambda value, _mode, digits: f"{value:.{digits}f}",
                      "wcmatch": lambda text, _: TRUE if "CANCEL" in text else None}

    def timing(self, **changes):
        """Run the command while every writing or input call is an error."""
        self.output.clear()

        def refuse(name):
            def call(*_):
                raise AssertionError(name + " during C3DTIMING")
            return call

        with patch.dict(self.g, {**self.timed, **{name: refuse(name) for name in WRITERS}, **changes}):
            before = dict(self.g)
            self.call("c:c3dtiming")
            after = dict(self.g)
        self.assertEqual(before.keys(), after.keys())
        self.assertEqual([k for k in before if before[k] is not after[k]], [])
        return "".join(self.output)


class TimingTests(TestCase):
    def on(self, play, **kind):
        case, result = Timing(), TestResult()

        def run(drawing):
            drawing.open_drawing(**kind)
            play(drawing)

        case.play = run
        case.run(result)
        for _, trace in result.errors + result.failures:
            self.fail(trace)

    def rows(self, text):
        return {line.split()[0]: line for line in text.splitlines() if line.split() and line.split()[0] in KEYS}

    def test_every_case_is_timed_and_nothing_changes(self):
        def play(d):
            state = d.state()
            text = d.timing()
            rows = self.rows(text)
            self.assertEqual(list(rows), KEYS)
            for line in rows.values():
                self.assertRegex(line, r"^\S+\s+300\.000\s+300\.000\s+1\s")
                self.assertNotIn("차 ", line)
            self.assertIn("1.86.2-COLLISION-R19F / ACADVER 24.1s (LMS Tech) / TEST.dxf", text)
            self.assertIn("logand가 실수를 거부=YES / equal 1 1.0=YES", text)
            self.assertIn("[C3DTIMING END]", text)
            self.assertEqual(d.state(), state)
            self.assertEqual(d.writes, [])
        self.assertGreater(len(KEYS), 20)
        self.on(play)

    def test_a_later_commit_and_result_are_the_same(self):
        seen = []
        for timed in (False, True):
            def play(d):
                first = d.run_drag((.05,))
                if timed:
                    result = exact(d.g["*c3d-ux-last*"])
                    self.assertIn("[C3DTIMING END]", d.timing())
                    self.assertEqual(exact(d.g["*c3d-ux-last*"]), result)
                seen.append((first, d.run_drag((.1,)), d.state(), d.calls()))
            self.on(play)
        self.assertEqual(seen[0][1][0], "DRAG_COMMITTED")
        self.assertEqual(seen[0], seen[1])

    def test_missing_core_ledger_or_session_is_explained(self):
        def play(d):
            text = d.timing(**{"*c3d-jb-loaded-product*": None})
            self.assertIn("먼저 C3D_Load_1_86_2_L27_R19F.lsp", text)
            text = d.timing(**{"entget": lambda *_: None, "dictsearch": lambda *_: None})
            self.assertIn("저장 기록이 없습니다", text)
            self.assertNotIn("[C3DTIMING 1]", text)
            text = d.timing(**{"*c3d-session*": None})
            self.assertIn("측정하지 않았습니다", text)
        self.on(play)

    def test_escape_ends_the_command_and_one_failed_case_does_not(self):
        def play(d):
            def stop(message):
                def call(*_):
                    raise ValueError(message)
                return call
            text = d.timing(**{"vl-list->string": stop("Function cancelled")})
            self.assertIn("중단했습니다", text)
            self.assertNotIn("[C3DTIMING END]", text)
            text = d.timing(**{"vl-list->string": stop("bad argument value")})
            self.assertRegex(self.rows(text)["STRING-ALL"], r"^STRING-ALL\s+-\s+-\s+-.*1차 bad argument value / 2차 bad")
            self.assertIn("300.000", self.rows(text)["READ"])
            self.assertIn("[C3DTIMING END]", text)
        self.on(play)

    def test_the_whole_run_is_bounded(self):
        def play(d):
            d.step = 20000
            text = d.timing()
            self.assertIn("TIME-LIMIT", self.rows(text)["READ"])
            self.assertNotIn("TIME-LIMIT", self.rows(text)["CURRENT"].split("2차")[0])
            self.assertIn("[C3DTIMING END]", text)
        self.on(play)

    def test_candidate_refuses_what_the_shipped_comparison_refuses(self):
        def play(d):
            rows = d.g["entget"]("record")
            at = next(i for i, r in enumerate(rows) if not isinstance(r, list) and r.car == 91)
            code, value = rows[at].car, rows[at].cdr
            edits = {"same": rows[at], "value": cons(code, value+1), "value type": cons(code, float(value)),
                     "code": cons(92, value), "code type": cons(float(code), value)}
            for name, row in edits.items():
                other = [*rows[:at], row, *rows[at+1:]]
                frame = {Sym("tm-a"): other, Sym("tm-b"): rows, Sym("*r19c-io-cache*"): None,
                         Sym("tm-types-b"): [d.g["type"](cells.cdr(r)) for r in rows]}
                d.vm.frames.append(frame)
                answers = []
                try:
                    with patch.dict(d.g, d.timed):
                        for fn in ("c3d-tm-current", "c3d-tm-candidate"):
                            try:
                                answers.append(bool(d.call(fn)))
                            except ValueError:
                                answers.append(False)
                finally:
                    d.vm.frames.remove(frame)
                self.assertEqual(answers, [name == "same"]*2, name)
        self.on(play)


class ClockTests(TestCase):
    def setUp(self):
        self.vm = Runtime(ADDON)
        self.now, self.cost, self.ran = 0, 20, 0

        def work():
            self.ran += 1
            self.now += self.cost
            return TRUE

        def catch(fn, args):
            try:
                return self.vm.call(fn, *(args or []))
            except ValueError as error:
                return error

        self.vm.globals.update({
            Sym("getvar"): lambda _: self.now % 4294967296, Sym("gc"): lambda: None, Sym("work"): work,
            Sym("none"): lambda: None, Sym("vl-catch-all-apply"): catch,
            Sym("vl-catch-all-error-p"): lambda e: TRUE if isinstance(e, Exception) else None,
            Sym("vl-catch-all-error-message"): str})

    def test_batches_double_until_the_clock_step_is_small(self):
        self.assertEqual(self.vm.call("c3d-tm-time", Sym("work")), [20., 16])
        self.assertEqual(self.ran, 31)
        self.cost = 700
        self.assertEqual(self.vm.call("c3d-tm-time", Sym("work")), [700., 1])

    def test_free_work_stops_at_the_largest_batch(self):
        self.cost = 0
        self.assertEqual(self.vm.call("c3d-tm-time", Sym("work")), [0., 512])

    def test_clock_wrap(self):
        self.now, self.cost = 4294967296-100, 400
        self.assertEqual(self.vm.call("c3d-tm-time", Sym("work")), [400., 1])

    def test_nil_is_never_reported_as_a_time(self):
        self.assertEqual(self.vm.call("c3d-tm-time", Sym("none")), "NIL")


class SourceTests(TestCase):
    def test_file_can_be_loaded_by_autocad_2022(self):
        data = ADDON.read_bytes()
        self.assertTrue(data.startswith(b"\xef\xbb\xbf;;;"))
        self.assertEqual(data.count(b"\n"), data.count(b"\r\n"))
        for name in re.findall(r"^\(defun (\S+)", SOURCE, re.M):
            self.assertRegex(name, r"^(c3d-tm-[\w-]+|c:C3DTIMING)$")

    def test_source_has_no_writing_call(self):
        code = re.sub(r'"[^"]*"', '""', re.sub(r";[^\n]*", "", SOURCE)).lower()
        for name in (*WRITERS, "command", "entmakex", "vla-", "setenv", "vl-file", "vl-registry", "eval", "load"):
            self.assertNotRegex(code, r"[(']\s*" + re.escape(name))
        self.assertEqual(re.findall(r"^\(setq", code, re.M), [])
