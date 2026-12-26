"""Exercise the R10A loader with R10 loaded and validate the in-memory release."""
from codecs import BOM_UTF8
from unittest import TestCase
from unittest.mock import patch

import test_jog_loader as host
from lisp import Runtime, Sym, TRUE
import build_wedge as r10
import build_outline as r10a


class OutlinePackageTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = r10a.render_outline()
        cls.core = Runtime(cls.files[r10a.CORE])
        cls.lines = cls.files[r10a.CORE].decode("utf-8-sig").splitlines()

    def setUp(self):
        self.enterContext(patch.multiple(host, CORE=r10a.CORE, LOADER=r10a.LOADER,
                                         PRODUCT=r10a.PRODUCT, orbit_core=lambda: self.core))
        f = self.fixture = host.JogLoaderTests()
        f.files, f.lines = self.files, self.lines
        f.setUp()
        f.available.update(r10.JOG_FUNCTIONS)
        f.exported = set(r10a.JOG_FUNCTIONS)
        f.jog = f.root + "/native2022/" + r10a.JOG_DLL
        f.collision = f.root + "/native2022/" + r10a.COLLISION_DLL
        f.paths.update((f.jog, f.collision))
        f.ci = set(r10a.COLLISION_FUNCTIONS)
        f.info.return_value = ["C3D_JOG_21", "ACAD2022", "L27-R10A"]
        self.vm = f.vm
        self.vm.globals["c3d_jog_info_21"] = f.info
        self.vm.globals["*c3d-l27-r10-file*"] = "D:/previous/" + r10.CORE

    def field(self, name):
        return self.vm.call("c3d-get", Sym(name), self.vm.globals["*c3d-jm-loader-status*"])

    def test_r10a_markers_and_unchanged_commands(self):
        self.assertEqual(set(self.files), {"C3D_Core_1_86_2_L27_R10A.lsp", "C3D_Load_1_86_2_L27_R10A.lsp"})
        self.assertEqual(self.lines[1], ";;; C3D-PACKAGE 1.86.2-COLLISION-R10A LOADER=27 INPUT-ABI=21")
        self.assertEqual(self.lines[-1], ";;; C3D-PACKAGE-END 1.86.2-COLLISION-R10A LOADER=27")
        self.assertEqual(self.core.globals["*c3d-jb-loaded-product*"], r10a.PRODUCT)
        for data in self.files.values():
            self.assertTrue(data.startswith(BOM_UTF8))
            self.assertEqual(data.count(b"\r\n"), len(data.splitlines()))
            self.assertNotIn(b"C3D_JogInput_20.dll", data)
            self.assertNotIn(b"*c3d-l27-r10-file*", data)
        self.assertIn(b"DLL 21]", self.files[r10a.LOADER])
        self.assertIn(b"DLL v21", self.files[r10a.CORE])
        self.assertEqual(len(r10a.COLLISION_FUNCTIONS), 8)
        self.assertEqual(r10a._symbols(self.files[r10a.CORE]), r10a.JOG_FUNCTIONS | r10a.COLLISION_FUNCTIONS)
        # All existing commands and solvers are unchanged in this display update.
        self.assertEqual(set(self.core.functions), set(Runtime(r10.render_wedge()[r10.CORE]).functions))
        self.assertEqual(r10a.COLLISION_FUNCTIONS, r10.COLLISION_FUNCTIONS)
        self.assertEqual(len(r10a.JOG_FUNCTIONS), 14)

    def test_09_resolves_siblings_and_loads_both_dlls(self):
        f = self.fixture
        f.dialog = None
        f.vars.update(DWGNAME="C3DEX09_WEDGE.dxf", DWGPREFIX=f.root + "/")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        f.pick.assert_not_called()
        self.assertEqual(f.requested, [f.root + "/native2022/C3D_JogInput_21.dll",
                                       f.root + "/native2022/C3D_Collision_7.dll"])
        self.assertIn("[C3D L27-R10A] JOG=READY / COLLISION=READY", "".join(f.output))
        self.assertIn("실선 모서리 미리보기", "".join(f.output))
        self.assertIn("VS → R", "".join(f.output))
        self.assertIn("C3DWEDGEPREP", "".join(f.output))
        self.assertIn("C3DWEDGETEST", "".join(f.output))
        for symbol in r10a.COLLISION_FUNCTIONS:
            with self.subTest(missing=symbol):
                f.available.remove(symbol)
                self.assertIsNone(self.vm.call("c3d-ci22-ready"))
                f.available.add(symbol)

    def test_r10_install_reuses_collision_but_requires_input_21(self):
        f = self.fixture
        f.available.update(r10.COLLISION_FUNCTIONS)
        for _ in range(2):
            self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
            f.assert_source("APPLOAD")
            self.assertEqual(f.requested, [f.jog])
            self.assertEqual(self.field("jog"), "READY")
            self.assertEqual(self.field("collision-dll"), "READY")
        self.assertEqual(self.vm.globals["*c3d-l27-r10a-file*"], f.core)

    def test_old_loader_in_previous_extraction_cannot_supply_a_missing_sibling(self):
        f = self.fixture
        f.paths.remove(f.loader)
        f.paths.update((f.root + "/" + r10.LOADER, self.vm.globals["*c3d-l27-r10-file*"]))
        f.pick.side_effect = None
        f.pick.return_value = f.root + "/" + r10.LOADER
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertEqual(f.pick.call_args.args[1], r10a.LOADER)
        self.assertFalse(f.requested)

    def test_all_previous_collision_operations_do_not_cover_missing_ramp(self):
        self.fixture.ci.remove("C3D_CI22_RAMP_7")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIsNone(self.vm.call("c3d-ci22-ready"))
        self.assertEqual(self.field("collision-dll"), "UNAVAILABLE")
        self.assertEqual(self.field("jog"), "READY")

    def test_r10_cannot_supply_missing_boundary_export(self):
        self.fixture.exported.remove("C3D_PV_BOUNDARY_21")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIn("C3D_PV_BOUNDARY_21", self.field("jog-error").upper())
        self.fixture.info.assert_not_called()

    def test_wrong_info_tag_does_not_authorize_movement(self):
        self.fixture.info.return_value = ["C3D_JOG_21", "ACAD2022", "L27-R10"]
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIn("JOG_PROTOCOL_MISMATCH", self.field("jog-error"))

    def test_loader_byte_size_must_match(self):
        f = self.fixture
        self.vm.globals["vl-file-size"] = lambda p: len(self.files[r10a.LOADER]) - 1
        f.pick.side_effect = None
        f.pick.return_value = f.loader
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertFalse(f.requested)
        f.info.assert_not_called()

    def test_core_size_mismatch_prevents_native_load(self):
        f = self.fixture
        sizes = {f.loader: len(self.files[r10a.LOADER]), f.core: len(self.files[r10a.CORE]) - 1}
        self.vm.globals["vl-file-size"] = sizes.get
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_SIZE_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_previous_core_cannot_replace_r10a(self):
        old = self.vm.globals["*c3d-l27-r10-file*"]
        self.assertIsNone(self.vm.call("c3d-jm-product-file-p", old))
        self.fixture.lines = list(self.lines)
        self.fixture.lines[1] = self.lines[1].replace("R10A", "R10")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_HEADER_MISMATCH", "".join(self.fixture.output))
        self.assertFalse(self.fixture.requested)

    def test_r10_footer_prevents_loading_incomplete_r10a(self):
        self.fixture.lines = list(self.lines)
        self.fixture.lines[-1] = self.lines[-1].replace("R10A", "R10")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_END_MISMATCH", "".join(self.fixture.output))
        self.assertFalse(self.fixture.requested)

    def test_in_memory_release_members_and_build_identity(self):
        self.assertEqual(r10a.PACKAGE, "C3DMOVE-L27-Jog2022-R10A")
        modules = {"C3D_JogInput_21.dll", "C3D_Collision_7.dll"}
        native = r10a.ROOT / ".build/out"
        with patch.object(r10a, "render_outline", return_value=dict(self.files)):
            # Python verification also runs on clean checkouts before compilation.
            if not all((native / name).is_file() for name in modules):
                with self.assertRaises(FileNotFoundError):
                    r10a.package_files()
                return
            parts = r10a.package_files()
        self.assertEqual({p for p in parts if p.endswith(".dll")},
                         {"native2022/" + name for name in modules})
        for name in modules:
            self.assertEqual(parts["native2022/" + name], (native / name).read_bytes())
        fixtures = {"C3DEX01_SLIDER.dxf", "C3DEX06_COVER.dxf", "C3DEX07_PUSH.dxf",
                    "C3DEX08_CHAIN.dxf", "C3DEX09_WEDGE.dxf"}
        self.assertEqual({p for p in parts if p.endswith(".dxf")}, fixtures)
        for name in fixtures:
            self.assertEqual(parts[name], (r10a.ROOT / "samples" / name).read_bytes())
        guide = (r10a.ROOT / "samples/JOG_2022_R10A.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(parts["START_HERE.txt"].decode("utf-8-sig").replace("\r\n", "\n"), guide)
        self.assertIn(b"-p:JogR10A=true", parts["Source/BUILD.txt"])
        self.assertIn(b"-p:CollisionR10=true", parts["Source/BUILD.txt"])
        self.assertIn(b"C3D_JOG_21 / ACAD2022 / L27-R10A", parts["Source/BUILD.txt"])
        for folder in ("jog", "native"):
            for source in (r10a.ROOT / folder).iterdir():
                if source.suffix in (".cs", ".csproj"):
                    self.assertEqual(parts[f"Source/{folder}/{source.name}"], source.read_bytes())
