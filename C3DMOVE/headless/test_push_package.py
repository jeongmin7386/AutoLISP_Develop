"""Exercise the rendered R8 package with the existing AutoCAD loader fixture."""
from codecs import BOM_UTF8
from unittest import TestCase
from unittest.mock import patch

import test_jog_loader as host
from lisp import Runtime, Sym, TRUE
from build_push import (CORE, LOADER, PRODUCT, JOG_DLL, JOG_FUNCTIONS, COLLISION_DLL,
                        COLLISION_FUNCTIONS, render_push)
from samples.package_push import FIXTURES, PACKAGE, _symbols


class PushPackageTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = render_push()
        cls.core = Runtime(cls.files[CORE])
        cls.lines = cls.files[CORE].decode("utf-8-sig").splitlines()

    def setUp(self):
        # Simulate a session with both R7 DLLs and its saved path still present.
        self.enterContext(patch.multiple(host, CORE=CORE, LOADER=LOADER,
                                         PRODUCT=PRODUCT, orbit_core=lambda: self.core))
        fixture = self.fixture = host.JogLoaderTests()
        fixture.files, fixture.lines = self.files, self.lines
        fixture.setUp()
        fixture.available.update(host.JOG_FUNCTIONS)
        fixture.exported = set(JOG_FUNCTIONS)
        fixture.jog = fixture.root + "/native2022/" + JOG_DLL
        fixture.paths.add(fixture.jog)
        fixture.info.return_value = ["C3D_JOG_18", "ACAD2022", "L27-R8"]
        fixture.vm.globals["c3d_jog_info_18"] = fixture.info
        fixture.ci = set(COLLISION_FUNCTIONS)
        fixture.collision = fixture.root + "/native2022/" + COLLISION_DLL
        fixture.paths.add(fixture.collision)
        self.vm = fixture.vm
        self.vm.globals["*c3d-l27-r7-file*"] = "D:/previous/C3D_Core_1_86_2_L27_R7.lsp"

    def field(self, name):
        return self.vm.call("c3d-get", Sym(name), self.vm.globals["*c3d-jm-loader-status*"])

    def test_release_names_markers_and_native_functions(self):
        self.assertEqual(PACKAGE, "C3DMOVE-L27-Jog2022-R8")
        self.assertEqual(set(self.files), {"C3D_Core_1_86_2_L27_R8.lsp", "C3D_Load_1_86_2_L27_R8.lsp"})
        self.assertEqual(FIXTURES, ("C3DEX01_SLIDER.dxf", "C3DEX06_COVER.dxf", "C3DEX07_PUSH.dxf"))
        for data in self.files.values():
            self.assertTrue(data.startswith(BOM_UTF8))
            self.assertEqual(data.count(b"\r\n"), len(data.splitlines()))
        self.assertEqual(self.lines[1], ";;; C3D-PACKAGE 1.86.2-COLLISION-R8 LOADER=27 INPUT-ABI=18")
        self.assertEqual(self.lines[-1], ";;; C3D-PACKAGE-END 1.86.2-COLLISION-R8 LOADER=27")
        self.assertEqual(self.core.globals["*c3d-jb-loaded-product*"], PRODUCT)
        self.assertEqual(_symbols(self.files[CORE]), JOG_FUNCTIONS | COLLISION_FUNCTIONS)
        self.assertNotIn(b"C3D_Collision_5.dll", self.files[CORE])
        self.assertNotIn(b"C3D_JogInput_17.dll", self.files[LOADER])
        self.assertIn(b"DLL v18", self.files[CORE])
        self.assertIn(b"DLL 18]", self.files[LOADER])
        for fn in ("c:c3dpush", "c:c3dpushprep", "c:c3dpushtest", "c:c3dmoveprep", "c:c3dbisecttest",
                   "c3d-r7-bisect", "c3d-r7-preview", "c3d-r8-start", "c3d-r8-preview",
                   "c3d-r8-check", "c3d-r8-solve"):
            self.assertIn(fn, self.core.functions)
            self.assertIn(fn.encode(), self.files[LOADER].lower())

    def test_example_07_finds_the_r8_loader_and_loads_both_new_dlls(self):
        f = self.fixture
        f.dialog = None
        f.vars.update(DWGNAME="C3DEX07_PUSH.dxf", DWGPREFIX=f.root + "/")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        f.pick.assert_not_called()
        f.info.assert_called_once_with()
        self.assertEqual(f.requested, [f.root + "/native2022/C3D_JogInput_18.dll",
                                       f.root + "/native2022/C3D_Collision_6.dll"])
        self.assertIn("[C3D L27-R8] JOG=READY / COLLISION=READY", "".join(f.output))

    def test_v5_cannot_supply_missing_v6_box_check(self):
        f = self.fixture
        f.ci.remove("C3D_CI22_BOX_6")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertEqual(self.field("core"), "READY")
        self.assertEqual(self.field("jog"), "READY")
        self.assertEqual(self.field("collision-dll"), "UNAVAILABLE")

    def test_r7_input_protocol_cannot_satisfy_the_r8_loader(self):
        self.fixture.info.return_value = ["C3D_JOG_18", "ACAD2022", "L27-R7"]
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertEqual(self.field("jog"), "UNAVAILABLE")
        self.assertEqual(self.field("collision-dll"), "READY")
        self.assertIn("JOG_PROTOCOL_MISMATCH", self.field("jog-error"))

    def test_r7_cannot_supply_missing_boundary_export(self):
        self.fixture.exported.remove("C3D_PV_BOUNDARY_18")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIn("C3D_PV_BOUNDARY_18", self.field("jog-error").upper())
        self.fixture.info.assert_not_called()

    def test_missing_push_command_blocks_the_loader(self):
        self.vm.globals["c3d-jm-command-p"] = lambda name: None if name == "c:c3dpushprep" else TRUE
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("c:c3dpushprep", self.field("core-error"))
        self.assertFalse(self.fixture.requested)

    def test_previous_core_rejected_even_with_matching_jog_abi(self):
        old = self.vm.globals["*c3d-l27-r7-file*"]
        self.assertIsNone(self.vm.call("c3d-jm-product-file-p", old))
        self.fixture.lines = list(self.lines)
        self.fixture.lines[1] = self.lines[1].replace("R8", "R7")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_HEADER_MISMATCH", "".join(self.fixture.output))
        self.assertFalse(self.fixture.requested)
