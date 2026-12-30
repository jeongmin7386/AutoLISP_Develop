"""Every case of the R19C commit, recovery, preview and preparation on R19L."""
from unittest import TestSuite
from unittest.mock import patch

import test_profile_every_regression as every
import test_profile_fast as fast
import test_profile_fast_reads as reads
import test_profile_fast_recovery as recovery
import test_profile_fast_regression as regression
from onfirst import OnFirstCore, first_core


class FirstPublishTests(OnFirstCore, fast.SinglePublishTests):
    pass


class FirstFailureTests(OnFirstCore, recovery.FastPublishTests):
    # The rules for the owned frame are those of R19K. Its class would select the R19K core.
    reframe, test_a_frame_starts_from_the_closed_record_that_it_replaces, test_capture_admits_only_the_bound_closed_frame = (
        getattr(every.EveryFailureTests, name) for name in (
            "reframe", "test_a_frame_starts_from_the_closed_record_that_it_replaces",
            "test_capture_admits_only_the_bound_closed_frame"))

    def test_the_core_is_that_of_this_release(self):
        self.assertIs(fast.fast_core(), first_core())
        self.assertIn("c3d-r19l-exact", first_core().functions)


class FirstReadCountTests(OnFirstCore, reads.CommitReadCountTests):
    pass


class FirstAssemblyTests(OnFirstCore, regression.FastAssemblyTests):
    pass


class FirstPreparationTests(OnFirstCore, regression.FastPreparationTests):
    pass


class FirstLoopTests(OnFirstCore, regression.FastLoopTests):
    pass


class FirstStepFinishTests(OnFirstCore, regression.FastStepFinishTests):
    pass


class FirstReferenceTests(OnFirstCore, regression.FastReferenceTests):
    pass


class FirstRoundCamTests(OnFirstCore, regression.FastRoundCamTests):
    pass


class FirstRecoveryTests(regression.FastCancelRecoveryTests):
    @classmethod
    def setUpClass(cls):
        with patch.object(regression, "fast_core", first_core):
            super().setUpClass()


def load_tests(loader, tests, pattern):
    """The inherited drag cases run once, in FirstPublishTests."""
    suite = TestSuite()
    for case in (FirstPublishTests, FirstFailureTests, FirstAssemblyTests, FirstPreparationTests, FirstLoopTests,
                 FirstStepFinishTests, FirstReferenceTests, FirstRoundCamTests, FirstRecoveryTests):
        suite.addTests(loader.loadTestsFromTestCase(case))
    suite.addTest(FirstReadCountTests("test_single_publication_reads_the_drawing_fifteen_times"))
    return suite
