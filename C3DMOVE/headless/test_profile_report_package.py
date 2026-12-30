"""Test R19M with the real sibling loader and the unchanged native modules."""
from codecs import BOM_UTF8
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from zipfile import ZipFile

import test_jog_loader as host
from lisp import Runtime, Sym, TRUE
import build_profile_first as previous
import build_profile_report as report
from samples import package as archives


class ProfileReportPackageTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = previous.render_profile_first()
        with patch.object(previous, "render_profile_first", return_value=cls.base):
            cls.files = report.render_profile_report()
        cls.core = Runtime(cls.files[report.CORE])
        cls.lines = report._lf(cls.files[report.CORE]).splitlines()

    def setUp(self):
        self.enterContext(patch.multiple(host, CORE=report.CORE, LOADER=report.LOADER,
                                         PRODUCT=report.PRODUCT, orbit_core=lambda: self.core))
        f = self.fixture = host.JogLoaderTests()
        f.files, f.lines = self.files, self.lines
        f.setUp()
        f.exported, f.ci = set(previous.JOG_FUNCTIONS), set(previous.COLLISION_FUNCTIONS)
        f.jog = f.root + "/native2022/C3D_JogInput_25.dll"
        f.collision = f.root + "/native2022/C3D_Collision_13.dll"
        f.paths.update((f.jog, f.collision))
        f.info.return_value = ["C3D_JOG_25", "ACAD2022", "L27-R19"]
        self.vm = f.vm
        self.vm.globals["c3d_jog_info_25"] = f.info
        self.vm.globals["*c3d-l27-r19l-file*"] = "D:/previous/" + previous.CORE

    def field(self, key):
        return self.vm.call("c3d-get", Sym(key), self.vm.globals["*c3d-jm-loader-status*"])

    def test_new_product_preserves_original_native_protocols(self):
        self.assertEqual(set(self.files), {"C3D_Core_1_86_2_L27_R19M.lsp", "C3D_Load_1_86_2_L27_R19M.lsp"})
        self.assertEqual(self.lines[1], ";;; C3D-PACKAGE 1.86.2-COLLISION-R19M LOADER=27 INPUT-ABI=25")
        self.assertEqual(self.lines[-1], ";;; C3D-PACKAGE-END 1.86.2-COLLISION-R19M LOADER=27")
        self.assertEqual(self.core.globals["*c3d-jb-loaded-product*"], report.PRODUCT)
        self.assertEqual(report.JOG_INFO, ("C3D_JOG_25", "ACAD2022", "L27-R19"))
        self.assertEqual(report._symbols(self.files[report.CORE]), previous.JOG_FUNCTIONS | previous.COLLISION_FUNCTIONS)
        self.assertIn(b"C3D_Collision_13.dll", self.files[report.CORE])
        self.assertIn(b"C3D_JogInput_25.dll", self.files[report.LOADER])
        for data in self.files.values():
            self.assertTrue(data.startswith(BOM_UTF8))
            self.assertEqual(data.count(b"\r\n"), len(data.splitlines()))
            for stale in (b"_L27_R19L.lsp", b"1.86.2-COLLISION-R19L", b"*c3d-l27-r19l-file*",
                          b"C3DEX19D_FLAT.DXF", b"C3DEX19D_LIGHT.dxf"):
                self.assertNotIn(stale, data)

    def test_loader_checks_all_new_and_previous_functions(self):
        old = report._required(self.base[previous.LOADER])
        new = report._required(self.files[report.LOADER])
        helpers = {name.encode() for name in self.core.functions if name.startswith("c3d-r19m-")}
        self.assertEqual(helpers, {b"c3d-r19m-report"})
        self.assertTrue({b"c3d-r19l-report", b"c3d-r19c-commit", b"c3d-r19j-look", b"c3d-r19i-check", b"c3d-r19h-source", b"c3d-r19e-still-p", b"c3d-r19d-ledger-link", b"c3d-r19b-track", b"c3d-r19b-start", b"c3d-profilep-fixture"} <= old)
        self.assertEqual(old | helpers, new)
        for name in new:
            self.assertIn(name.decode(), self.core.functions)

    def test_no_line_is_longer_than_autocad_has_read(self):
        # R19G loaded in AutoCAD 2022 with a loader line of 3,859 bytes.
        for data in self.files.values():
            self.assertLess(max(map(len, data.splitlines())), 3859)

    def test_render_rejects_unpatched_or_duplicated_functions(self):
        with patch("report_patch.wire_report", side_effect=lambda s: s) as wire:
            with self.assertRaisesRegex(ValueError, "its report function"):
                report._scripts(self.base)
            wire.assert_called_once_with(report._lf(self.base[previous.CORE]))
        duplicate = "".join(f"(defun {name} () nil)\n" for name in (*report.REPORT_REQUIRED, "c3d-r19m-report"))
        with patch("report_patch.wire_report", side_effect=lambda s: s.replace(
                "(setq *c3d-jb-loaded-product*", duplicate + "(setq *c3d-jb-loaded-product*", 1)):
            with self.assertRaisesRegex(ValueError, "duplicated.*c3d-r19m-report"):
                report._scripts(self.base)

    def test_roller_still_resolves_sibling_without_writes(self):
        f = self.fixture
        f.dialog = None
        f.vars.update(DWGNAME="C3DEX19B_ROLLER.dxf", DWGPREFIX=f.root + "/")
        writes = Mock()
        self.vm.globals.update({"c3d_ci22_sample_13": writes, "c3d_ci22_builder_13": writes})
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        f.pick.assert_not_called()
        writes.assert_not_called()
        self.assertEqual(f.requested, [f.jog, f.collision])
        self.assertIn("[C3D L27-R19M] JOG=READY / COLLISION=READY", "".join(f.output))
        self.assertIn("19·19B·19C·19D 준비 C3DPROFILEPREP", "".join(f.output))
        for symbol in f.ci:
            with self.subTest(missing=symbol):
                f.available.remove(symbol)
                self.assertIsNone(self.vm.call("c3d-ci22-ready"))
                f.available.add(symbol)

    def test_all_24_models_resolve_without_manual_selection(self):
        f = self.fixture
        f.dialog = None
        self.assertEqual(len(set(report.FIXTURES)), 24)
        self.assertEqual(report.FIXTURES, previous.FIXTURES)
        self.assertEqual(report.ROLLER, "C3DEX19B_ROLLER.dxf")
        for drawing in report.FIXTURES:
            with self.subTest(drawing=drawing):
                f.vars.update(DWGNAME=drawing, DWGPREFIX=f.root + "/")
                self.assertEqual(self.vm.call("c3d-jm-adjacent"), ["EXAMPLE", f.core])
        f.pick.assert_not_called()

    def test_r19l_session_reuses_both_dlls_and_keeps_the_old_path(self):
        f = self.fixture
        f.available.update(f.exported | f.ci)
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("APPLOAD")
        f.info.assert_called_once_with()
        self.assertFalse(f.requested)
        self.assertEqual(self.field("collision-dll"), "READY")
        self.assertEqual(self.vm.globals["*c3d-l27-r19m-file*"], f.core)
        self.assertEqual(self.vm.globals["*c3d-l27-r19l-file*"], "D:/previous/" + previous.CORE)

    def test_missing_native_sampleat_keeps_collision_unavailable(self):
        self.fixture.ci.remove("C3D_CI22_SAMPLEAT_13")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIsNone(self.vm.call("c3d-ci22-ready"))
        self.assertEqual(self.field("collision-dll"), "UNAVAILABLE")
        self.assertEqual(self.field("jog"), "READY")

    def test_missing_function_prevents_module_loading(self):
        self.vm.globals["c3d-jm-command-p"] = lambda fn: None if fn == "c3d-r19m-report" else TRUE
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("c3d-r19m-report", self.field("core-error"))
        self.assertFalse(self.fixture.requested)

    def test_lisp_revision_is_not_the_native_input_tag(self):
        self.fixture.info.return_value = ["C3D_JOG_25", "ACAD2022", "L27-R19M"]
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIn("JOG_PROTOCOL_MISMATCH", self.field("jog-error"))

    def test_r19l_core_rejected_even_when_renamed(self):
        f = self.fixture
        self.assertIsNone(self.vm.call("c3d-jm-product-file-p", f.root + "/" + previous.CORE))
        f.lines = list(self.lines)
        f.lines[1] = f.lines[1].replace("R19M", "R19L")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_HEADER_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_previous_loader_cannot_supply_a_missing_sibling(self):
        f = self.fixture
        f.paths.remove(f.loader)
        f.paths.add(f.root + "/" + previous.LOADER)
        f.pick.side_effect = None
        f.pick.return_value = f.root + "/" + previous.LOADER
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertEqual(f.pick.call_args.args[1], report.LOADER)
        self.assertFalse(f.requested)

    def test_truncated_core_blocks_module_loading(self):
        f = self.fixture
        sizes = {f.loader: len(self.files[report.LOADER]), f.core: len(self.files[report.CORE]) - 1}
        self.vm.globals["vl-file-size"] = sizes.get
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_SIZE_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_full_archive_changes_only_lisp_guide_and_source_heading(self):
        native = report.ROOT / ".build/out"
        with patch.object(previous, "render_profile_first", return_value=self.base):
            if not all((native / dll).is_file() for dll in (report.JOG_DLL, report.COLLISION_DLL)):
                with self.assertRaises(FileNotFoundError):
                    report.package_files()
                return
            original = previous.package_files()
        with patch.object(previous, "package_files", return_value=original.copy()):
            parts = report.package_files()
        self.assertEqual({name for name in parts if name.endswith(".lsp")}, set(self.files))
        self.assertEqual({name for name in parts if name.endswith(".dll")},
                         {"native2022/C3D_JogInput_25.dll", "native2022/C3D_Collision_13.dll"})
        self.assertEqual({name for name in parts if name.endswith(".dxf")},
                         set(previous.FIXTURES) | {report.ROLLER_LIGHT})
        self.assertEqual(len(report.FIXTURES), 24)
        unchanged = set(original) - {previous.CORE, previous.LOADER, "START_HERE.txt", "Source/BUILD.txt"}
        self.assertEqual(set(parts), unchanged | {report.CORE, report.LOADER, "START_HERE.txt", "Source/BUILD.txt",
                                                  report.ROLLER_LIGHT})
        self.assertEqual(parts[report.ROLLER_LIGHT], (report.ROOT / "samples" / report.ROLLER_LIGHT).read_bytes())
        for name in unchanged:
            self.assertEqual(parts[name], original[name], name)
        build = parts["Source/BUILD.txt"]
        self.assertEqual(build, original["Source/BUILD.txt"].replace(b"4.8 / R19L", b"4.8 / R19M"))
        self.assertIn(b"-p:JogR19=true", build)
        self.assertIn(b"-p:CollisionR19B=true", build)
        self.assertIn(b"C3D_JOG_25 / ACAD2022 / L27-R19", build)
        for name, data in self.files.items():
            self.assertEqual(parts[name], data)
        guide = (report.ROOT / "samples/JOG_2022_R19M.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(parts["START_HERE.txt"].decode("utf-8-sig").replace("\r\n", "\n"), guide)
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            root = workspace / "C3DMOVE"
            root.mkdir()
            prior = workspace / previous.ROLLER
            prior.write_bytes(b"existing user model")
            with patch.multiple(report, ROOT=root, DIST=root / "dist"), \
                    patch.object(archives, "DIST", root / "dist"), \
                    patch.object(report, "package_files", return_value=parts), patch("builtins.print"):
                archive = report.package()
            self.assertEqual(archive, root / "dist/C3DMOVE_R19M.zip")
            with ZipFile(archive) as bundle:
                self.assertIsNone(bundle.testzip())
                self.assertEqual(bundle.namelist(), list(parts))
                for name, data in parts.items():
                    self.assertEqual(bundle.read(name), data, name)
            self.assertEqual((workspace / "C3DMOVE_R19M.zip").read_bytes(), archive.read_bytes())
            self.assertEqual((workspace / "C3DMOVE_R19M_START.txt").read_bytes(), parts["START_HERE.txt"])
            self.assertEqual(list(workspace.glob("*.dxf")), [prior])
            self.assertEqual(prior.read_bytes(), b"existing user model")
