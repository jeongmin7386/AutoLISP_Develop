"""Run the packaged R7 Lisp loop. Only the host and solver interfaces are mocked."""
from pathlib import PurePosixPath
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import Runtime, Sym, TRUE, cons
from support import orbit_core
from build_orbit import CORE, LOADER, PRODUCT, render_orbit


def record(**values):
    return [cons(Sym(k.replace("_", "-")), v) for k, v in values.items()]


class OrbitTests(TestCase):
    def setUp(self):
        self.vm = orbit_core()
        self.env = self.vm.globals
        self.vars = {"CVPORT": 2, "PERSPECTIVE": 0, "VIEWDIR": [0., 0., 1.],
                     "VIEWCTR": [17., 5., 0.], "VIEWSIZE": 40., "VIEWTWIST": 0.,
                     "TARGET": [0., 0., 0.], "UCSORG": [0., 0., 0.],
                     "UCSXDIR": [1., 0., 0.], "UCSYDIR": [0., 1., 0.]}
        self.enterContext(patch.dict(self.env, {"getvar": self.vars.get}))
        self.start = record(view=self.vm.call("c3d-m6c-view"), view_normal=self.vars["VIEWDIR"])
        self.vars["VIEWDIR"] = [0., -1., 0.]
        self.vars["VIEWCTR"] = [0., 0., 0.]
        self.vars["TARGET"] = [17., 5., 0.]
        self.proof = Mock(return_value=["ORBIT_VIEW", "t1", 3])
        self.source = Mock(return_value=TRUE)
        self.verify = Mock(return_value=[TRUE])
        self.confirm = Mock(return_value=TRUE)
        self.reanchor = Mock(return_value=[6., 0., 0.])
        self.recheck = Mock(return_value=TRUE)

        def abort():
            raise ValueError(self.vm._get(Sym("*dc-error*")))

        def catch(fn, args):
            return self.vm.call(fn, *(args or []))

        self.env.update({
            "exit": abort, "vl-princ-to-string": repr,
            "trans": lambda p, src, dst, *flags: self.vars["VIEWDIR"] if src == 2 else p,
            "*c3d-m6c-start-state*": self.start,
            "*c3d-g6b-context*": record(bodies=["A"]),
            "*c3d-jm-token*": "t1", "*c3d-pv-sequence*": 3, "*c3d-pv-active*": TRUE,
            "*c3d-pv-confirmed*": None, "*c3d-jm-diagnostic*": None,
            "*sm-g6-blocked*": None, "*sm-g6-written*": None,
            "*sm-g6-state*": record(last=record(model="model", poses="poses")),
            "*ci-mode*": "On", "*ci-accepted*": [3, "displayed"],
            "*c3d-ik-request*": record(part="A", origin=[0., 0., 0.], local=[0., 0., 0.]),
            "c3d-ik-scale": lambda *_: 1., "c3d-pv-environment": self.source,
            "c3d-ci-recheck": self.recheck, "c3d-g6u-verify": self.verify,
            "c3d_jog_orbit_17": self.proof, "c3d-pv-confirm": self.confirm,
            "c3d-jm-selected-point": self.reanchor,
            "vl-catch-all-apply": catch, "vl-catch-all-error-p": lambda _: None,
        })

    def field(self, data, key):
        return self.vm.call("c3d-get", Sym(key), data)

    def events(self, *events):
        self.env["c3d_jog_poll_17"] = Mock(side_effect=events)
        return self.vm.call("c3d-jm-events-run", ["READY", "t1", 0., [0., 0., 0.]])

    def test_resume_from_last_pose_after_camera_turn(self):
        result = self.events(["PAUSE", "t1", 10., "ORBIT"], ["PAUSE", "t1", 20., "ORBIT"],
                             ["PAUSE", "t1", 30., "RELEASE_INPUT"],
                             ["REBASE", "t1", 40., [3., 4., 0.], 0], ["CLICK", "t1", 50.])
        self.assertEqual(result, [TRUE])
        self.recheck.assert_called_once_with(["A"])
        self.source.assert_called_once_with()
        self.proof.assert_called_once_with("t1", 3)
        self.assertEqual(self.verify.call_count, 2)
        self.reanchor.assert_called_once_with("A", [0., 0., 0.])
        self.assertEqual(self.field(self.env["*c3d-m6c-start-state*"], "view-normal"), [0., -1., 0.])
        self.assertEqual(self.field(self.env["*c3d-jm-diagnostic*"], "orbit-count"), 1)
        self.assertEqual(self.env["*ci-accepted*"], [3, "displayed"])
        self.confirm.assert_called_once_with()

    def test_pause_without_rotation_never_adopts_a_view(self):
        self.events(["PAUSE", "t1", 1., "NAVIGATION"],
                    ["REBASE", "t1", 2., [0., 0., 0.], 0], ["CLICK", "t1", 3.])
        self.assertIs(self.env["*c3d-m6c-start-state*"], self.start)
        self.proof.assert_not_called()

    def test_pause_cannot_commit_without_rebase(self):
        with self.assertRaisesRegex(ValueError, "JOG_REBASE_REQUIRED"):
            self.events(["PAUSE", "t1", 10., "ORBIT"], ["CLICK", "t1", 12.])
        self.confirm.assert_not_called()

    def test_orbit_context_and_obstacle_must_still_match(self):
        for key, value in (("CVPORT", 3), ("UCSORG", [1., 0., 0.]), ("VIEWSIZE", 35.), ("PERSPECTIVE", 1)):
            with self.subTest(key=key), patch.dict(self.vars, {key: value}):
                with self.assertRaisesRegex(ValueError, "ORBIT_"):
                    self.vm.call("c3d-orbit-resume")
        self.recheck.side_effect = ValueError("COLLISION_SOURCE_CHANGED")
        with self.assertRaisesRegex(ValueError, "COLLISION_SOURCE_CHANGED"):
            self.vm.call("c3d-orbit-resume")
        self.proof.assert_not_called()
        self.assertIs(self.env["*c3d-m6c-start-state*"], self.start)

    def test_wrong_receipt_preserves_old_view(self):
        self.proof.return_value = ["ORBIT_VIEW", "t1", 2]
        with self.assertRaisesRegex(ValueError, "ORBIT_NOT_CONFIRMED"):
            self.vm.call("c3d-orbit-resume")
        self.assertIs(self.env["*c3d-m6c-start-state*"], self.start)

    def test_preflight_matches_orbit_core_only(self):
        files = render_orbit()
        loader = Runtime(files[LOADER])
        lines = files[CORE].decode("utf-8-sig").splitlines()
        loader.globals.update({
            "vl-filename-directory": lambda p: str(PurePosixPath(p).parent),
            "vl-filename-extension": lambda p: PurePosixPath(p).suffix,
            "vl-filename-base": lambda p: PurePosixPath(p).stem,
            "strcase": str.upper, "vl-file-size": lambda _: len(files[CORE]),
            "open": lambda *_: iter(lines), "read-line": lambda f: next(f, None),
            "close": lambda _: None, "vl-catch-all-apply": lambda fn, a: loader.call(fn, *a),
            "vl-catch-all-error-p": lambda _: None,
        })
        self.assertEqual(loader.call("c3d-jm-file-preflight", "/folder/"+CORE), [TRUE])
        self.assertIsNone(loader.call("c3d-jm-product-file-p", "/folder/C3D_Core_1_86_2_L27.lsp"))
        self.assertIn(PRODUCT, lines[1])
        self.assertEqual(self.vm.globals["*c3d-jb-loaded-product*"], PRODUCT)
