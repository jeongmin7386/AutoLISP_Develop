"""R19M: C3DRESULT keeps the start and preview values when AutoCAD raises its own cancel after Esc.

Only the display may change. These cases hold the two changed functions and the new one against R19L;
test_profile_report_escape.py runs them on complete drawings.
"""
from unittest import TestCase
from unittest.mock import patch

from lisp import Sym, TRUE, cons
from onfirst import first_core
from onreport import report_core

KEPT = ["*r19b-fast*", "*r19b-full*", "*r19b-hits*", "*r19b-prime-ms*", "*r19c-tally*", "*r19c-show-ms*"]
DRIVE = "*r19m-drive-ms*"
BREAK = "기능을 취소함"


def plain(form):
    """A definition as text, without the release name in its messages."""
    return repr(form).replace("R19L", "R19M")


class SourceTests(TestCase):
    def test_only_two_functions_differ_from_r19l(self):
        old, new = first_core().functions, report_core().functions
        self.assertEqual((set(new) - set(old), set(old) - set(new)), ({"c3d-r19m-report"}, set()))
        self.assertEqual({str(name) for name in old if plain(old[name]) != plain(new[name])},
                         {"c3d-g6u-run", "c3d-ik-events"})

    def changed(self, name):
        """The local variables of both releases, and the one statement that differs."""
        (old, before), (new, after) = (core().functions[Sym(name)] for core in (first_core, report_core))
        pairs = [(a, b) for a, b in zip(before, after, strict=True) if a != b]
        self.assertEqual(len(pairs), 1)
        return old, new, *pairs[0]

    def test_the_drag_only_keeps_its_start_time(self):
        old, new, before, after = self.changed("c3d-ik-events")
        self.assertEqual(new, [x for x in old if x not in KEPT])
        self.assertEqual(before[-2], "rc-drive-ms")
        self.assertEqual(after, [*before, DRIVE, "rc-drive-ms"])

    def test_the_end_of_the_drag_only_adds_the_report(self):
        old, new, before, after = self.changed("c3d-g6u-run")
        self.assertEqual([x for x in new if x not in (*KEPT, DRIVE)], old)
        self.assertEqual(sorted(set(new) - set(old)), sorted([*KEPT, DRIVE]))
        (_, failed, steps, done), (_, failed_now, steps_now, done_now) = before, after
        self.assertEqual((failed_now, done_now), (failed, done))
        note, *middle, report = steps_now[1:]
        self.assertEqual(middle, steps[1:], "the reason, the closing and the check of the drawing")
        clock = ["setq", "*r19j-stop*", ["getvar", "MILLISECS"]]
        self.assertEqual(note, ["if", DRIVE, ["cond", ["*r19j-stop*"], ["t", clock]]])
        self.assertEqual(report, ["vl-catch-all-apply", ["quote", "c3d-r19m-report"], "nil"])

    def test_the_values_that_now_outlive_the_drag_serve_the_display_only(self):
        """Neither the check, nor the recovery, nor the commit asks for them."""
        users = {name: set() for name in (*KEPT, DRIVE)}
        for function, form in report_core().functions.items():
            text = repr(form)
            for name in users:
                if f"'{name}'" in text:
                    users[name].add(str(function))
        ends = {"c3d-g6u-run"}
        counts = ends | {"c3d-r19b-start", "c3d-r19k-report"}
        self.assertEqual(users, {
            "*r19b-fast*": counts | {"c3d-r19b-track"}, "*r19b-full*": counts | {"c3d-r19b-track"},
            "*r19b-hits*": counts | {"c3d-r19b-seed"}, "*r19b-prime-ms*": counts,
            "*r19c-tally*": ends | {"c3d-ik-events", "c3d-r19c-tally", "c3d-r19c-means", "c3d-r19c-show"},
            "*r19c-show-ms*": ends | {"c3d-ik-events", "c3d-r19c-means", "c3d-r19c-show"},
            DRIVE: ends | {"c3d-ik-events", "c3d-r19m-report"}})


class Stubs(TestCase):
    """One core whose outer calls are replaced. The values of the last frame are in the profile."""
    FRAME = [cons(Sym("mean-frame-ms"), 14.)]
    ROWS = [cons(Sym("drive-start-ms"), 37.), cons(Sym("blocks"), 2)]

    def setUp(self):
        self.vm = report_core()
        self.enterContext(patch.dict(self.vm.globals, {
            "*c3d-if-profile*": self.FRAME, "*r19j-stop*": None, "c3d-r19k-report": self.report,
        }))
        self.log = []

    def report(self, drive):
        self.log.append("report")
        self.assertEqual(drive, 37.)
        return self.ROWS

    @property
    def shown(self):
        return self.vm.globals["*c3d-if-profile*"]


class ReportTests(Stubs):
    def run_report(self, profile, drive):
        self.vm.globals.update({"*c3d-if-profile*": profile, DRIVE: drive})
        self.vm.call("c3d-r19m-report")
        return self.shown

    def test_what_is_missing_comes_last_and_once(self):
        whole = [*self.FRAME, *self.ROWS]
        self.assertEqual(self.run_report(self.FRAME, 37.), whole)
        self.assertEqual(self.run_report(self.shown, 37.), whole)
        self.assertEqual(self.run_report(None, 37.), self.ROWS)
        self.assertEqual(self.log, ["report"]*2)

    def test_a_report_that_is_there_stays_as_it_is(self):
        whole = [*self.ROWS, *self.FRAME]
        self.assertIs(self.run_report(whole, 37.), whole)
        self.assertFalse(self.log)

    def test_before_the_first_frame_there_is_nothing_to_show(self):
        self.assertIs(self.run_report(self.FRAME, None), self.FRAME)
        self.assertFalse(self.log)


class RunTests(Stubs):
    """C3D-G6U-RUN with the drag, the closing and the check replaced: what it does, in which order."""
    def setUp(self):
        super().setUp()
        self.trouble = None     # What breaks off the report.

    def one(self, core, events):
        """The result of one drag, the profile and the log."""
        log, vm = self.log, core()
        log.clear()

        def catch(name, args):
            try:
                return vm.call(name, *(args or []))
            except ValueError as error:
                return error

        def step(name, answer):
            return lambda *_: log.append(name) or answer

        def clock(name):
            log.append("clock")
            return 1000

        def report(drive):
            answer = self.report(drive)
            if self.trouble:
                raise ValueError(self.trouble)
            return answer

        with patch.dict(vm.globals, {
                "*c3d-if-profile*": self.FRAME, "*r19j-stop*": None, "*c3d-ik-request*": TRUE,
                "*c3d-jm-pending-close*": None, "c3d-ik-events": lambda: events(vm), "getvar": clock,
                "c3d-jm-close-active": step("close", [TRUE]), "c3d-g6u-end": step("check", [TRUE]),
                "c3d-r19k-report": report, "vl-catch-all-apply": catch,
                "vl-catch-all-error-p": lambda value: TRUE if isinstance(value, ValueError) else None,
                "vl-catch-all-error-message": str}):
            result = vm.call("c3d-g6u-run", [])
            return result, vm.globals["*c3d-if-profile*"], log[:], vm.globals["*r19j-stop*"]

    def broken(self, drive=37., stop=990, whole=False):
        def events(vm):
            vm._set(Sym(DRIVE), drive)
            vm._set(Sym("*r19j-stop*"), stop)
            if whole:
                vm._set(Sym("*c3d-if-profile*"), [*self.FRAME, *self.ROWS])
            raise ValueError(BREAK)
        return events

    def field(self, result, name):
        return self.vm.call("c3d-get", Sym(name), result)

    def test_the_report_follows_the_check(self):
        result, shown, log, stop = self.one(report_core, self.broken())
        self.assertEqual(log, ["close", "check", "report"])
        self.assertEqual(shown, [*self.FRAME, *self.ROWS])
        self.assertEqual([self.field(result, x) for x in ("status", "reason", "recovery", "geometry-recovery")],
                         ["NO_APPLY", BREAK, [TRUE], [TRUE]])
        self.assertEqual(stop, 990)

    def test_r19l_gives_the_same_answer_without_the_values(self):
        events = self.broken()
        old, new = self.one(first_core, events), self.one(report_core, events)
        self.assertEqual((new[0], new[2][:-1], new[3]), (old[0], old[2], old[3]))
        self.assertEqual(old[1], self.FRAME)

    def test_a_report_that_fails_costs_only_itself(self):
        whole, self.trouble = self.one(report_core, self.broken()), BREAK
        result, shown, log, stop = self.one(report_core, self.broken())
        self.assertEqual((result, log, stop), (whole[0], whole[2], whole[3]))
        self.assertEqual(shown, self.FRAME)

    def test_a_report_that_was_written_is_not_repeated(self):
        _, shown, log, _ = self.one(report_core, self.broken(whole=True))
        self.assertEqual((shown, log), ([*self.FRAME, *self.ROWS], ["close", "check"]))

    def test_the_end_of_the_drag_is_noted_if_autocad_was_faster(self):
        _, shown, log, stop = self.one(report_core, self.broken(stop=None))
        self.assertEqual((log, stop), (["clock", "close", "check", "report"], 1000))
        self.assertEqual(shown, [*self.FRAME, *self.ROWS])

    def test_a_drag_that_never_began_shows_nothing(self):
        result, shown, log, stop = self.one(report_core, self.broken(drive=None, stop=None))
        self.assertEqual((self.field(result, "status"), shown, log, stop), ("NO_APPLY", self.FRAME, ["close", "check"], None))

    def test_a_drag_that_succeeded_is_left_alone(self):
        def events(vm):
            vm._set(Sym(DRIVE), 37.)
            return [TRUE]
        old, new = self.one(first_core, events), self.one(report_core, events)
        self.assertEqual(new, old)
        self.assertEqual((new[1], new[2]), (self.FRAME, []))


if __name__ == "__main__":
    from unittest import main
    main()
