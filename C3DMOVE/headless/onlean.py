"""Select the R19P core for the cases written against the R19C core."""
from functools import lru_cache
from types import SimpleNamespace
from unittest.mock import patch

import build_profile_lean as release
import test_profile_fast as fast
import test_profile_fast_recovery as recovery
import test_profile_fast_regression as regression
from lisp import Runtime

RELEASE = SimpleNamespace(**{**vars(release),
                            "r19a": release.r19o.r19n.r19m.r19l.r19k.r19j.r19i.r19h.r19g.r19f.r19d.r19c.r19b.r19a})


@lru_cache(maxsize=1)
def lean_core():
    return Runtime(release.render_profile_lean()[release.CORE])


class OnLeanCore:
    def setUp(self):
        for module in (fast, recovery, regression):
            self.enterContext(patch.object(module, "fast_core", lean_core))
        self.enterContext(patch.object(regression, "RELEASE", RELEASE))
        super().setUp()
