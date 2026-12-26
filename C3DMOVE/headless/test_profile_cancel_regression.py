"""Every case of the R19C commit, recovery, preview and preparation on R19J."""
from unittest import TestSuite

import test_profile_fast as fast
import test_profile_fast_reads as reads
import test_profile_fast_recovery as recovery
import test_profile_fast_regression as regression
from oncancel import OnCancelCore, cancel_core
from unittest.mock import patch


class CancelPublishTests(OnCancelCore, fast.SinglePublishTests):
    pass


class CancelFailureTests(OnCancelCore, recovery.FastPublishTests):
    pass


class CancelReadCountTests(OnCancelCore, reads.CommitReadCountTests):
    pass


class CancelAssemblyTests(OnCancelCore, regression.FastAssemblyTests):
    pass


class CancelPreparationTests(OnCancelCore, regression.FastPreparationTests):
    pass


class CancelLoopTests(OnCancelCore, regression.FastLoopTests):
    pass


class CancelStepFinishTests(OnCancelCore, regression.FastStepFinishTests):
    pass


class CancelReferenceTests(OnCancelCore, regression.FastReferenceTests):
    pass


class CancelRoundCamTests(OnCancelCore, regression.FastRoundCamTests):
    pass


class CancelRecoveryTests(regression.FastCancelRecoveryTests):
    @classmethod
    def setUpClass(cls):
        with patch.object(regression, "fast_core", cancel_core):
            super().setUpClass()


def load_tests(loader, tests, pattern):
    """The inherited drag cases run once, in CancelPublishTests."""
    suite = TestSuite()
    for case in (CancelPublishTests, CancelFailureTests, CancelAssemblyTests, CancelPreparationTests, CancelLoopTests,
                 CancelStepFinishTests, CancelReferenceTests, CancelRoundCamTests, CancelRecoveryTests):
        suite.addTests(loader.loadTestsFromTestCase(case))
    suite.addTest(CancelReadCountTests("test_single_publication_reads_the_drawing_fifteen_times"))
    return suite
