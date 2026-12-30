"""Exercise the R12A APPLOAD gate, strict list access and diagnostic context."""
from unittest import TestCase
from unittest.mock import patch

from lisp import BUILTINS, Runtime, TRUE, nth, read_forms
from support import branch_core
import build_branch_hotfix as hotfix


def strict_nth(index, row):
    # Simulate a host that requires a cons cell for nth's list argument.
    if row is None or row == []:
        raise ValueError("bad argument type: consp nil")
    return nth(index, row)


class PatchHost(Runtime):
    def _eval(self, form):
        # Nested definitions must only be evaluated on the accepted path.
        if isinstance(form, list) and form and form[0] == "defun":
            self.functions[form[1]] = form[2], form[3:]
            return form[1]
        return super()._eval(form)


class BranchHotfixTests(TestCase):
    def setUp(self):
        self.vm = PatchHost(b"")
        self.output = []
        self.vm.globals.update({
            "princ": lambda s="": self.output.append(s),
            "vl-catch-all-apply": self.catch, "vl-catch-all-error-message": str,
            "vl-catch-all-error-p": lambda e: TRUE if isinstance(e, Exception) else None,
        })
        self.enterContext(patch.dict(BUILTINS, {"nth": strict_nth}))

    def catch(self, func, args):
        try:
            return self.vm.call(func, *(args or []))
        except ValueError as e:
            return e

    def load(self):
        self.vm._sequence(read_forms(hotfix.render()))

    def test_unloaded_older_and_newer_versions_not_modified(self):
        for product in (None, "1.86.2-COLLISION-R11", "1.86.2-COLLISION-R12A"):
            if product:
                self.vm.globals["*c3d-jb-loaded-product*"] = product
            self.output.clear()
            self.load()
            self.assertIn("패치 미적용", "".join(self.output))
            self.assertEqual(self.vm.functions, {})

    def test_repeated_load_matches_full_solver_and_passes_strict_virtual_demo(self):
        self.vm.globals["*c3d-jb-loaded-product*"] = hotfix.PRODUCT
        self.load()
        names = set(self.vm.functions)
        self.assertTrue({"c3d-r12g-cross-safe", "c3d-r12-solve", "c:c3dbranchtest"} <= names)
        base = branch_core()
        self.assertEqual(self.vm.functions, {k: base.functions[k] for k in names})
        self.vm.functions.update(base.functions)
        self.load()
        self.assertIn("패치를 적용했습니다", "".join(self.output))
        before = self.vm.globals.copy()
        self.vm.call("c:c3dbranchtest")
        self.assertIn("16/16 통과", "".join(self.output))
        self.assertEqual(self.vm.globals, before)

    def test_branch_and_serial_regressions_on_strict_host(self):
        vm = branch_core()
        self.assertIn("16/16 통과", vm.call("c3d-branch-demo"))
        self.assertIn("16/16 통과", vm.call("c3d-relay-demo"))

    def test_error_reports_case_and_stage_then_clears_trace(self):
        self.vm.globals["*c3d-jb-loaded-product*"] = hotfix.PRODUCT
        self.vm.functions.update(branch_core().functions)
        self.load()

        def injected(*args):
            raise ValueError("probe")

        with patch.dict(self.vm.globals, {"c3d-r12g-cross-safe": injected}):
            before = self.vm.globals.copy()
            self.vm.call("c:c3dbranchtest")
            self.assertIn("검사 중단 / probe / 1/16 접촉 전 이동 / 분기 사이 간섭 검사", "".join(self.output))
            self.assertEqual(self.vm.globals, before)
