"""Every case of the R19C commit, recovery, preview and preparation on R19H."""
from unittest import TestSuite

import test_profile_fast as fast
import test_profile_fast_reads as reads
import test_profile_fast_recovery as recovery
import test_profile_fast_regression as regression
from start import OnStartCore, start_core
from unittest.mock import patch


class StartPublishTests(OnStartCore, fast.SinglePublishTests):
    pass


class StartRecoveryTests(OnStartCore, recovery.FastPublishTests):
    pass


class StartReadCountTests(OnStartCore, reads.CommitReadCountTests):
    pass


class StartAssemblyTests(OnStartCore, regression.FastAssemblyTests):
    pass


class StartPreparationTests(OnStartCore, regression.FastPreparationTests):
    pass


class StartLoopTests(OnStartCore, regression.FastLoopTests):
    pass


class StartStepFinishTests(OnStartCore, regression.FastStepFinishTests):
    pass


class StartReferenceTests(OnStartCore, regression.FastReferenceTests):
    pass


class StartRoundCamTests(OnStartCore, regression.FastRoundCamTests):
    pass


class StartCancelRecoveryTests(regression.FastCancelRecoveryTests):
    @classmethod
    def setUpClass(cls):
        with patch.object(regression, "fast_core", start_core):
            super().setUpClass()


def load_tests(loader, tests, pattern):
    """The inherited drag cases run once, in StartPublishTests."""
    suite = TestSuite()
    for case in (StartPublishTests, StartRecoveryTests, StartAssemblyTests, StartPreparationTests, StartLoopTests,
                 StartStepFinishTests, StartReferenceTests, StartRoundCamTests, StartCancelRecoveryTests):
        suite.addTests(loader.loadTestsFromTestCase(case))
    suite.addTest(StartReadCountTests("test_single_publication_reads_the_drawing_fifteen_times"))
    return suite
