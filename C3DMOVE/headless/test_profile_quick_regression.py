"""Every case of the R19C commit, recovery, preview and preparation on R19D."""
from unittest import TestSuite

import test_profile_fast as fast
import test_profile_fast_reads as reads
import test_profile_fast_recovery as recovery
import test_profile_fast_regression as regression
from quick import OnQuickCore, quick_core
from unittest.mock import patch


class QuickPublishTests(OnQuickCore, fast.SinglePublishTests):
    pass


class QuickRecoveryTests(OnQuickCore, recovery.FastPublishTests):
    pass


class QuickReadCountTests(OnQuickCore, reads.CommitReadCountTests):
    pass


class QuickAssemblyTests(OnQuickCore, regression.FastAssemblyTests):
    pass


class QuickPreparationTests(OnQuickCore, regression.FastPreparationTests):
    pass


class QuickLoopTests(OnQuickCore, regression.FastLoopTests):
    pass


class QuickStepFinishTests(OnQuickCore, regression.FastStepFinishTests):
    pass


class QuickReferenceTests(OnQuickCore, regression.FastReferenceTests):
    pass


class QuickRoundCamTests(OnQuickCore, regression.FastRoundCamTests):
    pass


class QuickCancelRecoveryTests(regression.FastCancelRecoveryTests):
    @classmethod
    def setUpClass(cls):
        with patch.object(regression, "fast_core", quick_core):
            super().setUpClass()


def load_tests(loader, tests, pattern):
    """The inherited drag cases run once, in QuickPublishTests."""
    suite = TestSuite()
    for case in (QuickPublishTests, QuickRecoveryTests, QuickAssemblyTests, QuickPreparationTests, QuickLoopTests,
                 QuickStepFinishTests, QuickReferenceTests, QuickRoundCamTests, QuickCancelRecoveryTests):
        suite.addTests(loader.loadTestsFromTestCase(case))
    suite.addTest(QuickReadCountTests("test_single_publication_reads_the_drawing_fifteen_times"))
    return suite
