"""Exercise the R11 loader with R10A loaded and validate the in-memory release."""
from codecs import BOM_UTF8
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import test_jog_loader as host
from lisp import Runtime, Sym, TRUE
import build_outline as r10a
import build_relay as r11


class RelayPackageTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = r11.render_relay()
        cls.core = Runtime(cls.files[r11.CORE])
        cls.lines = cls.files[r11.CORE].decode("utf-8-sig").splitlines()

    def setUp(self):
        self.enterContext(patch.multiple(host, CORE=r11.CORE, LOADER=r11.LOADER,
                                         PRODUCT=r11.PRODUCT, orbit_core=lambda: self.core))
        f = self.fixture = host.JogLoaderTests()
        f.files, f.lines = self.files, self.lines
        f.setUp()
        f.available.update(r10a.JOG_FUNCTIONS)
        f.exported = set(r11.JOG_FUNCTIONS)
        f.jog = f.root + "/native2022/" + r11.JOG_DLL
        f.collision = f.root + "/native2022/" + r11.COLLISION_DLL
        f.paths.update((f.jog, f.collision))
        f.ci = set(r11.COLLISION_FUNCTIONS)
        f.info.return_value = ["C3D_JOG_22", "ACAD2022", "L27-R11"]
        self.vm = f.vm
        self.vm.globals["c3d_jog_info_22"] = f.info
        self.vm.globals["*c3d-l27-r10a-file*"] = "D:/previous/" + r10a.CORE

    def field(self, name):
        return self.vm.call("c3d-get", Sym(name), self.vm.globals["*c3d-jm-loader-status*"])

    def test_r11_markers_and_all_relay_entry_points(self):
        self.assertEqual(set(self.files), {"C3D_Core_1_86_2_L27_R11.lsp", "C3D_Load_1_86_2_L27_R11.lsp"})
        self.assertEqual(self.lines[1], ";;; C3D-PACKAGE 1.86.2-COLLISION-R11 LOADER=27 INPUT-ABI=22")
        self.assertEqual(self.lines[-1], ";;; C3D-PACKAGE-END 1.86.2-COLLISION-R11 LOADER=27")
        self.assertEqual(self.core.globals["*c3d-jb-loaded-product*"], r11.PRODUCT)
        for data in self.files.values():
            self.assertTrue(data.startswith(BOM_UTF8))
            self.assertEqual(data.count(b"\r\n"), len(data.splitlines()))
            self.assertNotIn(b"C3D_JogInput_21.dll", data)
            self.assertNotIn(b"*c3d-l27-r10a-file*", data)
        self.assertIn(b"DLL 22]", self.files[r11.LOADER])
        self.assertIn(b"DLL v22", self.files[r11.CORE])
        self.assertEqual(len(r11.COLLISION_FUNCTIONS), 8)
        self.assertEqual(r11._symbols(self.files[r11.CORE]), r11.JOG_FUNCTIONS | r11.COLLISION_FUNCTIONS)
        self.assertEqual(r11.COLLISION_FUNCTIONS, r10a.COLLISION_FUNCTIONS)
        self.assertEqual(len(r11.JOG_FUNCTIONS), 14)
        loader = self.files[r11.LOADER].lower()
        for name in ("c:c3drelaytest", "c:c3drelayprep", "c3d-r11-start", "c3d-r11-preview",
                     "c3d-r11-check", "c3d-r11-solve", "c3d-r11-verify-pair", "c3d-r11-config",
                     "c:c3dwedgeprep", "c:c3dwedgetest", "c3d-r10-decode-ramp", "c3d-r10-solve",
                     "c3d-r9-solve", "c3d-r8-solve", "c3d-r7-preview"):
            self.assertIn(name, self.core.functions)
            self.assertIn(name.encode(), loader)

    def test_missing_relay_config_prevents_native_load(self):
        self.vm.globals["c3d-jm-command-p"] = lambda fn: None if fn == "c3d-r11-config" else TRUE
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("c3d-r11-config", self.field("core-error"))
        self.assertFalse(self.fixture.requested)

    def test_10_resolves_siblings_and_loads_both_dlls(self):
        f = self.fixture
        f.dialog = None
        f.vars.update(DWGNAME="C3DEX10_RELAY.dxf", DWGPREFIX=f.root + "/")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        f.pick.assert_not_called()
        self.assertEqual(f.requested, [f.root + "/native2022/C3D_JogInput_22.dll",
                                       f.root + "/native2022/C3D_Collision_7.dll"])
        self.assertIn("[C3D L27-R11] JOG=READY / COLLISION=READY", "".join(f.output))
        self.assertIn("실선 모서리 미리보기", "".join(f.output))
        self.assertIn("VS → R", "".join(f.output))
        self.assertIn("C3DRELAYPREP", "".join(f.output))
        self.assertIn("C3DRELAYTEST", "".join(f.output))
        self.assertIn("C3DWEDGEPREP", "".join(f.output))
        self.assertIn("C3DWEDGETEST", "".join(f.output))
        for symbol in r11.COLLISION_FUNCTIONS:
            with self.subTest(missing=symbol):
                f.available.remove(symbol)
                self.assertIsNone(self.vm.call("c3d-ci22-ready"))
                f.available.add(symbol)

    def test_r10a_install_reuses_collision_but_requires_input_22(self):
        f = self.fixture
        f.available.update(r10a.COLLISION_FUNCTIONS)
        for _ in range(2):
            self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
            f.assert_source("APPLOAD")
            self.assertEqual(f.requested, [f.jog])
            self.assertEqual(self.field("jog"), "READY")
            self.assertEqual(self.field("collision-dll"), "READY")
        self.assertEqual(self.vm.globals["*c3d-l27-r11-file*"], f.core)

    def test_example_in_another_extraction_requires_a_loader_choice(self):
        f = self.fixture
        f.vars.update(DWGNAME="C3DEX10_RELAY.dxf", DWGPREFIX="D:/backup/")
        f.paths.add("D:/backup/" + r11.LOADER)
        f.pick.side_effect = None
        f.pick.return_value = f.loader
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertEqual(f.pick.call_args.args[1], r11.LOADER)
        f.assert_source("LOADER_SELECTED")
        self.assertEqual(f.requested, [f.jog, f.collision])

    def test_old_loader_in_previous_extraction_cannot_supply_a_missing_sibling(self):
        f = self.fixture
        f.paths.remove(f.loader)
        f.paths.update((f.root + "/" + r10a.LOADER, self.vm.globals["*c3d-l27-r10a-file*"]))
        f.pick.side_effect = None
        f.pick.return_value = f.root + "/" + r10a.LOADER
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertEqual(f.pick.call_args.args[1], r11.LOADER)
        self.assertFalse(f.requested)

    def test_all_previous_collision_operations_do_not_cover_missing_ramp(self):
        self.fixture.ci.remove("C3D_CI22_RAMP_7")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIsNone(self.vm.call("c3d-ci22-ready"))
        self.assertEqual(self.field("collision-dll"), "UNAVAILABLE")
        self.assertEqual(self.field("jog"), "READY")

    def test_r10a_cannot_supply_missing_boundary_export(self):
        self.fixture.exported.remove("C3D_PV_BOUNDARY_22")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIn("C3D_PV_BOUNDARY_22", self.field("jog-error").upper())
        self.fixture.info.assert_not_called()

    def test_wrong_info_tag_does_not_authorize_movement(self):
        self.fixture.info.return_value = ["C3D_JOG_22", "ACAD2022", "L27-R10A"]
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIn("JOG_PROTOCOL_MISMATCH", self.field("jog-error"))

    def test_loader_byte_size_must_match(self):
        f = self.fixture
        self.vm.globals["vl-file-size"] = lambda p: len(self.files[r11.LOADER]) - 1
        f.pick.side_effect = None
        f.pick.return_value = f.loader
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertFalse(f.requested)
        f.info.assert_not_called()

    def test_core_size_mismatch_prevents_native_load(self):
        f = self.fixture
        sizes = {f.loader: len(self.files[r11.LOADER]), f.core: len(self.files[r11.CORE]) - 1}
        self.vm.globals["vl-file-size"] = sizes.get
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_SIZE_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_previous_core_cannot_replace_r11(self):
        old = self.vm.globals["*c3d-l27-r10a-file*"]
        self.assertIsNone(self.vm.call("c3d-jm-product-file-p", old))
        self.fixture.lines = list(self.lines)
        self.fixture.lines[1] = self.lines[1].replace("R11", "R10A")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_HEADER_MISMATCH", "".join(self.fixture.output))
        self.assertFalse(self.fixture.requested)

    def test_r10a_footer_prevents_loading_incomplete_r11(self):
        self.fixture.lines = list(self.lines)
        self.fixture.lines[-1] = self.lines[-1].replace("R11", "R10A")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_END_MISMATCH", "".join(self.fixture.output))
        self.assertFalse(self.fixture.requested)

    def test_in_memory_release_members_and_build_identity(self):
        self.assertEqual(r11.PACKAGE, "C3DMOVE-L27-Jog2022-R11")
        modules = {"C3D_JogInput_22.dll", "C3D_Collision_7.dll"}
        native = r11.ROOT / ".build/out"
        with patch.object(r11, "render_relay", return_value=dict(self.files)):
            # Python verification also runs on clean checkouts before compilation.
            if not all((native / name).is_file() for name in modules):
                with self.assertRaises(FileNotFoundError):
                    r11.package_files()
                return
            parts = r11.package_files()
        self.assertEqual({p for p in parts if p.endswith(".dll")},
                         {"native2022/" + name for name in modules})
        for name in modules:
            self.assertEqual(parts["native2022/" + name], (native / name).read_bytes())
        # Reject a renamed or partially updated build even if all exports match.
        jog = parts["native2022/" + r11.JOG_DLL]
        for marker in (b"test build R11", "L27-R11".encode("utf-16le")):
            damaged = jog.replace(marker, b"?" * len(marker))
            with patch.object(Path, "read_bytes", return_value=damaged):
                with self.assertRaisesRegex(ValueError, "build identity"):
                    r11._module(r11.JOG_DLL, r11.JOG_FUNCTIONS)
        fixtures = {"C3DEX01_SLIDER.dxf", "C3DEX06_COVER.dxf", "C3DEX07_PUSH.dxf",
                    "C3DEX08_CHAIN.dxf", "C3DEX09_WEDGE.dxf", "C3DEX10_RELAY.dxf"}
        self.assertEqual({p for p in parts if p.endswith(".dxf")}, fixtures)
        for name in fixtures:
            self.assertEqual(parts[name], (r11.ROOT / "samples" / name).read_bytes())
        guide = (r11.ROOT / "samples/JOG_2022_R11.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(parts["START_HERE.txt"].decode("utf-8-sig").replace("\r\n", "\n"), guide)
        self.assertIn(b"-p:JogR11=true", parts["Source/BUILD.txt"])
        self.assertIn(b"-p:CollisionR10=true", parts["Source/BUILD.txt"])
        self.assertIn(b"C3D_JOG_22 / ACAD2022 / L27-R11", parts["Source/BUILD.txt"])
        for folder in ("jog", "native"):
            for source in (r11.ROOT / folder).iterdir():
                if source.suffix in (".cs", ".csproj"):
                    self.assertEqual(parts[f"Source/{folder}/{source.name}"], source.read_bytes())
