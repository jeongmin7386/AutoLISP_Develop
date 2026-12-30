"""Exercise prior profile, reference and round-cam scenarios in the R19B core.

These fixtures enter the Jog loop directly after discovery. No preview token
has been issued, so both ordinary preview and publication must use TRACK.
"""
from functools import lru_cache
from math import radians
from unittest import TestCase
from unittest.mock import Mock, patch

import support
import build_profile_perf as release
import test_profile_commit as commit
import test_profile_fix as fix
import test_profile_loop as loop
import test_profile_prep as prep
import test_spring_commit as spring
from lisp import Runtime, Sym, TRUE, cons
from profile_mock import custom, ellipse, prism, trilobe


@lru_cache(maxsize=1)
def perf_core():
    return Runtime(release.render_profile_perf()[release.CORE])


def bind_collision(test):
    # Move, never alias, the host doubles supplied by the older fixture.
    for key in tuple(test.g):
        if key.startswith("c3d_ci22_"):
            name = key.rsplit("_", 1)[0]+"_13"
            test.assertIn(name.upper(), release.COLLISION_FUNCTIONS)
            test.g[name] = test.g.pop(key)
    for method in ("prime", "sampleat"):
        test.g[f"c3d_ci22_{method}_13"] = Mock(
            side_effect=AssertionError("Preview token used outside c3d-ik-events"))
    test.assertIs(test.g, perf_core().globals)


class ProfileAssemblyRegressionTests(fix.ProfileFixTests):
    # Retain the original 18/18B/18C geometry, Dxf handles and reference
    # fixtures while the loaded product and the complete export list are new.
    def setUp(self):
        with patch.multiple(fix, fixed_core=perf_core, release=release):
            super().setUp()
        bind_collision(self)

    def load(self, roller, law=False):
        with patch.object(prep, "release", release.r19a):
            super().load(roller, law)

    def test_missing_preflight_dll_wrong_units_or_layout(self):
        for units, tab in ((1, 1), (4, 0)):
            self.host.vars.update(INSUNITS=units, TILEMODE=tab)
            self.assertIn(release.BLANK, self.build())
        self.host.vars.update(TILEMODE=1)
        self.names.remove(Sym("C3D_CI22_PREFLIGHT_13"))
        self.assertIn(release.COLLISION_DLL, self.build())
        self.preflight.assert_not_called()
        self.host.ask.assert_not_called()
        self.builder.assert_not_called()

    test_ellipse_prep = prep.ProfilePrepTests.test_ellipse_prep
    test_manual_shape_with_different_vertex_count = prep.ProfilePrepTests.test_manual_shape_with_different_vertex_count
    test_reject_wrong_assembly_and_legacy_commands = prep.ProfilePrepTests.test_reject_wrong_assembly_and_legacy_commands
    test_initial_separation_short_plate_and_obstructed_crest = prep.ProfilePrepTests.test_initial_separation_short_plate_and_obstructed_crest
    test_refuse_shape_replaced_during_undo = prep.ProfilePrepTests.test_refuse_shape_replaced_during_undo


def drawing_guides(filename):
    """Read the reference handles and thicknesses omitted by the solid fixture."""
    lines = (support.ROOT / "samples" / filename).read_text(encoding="utf-8-sig").splitlines()
    row, in_model = {}, False
    for tag, value in zip(lines[::2], lines[1::2], strict=True):
        code = int(tag)
        if code == 2 and value == "ENTITIES":
            in_model = True
        if not in_model:
            continue
        if code == 0:
            if row.get(0) in ("CIRCLE", "LINE"):
                yield row[5], [cons(0, row[0]), cons(8, row[8]), cons(39, float(row.get(39, 0.)))]
            if value == "ENDSEC":
                return
            row = {}
        row[code] = value


class Profile19PreparationTests(TestCase):
    """Use the shipped 19-series INSERTs and guides in the typed ledger host."""
    invoke = prep.ProfilePrepTests.invoke
    prepared = prep.ProfilePrepTests.prepared
    use_typed_ledger = prep.ProfilePrepTests.use_typed_ledger

    def setUp(self):
        with patch.multiple(prep, profile_core=perf_core, release=release):
            prep.ProfilePrepTests.setUp(self)
        bind_collision(self)

    def load(self, roller, light=False):
        filename = release.ROLLER if roller else release.LIGHT if light else release.EXAMPLE
        self.env.entities, self.children, model = prep.fixture(filename)
        self.assertEqual(model, ["34", "3B", "3E"])
        self.assertEqual(self.children, {"C3DEX18_CAM": "33",
                                        "C3DEX18_ROLLER" if roller else "C3DEX18_FLAT": "3A"})
        guides = dict(drawing_guides(filename))
        self.assertEqual(guides, {handle: [cons(0, kind), cons(8, "C3D_GUIDE"), cons(39, 0.)]
                                  for handle, kind in (("40", "CIRCLE"), ("41", "LINE"))})
        self.env.entities.update(guides)
        self.host.selection = list(reversed([*model, *guides]))

        # The native PRISM packet uses the generator's custom support law.
        # The 4-degree comparator keeps the same rise and dwell endpoints.
        points = custom(90 if light else 360)
        self.packet = prism(points)
        xs, ys, _ = zip(*points)
        self.cylinders = {}
        self.boxes = {"3E"}
        if roller:
            self.cylinders["3B/3A"] = ["CYLINDER", [0., 13., 0.], [0., 13., 10.], 3.]
            follower = ["3B/3A", [-3., 10., 0.], [3., 16., 10.]]
        else:
            self.boxes.add("3B/3A")
            follower = ["3B/3A", [-16., 10., 0.], [16., 14., 10.]]
        self.host.scene = ["OK", len(guides), follower, ["3E", [-10., 25., 0.], [10., 27., 10.]],
                           ["34/33", [min(xs), min(ys), 0.], [max(xs), max(ys), 10.]]]
        self.host.scan.return_value = self.host.scene

    def register(self, kind, y, count):
        self.prepared(kind, y, y+4.)
        self.assertEqual(self.field(self.g["*ci-source*"], "REFERENCE-COUNT"), 2)
        self.assertEqual(len(self.g["*ci-bodies*"]), 3)
        self.assertEqual(len(self.g["*r17-profile*"][6]), count)
        self.builder.assert_not_called()

    def test_19_flat_with_two_references(self):
        self.register("FLAT", 10., 360)

    def test_19b_roller_with_two_references(self):
        self.load(True)
        self.register("ROLLER", 13., 360)

    def test_19c_light_with_two_references(self):
        self.load(False, light=True)
        self.register("FLAT", 10., 90)


class ProfileLoopRegressionTests(loop.ProfileLoopTests):
    def setUp(self):
        with patch.object(support, "profile_core", perf_core):
            super().setUp()
        bind_collision(self)


class ProfileCommitRegressionTests(commit.ProfileCommitTests):
    def setUp(self):
        # The reopen test starts a second fixture using its original module's
        # class name. Its rediscovery and reverse stroke must also run on R19B.
        self.enterContext(patch.object(commit, "ProfileCommitTests", type(self)))
        with patch.object(support, "profile_core", perf_core):
            super().setUp()
        bind_collision(self)

    def check_commit_reads(self, kind, vertices):
        self.profile(kind, .24, vertices=vertices)
        self.read_prism.reset_mock()
        self.finish_input([loop.turn(50, .268)], "PUSH")
        self.frame(0, .268)
        self.read_prism.assert_not_called()
        capture = self.g["c3d-ci-capture"] = Mock(wraps=self.g["c3d-ci-capture"])
        # Even a matching preview key and a stale row for the exact displayed
        # angle cannot authorize a commit or suppress its fresh TRACK call.
        displayed = self.coordinates(self.proposed)[0]
        self.g.update({"*r19b-key*": "TRACK:"+"A"*32, "*r19b-preview*": TRUE,
                       "*r19b-points*": self.g["*r17-profile*"][6], "*r19b-radius*": self.radius,
                       "*r19-cache*": [TRUE, [displayed, "stale"]]})
        # publish() clears the reader counters at the confirmed click.
        self.publish(.268)
        self.assertEqual(capture.call_count, 2)
        self.read_prism.assert_called_once_with(loop.PATHS[0])
        self.assertNotIn(loop.PATHS[0], [c.args[0] for c in self.cylinder.call_args_list])
        self.assertLessEqual(self.track.call_count, 4)
        calls = [call.args for call in self.track.call_args_list]
        self.assertTrue(all(len(ring) == 360 and r == self.radius for ring, r, _ in calls))
        angles = [round(a, 9) for _, _, a in calls]
        self.assertIn(0., angles)
        self.assertIn(.24, angles)
        self.assertEqual(angles.count(.268), 1)

    def test_fresh_360_edge_ellipse_commit_bounds_full_ring_calls(self):
        self.check_commit_reads(loop.FLAT, ellipse(360))

    def test_fresh_360_edge_roller_commit_bounds_full_ring_calls(self):
        self.check_commit_reads(loop.ROLLER, trilobe(360))


class ProfileReferenceRegressionTests(fix.ProfileReferenceTests):
    def setUp(self):
        with patch.object(fix, "fixed_core", perf_core):
            super().setUp()
        bind_collision(self)

    def setup_count(self, count, start):
        self.profile(loop.FLAT, radians(start), vertices=custom(360), reference_count=count)
        source = self.g["*ci-source*"]
        self.assertEqual(self.get(source, "reference-count"), count)
        self.assertEqual(len(self.g["*ci-bodies*"]), 3)
        self.assertEqual(len(self.g["*r17-profile*"][6]), 360)
        self.raw = self.get(source, "raw")
        self.assertEqual(self.raw[:2], ["OK", count])
        self.assertEqual(len(self.raw), 5)
        self.g.pop("c3d-ci-capture")
        self.scan = Mock(return_value=[self.raw])
        self.g.update({"c3d_ci22_scan_13": self.scan, "c3d-ci22-ready": lambda: TRUE})
        bound = self.get(self.g["*c3d-g6b-context*"], "bodies")
        self.assertEqual(self.call("c3d-ci-capture", bound), source)
        self.scan.reset_mock()


class RoundCamCommitRegressionTests(spring.SpringCommitTests):
    def setUp(self):
        self.enterContext(patch.object(spring, "SpringCommitTests", type(self)))
        with patch.object(support, "spring_core", perf_core):
            super().setUp()
        for name in tuple(self.g):
            if name.startswith(("c3d_jog_", "c3d_pv_")) and name.endswith("_24"):
                self.g[name[:-2]+"25"] = self.g.pop(name)
        bind_collision(self)
        # A failed cylinder proof can now try to prove a prism. The same
        # round body is never a polygon and must still block publication.
        self.g["c3d_ci22_prism_13"] = Mock(return_value=None)
        self.g["c3d_ci22_track_13"] = Mock(side_effect=AssertionError("Round cam used TRACK"))
