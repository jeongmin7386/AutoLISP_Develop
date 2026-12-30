"""Run the generated R9 loader and inspect its release members without publishing."""
from codecs import BOM_UTF8
from unittest import TestCase
from unittest.mock import patch

import test_jog_loader as host
from lisp import Runtime, Sym, TRUE
import build_chain as r9
import build_push as r8


class ChainPackageTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = r9.render_chain()
        cls.core = Runtime(cls.files[r9.CORE])
        cls.lines = cls.files[r9.CORE].decode("utf-8-sig").splitlines()

    def setUp(self):
        self.enterContext(patch.multiple(host, CORE=r9.CORE, LOADER=r9.LOADER,
                                         PRODUCT=r9.PRODUCT, orbit_core=lambda: self.core))
        f = self.fixture = host.JogLoaderTests()
        f.files, f.lines = self.files, self.lines
        f.setUp()
        f.available.update(r8.JOG_FUNCTIONS)
        f.exported = set(r9.JOG_FUNCTIONS)
        f.jog = f.root + "/native2022/" + r9.JOG_DLL
        f.collision = f.root + "/native2022/" + r9.COLLISION_DLL
        f.paths.update((f.jog, f.collision))
        f.ci = set(r9.COLLISION_FUNCTIONS)
        f.info.return_value = ["C3D_JOG_19", "ACAD2022", "L27-R9"]
        self.vm = f.vm
        self.vm.globals["c3d_jog_info_19"] = f.info
        self.vm.globals["*c3d-l27-r8-file*"] = "D:/previous/" + r8.CORE

    def field(self, name):
        return self.vm.call("c3d-get", Sym(name), self.vm.globals["*c3d-jm-loader-status*"])

    def test_r9_markers_and_both_push_paths_are_registered(self):
        self.assertEqual(set(self.files), {"C3D_Core_1_86_2_L27_R9.lsp", "C3D_Load_1_86_2_L27_R9.lsp"})
        self.assertEqual(self.lines[1], ";;; C3D-PACKAGE 1.86.2-COLLISION-R9 LOADER=27 INPUT-ABI=19")
        self.assertEqual(self.lines[-1], ";;; C3D-PACKAGE-END 1.86.2-COLLISION-R9 LOADER=27")
        self.assertEqual(self.core.globals["*c3d-jb-loaded-product*"], r9.PRODUCT)
        for data in self.files.values():
            self.assertTrue(data.startswith(BOM_UTF8))
            self.assertEqual(data.count(b"\r\n"), len(data.splitlines()))
            self.assertNotIn(b"C3D_JogInput_18.dll", data)
        self.assertIn(b"DLL 19]", self.files[r9.LOADER])
        self.assertIn(b"DLL v19", self.files[r9.CORE])
        self.assertEqual(r9._symbols(self.files[r9.CORE]), r9.JOG_FUNCTIONS | r9.COLLISION_FUNCTIONS)
        for name in ("c:c3dchainprep", "c:c3dchaintest", "c3d-r9-solve", "c3d-r9-start",
                     "c3d-r9-preview", "c3d-r9-check", "c3d-r9-verify-pair", "c:c3dpushprep",
                     "c:c3dpushtest", "c3d-r8-solve", "c3d-r8-preview"):
            self.assertIn(name, self.core.functions)
            self.assertIn(name.encode(), self.files[r9.LOADER].lower())

    def test_08_resolves_siblings_and_loads_new_input_and_collision(self):
        f = self.fixture
        f.dialog = None
        f.vars.update(DWGNAME="C3DEX08_CHAIN.dxf", DWGPREFIX=f.root + "/")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        f.pick.assert_not_called()
        self.assertEqual(f.requested, [f.root + "/native2022/C3D_JogInput_19.dll",
                                       f.root + "/native2022/C3D_Collision_6.dll"])
        self.assertIn("[C3D L27-R9] JOG=READY / COLLISION=READY", "".join(f.output))
        self.assertIn("C3DCHAINPREP", "".join(f.output))
        self.assertIn("C3DCHAINTEST", "".join(f.output))

    def test_07_keeps_existing_collision_abi_but_requires_new_input(self):
        f = self.fixture
        f.dialog = None
        f.vars.update(DWGNAME="C3DEX07_PUSH.dxf", DWGPREFIX=f.root + "/")
        f.available.update(r8.COLLISION_FUNCTIONS)
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        self.assertEqual(f.requested, [f.jog])
        self.assertEqual(self.field("collision-dll"), "READY")

    def test_r8_cannot_supply_missing_boundary_export(self):
        self.fixture.exported.remove("C3D_PV_BOUNDARY_19")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIn("C3D_PV_BOUNDARY_19", self.field("jog-error").upper())
        self.fixture.info.assert_not_called()

    def test_wrong_info_tag_does_not_authorize_movement(self):
        self.fixture.info.return_value = ["C3D_JOG_19", "ACAD2022", "L27-R8"]
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIn("JOG_PROTOCOL_MISMATCH", self.field("jog-error"))

    def test_missing_pair_verification_prevents_native_load(self):
        self.vm.globals["c3d-jm-command-p"] = lambda fn: None if fn == "c3d-r9-verify-pair" else TRUE
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("c3d-r9-verify-pair", self.field("core-error"))
        self.assertFalse(self.fixture.requested)

    def test_r8_core_cannot_replace_r9(self):
        self.assertIsNone(self.vm.call("c3d-jm-product-file-p", self.vm.globals["*c3d-l27-r8-file*"]))
        self.fixture.lines = list(self.lines)
        self.fixture.lines[1] = self.lines[1].replace("R9", "R8")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_HEADER_MISMATCH", "".join(self.fixture.output))
        self.assertFalse(self.fixture.requested)

    def test_in_memory_release_members_and_build_identity(self):
        self.assertEqual(r9.PACKAGE, "C3DMOVE-L27-Jog2022-R9")
        modules = {"C3D_JogInput_19.dll", "C3D_Collision_6.dll"}
        native = r9.ROOT / ".build/out"
        with patch.object(r9, "render_chain", return_value=dict(self.files)):
            # The Python suite also runs before compilation on clean checkouts.
            if not all((native / name).is_file() for name in modules):
                with self.assertRaises(FileNotFoundError):
                    r9.package_files()
                return
            parts = r9.package_files()
        self.assertEqual({p for p in parts if p.endswith(".dll")},
                         {"native2022/" + name for name in modules})
        for name in modules:
            self.assertEqual(parts["native2022/" + name], (native / name).read_bytes())
        fixtures = {"C3DEX01_SLIDER.dxf", "C3DEX06_COVER.dxf", "C3DEX07_PUSH.dxf", "C3DEX08_CHAIN.dxf"}
        self.assertEqual({p for p in parts if p.endswith(".dxf")}, fixtures)
        for name in fixtures:
            self.assertEqual(parts[name], (r9.ROOT / "samples" / name).read_bytes())
        guide = (r9.ROOT / "samples/JOG_2022_R9.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(parts["START_HERE.txt"].decode("utf-8-sig").replace("\r\n", "\n"), guide)
        self.assertIn(b"-p:JogR9=true", parts["Source/BUILD.txt"])
        self.assertIn(b"-p:CollisionR8=true", parts["Source/BUILD.txt"])
