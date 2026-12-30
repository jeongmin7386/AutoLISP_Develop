"""R19B keeps Jog 25 and refuses the earlier collision reader."""
from codecs import BOM_UTF8
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from zipfile import ZipFile

import test_jog_loader as host
from lisp import Runtime, Sym, TRUE
import build_profile_fix as previous
import build_profile_perf as perf
from samples import package as archives


class ProfilePerfPackageTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = previous.render_profile_fix()
        with patch.object(previous, "render_profile_fix", return_value=cls.base):
            cls.files = perf.render_profile_perf()
        cls.core = Runtime(cls.files[perf.CORE])
        cls.lines = cls.files[perf.CORE].decode("utf-8-sig").splitlines()

    def setUp(self):
        self.enterContext(patch.multiple(host, CORE=perf.CORE, LOADER=perf.LOADER,
                                         PRODUCT=perf.PRODUCT, orbit_core=lambda: self.core))
        f = self.fixture = host.JogLoaderTests()
        f.files, f.lines = self.files, self.lines
        f.setUp()
        f.available.update(previous.COLLISION_FUNCTIONS)
        f.exported, f.ci = set(previous.JOG_FUNCTIONS), set(perf.COLLISION_FUNCTIONS)
        f.jog = f.root + "/native2022/C3D_JogInput_25.dll"
        f.collision = f.root + "/native2022/C3D_Collision_13.dll"
        f.paths.update((f.jog, f.collision, f.root + "/native2022/C3D_Collision_12.dll"))
        f.info.return_value = ["C3D_JOG_25", "ACAD2022", "L27-R19"]
        self.vm = f.vm
        self.vm.globals["c3d_jog_info_25"] = f.info
        self.vm.globals["*c3d-l27-r19a-file*"] = "D:/previous/" + previous.CORE

    def field(self, key):
        return self.vm.call("c3d-get", Sym(key), self.vm.globals["*c3d-jm-loader-status*"])

    def test_release_keeps_jog25_and_changes_all_collision_references(self):
        self.assertEqual(set(self.files), {"C3D_Core_1_86_2_L27_R19B.lsp", "C3D_Load_1_86_2_L27_R19B.lsp"})
        self.assertEqual(self.lines[1], ";;; C3D-PACKAGE 1.86.2-COLLISION-R19B LOADER=27 INPUT-ABI=25")
        self.assertEqual(self.lines[-1], ";;; C3D-PACKAGE-END 1.86.2-COLLISION-R19B LOADER=27")
        self.assertEqual(self.core.globals["*c3d-jb-loaded-product*"], perf.PRODUCT)
        self.assertEqual(perf.JOG_INFO, ("C3D_JOG_25", "ACAD2022", "L27-R19"))
        expected = {name.replace("_12", "_13") for name in previous.COLLISION_FUNCTIONS} | {
            "C3D_CI22_PRIME_13", "C3D_CI22_SAMPLEAT_13"}
        self.assertEqual(len(expected), 17)
        self.assertEqual(perf._symbols(self.files[perf.CORE]), previous.JOG_FUNCTIONS | expected)
        self.assertEqual(perf._symbols(self.base[previous.CORE]), previous.JOG_FUNCTIONS | previous.COLLISION_FUNCTIONS)
        self.assertIn(b"C3D_Collision_13.dll", self.files[perf.CORE])
        for data in self.files.values():
            self.assertTrue(data.startswith(BOM_UTF8))
            self.assertEqual(data.count(b"\r\n"), len(data.splitlines()))
            for stale in (b"_L27_R19A.lsp", b"C3D_Collision_12.dll", b"Collision 12",
                          b"*c3d-l27-r19a-file*", b"1.86.2-COLLISION-R19A"):
                self.assertNotIn(stale, data)
        required = perf._required(self.files[perf.LOADER])
        self.assertTrue(perf._required(self.base[previous.LOADER]) <= required)
        helpers = {name.encode() for name in self.core.functions if name.startswith("c3d-r19b-")}
        self.assertTrue({b"c3d-r19b-track", b"c3d-r19b-start"} <= helpers)
        self.assertEqual(helpers, required - perf._required(self.base[previous.LOADER]))
        for name in ("c3d-profilep-preflight", "c3d-profilep-diagnostic", "c3d-profilep-accept-refs",
                     "c3d-profilep-fixture", "c3d-profilep-reference-p", "c3d-rts-strict-fixture"):
            self.assertIn(name, self.core.functions)
            self.assertIn(name.encode(), required)

    def test_flat_example_autoloads_without_creating_bodies(self):
        f = self.fixture
        f.dialog = None
        f.vars.update(DWGNAME="C3DEX19_FLAT.dxf", DWGPREFIX=f.root + "/")
        writes = Mock()
        self.vm.globals.update({"c3d_ci22_sample_13": writes, "c3d_ci22_builder_13": writes})
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        f.pick.assert_not_called()
        writes.assert_not_called()
        self.assertEqual(f.requested, [f.jog, f.collision])
        self.assertIn("[C3D L27-R19B] JOG=READY / COLLISION=READY", "".join(f.output))
        self.assertIn("C3DPROFILEBUILD (C3DEX18_BLANK.dxf)", "".join(f.output))
        self.assertIn("19·19B·19C 준비 C3DPROFILEPREP", "".join(f.output))
        for symbol in f.ci:
            with self.subTest(missing=symbol):
                f.available.remove(symbol)
                self.assertIsNone(self.vm.call("c3d-ci22-ready"))
                f.available.add(symbol)

    def test_r19a_session_loads_only_the_new_reader(self):
        f = self.fixture
        f.available.update(f.exported)
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("APPLOAD")
        f.info.assert_called_once_with()
        self.assertEqual(f.requested, [f.collision])
        self.assertEqual(self.field("collision-dll"), "READY")
        self.assertEqual(self.vm.globals["*c3d-l27-r19b-file*"], f.core)
        self.assertEqual(self.vm.globals["*c3d-l27-r19a-file*"], "D:/previous/" + previous.CORE)

    def test_roller_and_light_examples_resolve_without_selection(self):
        f = self.fixture
        f.dialog = None
        for drawing in ("C3DEX19B_ROLLER.dxf", "C3DEX19C_LIGHT.dxf"):
            with self.subTest(drawing=drawing):
                f.vars.update(DWGNAME=drawing, DWGPREFIX=f.root + "/")
                self.assertEqual(self.vm.call("c3d-jm-adjacent"), ["EXAMPLE", f.core])
        f.pick.assert_not_called()

    def test_previous_models_still_resolve_the_sibling(self):
        f = self.fixture
        f.dialog = None
        for drawing in previous.FIXTURES:
            with self.subTest(drawing=drawing):
                f.vars.update(DWGNAME=drawing, DWGPREFIX=f.root + "/")
                self.assertEqual(self.vm.call("c3d-jm-adjacent"), ["EXAMPLE", f.core])
        f.pick.assert_not_called()

    def test_old_collision_reader_cannot_replace_a_missing_abi13_dll(self):
        f = self.fixture
        f.paths.remove(f.collision)
        f.available.update(f.exported)
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertEqual(self.field("collision-dll"), "UNAVAILABLE")
        self.assertIsNone(self.vm.call("c3d-ci22-ready"))
        self.assertFalse(f.requested)

    def test_missing_native_prime_keeps_collision_unavailable(self):
        self.fixture.ci.remove("C3D_CI22_PRIME_13")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIsNone(self.vm.call("c3d-ci22-ready"))
        self.assertEqual(self.field("collision-dll"), "UNAVAILABLE")
        self.assertEqual(self.field("jog"), "READY")

    def test_missing_native_sampleat_keeps_collision_unavailable(self):
        self.fixture.ci.remove("C3D_CI22_SAMPLEAT_13")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIsNone(self.vm.call("c3d-ci22-ready"))
        self.assertEqual(self.field("collision-dll"), "UNAVAILABLE")
        self.assertEqual(self.field("jog"), "READY")

    def test_missing_lisp_preflight_blocks_module_loading(self):
        self.vm.globals["c3d-jm-command-p"] = lambda fn: None if fn == "c3d-profilep-preflight" else TRUE
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("c3d-profilep-preflight", self.field("core-error"))
        self.assertFalse(self.fixture.requested)

    def test_missing_r19b_track_helper_blocks_module_loading(self):
        self.vm.globals["c3d-jm-command-p"] = lambda fn: None if fn == "c3d-r19b-track" else TRUE
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("c3d-r19b-track", self.field("core-error"))
        self.assertFalse(self.fixture.requested)

    def test_lisp_revision_cannot_replace_the_input_protocol(self):
        self.fixture.info.return_value = ["C3D_JOG_25", "ACAD2022", "L27-R19B"]
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIn("JOG_PROTOCOL_MISMATCH", self.field("jog-error"))

    def test_previous_core_rejected_even_when_renamed(self):
        f = self.fixture
        self.assertIsNone(self.vm.call("c3d-jm-product-file-p", f.root + "/" + previous.CORE))
        f.lines = list(self.lines)
        f.lines[1] = f.lines[1].replace("R19B", "R19A")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_HEADER_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_r19a_loader_cannot_supply_a_missing_sibling(self):
        f = self.fixture
        f.paths.remove(f.loader)
        f.paths.add(f.root + "/" + previous.LOADER)
        f.pick.side_effect = None
        f.pick.return_value = f.root + "/" + previous.LOADER
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertEqual(f.pick.call_args.args[1], perf.LOADER)
        self.assertFalse(f.requested)

    def test_missing_or_truncated_core_blocks_module_loading(self):
        f = self.fixture
        sizes = {f.loader: len(self.files[perf.LOADER]), f.core: len(self.files[perf.CORE]) - 1}
        self.vm.globals["vl-file-size"] = sizes.get
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_SIZE_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_archive_and_standalone_copies_in_an_isolated_directory(self):
        native = perf.ROOT / ".build/out"
        with patch.object(previous, "render_profile_fix", return_value=self.base):
            if not all((native / dll).is_file() for dll in (perf.JOG_DLL, perf.COLLISION_DLL)):
                with self.assertRaises(FileNotFoundError):
                    perf.package_files()
                return
            parts = perf.package_files()
        self.assertEqual({name for name in parts if name.endswith(".lsp")}, set(self.files))
        self.assertEqual({name for name in parts if name.endswith(".dll")},
                         {"native2022/C3D_JogInput_25.dll", "native2022/C3D_Collision_13.dll"})
        self.assertIn(b"-p:JogR19=true", parts["Source/BUILD.txt"])
        self.assertIn(b"-p:CollisionR19B=true", parts["Source/BUILD.txt"])
        self.assertIn(b"C3D_JOG_25 / ACAD2022 / L27-R19", parts["Source/BUILD.txt"])
        for dll in (perf.JOG_DLL, perf.COLLISION_DLL):
            self.assertEqual(parts["native2022/" + dll], (native / dll).read_bytes())
        for folder in ("native", "jog"):
            for source in (perf.ROOT / folder).iterdir():
                if source.suffix in (".cs", ".csproj"):
                    self.assertEqual(parts[f"Source/{folder}/{source.name}"], source.read_bytes())
        broken = parts["native2022/" + perf.COLLISION_DLL].replace(b"C3D_CI22_SAMPLEAT_13", b"C3D_CI22_SAMPLEAT_12")
        with patch.object(Path, "read_bytes", return_value=broken):
            with self.assertRaisesRegex(ValueError, "exports"):
                perf._collision()
        token = "TRACK_STALE".encode("utf-16le")
        broken = parts["native2022/" + perf.COLLISION_DLL].replace(token, bytes(len(token)))
        with patch.object(Path, "read_bytes", return_value=broken):
            with self.assertRaisesRegex(ValueError, "cached profile"):
                perf._collision()
        for name, data in self.files.items():
            self.assertEqual(parts[name], data)
        samples = perf.ROOT / "samples"
        guide = (samples / "JOG_2022_R19B.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(parts["START_HERE.txt"].decode("utf-8-sig").replace("\r\n", "\n"), guide)
        models = {"C3DEX19_FLAT.dxf", "C3DEX19B_ROLLER.dxf", "C3DEX19C_LIGHT.dxf"}
        drawings = set(previous.FIXTURES) | models
        self.assertEqual({name for name in parts if name.endswith(".dxf")}, drawings)
        for drawing in drawings:
            self.assertEqual(parts[drawing], (samples / drawing).read_bytes())
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            root = workspace / "C3DMOVE"
            root.mkdir()
            previous_zip = workspace / "C3DMOVE_R19A.zip"
            previous_zip.write_bytes(b"previous release")
            prior_model = workspace / previous.EXAMPLE
            prior_model.write_bytes(parts[previous.EXAMPLE])
            stamp = prior_model.stat().st_mtime_ns
            with patch.multiple(perf, ROOT=root, DIST=root / "dist"), \
                    patch.object(archives, "DIST", root / "dist"), \
                    patch.object(perf, "package_files", return_value=parts), patch("builtins.print"):
                archive = perf.package()
            self.assertEqual(archive, root / "dist/C3DMOVE_R19B.zip")
            with ZipFile(archive) as bundle:
                self.assertIsNone(bundle.testzip())
                self.assertEqual(bundle.namelist(), list(parts))
                for name, data in parts.items():
                    self.assertEqual(bundle.read(name), data, name)
            self.assertEqual((workspace / "C3DMOVE_R19B.zip").read_bytes(), archive.read_bytes())
            for name in models:
                self.assertEqual((workspace / name).read_bytes(), parts[name])
            self.assertEqual((workspace / "C3DMOVE_R19B_START.txt").read_bytes(), parts["START_HERE.txt"])
            self.assertEqual(previous_zip.read_bytes(), b"previous release")
            self.assertEqual(stamp, prior_model.stat().st_mtime_ns)
