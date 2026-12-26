"""R12A is a complete Lisp update using the existing R12 native modules."""
from codecs import BOM_UTF8
from unittest import TestCase
from unittest.mock import patch

import test_jog_loader as host
from lisp import Runtime, Sym, TRUE
import build_branch as r12
import build_branch_fix as fix


class BranchFixPackageTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = r12.render_branch()
        cls.files = fix._scripts(cls.base)
        cls.core = Runtime(cls.files[fix.CORE])
        cls.lines = cls.files[fix.CORE].decode("utf-8-sig").splitlines()

    def setUp(self):
        self.enterContext(patch.multiple(host, CORE=fix.CORE, LOADER=fix.LOADER,
                                         PRODUCT=fix.PRODUCT, orbit_core=lambda: self.core))
        f = self.fixture = host.JogLoaderTests()
        f.files, f.lines = self.files, self.lines
        f.setUp()
        f.exported, f.ci = set(r12.JOG_FUNCTIONS), set(r12.COLLISION_FUNCTIONS)
        f.jog = f.root + "/native2022/C3D_JogInput_23.dll"
        f.collision = f.root + "/native2022/C3D_Collision_7.dll"
        f.paths.update((f.jog, f.collision))
        f.info.return_value = ["C3D_JOG_23", "ACAD2022", "L27-R12"]
        self.vm = f.vm
        self.vm.globals["c3d_jog_info_23"] = f.info
        self.vm.globals["*c3d-l27-r12-file*"] = "D:/previous/" + r12.CORE

    def test_full_package_keeps_all_native_modules_drawings_and_sources(self):
        self.assertEqual(fix.PACKAGE, "C3DMOVE_R12A")
        with patch.object(r12, "render_branch", side_effect=self.base.copy):
            # A clean source checkout has no compiled .NET binaries.
            if not all((r12.ROOT / ".build/out" / dll).is_file()
                       for dll in (r12.JOG_DLL, r12.COLLISION_DLL)):
                with self.assertRaises(FileNotFoundError):
                    fix.package_files()
                return
            original = r12.package_files()
            parts = fix.package_files()
        self.assertEqual({k for k in parts if k.lower().endswith(".lsp")},
                         {"C3D_Load_1_86_2_L27_R12A.lsp", "C3D_Core_1_86_2_L27_R12A.lsp"})
        self.assertEqual({k for k in parts if k.endswith(".dxf")}, set(r12.FIXTURES))
        self.assertEqual({k for k in parts if k.endswith(".dll")},
                         {"native2022/C3D_JogInput_23.dll", "native2022/C3D_Collision_7.dll"})
        unchanged = set(original) - {r12.CORE, r12.LOADER, "START_HERE.txt"}
        self.assertEqual(set(parts), unchanged | {fix.CORE, fix.LOADER, "START_HERE.txt"})
        for name in unchanged:
            self.assertEqual(parts[name], original[name], name)
        for name, data in self.files.items():
            self.assertEqual(parts[name], data)
        guide = parts["START_HERE.txt"].decode("utf-8-sig")
        for label in (fix.CORE, fix.LOADER, "[C3D L27-R12A] JOG=READY", "L27-R12입니다.",
                      "16/16", "항목 번호와 계산 단계"):
            self.assertIn(label, guide)
        self.assertNotIn(r12.LOADER, guide)
        self.assertNotIn(r12.CORE, guide)

    def test_updated_markers_and_original_input_protocol(self):
        self.assertEqual(self.lines[1], ";;; C3D-PACKAGE 1.86.2-COLLISION-R12A LOADER=27 INPUT-ABI=23")
        self.assertEqual(self.lines[-1], ";;; C3D-PACKAGE-END 1.86.2-COLLISION-R12A LOADER=27")
        self.assertEqual(self.core.globals["*c3d-jb-loaded-product*"], fix.PRODUCT)
        self.assertIn("c3d-r12g-test-stage", self.core.functions)
        self.assertEqual(r12._symbols(self.files[fix.CORE]), r12.JOG_FUNCTIONS | r12.COLLISION_FUNCTIONS)
        for data in self.files.values():
            self.assertTrue(data.startswith(BOM_UTF8))
            self.assertEqual(data.count(b"\r\n"), len(data.splitlines()))
            self.assertNotIn(b"_L27_R12.lsp", data)
            self.assertNotIn(b"*c3d-l27-r12-file*", data)

    def test_example_resolves_r12a_and_runs_corrected_virtual_cases(self):
        f = self.fixture
        f.dialog = None
        f.vars.update(DWGNAME="C3DEX11_BRANCH.dxf", DWGPREFIX=f.root + "/")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        f.pick.assert_not_called()
        self.assertEqual(f.requested, [f.jog, f.collision])
        self.assertIn("[C3D L27-R12A] JOG=READY / COLLISION=READY", "".join(f.output))
        self.vm.call("c:c3dbranchtest")
        self.assertIn("가상 분기 밀기 검사 16/16 통과", "".join(f.output))

    def test_appload_reuses_loaded_r12_dlls_and_updates_only_its_own_path(self):
        f = self.fixture
        f.available.update(f.exported | f.ci)
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("APPLOAD")
        f.info.assert_called_once_with()
        self.assertFalse(f.requested)
        self.assertEqual(self.vm.globals["*c3d-l27-r12a-file*"], f.core)
        self.assertEqual(self.vm.globals["*c3d-l27-r12-file*"], "D:/previous/" + r12.CORE)

    def test_lisp_revision_is_not_a_native_info_tag(self):
        self.fixture.info.return_value = ["C3D_JOG_23", "ACAD2022", "L27-R12A"]
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        status = self.vm.globals["*c3d-jm-loader-status*"]
        self.assertIn("JOG_PROTOCOL_MISMATCH", self.vm.call("c3d-get", Sym("jog-error"), status))

    def test_mixed_r12_core_is_rejected_before_loading(self):
        f = self.fixture
        self.assertIsNone(self.vm.call("c3d-jm-product-file-p", f.root + "/" + r12.CORE))
        f.lines = list(self.lines)
        f.lines[1] = f.lines[1].replace("R12A", "R12")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_HEADER_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)
