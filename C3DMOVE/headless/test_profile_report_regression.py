"""Every case of the R19C commit, recovery, preview and preparation on R19M."""
from unittest import TestSuite
from unittest.mock import patch

import test_profile_every_regression as every
import test_profile_fast as fast
import test_profile_fast_reads as reads
import test_profile_fast_recovery as recovery
import test_profile_fast_regression as regression
from onreport import OnReportCore, report_core


class ReportPublishTests(OnReportCore, fast.SinglePublishTests):
    pass


class ReportFailureTests(OnReportCore, recovery.FastPublishTests):
    # The rules for the owned frame are those of R19K. Its class would select the R19K core.
    reframe, test_a_frame_starts_from_the_closed_record_that_it_replaces, test_capture_admits_only_the_bound_closed_frame = (
        getattr(every.EveryFailureTests, name) for name in (
            "reframe", "test_a_frame_starts_from_the_closed_record_that_it_replaces",
            "test_capture_admits_only_the_bound_closed_frame"))

    def test_the_core_is_that_of_this_release(self):
        self.assertIs(fast.fast_core(), report_core())
        self.assertIn("c3d-r19m-report", report_core().functions)


class ReportReadCountTests(OnReportCore, reads.CommitReadCountTests):
    pass


class ReportAssemblyTests(OnReportCore, regression.FastAssemblyTests):
    pass


class ReportPreparationTests(OnReportCore, regression.FastPreparationTests):
    pass


class ReportLoopTests(OnReportCore, regression.FastLoopTests):
    pass


class ReportStepFinishTests(OnReportCore, regression.FastStepFinishTests):
    pass


class ReportReferenceTests(OnReportCore, regression.FastReferenceTests):
    pass


class ReportRoundCamTests(OnReportCore, regression.FastRoundCamTests):
    pass


class ReportRecoveryTests(regression.FastCancelRecoveryTests):
    @classmethod
    def setUpClass(cls):
        with patch.object(regression, "fast_core", report_core):
            super().setUpClass()


def load_tests(loader, tests, pattern):
    """The inherited drag cases run once, in ReportPublishTests."""
    suite = TestSuite()
    for case in (ReportPublishTests, ReportFailureTests, ReportAssemblyTests, ReportPreparationTests, ReportLoopTests,
                 ReportStepFinishTests, ReportReferenceTests, ReportRoundCamTests, ReportRecoveryTests):
        suite.addTests(loader.loadTestsFromTestCase(case))
    suite.addTest(ReportReadCountTests("test_single_publication_reads_the_drawing_fifteen_times"))
    return suite
