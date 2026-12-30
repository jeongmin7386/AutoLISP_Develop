"""Run the retained profile, reference and round-cam scenarios on the R19C core.

The commit patch touches the shared frame capture, rollback, BLOCK and explicit
recovery. These cases keep STEP, FINISH and CANCEL on their earlier paths.
"""
from types import SimpleNamespace
from unittest.mock import patch

import build_profile_fast as release
import test_cancel_recovery as recovery
import test_profile_perf_regression as previous
from test_profile_fast import fast_core

# The R19B fixtures ask for the pre-R19B module by this name.
RELEASE = SimpleNamespace(**{**vars(release), "r19a": release.r19b.r19a})


class OnFastCore:
    def setUp(self):
        self.enterContext(patch.multiple(previous, perf_core=fast_core, release=RELEASE))
        super().setUp()


class FastAssemblyTests(OnFastCore, previous.ProfileAssemblyRegressionTests):
    pass


class FastPreparationTests(OnFastCore, previous.Profile19PreparationTests):
    def test_19d_light_roller_with_two_references(self):
        # Same INSERT names, handles and guides; only the facet count differs.
        with patch.object(RELEASE, "ROLLER", release.ROLLER_LIGHT), \
                patch.object(previous, "custom", lambda count: CUSTOM(90)):
            self.load(True)
        self.register("ROLLER", 13., 90)


CUSTOM = previous.custom


class FastLoopTests(OnFastCore, previous.ProfileLoopRegressionTests):
    pass


class FastStepFinishTests(OnFastCore, previous.ProfileCommitRegressionTests):
    pass


class FastReferenceTests(OnFastCore, previous.ProfileReferenceRegressionTests):
    pass


class FastRoundCamTests(OnFastCore, previous.RoundCamCommitRegressionTests):
    pass


class FastCancelRecoveryTests(recovery.CancelRecoveryTests):
    @classmethod
    def setUpClass(cls):
        with patch.object(recovery, "orbit_core", fast_core):
            super().setUpClass()
