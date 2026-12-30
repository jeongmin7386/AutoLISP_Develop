"""Check R16 sibling lookup, the R12 input protocol and release contents."""
from codecs import BOM_UTF8
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

import test_jog_loader as host
from lisp import Runtime, Sym, TRUE
import build_mixed as r15
import build_lever as r16
from samples import package as archives


class LeverPackageTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.compiled = all((r15.ROOT / ".build/out" / dll).is_file()
                           for dll in (r15.JOG_DLL, r15.COLLISION_DLL))
        cls.base = r15.package_files() if cls.compiled else r15.render_mixed()
        with patch.object(r15, "render_mixed", return_value=cls.base):
            cls.files = r16.render_lever()
        cls.core = Runtime(cls.files[r16.CORE])
        cls.lines = cls.files[r16.CORE].decode("utf-8-sig").splitlines()

    def setUp(self):
        self.enterContext(patch.multiple(host, CORE=r16.CORE, LOADER=r16.LOADER,
                                         PRODUCT=r16.PRODUCT, orbit_core=lambda: self.core))
        f = self.fixture = host.JogLoaderTests()
        f.files, f.lines = self.files, self.lines
        f.setUp()
        f.exported, f.ci = set(r15.JOG_FUNCTIONS), set(r15.COLLISION_FUNCTIONS)
        f.jog = f.root + "/native2022/C3D_JogInput_23.dll"
        f.collision = f.root + "/native2022/C3D_Collision_8.dll"
        f.paths.update((f.jog, f.collision))
        f.info.return_value = ["C3D_JOG_23", "ACAD2022", "L27-R12"]
        self.vm = f.vm
        self.vm.globals["c3d_jog_info_23"] = f.info
        self.vm.globals["*c3d-l27-r15-file*"] = "D:/previous/" + r15.CORE

    def field(self, key):
        return self.vm.call("c3d-get", Sym(key), self.vm.globals["*c3d-jm-loader-status*"])

    def test_release_markers_preflight_and_r12a_diagnostics(self):
        self.assertEqual(set(self.files), {"C3D_Core_1_86_2_L27_R16.lsp", "C3D_Load_1_86_2_L27_R16.lsp"})
        self.assertEqual(self.lines[1], ";;; C3D-PACKAGE 1.86.2-COLLISION-R16 LOADER=27 INPUT-ABI=23")
        self.assertEqual(self.lines[-1], ";;; C3D-PACKAGE-END 1.86.2-COLLISION-R16 LOADER=27")
        self.assertEqual(self.core.globals["*c3d-jb-loaded-product*"], r16.PRODUCT)
        self.assertEqual(r16._symbols(self.files[r16.CORE]), r15.JOG_FUNCTIONS | r15.COLLISION_FUNCTIONS)
        self.assertIn("c3d-r12g-test-stage", self.core.functions)
        for data in self.files.values():
            self.assertTrue(data.startswith(BOM_UTF8))
            self.assertEqual(data.count(b"\r\n"), len(data.splitlines()))
            self.assertNotIn(b"_L27_R15.lsp", data)
            self.assertNotIn(b"*c3d-l27-r15-file*", data)
        loader = self.files[r16.LOADER].lower()
        for name in ("c:c3dlevertest", "c:c3dleverprep", "c:c3dleverset", "c3d-r16-solve",
                     "c3d-r16-start", "c3d-r16-run", "c3d-r16-layout", "c3d-r16-check",
                     "c3d-r16-preview", "c3d-r16-verify-pair", "c3d-r16-result",
                     "c3d-r16-commit-guard", "c3d-r16-guard",
                     "c:c3dmixedtest", "c:c3dmixedprep", "c:c3dmixedset", "c3d-r15-layout",
                     "c3d-r15-solve", "c3d-r15-verify-pair", "c:c3dmergetest", "c3d-r13-solve"):
            self.assertIn(name, self.core.functions)
            self.assertIn(name.encode(), loader)

    def test_example_15_resolves_loader_and_loads_the_r14_binaries(self):
        f = self.fixture
        f.dialog = None
        f.vars.update(DWGNAME="C3DEX15_LEVER.dxf", DWGPREFIX=f.root + "/")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        f.pick.assert_not_called()
        self.assertEqual(f.requested, [f.jog, f.collision])
        output = "".join(f.output)
        self.assertIn("[C3D L27-R16] JOG=READY / COLLISION=READY", output)
        for command in ("C3DLEVERTEST", "C3DLEVERPREP", "C3DLEVERSET", "C3DMIXEDTEST", "C3DMIXEDSET"):
            self.assertIn(command, output)

    def test_appload_reuses_ready_modules_without_changing_the_r15_path(self):
        f = self.fixture
        f.available.update(f.exported | f.ci)
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("APPLOAD")
        f.info.assert_called_once_with()
        self.assertFalse(f.requested)
        self.assertEqual(self.vm.globals["*c3d-l27-r16-file*"], f.core)
        self.assertEqual(self.vm.globals["*c3d-l27-r15-file*"], "D:/previous/" + r15.CORE)
        self.assertEqual(self.field("jog"), "READY")
        self.assertEqual(self.field("collision-dll"), "READY")

    def test_all_previous_examples_resolve_the_r16_sibling(self):
        f = self.fixture
        f.dialog = None
        for drawing in r15.FIXTURES:
            with self.subTest(drawing=drawing):
                f.vars.update(DWGNAME=drawing, DWGPREFIX=f.root + "/")
                self.assertEqual(self.vm.call("c3d-jm-adjacent"), ["EXAMPLE", f.core])
        f.pick.assert_not_called()

    def test_incomplete_collision_module_cannot_validate_a_lever(self):
        self.fixture.ci.remove("C3D_CI22_LEVER_8")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIsNone(self.vm.call("c3d-ci22-ready"))
        self.assertEqual(self.field("collision-dll"), "UNAVAILABLE")
        self.assertEqual(self.field("jog"), "READY")

    def test_unchanged_mixed_command_runs_all_previous_cases(self):
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.vm.call("c:c3dmixedtest")
        self.assertIn("[C3DMIXEDTEST] 가상 혼합 밀기 검사 24/24 통과", "".join(self.fixture.output))

    def test_native_revision_cannot_be_replaced_with_the_lisp_revision(self):
        self.fixture.info.return_value = ["C3D_JOG_23", "ACAD2022", "L27-R16"]
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIn("JOG_PROTOCOL_MISMATCH", self.field("jog-error"))

    def test_lever_check_is_required_before_loading_the_modules(self):
        self.vm.globals["c3d-jm-command-p"] = lambda fn: None if fn == "c3d-r16-check" else TRUE
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("c3d-r16-check", self.field("core-error"))
        self.assertFalse(self.fixture.requested)

    def test_lever_commit_guard_is_required_before_loading_the_modules(self):
        self.vm.globals["c3d-jm-command-p"] = lambda fn: None if fn == "c3d-r16-commit-guard" else TRUE
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("c3d-r16-commit-guard", self.field("core-error"))
        self.assertFalse(self.fixture.requested)

    def test_r15_core_is_rejected_even_when_renamed_to_match(self):
        f = self.fixture
        self.assertIsNone(self.vm.call("c3d-jm-product-file-p", f.root + "/" + r15.CORE))
        f.lines = list(self.lines)
        f.lines[1] = f.lines[1].replace("R16", "R15")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_HEADER_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_earlier_revisions_cannot_supply_an_r16_loader_or_core(self):
        previous = ("R1", "R2", "R3", "R4", "R5", "R6", "R6A", "R6B", "R6C", "R7",
                    "R8", "R9", "R10", "R10A", "R11", "R12", "R12A", "R13", "R14", "R15")
        for tag in previous:
            with self.subTest(revision=tag):
                path = self.fixture.core.replace("_R16.", "_" + tag + ".")
                old_loader = self.fixture.loader.replace("_R16.", "_" + tag + ".")
                self.fixture.paths.add(old_loader)
                self.assertIsNone(self.vm.call("c3d-jm-release-dir", old_loader))
                self.assertIsNone(self.vm.call("c3d-jm-product-file-p", path))
                stream = iter([self.lines[0], self.lines[1].replace("R16", tag)])
                readback = self.vm.call("c3d-jm-file-read", stream)
                self.assertEqual(self.vm.call("cdr", readback), "PACKAGE_HEADER_MISMATCH")

    def test_wrong_footer_prevents_loading_a_partially_updated_core(self):
        f = self.fixture
        f.lines = list(self.lines)
        f.lines[-1] = self.lines[-1].replace("R16", "R15")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_END_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_old_loader_is_not_used_to_resolve_a_missing_sibling(self):
        f = self.fixture
        f.paths.remove(f.loader)
        f.paths.add(f.root + "/" + r15.LOADER)
        f.pick.side_effect = None
        f.pick.return_value = f.root + "/" + r15.LOADER
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertEqual(f.pick.call_args.args[1], r16.LOADER)
        self.assertFalse(f.requested)

    def test_wrong_core_size_blocks_loading(self):
        f = self.fixture
        sizes = {f.loader: len(self.files[r16.LOADER]), f.core: len(self.files[r16.CORE]) - 1}
        self.vm.globals["vl-file-size"] = sizes.get
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_SIZE_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_full_release_and_workspace_copies_in_an_isolated_directory(self):
        if not self.compiled:
            with self.assertRaises(FileNotFoundError):
                r16.package_files()
            return
        previous = self.base
        with patch.object(r15, "package_files", return_value=previous):
            parts = r16.package_files()
        shared = set(previous) - {r15.CORE, r15.LOADER, "START_HERE.txt"}
        self.assertEqual(set(parts), shared | {r16.CORE, r16.LOADER, "START_HERE.txt", "C3DEX15_LEVER.dxf"})
        for name in shared:
            self.assertEqual(parts[name], previous[name], name)
        self.assertEqual({name for name in parts if name.endswith(".dll")},
                         {"native2022/C3D_JogInput_23.dll", "native2022/C3D_Collision_8.dll"})
        self.assertIn(b"-p:JogR12=true", parts["Source/BUILD.txt"])
        self.assertIn(b"-p:CollisionR14=true", parts["Source/BUILD.txt"])
        for name, data in self.files.items():
            self.assertEqual(parts[name], data)
        samples = r16.ROOT / "samples"
        guide = (samples / "JOG_2022_R16.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(parts["START_HERE.txt"].decode("utf-8-sig").replace("\r\n", "\n"), guide)
        self.assertEqual(parts["C3DEX15_LEVER.dxf"], (samples / "C3DEX15_LEVER.dxf").read_bytes())
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            root = workspace / "C3DMOVE"
            root.mkdir()
            with patch.multiple(r16, ROOT=root, DIST=root / "dist"), \
                    patch.object(archives, "DIST", root / "dist"), \
                    patch.object(r16, "package_files", return_value=parts), patch("builtins.print"):
                archive = r16.package()
            self.assertEqual(archive, root / "dist/C3DMOVE_R16.zip")
            with ZipFile(archive) as bundle:
                self.assertIsNone(bundle.testzip())
                self.assertEqual(bundle.namelist(), list(parts))
                for name, data in parts.items():
                    self.assertEqual(bundle.read(name), data, name)
            self.assertEqual((workspace / "C3DMOVE_R16.zip").read_bytes(), archive.read_bytes())
            self.assertEqual((workspace / "C3DEX15_LEVER.dxf").read_bytes(), parts[r16.EXAMPLE])
            self.assertEqual((workspace / "C3DMOVE_R16_START.txt").read_bytes(), parts["START_HERE.txt"])
