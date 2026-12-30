"""Every case of the R19C commit, recovery, preview and preparation on R19I."""
from unittest import TestSuite

import test_profile_fast as fast
import test_profile_fast_reads as reads
import test_profile_fast_recovery as recovery
import test_profile_fast_regression as regression
from onclick import OnClickCore, click_core
from unittest.mock import patch


class ClickPublishTests(OnClickCore, fast.SinglePublishTests):
    pass


class ClickRecoveryTests(OnClickCore, recovery.FastPublishTests):
    pass


class ClickReadCountTests(OnClickCore, reads.CommitReadCountTests):
    pass


class ClickAssemblyTests(OnClickCore, regression.FastAssemblyTests):
    pass


class ClickPreparationTests(OnClickCore, regression.FastPreparationTests):
    pass


class ClickLoopTests(OnClickCore, regression.FastLoopTests):
    pass


class ClickStepFinishTests(OnClickCore, regression.FastStepFinishTests):
    pass


class ClickReferenceTests(OnClickCore, regression.FastReferenceTests):
    pass


class ClickRoundCamTests(OnClickCore, regression.FastRoundCamTests):
    pass


class ClickCancelRecoveryTests(regression.FastCancelRecoveryTests):
    @classmethod
    def setUpClass(cls):
        with patch.object(regression, "fast_core", click_core):
            super().setUpClass()


def load_tests(loader, tests, pattern):
    """The inherited drag cases run once, in ClickPublishTests."""
    suite = TestSuite()
    for case in (ClickPublishTests, ClickRecoveryTests, ClickAssemblyTests, ClickPreparationTests, ClickLoopTests,
                 ClickStepFinishTests, ClickReferenceTests, ClickRoundCamTests, ClickCancelRecoveryTests):
        suite.addTests(loader.loadTestsFromTestCase(case))
    suite.addTest(ClickReadCountTests("test_single_publication_reads_the_drawing_fifteen_times"))
    return suite
