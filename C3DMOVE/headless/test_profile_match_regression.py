"""Every case of the R19C commit, recovery, preview and preparation on R19N."""
from unittest import TestSuite
from unittest.mock import patch

import test_profile_every_regression as every
import test_profile_fast as fast
import test_profile_fast_reads as reads
import test_profile_fast_recovery as recovery
import test_profile_fast_regression as regression
from onmatch import OnMatchCore, match_core


class MatchPublishTests(OnMatchCore, fast.SinglePublishTests):
    pass


class MatchFailureTests(OnMatchCore, recovery.FastPublishTests):
    # The rules for the owned frame are those of R19K. Its class would select the R19K core.
    reframe, test_a_frame_starts_from_the_closed_record_that_it_replaces, test_capture_admits_only_the_bound_closed_frame = (
        getattr(every.EveryFailureTests, name) for name in (
            "reframe", "test_a_frame_starts_from_the_closed_record_that_it_replaces",
            "test_capture_admits_only_the_bound_closed_frame"))

    def test_the_core_is_that_of_this_release(self):
        self.assertIs(fast.fast_core(), match_core())
        self.assertIn("c3d-r19n-held", match_core().functions)


class MatchReadCountTests(OnMatchCore, reads.CommitReadCountTests):
    pass


class MatchAssemblyTests(OnMatchCore, regression.FastAssemblyTests):
    pass


class MatchPreparationTests(OnMatchCore, regression.FastPreparationTests):
    pass


class MatchLoopTests(OnMatchCore, regression.FastLoopTests):
    pass


class MatchStepFinishTests(OnMatchCore, regression.FastStepFinishTests):
    pass


class MatchReferenceTests(OnMatchCore, regression.FastReferenceTests):
    pass


class MatchRoundCamTests(OnMatchCore, regression.FastRoundCamTests):
    pass


class MatchRecoveryTests(regression.FastCancelRecoveryTests):
    @classmethod
    def setUpClass(cls):
        with patch.object(regression, "fast_core", match_core):
            super().setUpClass()


def load_tests(loader, tests, pattern):
    """The inherited drag cases run once, in MatchPublishTests."""
    suite = TestSuite()
    for case in (MatchPublishTests, MatchFailureTests, MatchAssemblyTests, MatchPreparationTests, MatchLoopTests,
                 MatchStepFinishTests, MatchReferenceTests, MatchRoundCamTests, MatchRecoveryTests):
        suite.addTests(loader.loadTestsFromTestCase(case))
    suite.addTest(MatchReadCountTests("test_single_publication_reads_the_drawing_fifteen_times"))
    return suite
