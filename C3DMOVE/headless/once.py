"""Select the R19G core for the cases written against the R19C core."""
from functools import lru_cache
from types import SimpleNamespace
from unittest.mock import patch

import build_profile_once as release
import test_profile_fast as fast
import test_profile_fast_recovery as recovery
import test_profile_fast_regression as regression
from lisp import Runtime

RELEASE = SimpleNamespace(**{**vars(release), "r19a": release.r19f.r19d.r19c.r19b.r19a})


@lru_cache(maxsize=1)
def once_core():
    return Runtime(release.render_profile_once()[release.CORE])


class OnOnceCore:
    def setUp(self):
        for module in (fast, recovery, regression):
            self.enterContext(patch.object(module, "fast_core", once_core))
        self.enterContext(patch.object(regression, "RELEASE", RELEASE))
        super().setUp()
