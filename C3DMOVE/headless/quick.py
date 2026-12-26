"""Select the R19D core for the cases written against the R19C core."""
from functools import lru_cache
from types import SimpleNamespace
from unittest.mock import patch

import build_profile_quick as release
import test_profile_fast as fast
import test_profile_fast_recovery as recovery
import test_profile_fast_regression as regression
from lisp import Runtime

RELEASE = SimpleNamespace(**{**vars(release), "r19a": release.r19c.r19b.r19a})


@lru_cache(maxsize=1)
def quick_core():
    return Runtime(release.render_profile_quick()[release.CORE])


class OnQuickCore:
    def setUp(self):
        for module in (fast, recovery, regression):
            self.enterContext(patch.object(module, "fast_core", quick_core))
        self.enterContext(patch.object(regression, "RELEASE", RELEASE))
        super().setUp()
