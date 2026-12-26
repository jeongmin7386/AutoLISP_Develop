"""Check R17 sibling lookup, the R12 input protocol and release contents."""
from codecs import BOM_UTF8
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

import test_jog_loader as host
from lisp import Runtime, Sym, TRUE
import build_lever as r16
import build_cam as r17
from samples import package as archives


class CamPackageTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = r16.render_lever()
        with patch.object(r16, "render_lever", return_value=cls.base):
            cls.files = r17.render_cam()
        cls.core = Runtime(cls.files[r17.CORE])
        cls.lines = cls.files[r17.CORE].decode("utf-8-sig").splitlines()

    def setUp(self):
        self.enterContext(patch.multiple(host, CORE=r17.CORE, LOADER=r17.LOADER,
                                         PRODUCT=r17.PRODUCT, orbit_core=lambda: self.core))
        f = self.fixture = host.JogLoaderTests()
        f.files, f.lines = self.files, self.lines
        f.setUp()
        f.available.update(r16.COLLISION_FUNCTIONS)
        f.exported, f.ci = set(r16.JOG_FUNCTIONS), set(r17.COLLISION_FUNCTIONS)
        f.jog = f.root + "/native2022/C3D_JogInput_23.dll"
        f.collision = f.root + "/native2022/C3D_Collision_9.dll"
        f.paths.update((f.jog, f.collision, f.root + "/native2022/C3D_Collision_8.dll"))
        f.info.return_value = ["C3D_JOG_23", "ACAD2022", "L27-R12"]
        self.vm = f.vm
        self.vm.globals["c3d_jog_info_23"] = f.info
        self.vm.globals["*c3d-l27-r16-file*"] = "D:/previous/" + r16.CORE

    def field(self, key):
        return self.vm.call("c3d-get", Sym(key), self.vm.globals["*c3d-jm-loader-status*"])

    def test_release_markers_preflight_and_r12a_diagnostics(self):
        self.assertEqual(set(self.files), {"C3D_Core_1_86_2_L27_R17.lsp", "C3D_Load_1_86_2_L27_R17.lsp"})
        self.assertEqual(self.lines[1], ";;; C3D-PACKAGE 1.86.2-COLLISION-R17 LOADER=27 INPUT-ABI=23")
        self.assertEqual(self.lines[-1], ";;; C3D-PACKAGE-END 1.86.2-COLLISION-R17 LOADER=27")
        self.assertEqual(self.core.globals["*c3d-jb-loaded-product*"], r17.PRODUCT)
        expected = {"C3D_CI22_" + op + "_9" for op in
                    ("SCAN", "SELECTED", "PAIR", "TEST", "PREVIEW", "PROOF",
                     "BOX", "RAMP", "LEVER", "CYLINDER", "SAMPLE")}
        self.assertEqual(r17.COLLISION_FUNCTIONS, expected)
        self.assertEqual(r17._symbols(self.files[r17.CORE]), r16.JOG_FUNCTIONS | expected)
        self.assertIn("c3d-r12g-test-stage", self.core.functions)
        for data in self.files.values():
            self.assertTrue(data.startswith(BOM_UTF8))
            self.assertEqual(data.count(b"\r\n"), len(data.splitlines()))
            self.assertNotIn(b"_L27_R16.lsp", data)
            self.assertNotIn(b"C3D_Collision_8.dll", data)
            self.assertNotIn(b"*c3d-l27-r16-file*", data)
        loader = self.files[r17.LOADER].lower()
        for name in ("c:c3dcamtest", "c:c3dcamprep", "c:c3dcamset", "c:c3dcambuild", "c3d-r17-solve",
                     "c3d-r17-start", "c3d-r17-run", "c3d-r17-layout", "c3d-r17-check",
                     "c3d-r17-preview", "c3d-r17-verify-pair", "c3d-r17-result",
                     "c3d-r17-commit-guard", "c3d-r17-guard",
                     "c3d-pin-slide-config", "c3d-pin-slide-state", "c3d-pin-slide-wall", "c3d-camp-scene",
                     "c:c3dlevertest", "c:c3dleverprep", "c:c3dleverset", "c3d-r16-layout",
                     "c3d-r16-solve", "c3d-r16-verify-pair", "c:c3dmergetest", "c3d-r13-solve"):
            self.assertIn(name, self.core.functions)
            self.assertIn(name.encode(), loader)

    def test_example_16_resolves_loader_and_loads_both_dlls(self):
        f = self.fixture
        f.dialog = None
        f.vars.update(DWGNAME="C3DEX16_CAM.dxf", DWGPREFIX=f.root + "/")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        f.pick.assert_not_called()
        self.assertEqual(f.requested, [f.jog, f.collision])
        output = "".join(f.output)
        self.assertIn("[C3D L27-R17] JOG=READY / COLLISION=READY", output)
        for command in ("C3DCAMTEST", "C3DCAMPREP", "C3DCAMSET", "C3DCAMBUILD", "C3DLEVERTEST", "C3DLEVERSET"):
            self.assertIn(command, output)
        for symbol in f.ci:
            with self.subTest(missing=symbol):
                f.available.remove(symbol)
                self.assertIsNone(self.vm.call("c3d-ci22-ready"))
                f.available.add(symbol)

    def test_example_16b_upgrades_r16_by_loading_only_collision_9(self):
        f = self.fixture
        f.dialog = None
        f.available.update(f.exported)
        f.vars.update(DWGNAME="C3DEX16B_ROLLER.dxf", DWGPREFIX=f.root + "/")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        f.pick.assert_not_called()
        self.assertEqual(f.requested, [f.collision])
        self.assertEqual(self.field("collision-dll"), "READY")
        self.assertIn("16·16B 준비 C3DCAMPREP", "".join(f.output))

    def test_no_automatic_fallback_to_collision_8(self):
        f = self.fixture
        f.paths.remove(f.collision)
        f.available.update(f.exported)
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertEqual(self.field("collision-dll"), "UNAVAILABLE")
        self.assertIsNone(self.vm.call("c3d-ci22-ready"))
        self.assertFalse(f.requested)

    def test_appload_reuses_ready_modules_without_changing_the_r16_path(self):
        f = self.fixture
        f.available.update(f.exported | f.ci)
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("APPLOAD")
        f.info.assert_called_once_with()
        self.assertFalse(f.requested)
        self.assertEqual(self.vm.globals["*c3d-l27-r17-file*"], f.core)
        self.assertEqual(self.vm.globals["*c3d-l27-r16-file*"], "D:/previous/" + r16.CORE)
        self.assertEqual(self.field("jog"), "READY")
        self.assertEqual(self.field("collision-dll"), "READY")

    def test_all_previous_examples_resolve_the_r17_sibling(self):
        f = self.fixture
        f.dialog = None
        for drawing in r16.FIXTURES:
            with self.subTest(drawing=drawing):
                f.vars.update(DWGNAME=drawing, DWGPREFIX=f.root + "/")
                self.assertEqual(self.vm.call("c3d-jm-adjacent"), ["EXAMPLE", f.core])
        f.pick.assert_not_called()

    def test_incomplete_collision_module_cannot_validate_a_cylinder(self):
        self.fixture.ci.remove("C3D_CI22_CYLINDER_9")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIsNone(self.vm.call("c3d-ci22-ready"))
        self.assertEqual(self.field("collision-dll"), "UNAVAILABLE")
        self.assertEqual(self.field("jog"), "READY")

    def test_early_abi_9_without_sample_builder_cannot_report_ready(self):
        self.fixture.ci.remove("C3D_CI22_SAMPLE_9")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIsNone(self.vm.call("c3d-ci22-ready"))
        self.assertEqual(self.field("collision-dll"), "UNAVAILABLE")
        self.assertEqual(self.field("jog"), "READY")

    def test_loader_and_virtual_commands_never_create_sample_bodies(self):
        sample_calls = []
        self.vm.globals["c3d_ci22_sample_9"] = sample_calls.append
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.vm.call("c:c3dcamtest")
        self.assertIn("[C3DCAMTEST] 가상 캠 밀기 검사 32/32 통과", "".join(self.fixture.output))
        self.vm.call("c:c3dlevertest")
        self.assertIn("[C3DLEVERTEST] 가상 레버 밀기 검사 24/24 통과", "".join(self.fixture.output))
        self.assertFalse(sample_calls)

    def test_native_revision_cannot_be_replaced_with_the_lisp_revision(self):
        self.fixture.info.return_value = ["C3D_JOG_23", "ACAD2022", "L27-R17"]
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIn("JOG_PROTOCOL_MISMATCH", self.field("jog-error"))

    def test_cam_check_is_required_before_loading_the_modules(self):
        self.vm.globals["c3d-jm-command-p"] = lambda fn: None if fn == "c3d-r17-check" else TRUE
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("c3d-r17-check", self.field("core-error"))
        self.assertFalse(self.fixture.requested)

    def test_cam_commit_guard_is_required_before_loading_the_modules(self):
        self.vm.globals["c3d-jm-command-p"] = lambda fn: None if fn == "c3d-r17-commit-guard" else TRUE
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("c3d-r17-commit-guard", self.field("core-error"))
        self.assertFalse(self.fixture.requested)

    def test_r16_core_is_rejected_even_when_renamed_to_match(self):
        f = self.fixture
        self.assertIsNone(self.vm.call("c3d-jm-product-file-p", f.root + "/" + r16.CORE))
        f.lines = list(self.lines)
        f.lines[1] = f.lines[1].replace("R17", "R16")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_HEADER_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_earlier_revisions_cannot_supply_an_r17_loader_or_core(self):
        previous = ("R1", "R2", "R3", "R4", "R5", "R6", "R6A", "R6B", "R6C", "R7",
                    "R8", "R9", "R10", "R10A", "R11", "R12", "R12A", "R13", "R14", "R15", "R16")
        for tag in previous:
            with self.subTest(revision=tag):
                path = self.fixture.core.replace("_R17.", "_" + tag + ".")
                old_loader = self.fixture.loader.replace("_R17.", "_" + tag + ".")
                self.fixture.paths.add(old_loader)
                self.assertIsNone(self.vm.call("c3d-jm-release-dir", old_loader))
                self.assertIsNone(self.vm.call("c3d-jm-product-file-p", path))
                stream = iter([self.lines[0], self.lines[1].replace("R17", tag)])
                readback = self.vm.call("c3d-jm-file-read", stream)
                self.assertEqual(self.vm.call("cdr", readback), "PACKAGE_HEADER_MISMATCH")

    def test_wrong_footer_prevents_loading_a_partially_updated_core(self):
        f = self.fixture
        f.lines = list(self.lines)
        f.lines[-1] = self.lines[-1].replace("R17", "R16")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_END_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_old_loader_is_not_used_to_resolve_a_missing_sibling(self):
        f = self.fixture
        f.paths.remove(f.loader)
        f.paths.add(f.root + "/" + r16.LOADER)
        f.pick.side_effect = None
        f.pick.return_value = f.root + "/" + r16.LOADER
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertEqual(f.pick.call_args.args[1], r17.LOADER)
        self.assertFalse(f.requested)

    def test_wrong_core_size_blocks_loading(self):
        f = self.fixture
        sizes = {f.loader: len(self.files[r17.LOADER]), f.core: len(self.files[r17.CORE]) - 1}
        self.vm.globals["vl-file-size"] = sizes.get
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_SIZE_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_full_release_and_workspace_copies_in_an_isolated_directory(self):
        native = r17.ROOT / ".build/out"
        with patch.object(r16, "render_lever", return_value=self.base):
            if not all((native / dll).is_file() for dll in (r17.JOG_DLL, r17.COLLISION_DLL)):
                with self.assertRaises(FileNotFoundError):
                    r17.package_files()
                return
            parts = r17.package_files()
        self.assertEqual({name for name in parts if name.endswith(".lsp")}, set(self.files))
        self.assertEqual({name for name in parts if name.endswith(".dll")},
                         {"native2022/C3D_JogInput_23.dll", "native2022/C3D_Collision_9.dll"})
        self.assertIn(b"-p:JogR12=true", parts["Source/BUILD.txt"])
        self.assertIn(b"-p:CollisionR17=true", parts["Source/BUILD.txt"])
        self.assertIn(b"C3D_JOG_23 / ACAD2022 / L27-R12", parts["Source/BUILD.txt"])
        self.assertIn("Source/native/Cylinder2022.cs", parts)
        self.assertIn("Source/native/Sample2022.cs", parts)
        for folder in ("native", "jog"):
            for source in (r17.ROOT / folder).iterdir():
                if source.suffix in (".cs", ".csproj"):
                    self.assertEqual(parts[f"Source/{folder}/{source.name}"], source.read_bytes())
        for dll in (r17.JOG_DLL, r17.COLLISION_DLL):
            self.assertEqual(parts["native2022/" + dll], (native / dll).read_bytes())
        partial = parts["native2022/" + r17.COLLISION_DLL].replace(b"C3D_CI22_CYLINDER_9", b"C3D_CI22_CYLINDER_8")
        with patch.object(Path, "read_bytes", return_value=partial):
            with self.assertRaisesRegex(ValueError, "exports"):
                r17._module(r17.COLLISION_DLL, r17.COLLISION_FUNCTIONS)
        for name, data in self.files.items():
            self.assertEqual(parts[name], data)
        samples = r17.ROOT / "samples"
        guide = (samples / "JOG_2022_R17.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(parts["START_HERE.txt"].decode("utf-8-sig").replace("\r\n", "\n"), guide)
        drawings = set(r16.FIXTURES) | {"C3DEX16_CAM.dxf", "C3DEX16B_ROLLER.dxf"}
        self.assertEqual({name for name in parts if name.endswith(".dxf")}, drawings)
        for drawing in drawings:
            self.assertEqual(parts[drawing], (samples / drawing).read_bytes())
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            root = workspace / "C3DMOVE"
            root.mkdir()
            with patch.multiple(r17, ROOT=root, DIST=root / "dist"), \
                    patch.object(archives, "DIST", root / "dist"), \
                    patch.object(r17, "package_files", return_value=parts), patch("builtins.print"):
                archive = r17.package()
            self.assertEqual(archive, root / "dist/C3DMOVE_R17.zip")
            with ZipFile(archive) as bundle:
                self.assertIsNone(bundle.testzip())
                self.assertEqual(bundle.namelist(), list(parts))
                for name, data in parts.items():
                    self.assertEqual(bundle.read(name), data, name)
            self.assertEqual((workspace / "C3DMOVE_R17.zip").read_bytes(), archive.read_bytes())
            self.assertEqual((workspace / "C3DEX16_CAM.dxf").read_bytes(), parts[r17.EXAMPLE])
            self.assertEqual((workspace / "C3DEX16B_ROLLER.dxf").read_bytes(), parts[r17.ROLLER])
            self.assertEqual((workspace / "C3DMOVE_R17_START.txt").read_bytes(), parts["START_HERE.txt"])
