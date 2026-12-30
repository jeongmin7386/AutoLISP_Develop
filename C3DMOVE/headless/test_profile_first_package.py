"""Test R19L with the real sibling loader and the unchanged native modules."""
from codecs import BOM_UTF8
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from zipfile import ZipFile

import test_jog_loader as host
from lisp import Runtime, Sym, TRUE
import build_profile_every as previous
import build_profile_first as first
from samples import package as archives


class ProfileFirstPackageTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = previous.render_profile_every()
        with patch.object(previous, "render_profile_every", return_value=cls.base):
            cls.files = first.render_profile_first()
        cls.core = Runtime(cls.files[first.CORE])
        cls.lines = first._lf(cls.files[first.CORE]).splitlines()

    def setUp(self):
        self.enterContext(patch.multiple(host, CORE=first.CORE, LOADER=first.LOADER,
                                         PRODUCT=first.PRODUCT, orbit_core=lambda: self.core))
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
        self.vm.globals["*c3d-l27-r19k-file*"] = "D:/previous/" + previous.CORE

    def field(self, key):
        return self.vm.call("c3d-get", Sym(key), self.vm.globals["*c3d-jm-loader-status*"])

    def test_new_product_preserves_original_native_protocols(self):
        self.assertEqual(set(self.files), {"C3D_Core_1_86_2_L27_R19L.lsp", "C3D_Load_1_86_2_L27_R19L.lsp"})
        self.assertEqual(self.lines[1], ";;; C3D-PACKAGE 1.86.2-COLLISION-R19L LOADER=27 INPUT-ABI=25")
        self.assertEqual(self.lines[-1], ";;; C3D-PACKAGE-END 1.86.2-COLLISION-R19L LOADER=27")
        self.assertEqual(self.core.globals["*c3d-jb-loaded-product*"], first.PRODUCT)
        self.assertEqual(first.JOG_INFO, ("C3D_JOG_25", "ACAD2022", "L27-R19"))
        self.assertEqual(first._symbols(self.files[first.CORE]), previous.JOG_FUNCTIONS | previous.COLLISION_FUNCTIONS)
        self.assertIn(b"C3D_Collision_13.dll", self.files[first.CORE])
        self.assertIn(b"C3D_JogInput_25.dll", self.files[first.LOADER])
        for data in self.files.values():
            self.assertTrue(data.startswith(BOM_UTF8))
            self.assertEqual(data.count(b"\r\n"), len(data.splitlines()))
            for stale in (b"_L27_R19K.lsp", b"1.86.2-COLLISION-R19K", b"*c3d-l27-r19k-file*",
                          b"C3DEX19D_FLAT.DXF", b"C3DEX19D_LIGHT.dxf"):
                self.assertNotIn(stale, data)

    def test_loader_checks_all_new_and_previous_functions(self):
        old = first._required(self.base[previous.LOADER])
        new = first._required(self.files[first.LOADER])
        helpers = {name.encode() for name in self.core.functions if name.startswith("c3d-r19l-")}
        self.assertEqual(helpers, {b"c3d-r19l-" + name for name in (
            b"typed-p", b"pair", b"exact", b"reconcile", b"match", b"ms", b"report")})
        self.assertTrue({b"c3d-r19k-report", b"c3d-r19c-commit", b"c3d-r19j-look", b"c3d-r19i-check", b"c3d-r19h-source", b"c3d-r19e-still-p", b"c3d-r19d-ledger-link", b"c3d-r19b-track", b"c3d-r19b-start", b"c3d-profilep-fixture"} <= old)
        self.assertEqual(old | helpers, new)
        for name in new:
            self.assertIn(name.decode(), self.core.functions)

    def test_no_line_is_longer_than_autocad_has_read(self):
        # R19G loaded in AutoCAD 2022 with a loader line of 3,859 bytes.
        for data in self.files.values():
            self.assertLess(max(map(len, data.splitlines())), 3859)

    def test_render_rejects_unpatched_or_duplicated_functions(self):
        with patch("first_patch.wire_first", side_effect=lambda s: s) as wire:
            with self.assertRaisesRegex(ValueError, "its start functions"):
                first._scripts(self.base)
            wire.assert_called_once_with(first._lf(self.base[previous.CORE]))
        duplicate = "".join(f"(defun {name} () nil)\n" for name in (*first.FIRST_REQUIRED, "c3d-r19l-report"))
        with patch("first_patch.wire_first", side_effect=lambda s: s.replace(
                "(setq *c3d-jb-loaded-product*", duplicate + "(setq *c3d-jb-loaded-product*", 1)):
            with self.assertRaisesRegex(ValueError, "duplicated.*c3d-r19l-report"):
                first._scripts(self.base)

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
        self.assertIn("[C3D L27-R19L] JOG=READY / COLLISION=READY", "".join(f.output))
        self.assertIn("19·19B·19C·19D 준비 C3DPROFILEPREP", "".join(f.output))
        for symbol in f.ci:
            with self.subTest(missing=symbol):
                f.available.remove(symbol)
                self.assertIsNone(self.vm.call("c3d-ci22-ready"))
                f.available.add(symbol)

    def test_all_24_models_resolve_without_manual_selection(self):
        f = self.fixture
        f.dialog = None
        self.assertEqual(len(set(first.FIXTURES)), 24)
        self.assertEqual(first.FIXTURES, previous.FIXTURES)
        self.assertEqual(first.ROLLER, "C3DEX19B_ROLLER.dxf")
        for drawing in first.FIXTURES:
            with self.subTest(drawing=drawing):
                f.vars.update(DWGNAME=drawing, DWGPREFIX=f.root + "/")
                self.assertEqual(self.vm.call("c3d-jm-adjacent"), ["EXAMPLE", f.core])
        f.pick.assert_not_called()

    def test_r19k_session_reuses_both_dlls_and_keeps_the_old_path(self):
        f = self.fixture
        f.available.update(f.exported | f.ci)
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("APPLOAD")
        f.info.assert_called_once_with()
        self.assertFalse(f.requested)
        self.assertEqual(self.field("collision-dll"), "READY")
        self.assertEqual(self.vm.globals["*c3d-l27-r19l-file*"], f.core)
        self.assertEqual(self.vm.globals["*c3d-l27-r19k-file*"], "D:/previous/" + previous.CORE)

    def test_missing_native_sampleat_keeps_collision_unavailable(self):
        self.fixture.ci.remove("C3D_CI22_SAMPLEAT_13")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIsNone(self.vm.call("c3d-ci22-ready"))
        self.assertEqual(self.field("collision-dll"), "UNAVAILABLE")
        self.assertEqual(self.field("jog"), "READY")

    def test_missing_function_prevents_module_loading(self):
        self.vm.globals["c3d-jm-command-p"] = lambda fn: None if fn == "c3d-r19l-report" else TRUE
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("c3d-r19l-report", self.field("core-error"))
        self.assertFalse(self.fixture.requested)

    def test_lisp_revision_is_not_the_native_input_tag(self):
        self.fixture.info.return_value = ["C3D_JOG_25", "ACAD2022", "L27-R19L"]
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIn("JOG_PROTOCOL_MISMATCH", self.field("jog-error"))

    def test_r19k_core_rejected_even_when_renamed(self):
        f = self.fixture
        self.assertIsNone(self.vm.call("c3d-jm-product-file-p", f.root + "/" + previous.CORE))
        f.lines = list(self.lines)
        f.lines[1] = f.lines[1].replace("R19L", "R19K")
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
        self.assertEqual(f.pick.call_args.args[1], first.LOADER)
        self.assertFalse(f.requested)

    def test_truncated_core_blocks_module_loading(self):
        f = self.fixture
        sizes = {f.loader: len(self.files[first.LOADER]), f.core: len(self.files[first.CORE]) - 1}
        self.vm.globals["vl-file-size"] = sizes.get
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_SIZE_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_full_archive_changes_only_lisp_guide_and_source_heading(self):
        native = first.ROOT / ".build/out"
        with patch.object(previous, "render_profile_every", return_value=self.base):
            if not all((native / dll).is_file() for dll in (first.JOG_DLL, first.COLLISION_DLL)):
                with self.assertRaises(FileNotFoundError):
                    first.package_files()
                return
            original = previous.package_files()
        with patch.object(previous, "package_files", return_value=original.copy()):
            parts = first.package_files()
        self.assertEqual({name for name in parts if name.endswith(".lsp")}, set(self.files))
        self.assertEqual({name for name in parts if name.endswith(".dll")},
                         {"native2022/C3D_JogInput_25.dll", "native2022/C3D_Collision_13.dll"})
        self.assertEqual({name for name in parts if name.endswith(".dxf")},
                         set(previous.FIXTURES) | {first.ROLLER_LIGHT})
        self.assertEqual(len(first.FIXTURES), 24)
        unchanged = set(original) - {previous.CORE, previous.LOADER, "START_HERE.txt", "Source/BUILD.txt"}
        self.assertEqual(set(parts), unchanged | {first.CORE, first.LOADER, "START_HERE.txt", "Source/BUILD.txt",
                                                  first.ROLLER_LIGHT})
        self.assertEqual(parts[first.ROLLER_LIGHT], (first.ROOT / "samples" / first.ROLLER_LIGHT).read_bytes())
        for name in unchanged:
            self.assertEqual(parts[name], original[name], name)
        build = parts["Source/BUILD.txt"]
        self.assertEqual(build, original["Source/BUILD.txt"].replace(b"4.8 / R19K", b"4.8 / R19L"))
        self.assertIn(b"-p:JogR19=true", build)
        self.assertIn(b"-p:CollisionR19B=true", build)
        self.assertIn(b"C3D_JOG_25 / ACAD2022 / L27-R19", build)
        for name, data in self.files.items():
            self.assertEqual(parts[name], data)
        guide = (first.ROOT / "samples/JOG_2022_R19L.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(parts["START_HERE.txt"].decode("utf-8-sig").replace("\r\n", "\n"), guide)
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            root = workspace / "C3DMOVE"
            root.mkdir()
            prior = workspace / previous.ROLLER
            prior.write_bytes(b"existing user model")
            with patch.multiple(first, ROOT=root, DIST=root / "dist"), \
                    patch.object(archives, "DIST", root / "dist"), \
                    patch.object(first, "package_files", return_value=parts), patch("builtins.print"):
                archive = first.package()
            self.assertEqual(archive, root / "dist/C3DMOVE_R19L.zip")
            with ZipFile(archive) as bundle:
                self.assertIsNone(bundle.testzip())
                self.assertEqual(bundle.namelist(), list(parts))
                for name, data in parts.items():
                    self.assertEqual(bundle.read(name), data, name)
            self.assertEqual((workspace / "C3DMOVE_R19L.zip").read_bytes(), archive.read_bytes())
            self.assertEqual((workspace / "C3DMOVE_R19L_START.txt").read_bytes(), parts["START_HERE.txt"])
            self.assertEqual(list(workspace.glob("*.dxf")), [prior])
            self.assertEqual(prior.read_bytes(), b"existing user model")
