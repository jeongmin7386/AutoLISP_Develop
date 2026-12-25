"""Run the tests of every other mechanism on the current core.

    python -B headless/check_mechanisms.py [test module ...]

Each mechanism is tested in verify.py on the release that introduced it. Pose
and mate arithmetic is shared, so this repeats those cases, unchanged, on R19M.
Modules that also assert the product name or the native readiness of their own
release cannot pass on any later core and are not listed.

The *_commit modules call STEP and FINISH. Both are still in the core, but CMOVE
confirms in one transaction since R19K. test_profile_every_commit.py repeats the
same cases on that route, and verify.py runs it.
"""
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT.parent), str(ROOT)]

import support
from onreport import report_core

CASES = ("solver pose_ik closest collision_geometry alerts alert_geometry cancel_recovery "
         "slider_intent arrow_loop bisect_demo boundary boundary_loop outline_motion push_loop "
         "push_commit push_prep chain_demo chain_loop chain_commit chain_guards wedge_demo wedge_loop "
         "wedge_commit wedge_compat relay_demo relay_loop relay_commit relay_guards branch_loop branch_commit "
         "branch_guards merge_geometry merge_demo merge_guards merge_loop merge_commit rotary_geometry "
         "rotary_demo rotary_loop rotary_commit mixed_geometry mixed_layout mixed_demo mixed_loop mixed_commit "
         "lever_geometry lever_layout lever_demo lever_loop lever_commit cam_geometry cam_demo cam_loop "
         "cam_commit spring_geometry spring_demo spring_loop spring_commit").split()


class NativeNames(dict):
    """The older host doubles, answering under the native names of this release."""
    def other(self, name):
        parts = re.fullmatch(r"(c3d_(?:jog|pv|ci22)_[a-z]+)_\d+", name) if isinstance(name, str) else None
        if parts:
            return next((k for k in self if re.fullmatch(re.escape(parts[1]) + r"_\d+", k)), None)

    def __contains__(self, name):
        return super().__contains__(name) or self.other(name) is not None

    def __getitem__(self, name):
        return super().__getitem__(name if super().__contains__(name) else self.other(name) or name)

    def get(self, name, default=None):
        return self[name] if name in self else default


def current_core():
    vm = report_core()
    if not isinstance(vm.globals, NativeNames):
        vm.globals = vm.frames[0] = NativeNames(vm.globals)
        # A round or box body has no prism. This proof is newer than those hosts.
        vm.globals["c3d_ci22_prism_0"] = lambda *_: None
    return vm


def main():
    for name in dir(support):
        if name == "core" or name.endswith("_core"):
            setattr(support, name, current_core)
    # Drop the modules that onreport.py imported before the replacement.
    for name in [m for m in sys.modules if m.startswith("test_")]:
        del sys.modules[name]
    names = sys.argv[1:] or ["test_" + case for case in CASES]
    result = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromNames(names))
    sys.exit(0 if result.wasSuccessful() else 1)


if __name__ == "__main__":
    main()
