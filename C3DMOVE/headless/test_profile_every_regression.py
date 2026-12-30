"""Every case of the R19C commit, recovery, preview and preparation on R19K."""
from unittest import TestSuite
from unittest.mock import patch

import test_profile_fast as fast
import test_profile_fast_reads as reads
import test_profile_fast_recovery as recovery
import test_profile_fast_regression as regression
from lisp import Sym, TRUE
from onevery import OnEveryCore, every_core
from test_collision import record


class EveryPublishTests(OnEveryCore, fast.SinglePublishTests):
    pass


class EveryFailureTests(OnEveryCore, recovery.FastPublishTests):
    def reframe(self, **changes):
        """The owned frame with other records in it, and the context that agrees with them."""
        context, frame = (dict(self.pair(row) for row in rows) for rows in (self.g["*c3d-g6b-context*"], self.frame))
        self.frame = record(**{**frame, **changes})
        same = {key: changes[key] for key in ("start", "last") if key in changes}
        self.g["*c3d-g6b-context*"] = record(**{**context, **same, "frame": self.frame})

    def test_a_frame_starts_from_the_closed_record_that_it_replaces(self):
        put = lambda key, value, rows: self.call("c3d-put", Sym(key), value, rows)
        for label, change in (
                ("another start", lambda: dict(start=put("coordinates", [.6, 11.], self.source))),
                ("open last", lambda: dict.fromkeys(("start", "last"), put("open", TRUE, self.source))),
                ("last number", lambda: dict(zip(("start", "last", "next"), (
                    put("serial", n, rows) for n, rows in ((2147483645, self.source), (2147483645, self.source),
                                                           (2147483647, self.target))))))):
            with self.subTest(label=label):
                self.single()
                self.reframe(**change())
                with self.assertRaisesRegex(ValueError, "NATIVE_FRAME_CHANGED"):
                    self.publish()
                self.write.assert_not_called()

    def test_capture_admits_only_the_bound_closed_frame(self):
        """The kind of mechanism is no part of the frame any more. All other limits stay."""
        for label, mechanism in (("profile cam", TRUE), ("any other", None)):
            with self.subTest(label=label):
                self.single()
                self.g["c3d-r19-active"] = lambda mechanism=mechanism: mechanism
                self.assertEqual(self.publish(), TRUE)
                self.assertEqual(self.events, ["write", ("close", TRUE)])
        for label, options in (("unbound", {}), ("one-serial", dict(serial=2)), ("open-next", dict(opened=TRUE)),
                               ("unknown", dict(operation="PROFILE_OTHER"))):
            for mechanism in (TRUE, None):
                with self.subTest(label=label, profile=mechanism):
                    self.single(**options)
                    self.g["c3d-r19-active"] = lambda mechanism=mechanism: mechanism
                    if label == "unbound":
                        self.g["*r19c-single*"] = None
                    with self.assertRaisesRegex(ValueError, "NATIVE_FRAME_CHANGED"):
                        self.publish()
                    self.write.assert_not_called()


class EveryReadCountTests(OnEveryCore, reads.CommitReadCountTests):
    pass


class EveryAssemblyTests(OnEveryCore, regression.FastAssemblyTests):
    pass


class EveryPreparationTests(OnEveryCore, regression.FastPreparationTests):
    pass


class EveryLoopTests(OnEveryCore, regression.FastLoopTests):
    pass


class EveryStepFinishTests(OnEveryCore, regression.FastStepFinishTests):
    pass


class EveryReferenceTests(OnEveryCore, regression.FastReferenceTests):
    pass


class EveryRoundCamTests(OnEveryCore, regression.FastRoundCamTests):
    pass


class EveryRecoveryTests(regression.FastCancelRecoveryTests):
    @classmethod
    def setUpClass(cls):
        with patch.object(regression, "fast_core", every_core):
            super().setUpClass()


def load_tests(loader, tests, pattern):
    """The inherited drag cases run once, in EveryPublishTests."""
    suite = TestSuite()
    for case in (EveryPublishTests, EveryFailureTests, EveryAssemblyTests, EveryPreparationTests, EveryLoopTests,
                 EveryStepFinishTests, EveryReferenceTests, EveryRoundCamTests, EveryRecoveryTests):
        suite.addTests(loader.loadTestsFromTestCase(case))
    suite.addTest(EveryReadCountTests("test_single_publication_reads_the_drawing_fifteen_times"))
    return suite
