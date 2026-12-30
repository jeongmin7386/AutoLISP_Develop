"""R19A keeps Jog 25 and refuses the earlier collision reader."""
from codecs import BOM_UTF8
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from zipfile import ZipFile

import test_jog_loader as host
from lisp import Runtime, Sym, TRUE
import build_profile as r19
import build_profile_fix as fix
from samples import package as archives


class ProfileFixPackageTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = r19.render_profile()
        with patch.object(r19, "render_profile", return_value=cls.base):
            cls.files = fix.render_profile_fix()
        cls.core = Runtime(cls.files[fix.CORE])
        cls.lines = cls.files[fix.CORE].decode("utf-8-sig").splitlines()

    def setUp(self):
        self.enterContext(patch.multiple(host, CORE=fix.CORE, LOADER=fix.LOADER,
                                         PRODUCT=fix.PRODUCT, orbit_core=lambda: self.core))
        f = self.fixture = host.JogLoaderTests()
        f.files, f.lines = self.files, self.lines
        f.setUp()
        f.available.update(r19.COLLISION_FUNCTIONS)
        f.exported, f.ci = set(r19.JOG_FUNCTIONS), set(fix.COLLISION_FUNCTIONS)
        f.jog = f.root + "/native2022/C3D_JogInput_25.dll"
        f.collision = f.root + "/native2022/C3D_Collision_12.dll"
        f.paths.update((f.jog, f.collision, f.root + "/native2022/C3D_Collision_11.dll"))
        f.info.return_value = ["C3D_JOG_25", "ACAD2022", "L27-R19"]
        self.vm = f.vm
        self.vm.globals["c3d_jog_info_25"] = f.info
        self.vm.globals["*c3d-l27-r19-file*"] = "D:/previous/" + r19.CORE

    def field(self, key):
        return self.vm.call("c3d-get", Sym(key), self.vm.globals["*c3d-jm-loader-status*"])

    def test_release_keeps_jog25_and_changes_all_collision_references(self):
        self.assertEqual(set(self.files), {"C3D_Core_1_86_2_L27_R19A.lsp", "C3D_Load_1_86_2_L27_R19A.lsp"})
        self.assertEqual(self.lines[1], ";;; C3D-PACKAGE 1.86.2-COLLISION-R19A LOADER=27 INPUT-ABI=25")
        self.assertEqual(self.lines[-1], ";;; C3D-PACKAGE-END 1.86.2-COLLISION-R19A LOADER=27")
        self.assertEqual(self.core.globals["*c3d-jb-loaded-product*"], fix.PRODUCT)
        self.assertEqual(fix.JOG_INFO, ("C3D_JOG_25", "ACAD2022", "L27-R19"))
        expected = {name.replace("_11", "_12") for name in r19.COLLISION_FUNCTIONS} | {"C3D_CI22_PREFLIGHT_12"}
        self.assertEqual(len(expected), 15)
        self.assertEqual(fix._symbols(self.files[fix.CORE]), r19.JOG_FUNCTIONS | expected)
        self.assertEqual(fix._symbols(self.base[r19.CORE]), r19.JOG_FUNCTIONS | r19.COLLISION_FUNCTIONS)
        self.assertIn(b"C3D_Collision_12.dll", self.files[fix.CORE])
        for data in self.files.values():
            self.assertTrue(data.startswith(BOM_UTF8))
            self.assertEqual(data.count(b"\r\n"), len(data.splitlines()))
            for stale in (b"_L27_R19.lsp", b"C3D_Collision_11.dll", b"Collision 11",
                          b"*c3d-l27-r19-file*", b"R19AA"):
                self.assertNotIn(stale, data)
        required = r19._required(self.files[fix.LOADER])
        self.assertTrue(r19._required(self.base[r19.LOADER]) <= required)
        for name in ("c3d-profilep-preflight", "c3d-profilep-diagnostic", "c3d-profilep-accept-refs",
                     "c3d-profilep-fixture", "c3d-profilep-reference-p", "c3d-rts-strict-fixture"):
            self.assertIn(name, self.core.functions)
            self.assertIn(name.encode(), required)

    def test_empty_example_autoloads_without_creating_bodies(self):
        f = self.fixture
        f.dialog = None
        f.vars.update(DWGNAME="C3DEX18_BLANK.dxf", DWGPREFIX=f.root + "/")
        writes = Mock()
        self.vm.globals.update({"c3d_ci22_sample_12": writes, "c3d_ci22_builder_12": writes})
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        f.pick.assert_not_called()
        writes.assert_not_called()
        self.assertEqual(f.requested, [f.jog, f.collision])
        self.assertIn("[C3D L27-R19A] JOG=READY / COLLISION=READY", "".join(f.output))
        self.assertIn("C3DPROFILEBUILD (C3DEX18_BLANK.dxf)", "".join(f.output))
        for symbol in f.ci:
            with self.subTest(missing=symbol):
                f.available.remove(symbol)
                self.assertIsNone(self.vm.call("c3d-ci22-ready"))
                f.available.add(symbol)

    def test_r19_session_loads_only_the_new_reader(self):
        f = self.fixture
        f.available.update(f.exported)
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("APPLOAD")
        f.info.assert_called_once_with()
        self.assertEqual(f.requested, [f.collision])
        self.assertEqual(self.field("collision-dll"), "READY")
        self.assertEqual(self.vm.globals["*c3d-l27-r19a-file*"], f.core)
        self.assertEqual(self.vm.globals["*c3d-l27-r19-file*"], "D:/previous/" + r19.CORE)

    def test_previous_models_still_resolve_the_sibling(self):
        f = self.fixture
        f.dialog = None
        for drawing in r19.FIXTURES:
            with self.subTest(drawing=drawing):
                f.vars.update(DWGNAME=drawing, DWGPREFIX=f.root + "/")
                self.assertEqual(self.vm.call("c3d-jm-adjacent"), ["EXAMPLE", f.core])
        f.pick.assert_not_called()

    def test_old_collision_reader_cannot_replace_a_missing_abi12_dll(self):
        f = self.fixture
        f.paths.remove(f.collision)
        f.available.update(f.exported)
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertEqual(self.field("collision-dll"), "UNAVAILABLE")
        self.assertIsNone(self.vm.call("c3d-ci22-ready"))
        self.assertFalse(f.requested)

    def test_missing_native_preflight_keeps_collision_unavailable(self):
        self.fixture.ci.remove("C3D_CI22_PREFLIGHT_12")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIsNone(self.vm.call("c3d-ci22-ready"))
        self.assertEqual(self.field("collision-dll"), "UNAVAILABLE")
        self.assertEqual(self.field("jog"), "READY")

    def test_missing_lisp_preflight_blocks_module_loading(self):
        self.vm.globals["c3d-jm-command-p"] = lambda fn: None if fn == "c3d-profilep-preflight" else TRUE
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("c3d-profilep-preflight", self.field("core-error"))
        self.assertFalse(self.fixture.requested)

    def test_lisp_revision_cannot_replace_the_input_protocol(self):
        self.fixture.info.return_value = ["C3D_JOG_25", "ACAD2022", "L27-R19A"]
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIn("JOG_PROTOCOL_MISMATCH", self.field("jog-error"))

    def test_previous_core_rejected_even_when_renamed(self):
        f = self.fixture
        self.assertIsNone(self.vm.call("c3d-jm-product-file-p", f.root + "/" + r19.CORE))
        f.lines = list(self.lines)
        f.lines[1] = f.lines[1].replace("R19A", "R19")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_HEADER_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_r19_loader_cannot_supply_a_missing_sibling(self):
        f = self.fixture
        f.paths.remove(f.loader)
        f.paths.add(f.root + "/" + r19.LOADER)
        f.pick.side_effect = None
        f.pick.return_value = f.root + "/" + r19.LOADER
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertEqual(f.pick.call_args.args[1], fix.LOADER)
        self.assertFalse(f.requested)

    def test_missing_or_truncated_core_blocks_module_loading(self):
        f = self.fixture
        sizes = {f.loader: len(self.files[fix.LOADER]), f.core: len(self.files[fix.CORE]) - 1}
        self.vm.globals["vl-file-size"] = sizes.get
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_SIZE_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_archive_and_standalone_copies_in_an_isolated_directory(self):
        native = fix.ROOT / ".build/out"
        with patch.object(r19, "render_profile", return_value=self.base):
            if not all((native / dll).is_file() for dll in (fix.JOG_DLL, fix.COLLISION_DLL)):
                with self.assertRaises(FileNotFoundError):
                    fix.package_files()
                return
            parts = fix.package_files()
        self.assertEqual({name for name in parts if name.endswith(".lsp")}, set(self.files))
        self.assertEqual({name for name in parts if name.endswith(".dll")},
                         {"native2022/C3D_JogInput_25.dll", "native2022/C3D_Collision_12.dll"})
        self.assertIn(b"-p:JogR19=true", parts["Source/BUILD.txt"])
        self.assertIn(b"-p:CollisionR19A=true", parts["Source/BUILD.txt"])
        self.assertIn(b"C3D_JOG_25 / ACAD2022 / L27-R19", parts["Source/BUILD.txt"])
        for dll in (fix.JOG_DLL, fix.COLLISION_DLL):
            self.assertEqual(parts["native2022/" + dll], (native / dll).read_bytes())
        for folder in ("native", "jog"):
            for source in (fix.ROOT / folder).iterdir():
                if source.suffix in (".cs", ".csproj"):
                    self.assertEqual(parts[f"Source/{folder}/{source.name}"], source.read_bytes())
        broken = parts["native2022/" + fix.COLLISION_DLL].replace(b"C3D_CI22_PREFLIGHT_12", b"C3D_CI22_PREFLIGHT_11")
        with patch.object(Path, "read_bytes", return_value=broken):
            with self.assertRaisesRegex(ValueError, "exports"):
                fix._collision()
        for name, data in self.files.items():
            self.assertEqual(parts[name], data)
        samples = fix.ROOT / "samples"
        guide = (samples / "JOG_2022_R19A.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(parts["START_HERE.txt"].decode("utf-8-sig").replace("\r\n", "\n"), guide)
        drawings = set(r19.FIXTURES) | {"C3DEX18_BLANK.dxf"}
        self.assertEqual({name for name in parts if name.endswith(".dxf")}, drawings)
        for drawing in drawings:
            self.assertEqual(parts[drawing], (samples / drawing).read_bytes())
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            root = workspace / "C3DMOVE"
            root.mkdir()
            previous = workspace / "C3DMOVE_R19.zip"
            previous.write_bytes(b"previous release")
            prior_model = workspace / fix.EXAMPLE
            prior_model.write_bytes(parts[fix.EXAMPLE])
            stamp = prior_model.stat().st_mtime_ns
            with patch.multiple(fix, ROOT=root, DIST=root / "dist"), \
                    patch.object(archives, "DIST", root / "dist"), \
                    patch.object(fix, "package_files", return_value=parts), patch("builtins.print"):
                archive = fix.package()
            self.assertEqual(archive, root / "dist/C3DMOVE_R19A.zip")
            with ZipFile(archive) as bundle:
                self.assertIsNone(bundle.testzip())
                self.assertEqual(bundle.namelist(), list(parts))
                for name, data in parts.items():
                    self.assertEqual(bundle.read(name), data, name)
            self.assertEqual((workspace / "C3DMOVE_R19A.zip").read_bytes(), archive.read_bytes())
            for name in (fix.EXAMPLE, fix.ROLLER, fix.CUSTOM, fix.BLANK):
                self.assertEqual((workspace / name).read_bytes(), parts[name])
            self.assertEqual((workspace / "C3DMOVE_R19A_START.txt").read_bytes(), parts["START_HERE.txt"])
            self.assertEqual(previous.read_bytes(), b"previous release")
            self.assertEqual(stamp, prior_model.stat().st_mtime_ns)
