"""The commit cases of the eleven other mechanisms, on the route CMOVE takes since R19K.

test_push_commit.py to test_spring_commit.py stay as they are. They confirm by
STEP and FINISH. This reads the same files, replaces only the words that name
that route, each a fixed number of times, and runs every case on the new core.
"""
import copy
import sys
from pathlib import Path
from types import ModuleType
from unittest import TestSuite
from unittest.mock import patch

import support
from check_mechanisms import NativeNames
from onevery import every_core

# A module follows the modules it imports.
MECHANISMS = "push chain wedge relay branch merge rotary mixed lever cam spring".split()
CALLS = dict(push=6, chain=5, wedge=8, relay=7, branch=5, merge=3, rotary=8, mixed=5, lever=5, cam=5, spring=5)
FAILED = '[("STEP", "begin"), ("STEP", "apply"), ("STEP", "rollback")]'
# (old words, new words, how often). The new route has no open state between two
# transactions: BEGIN, both writes and the end of the Undo group are one of them.
WORDS = (
    ('''        self.assertTrue(self.get(self.drawing, "open"))
        result = self.call("c3d-g6-motion-end", self.g["*sm-g6-state*"], None, Sym("c3d-g6b-io"))
        self.assertEqual(self.get(result, "status"), "COMMITTED")
''', '''        self.assertEqual(self.get(self.g["*sm-g6-state*"], "status"), "CLOSED")
        self.assertEqual([self.g[k] for k in ("*sm-g6-written*", "*sm-g6-ended*", "*sm-g6-blocked*")], [TRUE, TRUE, None])
''', 1),
    ('''[("STEP", "begin"), ("STEP", "apply"), ("STEP", "publish"),
                                    ("FINISH", "apply"), ("FINISH", "publish")]''',
     '[("PROFILE_COMMIT", x) for x in ("begin", "apply", "publish")]', 1),
)


def translate(name, text):
    """The case file of one mechanism with the words of the new route."""
    def replace(old, new, times):
        nonlocal text
        if text.count(old) != times:
            raise ValueError(f"{name}: {times} expected, {text.count(old)} found: {old}")
        text = text.replace(old, new)

    for words in WORDS:
        replace(*words)
    replace('self.call("c3d-pv-commit")', 'self.call("c3d-r19c-commit")', CALLS[name])
    for old in (FAILED, 'self.assertEqual(self.ops[-1], ("STEP", "rollback"))'):
        text = text.replace(old, old.replace("STEP", "PROFILE_COMMIT"))
    if '"STEP"' in text or '"FINISH"' in text or "c3d-g6-motion-end" in text:
        raise ValueError(f"{name}: a word of the old route is left")
    return text


def current_core():
    """The R19K core with the native names of the older hosts. The shared one stays as it is."""
    vm = copy.copy(every_core())
    vm.globals = NativeNames(vm.globals)
    vm.globals.update({"c3d_ci22_prism_0": lambda *_: None, "tblobjname": lambda *_: "modelspace",
                       **dict.fromkeys(("*c3d-if-profile*", "*sm-g6-written*", "*sm-g6-ended*", "*sm-g6-blocked*"))})
    vm.frames = [vm.globals]
    return vm


def cases():
    """Import the fixtures and the translated files, apart from the modules of the other tests."""
    own, found = ModuleType("support"), {}
    own.__dict__.update({k: current_core if k == "core" or k.endswith("_core") else v for k, v in vars(support).items()})
    with patch.dict(sys.modules, support=own):
        for name in [m for m in sys.modules if m.startswith("test_") and m != __name__]:
            del sys.modules[name]
        for name in MECHANISMS:
            path = Path(__file__).with_name(f"test_{name}_commit.py")
            module = sys.modules[path.stem] = ModuleType(path.stem)
            module.__file__ = str(path)
            exec(compile(translate(name, path.read_text(encoding="utf-8")), str(path), "exec"), module.__dict__)
            found[name] = getattr(module, name.capitalize() + "CommitTests")
    return found


def load_tests(loader, tests, pattern):
    return TestSuite(loader.loadTestsFromTestCase(case) for case in cases().values())


if __name__ == "__main__":
    from unittest import main
    main()
