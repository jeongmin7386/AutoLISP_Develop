"""Check R14 sibling lookup and Jog 23 / collision 8 upgrade behavior."""
from codecs import BOM_UTF8
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

import test_jog_loader as host
from lisp import Runtime, Sym, TRUE
import build_merge as r13
import build_rotary as r14
from samples import package as archives


class RotaryPackageTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = r14.render_rotary()
        cls.core = Runtime(cls.files[r14.CORE])
        cls.lines = cls.files[r14.CORE].decode("utf-8-sig").splitlines()

    def setUp(self):
        self.enterContext(patch.multiple(host, CORE=r14.CORE, LOADER=r14.LOADER,
                                         PRODUCT=r14.PRODUCT, orbit_core=lambda: self.core))
        f = self.fixture = host.JogLoaderTests()
        f.files, f.lines = self.files, self.lines
        f.setUp()
        f.available.update(r13.COLLISION_FUNCTIONS)
        f.exported, f.ci = set(r13.JOG_FUNCTIONS), set(r14.COLLISION_FUNCTIONS)
        f.jog = f.root + "/native2022/C3D_JogInput_23.dll"
        f.collision = f.root + "/native2022/C3D_Collision_8.dll"
        f.paths.update((f.jog, f.collision, f.root + "/native2022/C3D_Collision_7.dll"))
        f.info.return_value = ["C3D_JOG_23", "ACAD2022", "L27-R12"]
        self.vm = f.vm
        self.vm.globals["c3d_jog_info_23"] = f.info
        self.vm.globals["*c3d-l27-r13-file*"] = "D:/previous/" + r13.CORE

    def field(self, key):
        return self.vm.call("c3d-get", Sym(key), self.vm.globals["*c3d-jm-loader-status*"])

    def test_release_markers_preflight_and_r12a_diagnostics(self):
        self.assertEqual(set(self.files), {"C3D_Core_1_86_2_L27_R14.lsp", "C3D_Load_1_86_2_L27_R14.lsp"})
        self.assertEqual(self.lines[1], ";;; C3D-PACKAGE 1.86.2-COLLISION-R14 LOADER=27 INPUT-ABI=23")
        self.assertEqual(self.lines[-1], ";;; C3D-PACKAGE-END 1.86.2-COLLISION-R14 LOADER=27")
        self.assertEqual(self.core.globals["*c3d-jb-loaded-product*"], r14.PRODUCT)
        expected = {"C3D_CI22_" + op + "_8" for op in
                    ("SCAN", "SELECTED", "PAIR", "TEST", "PREVIEW", "PROOF", "BOX", "RAMP", "LEVER")}
        self.assertEqual(r14.COLLISION_FUNCTIONS, expected)
        self.assertEqual(r14._symbols(self.files[r14.CORE]), r13.JOG_FUNCTIONS | expected)
        self.assertIn("c3d-r12g-test-stage", self.core.functions)
        for data in self.files.values():
            self.assertTrue(data.startswith(BOM_UTF8))
            self.assertEqual(data.count(b"\r\n"), len(data.splitlines()))
            self.assertNotIn(b"_L27_R13.lsp", data)
            self.assertNotIn(b"*c3d-l27-r13-file*", data)
            self.assertNotIn(b"C3D_Collision_7.dll", data)
        loader = self.files[r14.LOADER].lower()
        for name in ("c:c3drotarytest", "c:c3drotaryprep", "c:c3drotaryset", "c3d-r14-layout",
                     "c3d-r14-start", "c3d-r14-solve",
                     "c3d-r14-check", "c3d-r14-run", "c3d-r14-preview", "c3d-r14-verify-pair",
                     "c3d-r14-result", "c3d-r14-commit-guard", "c3d-r14-guard",
                     "c:c3dmergetest", "c:c3dmergeprep",
                     "c3d-r13-solve", "c3d-r13-run", "c3d-r13-result", "c3d-r13-valid-graph",
                     "c:c3dbranchtest", "c:c3dbranchprep", "c3d-r12-solve", "c3d-r12-verify-pair"):
            self.assertIn(name, self.core.functions)
            self.assertIn(name.encode(), loader)

    def test_example_13_resolves_loader_and_loads_both_modules(self):
        f = self.fixture
        f.dialog = None
        f.vars.update(DWGNAME="C3DEX13_ROTARY.dxf", DWGPREFIX=f.root + "/")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        f.pick.assert_not_called()
        self.assertEqual(f.requested, [f.jog, f.collision])
        output = "".join(f.output)
        self.assertIn("[C3D L27-R14] JOG=READY / COLLISION=READY", output)
        for command in ("C3DROTARYTEST", "C3DROTARYPREP", "C3DROTARYSET", "C3DMERGETEST", "C3DMERGEPREP"):
            self.assertIn(command, output)
        for symbol in f.ci:
            with self.subTest(missing=symbol):
                f.available.remove(symbol)
                self.assertIsNone(self.vm.call("c3d-ci22-ready"))
                f.available.add(symbol)

    def test_offset_example_resolves_loader_and_displays_custom_setup(self):
        f = self.fixture
        f.dialog = None
        f.vars.update(DWGNAME="C3DEX13B_OFFSET.dxf", DWGPREFIX=f.root + "/")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        f.pick.assert_not_called()
        self.assertIn("예제 13B", "".join(f.output))
        self.assertIn("C3DROTARYSET", "".join(f.output))

    def test_r13_upgrade_loads_only_collision_8(self):
        f = self.fixture
        f.available.update(f.exported)
        f.dialog = None
        f.vars.update(DWGNAME="C3DEX12_MERGE.dxf", DWGPREFIX=f.root + "/")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        self.assertEqual(f.requested, [f.collision])
        self.assertEqual(self.field("collision-dll"), "READY")

    def test_missing_lever_cannot_be_supplied_by_old_ramp_and_box_exports(self):
        self.fixture.ci.remove("C3D_CI22_LEVER_8")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIsNone(self.vm.call("c3d-ci22-ready"))
        self.assertEqual(self.field("collision-dll"), "UNAVAILABLE")
        self.assertEqual(self.field("jog"), "READY")

    def test_missing_collision_8_file_never_falls_back_to_collision_7(self):
        f = self.fixture
        f.paths.remove(f.collision)
        f.available.update(f.exported)
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertFalse(f.requested)
        self.assertEqual(self.field("collision-dll"), "UNAVAILABLE")
        self.assertIsNone(self.vm.call("c3d-ci22-ready"))

    def test_appload_reuses_ready_modules_without_changing_the_r13_path(self):
        f = self.fixture
        f.available.update(f.exported | f.ci)
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("APPLOAD")
        f.info.assert_called_once_with()
        self.assertFalse(f.requested)
        self.assertEqual(self.vm.globals["*c3d-l27-r14-file*"], f.core)
        self.assertEqual(self.vm.globals["*c3d-l27-r13-file*"], "D:/previous/" + r13.CORE)
        self.assertEqual(self.field("jog"), "READY")
        self.assertEqual(self.field("collision-dll"), "READY")

    def test_unchanged_merge_command_runs_all_previous_cases(self):
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.vm.call("c:c3dmergetest")
        self.assertIn("[C3DMERGETEST] 가상 합류 밀기 검사 24/24 통과", "".join(self.fixture.output))

    def test_native_revision_cannot_be_replaced_with_the_lisp_revision(self):
        self.fixture.info.return_value = ["C3D_JOG_23", "ACAD2022", "L27-R14"]
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIn("JOG_PROTOCOL_MISMATCH", self.field("jog-error"))

    def test_rotary_check_is_required_before_loading_the_modules(self):
        self.vm.globals["c3d-jm-command-p"] = lambda fn: None if fn == "c3d-r14-check" else TRUE
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("c3d-r14-check", self.field("core-error"))
        self.assertFalse(self.fixture.requested)

    def test_custom_layout_validation_is_required_before_loading_the_modules(self):
        self.vm.globals["c3d-jm-command-p"] = lambda fn: None if fn == "c3d-r14-layout" else TRUE
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("c3d-r14-layout", self.field("core-error"))
        self.assertFalse(self.fixture.requested)

    def test_r13_core_is_rejected_even_when_renamed_to_match(self):
        f = self.fixture
        self.assertIsNone(self.vm.call("c3d-jm-product-file-p", f.root + "/" + r13.CORE))
        f.lines = list(self.lines)
        f.lines[1] = f.lines[1].replace("R14", "R13")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_HEADER_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_old_loader_is_not_used_to_resolve_a_missing_sibling(self):
        f = self.fixture
        f.paths.remove(f.loader)
        f.paths.add(f.root + "/" + r13.LOADER)
        f.pick.side_effect = None
        f.pick.return_value = f.root + "/" + r13.LOADER
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertEqual(f.pick.call_args.args[1], r14.LOADER)
        self.assertFalse(f.requested)

    def test_wrong_core_size_blocks_loading(self):
        f = self.fixture
        sizes = {f.loader: len(self.files[r14.LOADER]), f.core: len(self.files[r14.CORE]) - 1}
        self.vm.globals["vl-file-size"] = sizes.get
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_SIZE_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_full_release_and_workspace_copies_in_an_isolated_directory(self):
        native = r14.ROOT / ".build/out"
        with patch.object(r14, "render_rotary", side_effect=self.files.copy):
            # Checkouts without a native build must fail before writing a package.
            if not all((native / dll).is_file() for dll in (r14.JOG_DLL, r14.COLLISION_DLL)):
                with self.assertRaises(FileNotFoundError):
                    r14.package_files()
                return
            parts = r14.package_files()
        self.assertEqual({name for name in parts if name.endswith(".dll")},
                         {"native2022/C3D_JogInput_23.dll", "native2022/C3D_Collision_8.dll"})
        for dll in (r14.JOG_DLL, r14.COLLISION_DLL):
            self.assertEqual(parts["native2022/" + dll], (native / dll).read_bytes())
        partial = parts["native2022/" + r14.COLLISION_DLL].replace(b"C3D_CI22_LEVER_8", b"C3D_CI22_LEVER_7")
        with patch.object(Path, "read_bytes", return_value=partial):
            with self.assertRaisesRegex(ValueError, "exports"):
                r14._module(r14.COLLISION_DLL, r14.COLLISION_FUNCTIONS)
        incomplete = parts["native2022/" + r14.COLLISION_DLL].replace("PROFILE".encode("utf-16le"), bytes(14))
        with patch.object(Path, "read_bytes", return_value=incomplete):
            with self.assertRaisesRegex(ValueError, "profile"):
                r14._module(r14.COLLISION_DLL, r14.COLLISION_FUNCTIONS)
        self.assertEqual({name for name in parts if name.endswith(".lsp")}, set(self.files))
        self.assertIn(b"-p:JogR12=true", parts["Source/BUILD.txt"])
        self.assertIn(b"-p:CollisionR14=true", parts["Source/BUILD.txt"])
        self.assertIn(b"C3D_JOG_23 / ACAD2022 / L27-R12", parts["Source/BUILD.txt"])
        for folder in ("jog", "native"):
            for source in (r14.ROOT / folder).iterdir():
                if source.suffix in (".cs", ".csproj"):
                    self.assertEqual(parts[f"Source/{folder}/{source.name}"], source.read_bytes())
        for name, data in self.files.items():
            self.assertEqual(parts[name], data)
        samples = r14.ROOT / "samples"
        guide = (samples / "JOG_2022_R14.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(parts["START_HERE.txt"].decode("utf-8-sig").replace("\r\n", "\n"), guide)
        drawings = set(r13.FIXTURES) | {"C3DEX13_ROTARY.dxf", "C3DEX13B_OFFSET.dxf"}
        self.assertEqual({name for name in parts if name.endswith(".dxf")}, drawings)
        for name in drawings:
            self.assertEqual(parts[name], (samples / name).read_bytes())
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            root = workspace / "C3DMOVE"
            root.mkdir()
            with patch.multiple(r14, ROOT=root, DIST=root / "dist"), \
                    patch.object(archives, "DIST", root / "dist"), \
                    patch.object(r14, "package_files", return_value=parts), patch("builtins.print"):
                archive = r14.package()
            self.assertEqual(archive, root / "dist/C3DMOVE_R14.zip")
            with ZipFile(archive) as bundle:
                self.assertIsNone(bundle.testzip())
                self.assertEqual(bundle.namelist(), list(parts))
                for name, data in parts.items():
                    self.assertEqual(bundle.read(name), data, name)
            self.assertEqual((workspace / "C3DMOVE_R14.zip").read_bytes(), archive.read_bytes())
            self.assertEqual((workspace / "C3DEX13_ROTARY.dxf").read_bytes(), parts[r14.EXAMPLE])
            self.assertEqual((workspace / "C3DEX13B_OFFSET.dxf").read_bytes(), parts[r14.OFFSET_EXAMPLE])
            self.assertEqual((workspace / "C3DMOVE_R14_START.txt").read_bytes(), parts["START_HERE.txt"])
