"""Every case of the R19C commit, recovery, preview and preparation on R19O."""
from unittest import TestSuite
from unittest.mock import patch

import test_profile_every_regression as every
import test_profile_fast as fast
import test_profile_fast_reads as reads
import test_profile_fast_recovery as recovery
import test_profile_fast_regression as regression
from ontyped import OnTypedCore, typed_core


class TypedPublishTests(OnTypedCore, fast.SinglePublishTests):
    pass


class TypedFailureTests(OnTypedCore, recovery.FastPublishTests):
    # The rules for the owned frame are those of R19K. Its class would select the R19K core.
    reframe, test_a_frame_starts_from_the_closed_record_that_it_replaces, test_capture_admits_only_the_bound_closed_frame = (
        getattr(every.EveryFailureTests, name) for name in (
            "reframe", "test_a_frame_starts_from_the_closed_record_that_it_replaces",
            "test_capture_admits_only_the_bound_closed_frame"))

    def test_the_core_is_that_of_this_release(self):
        self.assertIs(fast.fast_core(), typed_core())
        self.assertIn("c3d-r19o-typed", typed_core().functions)


class TypedReadCountTests(OnTypedCore, reads.CommitReadCountTests):
    pass


class TypedAssemblyTests(OnTypedCore, regression.FastAssemblyTests):
    pass


class TypedPreparationTests(OnTypedCore, regression.FastPreparationTests):
    pass


class TypedLoopTests(OnTypedCore, regression.FastLoopTests):
    pass


class TypedStepFinishTests(OnTypedCore, regression.FastStepFinishTests):
    pass


class TypedReferenceTests(OnTypedCore, regression.FastReferenceTests):
    pass


class TypedRoundCamTests(OnTypedCore, regression.FastRoundCamTests):
    pass


class TypedRecoveryTests(regression.FastCancelRecoveryTests):
    @classmethod
    def setUpClass(cls):
        with patch.object(regression, "fast_core", typed_core):
            super().setUpClass()


def load_tests(loader, tests, pattern):
    """The inherited drag cases run once, in TypedPublishTests."""
    suite = TestSuite()
    for case in (TypedPublishTests, TypedFailureTests, TypedAssemblyTests, TypedPreparationTests, TypedLoopTests,
                 TypedStepFinishTests, TypedReferenceTests, TypedRoundCamTests, TypedRecoveryTests):
        suite.addTests(loader.loadTestsFromTestCase(case))
    suite.addTest(TypedReadCountTests("test_single_publication_reads_the_drawing_fifteen_times"))
    return suite
