"""Every case of the R19C commit, recovery, preview and preparation on R19F."""
from unittest import TestSuite

import test_profile_fast as fast
import test_profile_fast_reads as reads
import test_profile_fast_recovery as recovery
import test_profile_fast_regression as regression
from steady import OnSteadyCore, steady_core
from unittest.mock import patch


class SteadyPublishTests(OnSteadyCore, fast.SinglePublishTests):
    pass


class SteadyRecoveryTests(OnSteadyCore, recovery.FastPublishTests):
    pass


class SteadyReadCountTests(OnSteadyCore, reads.CommitReadCountTests):
    pass


class SteadyAssemblyTests(OnSteadyCore, regression.FastAssemblyTests):
    pass


class SteadyPreparationTests(OnSteadyCore, regression.FastPreparationTests):
    pass


class SteadyLoopTests(OnSteadyCore, regression.FastLoopTests):
    pass


class SteadyStepFinishTests(OnSteadyCore, regression.FastStepFinishTests):
    pass


class SteadyReferenceTests(OnSteadyCore, regression.FastReferenceTests):
    pass


class SteadyRoundCamTests(OnSteadyCore, regression.FastRoundCamTests):
    pass


class SteadyCancelRecoveryTests(regression.FastCancelRecoveryTests):
    @classmethod
    def setUpClass(cls):
        with patch.object(regression, "fast_core", steady_core):
            super().setUpClass()


def load_tests(loader, tests, pattern):
    """The inherited drag cases run once, in SteadyPublishTests."""
    suite = TestSuite()
    for case in (SteadyPublishTests, SteadyRecoveryTests, SteadyAssemblyTests, SteadyPreparationTests, SteadyLoopTests,
                 SteadyStepFinishTests, SteadyReferenceTests, SteadyRoundCamTests, SteadyCancelRecoveryTests):
        suite.addTests(loader.loadTestsFromTestCase(case))
    suite.addTest(SteadyReadCountTests("test_single_publication_reads_the_drawing_fifteen_times"))
    return suite
