"""Every case of the R19C commit, recovery, preview and preparation on R19G."""
from unittest import TestSuite

import test_profile_fast as fast
import test_profile_fast_reads as reads
import test_profile_fast_recovery as recovery
import test_profile_fast_regression as regression
from once import OnOnceCore, once_core
from unittest.mock import patch


class OncePublishTests(OnOnceCore, fast.SinglePublishTests):
    pass


class OnceRecoveryTests(OnOnceCore, recovery.FastPublishTests):
    pass


class OnceReadCountTests(OnOnceCore, reads.CommitReadCountTests):
    pass


class OnceAssemblyTests(OnOnceCore, regression.FastAssemblyTests):
    pass


class OncePreparationTests(OnOnceCore, regression.FastPreparationTests):
    pass


class OnceLoopTests(OnOnceCore, regression.FastLoopTests):
    pass


class OnceStepFinishTests(OnOnceCore, regression.FastStepFinishTests):
    pass


class OnceReferenceTests(OnOnceCore, regression.FastReferenceTests):
    pass


class OnceRoundCamTests(OnOnceCore, regression.FastRoundCamTests):
    pass


class OnceCancelRecoveryTests(regression.FastCancelRecoveryTests):
    @classmethod
    def setUpClass(cls):
        with patch.object(regression, "fast_core", once_core):
            super().setUpClass()


def load_tests(loader, tests, pattern):
    """The inherited drag cases run once, in OncePublishTests."""
    suite = TestSuite()
    for case in (OncePublishTests, OnceRecoveryTests, OnceAssemblyTests, OncePreparationTests, OnceLoopTests,
                 OnceStepFinishTests, OnceReferenceTests, OnceRoundCamTests, OnceCancelRecoveryTests):
        suite.addTests(loader.loadTestsFromTestCase(case))
    suite.addTest(OnceReadCountTests("test_single_publication_reads_the_drawing_fifteen_times"))
    return suite
