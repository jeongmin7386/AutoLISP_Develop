"""Exercise the R12 loader with R11 loaded and validate the in-memory release."""
from codecs import BOM_UTF8
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import test_jog_loader as host
from lisp import Runtime, Sym, TRUE
import build_relay as r11
import build_branch as r12


class BranchPackageTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = r12.render_branch()
        cls.core = Runtime(cls.files[r12.CORE])
        cls.lines = cls.files[r12.CORE].decode("utf-8-sig").splitlines()

    def setUp(self):
        self.enterContext(patch.multiple(host, CORE=r12.CORE, LOADER=r12.LOADER,
                                         PRODUCT=r12.PRODUCT, orbit_core=lambda: self.core))
        f = self.fixture = host.JogLoaderTests()
        f.files, f.lines = self.files, self.lines
        f.setUp()
        f.available.update(r11.JOG_FUNCTIONS)
        f.exported = set(r12.JOG_FUNCTIONS)
        f.jog = f.root + "/native2022/" + r12.JOG_DLL
        f.collision = f.root + "/native2022/" + r12.COLLISION_DLL
        f.paths.update((f.jog, f.collision))
        f.ci = set(r12.COLLISION_FUNCTIONS)
        f.info.return_value = ["C3D_JOG_23", "ACAD2022", "L27-R12"]
        self.vm = f.vm
        self.vm.globals["c3d_jog_info_23"] = f.info
        self.vm.globals["*c3d-l27-r11-file*"] = "D:/previous/" + r11.CORE

    def field(self, name):
        return self.vm.call("c3d-get", Sym(name), self.vm.globals["*c3d-jm-loader-status*"])

    def test_r12_markers_and_branch_and_relay_entry_points(self):
        self.assertEqual(set(self.files), {"C3D_Core_1_86_2_L27_R12.lsp", "C3D_Load_1_86_2_L27_R12.lsp"})
        self.assertEqual(self.lines[1], ";;; C3D-PACKAGE 1.86.2-COLLISION-R12 LOADER=27 INPUT-ABI=23")
        self.assertEqual(self.lines[-1], ";;; C3D-PACKAGE-END 1.86.2-COLLISION-R12 LOADER=27")
        self.assertEqual(self.core.globals["*c3d-jb-loaded-product*"], r12.PRODUCT)
        for data in self.files.values():
            self.assertTrue(data.startswith(BOM_UTF8))
            self.assertEqual(data.count(b"\r\n"), len(data.splitlines()))
            self.assertNotIn(b"C3D_JogInput_22.dll", data)
            self.assertNotIn(b"*c3d-l27-r11-file*", data)
        self.assertIn(b"DLL 23]", self.files[r12.LOADER])
        self.assertIn(b"DLL v23", self.files[r12.CORE])
        self.assertEqual(len(r12.COLLISION_FUNCTIONS), 8)
        self.assertEqual(r12._symbols(self.files[r12.CORE]), r12.JOG_FUNCTIONS | r12.COLLISION_FUNCTIONS)
        self.assertEqual(r12.COLLISION_FUNCTIONS, r11.COLLISION_FUNCTIONS)
        self.assertEqual(len(r12.JOG_FUNCTIONS), 14)
        loader = self.files[r12.LOADER].lower()
        for name in ("c:c3dbranchtest", "c:c3dbranchprep", "c3d-r12-start", "c3d-r12-preview",
                     "c3d-r12-check", "c3d-r12-solve", "c3d-r12-verify-pair", "c3d-r12-result",
                     "c:c3drelaytest", "c:c3drelayprep", "c3d-r11-start", "c3d-r11-preview",
                     "c3d-r11-check", "c3d-r11-solve", "c3d-r11-verify-pair", "c3d-r11-config",
                     "c:c3dwedgeprep", "c:c3dwedgetest", "c3d-r10-decode-ramp", "c3d-r10-solve",
                     "c3d-r9-solve", "c3d-r8-solve", "c3d-r7-preview"):
            self.assertIn(name, self.core.functions)
            self.assertIn(name.encode(), loader)

    def test_missing_branch_verification_prevents_native_load(self):
        self.vm.globals["c3d-jm-command-p"] = lambda fn: None if fn == "c3d-r12-verify-pair" else TRUE
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("c3d-r12-verify-pair", self.field("core-error"))
        self.assertFalse(self.fixture.requested)

    def test_11_resolves_siblings_and_loads_both_dlls(self):
        f = self.fixture
        f.dialog = None
        f.vars.update(DWGNAME="C3DEX11_BRANCH.dxf", DWGPREFIX=f.root + "/")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        f.pick.assert_not_called()
        self.assertEqual(f.requested, [f.root + "/native2022/C3D_JogInput_23.dll",
                                       f.root + "/native2022/C3D_Collision_7.dll"])
        self.assertIn("[C3D L27-R12] JOG=READY / COLLISION=READY", "".join(f.output))
        self.assertIn("실선 모서리 미리보기", "".join(f.output))
        self.assertIn("VS → R", "".join(f.output))
        self.assertIn("C3DBRANCHPREP", "".join(f.output))
        self.assertIn("C3DBRANCHTEST", "".join(f.output))
        self.assertIn("C3DRELAYPREP", "".join(f.output))
        self.assertIn("C3DRELAYTEST", "".join(f.output))
        self.assertIn("C3DWEDGEPREP", "".join(f.output))
        self.assertIn("C3DWEDGETEST", "".join(f.output))
        for symbol in r12.COLLISION_FUNCTIONS:
            with self.subTest(missing=symbol):
                f.available.remove(symbol)
                self.assertIsNone(self.vm.call("c3d-ci22-ready"))
                f.available.add(symbol)

    def test_r11_install_reuses_collision_but_requires_input_23(self):
        f = self.fixture
        f.available.update(r11.COLLISION_FUNCTIONS)
        for _ in range(2):
            self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
            f.assert_source("APPLOAD")
            self.assertEqual(f.requested, [f.jog])
            self.assertEqual(self.field("jog"), "READY")
            self.assertEqual(self.field("collision-dll"), "READY")
        self.assertEqual(self.vm.globals["*c3d-l27-r12-file*"], f.core)

    def test_previous_relay_command_still_exercises_the_r11_solver(self):
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f = self.fixture
        f.output.clear()
        self.vm.call("c:c3drelaytest")
        self.assertIn("[C3DRELAYTEST] 가상 연쇄 전달 검사 16/16 통과", "".join(f.output))

    def test_example_in_another_extraction_requires_a_loader_choice(self):
        f = self.fixture
        f.vars.update(DWGNAME="C3DEX11_BRANCH.dxf", DWGPREFIX="D:/backup/")
        f.paths.add("D:/backup/" + r12.LOADER)
        f.pick.side_effect = None
        f.pick.return_value = f.loader
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertEqual(f.pick.call_args.args[1], r12.LOADER)
        f.assert_source("LOADER_SELECTED")
        self.assertEqual(f.requested, [f.jog, f.collision])

    def test_old_loader_in_previous_extraction_cannot_supply_a_missing_sibling(self):
        f = self.fixture
        f.paths.remove(f.loader)
        f.paths.update((f.root + "/" + r11.LOADER, self.vm.globals["*c3d-l27-r11-file*"]))
        f.pick.side_effect = None
        f.pick.return_value = f.root + "/" + r11.LOADER
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertEqual(f.pick.call_args.args[1], r12.LOADER)
        self.assertFalse(f.requested)

    def test_all_previous_collision_operations_do_not_cover_missing_ramp(self):
        self.fixture.ci.remove("C3D_CI22_RAMP_7")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIsNone(self.vm.call("c3d-ci22-ready"))
        self.assertEqual(self.field("collision-dll"), "UNAVAILABLE")
        self.assertEqual(self.field("jog"), "READY")

    def test_r11_cannot_supply_missing_boundary_export(self):
        self.fixture.exported.remove("C3D_PV_BOUNDARY_23")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIn("C3D_PV_BOUNDARY_23", self.field("jog-error").upper())
        self.fixture.info.assert_not_called()

    def test_wrong_info_tag_does_not_authorize_movement(self):
        self.fixture.info.return_value = ["C3D_JOG_23", "ACAD2022", "L27-R11"]
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIn("JOG_PROTOCOL_MISMATCH", self.field("jog-error"))

    def test_loader_byte_size_must_match(self):
        f = self.fixture
        self.vm.globals["vl-file-size"] = lambda p: len(self.files[r12.LOADER]) - 1
        f.pick.side_effect = None
        f.pick.return_value = f.loader
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertFalse(f.requested)
        f.info.assert_not_called()

    def test_core_size_mismatch_prevents_native_load(self):
        f = self.fixture
        sizes = {f.loader: len(self.files[r12.LOADER]), f.core: len(self.files[r12.CORE]) - 1}
        self.vm.globals["vl-file-size"] = sizes.get
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_SIZE_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_previous_core_cannot_replace_r12(self):
        old = self.vm.globals["*c3d-l27-r11-file*"]
        self.assertIsNone(self.vm.call("c3d-jm-product-file-p", old))
        self.fixture.lines = list(self.lines)
        self.fixture.lines[1] = self.lines[1].replace("R12", "R11")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_HEADER_MISMATCH", "".join(self.fixture.output))
        self.assertFalse(self.fixture.requested)

    def test_r11_footer_prevents_loading_incomplete_r12(self):
        self.fixture.lines = list(self.lines)
        self.fixture.lines[-1] = self.lines[-1].replace("R12", "R11")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_END_MISMATCH", "".join(self.fixture.output))
        self.assertFalse(self.fixture.requested)

    def test_in_memory_release_members_and_build_identity(self):
        self.assertEqual(r12.PACKAGE, "C3DMOVE-L27-Jog2022-R12")
        modules = {"C3D_JogInput_23.dll", "C3D_Collision_7.dll"}
        native = r12.ROOT / ".build/out"
        with patch.object(r12, "render_branch", return_value=dict(self.files)):
            # Python verification also runs on clean checkouts before compilation.
            if not all((native / name).is_file() for name in modules):
                with self.assertRaises(FileNotFoundError):
                    r12.package_files()
                return
            parts = r12.package_files()
        self.assertEqual({p for p in parts if p.endswith(".dll")},
                         {"native2022/" + name for name in modules})
        for name in modules:
            self.assertEqual(parts["native2022/" + name], (native / name).read_bytes())
        # Reject a renamed or partially updated build even if all exports match.
        jog = parts["native2022/" + r12.JOG_DLL]
        for marker in (b"test build R12", "L27-R12".encode("utf-16le")):
            damaged = jog.replace(marker, b"?" * len(marker))
            with patch.object(Path, "read_bytes", return_value=damaged):
                with self.assertRaisesRegex(ValueError, "build identity"):
                    r12._module(r12.JOG_DLL, r12.JOG_FUNCTIONS)
        fixtures = {"C3DEX01_SLIDER.dxf", "C3DEX06_COVER.dxf", "C3DEX07_PUSH.dxf",
                    "C3DEX08_CHAIN.dxf", "C3DEX09_WEDGE.dxf", "C3DEX10_RELAY.dxf", "C3DEX11_BRANCH.dxf"}
        self.assertEqual({p for p in parts if p.endswith(".dxf")}, fixtures)
        for name in fixtures:
            self.assertEqual(parts[name], (r12.ROOT / "samples" / name).read_bytes())
        guide = (r12.ROOT / "samples/JOG_2022_R12.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(parts["START_HERE.txt"].decode("utf-8-sig").replace("\r\n", "\n"), guide)
        self.assertIn(b"-p:JogR12=true", parts["Source/BUILD.txt"])
        self.assertIn(b"-p:CollisionR10=true", parts["Source/BUILD.txt"])
        self.assertIn(b"C3D_JOG_23 / ACAD2022 / L27-R12", parts["Source/BUILD.txt"])
        for folder in ("jog", "native"):
            for source in (r12.ROOT / folder).iterdir():
                if source.suffix in (".cs", ".csproj"):
                    self.assertEqual(parts[f"Source/{folder}/{source.name}"], source.read_bytes())
