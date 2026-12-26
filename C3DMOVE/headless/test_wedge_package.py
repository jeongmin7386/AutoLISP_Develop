"""Exercise the R10 loader with R9 loaded and validate the in-memory release."""
from codecs import BOM_UTF8
from unittest import TestCase
from unittest.mock import patch

import test_jog_loader as host
from lisp import Runtime, Sym, TRUE
import build_chain as r9
import build_wedge as r10


class WedgePackageTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = r10.render_wedge()
        cls.core = Runtime(cls.files[r10.CORE])
        cls.lines = cls.files[r10.CORE].decode("utf-8-sig").splitlines()

    def setUp(self):
        self.enterContext(patch.multiple(host, CORE=r10.CORE, LOADER=r10.LOADER,
                                         PRODUCT=r10.PRODUCT, orbit_core=lambda: self.core))
        f = self.fixture = host.JogLoaderTests()
        f.files, f.lines = self.files, self.lines
        f.setUp()
        f.available.update(r9.JOG_FUNCTIONS | r9.COLLISION_FUNCTIONS)
        f.exported = set(r10.JOG_FUNCTIONS)
        f.jog = f.root + "/native2022/" + r10.JOG_DLL
        f.collision = f.root + "/native2022/" + r10.COLLISION_DLL
        f.paths.update((f.jog, f.collision))
        f.ci = set(r10.COLLISION_FUNCTIONS)
        f.info.return_value = ["C3D_JOG_20", "ACAD2022", "L27-R10"]
        self.vm = f.vm
        self.vm.globals["c3d_jog_info_20"] = f.info
        self.vm.globals["*c3d-l27-r9-file*"] = "D:/previous/" + r9.CORE

    def field(self, name):
        return self.vm.call("c3d-get", Sym(name), self.vm.globals["*c3d-jm-loader-status*"])

    def test_r10_markers_and_all_three_push_paths_are_registered(self):
        self.assertEqual(set(self.files), {"C3D_Core_1_86_2_L27_R10.lsp", "C3D_Load_1_86_2_L27_R10.lsp"})
        self.assertEqual(self.lines[1], ";;; C3D-PACKAGE 1.86.2-COLLISION-R10 LOADER=27 INPUT-ABI=20")
        self.assertEqual(self.lines[-1], ";;; C3D-PACKAGE-END 1.86.2-COLLISION-R10 LOADER=27")
        self.assertEqual(self.core.globals["*c3d-jb-loaded-product*"], r10.PRODUCT)
        for data in self.files.values():
            self.assertTrue(data.startswith(BOM_UTF8))
            self.assertEqual(data.count(b"\r\n"), len(data.splitlines()))
            self.assertNotIn(b"C3D_JogInput_19.dll", data)
            self.assertNotIn(b"C3D_Collision_6.dll", data)
        self.assertIn(b"DLL 20]", self.files[r10.LOADER])
        self.assertIn(b"DLL v20", self.files[r10.CORE])
        self.assertEqual(len(r10.COLLISION_FUNCTIONS), 8)
        self.assertEqual(r10._symbols(self.files[r10.CORE]), r10.JOG_FUNCTIONS | r10.COLLISION_FUNCTIONS)
        for name in ("c3d-ci22-ready", "c3d-ci22-load", "c:c3dwedgetest", "c:c3dwedgeprep",
                     "c3d-r10-start", "c3d-r10-preview", "c3d-r10-check", "c3d-r10-ramp",
                     "c3d-r10-solve", "c3d-r10-verify-pair", "c:c3dchainprep",
                     "c:c3dchaintest", "c3d-r9-solve", "c3d-r9-preview", "c3d-r9-verify-pair",
                     "c:c3dpushprep", "c:c3dpushtest", "c3d-r8-solve", "c3d-r8-preview"):
            self.assertIn(name, self.core.functions)
            self.assertIn(name.encode(), self.files[r10.LOADER].lower())

    def test_09_resolves_siblings_and_loads_both_new_dlls(self):
        f = self.fixture
        f.dialog = None
        f.vars.update(DWGNAME="C3DEX09_WEDGE.dxf", DWGPREFIX=f.root + "/")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        f.pick.assert_not_called()
        self.assertEqual(f.requested, [f.root + "/native2022/C3D_JogInput_20.dll",
                                       f.root + "/native2022/C3D_Collision_7.dll"])
        self.assertIn("[C3D L27-R10] JOG=READY / COLLISION=READY", "".join(f.output))
        self.assertIn("C3DWEDGEPREP", "".join(f.output))
        self.assertIn("C3DWEDGETEST", "".join(f.output))
        for symbol in r10.COLLISION_FUNCTIONS:
            with self.subTest(missing=symbol):
                f.available.remove(symbol)
                self.assertIsNone(self.vm.call("c3d-ci22-ready"))
                f.available.add(symbol)

    def test_08_resolves_same_release_and_reuses_ready_dlls(self):
        f = self.fixture
        f.dialog = None
        f.vars.update(DWGNAME="C3DEX08_CHAIN.dxf", DWGPREFIX=f.root + "/")
        f.available.update(r10.JOG_FUNCTIONS | r10.COLLISION_FUNCTIONS)
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        self.assertFalse(f.requested)
        self.assertEqual(self.field("jog"), "READY")
        self.assertEqual(self.field("collision-dll"), "READY")

    def test_all_previous_collision_operations_do_not_cover_missing_ramp(self):
        self.fixture.ci.remove("C3D_CI22_RAMP_7")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIsNone(self.vm.call("c3d-ci22-ready"))
        self.assertEqual(self.field("collision-dll"), "UNAVAILABLE")
        self.assertEqual(self.field("jog"), "READY")

    def test_r9_cannot_supply_missing_boundary_export(self):
        self.fixture.exported.remove("C3D_PV_BOUNDARY_20")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIn("C3D_PV_BOUNDARY_20", self.field("jog-error").upper())
        self.fixture.info.assert_not_called()

    def test_wrong_info_tag_does_not_authorize_movement(self):
        self.fixture.info.return_value = ["C3D_JOG_20", "ACAD2022", "L27-R9"]
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIn("JOG_PROTOCOL_MISMATCH", self.field("jog-error"))

    def test_missing_ramp_validation_prevents_native_load(self):
        self.vm.globals["c3d-jm-command-p"] = lambda fn: None if fn == "c3d-r10-ramp" else TRUE
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("c3d-r10-ramp", self.field("core-error"))
        self.assertFalse(self.fixture.requested)

    def test_previous_core_cannot_replace_r10(self):
        old = self.vm.globals["*c3d-l27-r9-file*"]
        self.assertIsNone(self.vm.call("c3d-jm-product-file-p", old))
        self.fixture.lines = list(self.lines)
        self.fixture.lines[1] = self.lines[1].replace("R10", "R9")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_HEADER_MISMATCH", "".join(self.fixture.output))
        self.assertFalse(self.fixture.requested)

    def test_in_memory_release_members_and_build_identity(self):
        self.assertEqual(r10.PACKAGE, "C3DMOVE-L27-Jog2022-R10")
        modules = {"C3D_JogInput_20.dll", "C3D_Collision_7.dll"}
        native = r10.ROOT / ".build/out"
        with patch.object(r10, "render_wedge", return_value=dict(self.files)):
            # Python verification also runs on clean checkouts before compilation.
            if not all((native / name).is_file() for name in modules):
                with self.assertRaises(FileNotFoundError):
                    r10.package_files()
                return
            parts = r10.package_files()
        self.assertEqual({p for p in parts if p.endswith(".dll")},
                         {"native2022/" + name for name in modules})
        for name in modules:
            self.assertEqual(parts["native2022/" + name], (native / name).read_bytes())
        fixtures = {"C3DEX01_SLIDER.dxf", "C3DEX06_COVER.dxf", "C3DEX07_PUSH.dxf",
                    "C3DEX08_CHAIN.dxf", "C3DEX09_WEDGE.dxf"}
        self.assertEqual({p for p in parts if p.endswith(".dxf")}, fixtures)
        for name in fixtures:
            self.assertEqual(parts[name], (r10.ROOT / "samples" / name).read_bytes())
        guide = (r10.ROOT / "samples/JOG_2022_R10.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(parts["START_HERE.txt"].decode("utf-8-sig").replace("\r\n", "\n"), guide)
        self.assertIn(b"-p:JogR10=true", parts["Source/BUILD.txt"])
        self.assertIn(b"-p:CollisionR10=true", parts["Source/BUILD.txt"])
