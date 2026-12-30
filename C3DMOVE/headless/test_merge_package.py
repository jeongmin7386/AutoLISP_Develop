"""Check R13 sibling lookup, the R12 input protocol and release contents."""
from codecs import BOM_UTF8
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

import test_jog_loader as host
from lisp import Runtime, Sym, TRUE
import build_branch as r12
import build_merge as r13
from samples import package as archives


class MergePackageTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = r12.render_branch()
        with patch.object(r12, "render_branch", return_value=cls.base):
            cls.files = r13.render_merge()
        cls.core = Runtime(cls.files[r13.CORE])
        cls.lines = cls.files[r13.CORE].decode("utf-8-sig").splitlines()

    def setUp(self):
        self.enterContext(patch.multiple(host, CORE=r13.CORE, LOADER=r13.LOADER,
                                         PRODUCT=r13.PRODUCT, orbit_core=lambda: self.core))
        f = self.fixture = host.JogLoaderTests()
        f.files, f.lines = self.files, self.lines
        f.setUp()
        f.exported, f.ci = set(r12.JOG_FUNCTIONS), set(r12.COLLISION_FUNCTIONS)
        f.jog = f.root + "/native2022/C3D_JogInput_23.dll"
        f.collision = f.root + "/native2022/C3D_Collision_7.dll"
        f.paths.update((f.jog, f.collision))
        f.info.return_value = ["C3D_JOG_23", "ACAD2022", "L27-R12"]
        self.vm = f.vm
        self.vm.globals["c3d_jog_info_23"] = f.info
        self.vm.globals["*c3d-l27-r12-file*"] = "D:/previous/" + r12.CORE

    def field(self, key):
        return self.vm.call("c3d-get", Sym(key), self.vm.globals["*c3d-jm-loader-status*"])

    def test_release_markers_preflight_and_r12a_diagnostics(self):
        self.assertEqual(set(self.files), {"C3D_Core_1_86_2_L27_R13.lsp", "C3D_Load_1_86_2_L27_R13.lsp"})
        self.assertEqual(self.lines[1], ";;; C3D-PACKAGE 1.86.2-COLLISION-R13 LOADER=27 INPUT-ABI=23")
        self.assertEqual(self.lines[-1], ";;; C3D-PACKAGE-END 1.86.2-COLLISION-R13 LOADER=27")
        self.assertEqual(self.core.globals["*c3d-jb-loaded-product*"], r13.PRODUCT)
        self.assertEqual(r13._symbols(self.files[r13.CORE]), r12.JOG_FUNCTIONS | r12.COLLISION_FUNCTIONS)
        self.assertIn("c3d-r12g-test-stage", self.core.functions)
        for data in self.files.values():
            self.assertTrue(data.startswith(BOM_UTF8))
            self.assertEqual(data.count(b"\r\n"), len(data.splitlines()))
            self.assertNotIn(b"_L27_R12.lsp", data)
            self.assertNotIn(b"*c3d-l27-r12-file*", data)
        loader = self.files[r13.LOADER].lower()
        for name in ("c:c3dmergetest", "c:c3dmergeprep", "c3d-r13-solve", "c3d-r13-run",
                     "c3d-r13-result", "c3d-r13-valid-graph", "c3d-r13-parallel-p",
                     "c3d-r13-level", "c:c3dbranchtest",
                     "c:c3dbranchprep", "c3d-r12-solve", "c3d-r12-verify-pair"):
            self.assertIn(name, self.core.functions)
            self.assertIn(name.encode(), loader)

    def test_example_12_resolves_loader_and_loads_the_r12_binaries(self):
        f = self.fixture
        f.dialog = None
        f.vars.update(DWGNAME="C3DEX12_MERGE.dxf", DWGPREFIX=f.root + "/")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        f.pick.assert_not_called()
        self.assertEqual(f.requested, [f.jog, f.collision])
        output = "".join(f.output)
        self.assertIn("[C3D L27-R13] JOG=READY / COLLISION=READY", output)
        for command in ("C3DMERGETEST", "C3DMERGEPREP", "C3DBRANCHPREP", "C3DBRANCHTEST"):
            self.assertIn(command, output)

    def test_appload_reuses_ready_modules_without_changing_the_r12_path(self):
        f = self.fixture
        f.available.update(f.exported | f.ci)
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("APPLOAD")
        f.info.assert_called_once_with()
        self.assertFalse(f.requested)
        self.assertEqual(self.vm.globals["*c3d-l27-r13-file*"], f.core)
        self.assertEqual(self.vm.globals["*c3d-l27-r12-file*"], "D:/previous/" + r12.CORE)
        self.assertEqual(self.field("jog"), "READY")
        self.assertEqual(self.field("collision-dll"), "READY")

    def test_unchanged_branch_command_runs_all_previous_cases(self):
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.vm.call("c:c3dbranchtest")
        self.assertIn("[C3DBRANCHTEST] 가상 분기 밀기 검사 16/16 통과", "".join(self.fixture.output))

    def test_native_revision_cannot_be_replaced_with_the_lisp_revision(self):
        self.fixture.info.return_value = ["C3D_JOG_23", "ACAD2022", "L27-R13"]
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIn("JOG_PROTOCOL_MISMATCH", self.field("jog-error"))

    def test_graph_validation_is_required_before_loading_the_modules(self):
        self.vm.globals["c3d-jm-command-p"] = lambda fn: None if fn == "c3d-r13-valid-graph" else TRUE
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("c3d-r13-valid-graph", self.field("core-error"))
        self.assertFalse(self.fixture.requested)

    def test_r12_core_is_rejected_even_when_renamed_to_match(self):
        f = self.fixture
        self.assertIsNone(self.vm.call("c3d-jm-product-file-p", f.root + "/" + r12.CORE))
        f.lines = list(self.lines)
        f.lines[1] = f.lines[1].replace("R13", "R12")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_HEADER_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_old_loader_is_not_used_to_resolve_a_missing_sibling(self):
        f = self.fixture
        f.paths.remove(f.loader)
        f.paths.add(f.root + "/" + r12.LOADER)
        f.pick.side_effect = None
        f.pick.return_value = f.root + "/" + r12.LOADER
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertEqual(f.pick.call_args.args[1], r13.LOADER)
        self.assertFalse(f.requested)

    def test_wrong_core_size_blocks_loading(self):
        f = self.fixture
        sizes = {f.loader: len(self.files[r13.LOADER]), f.core: len(self.files[r13.CORE]) - 1}
        self.vm.globals["vl-file-size"] = sizes.get
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_SIZE_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_full_release_and_workspace_copies_in_an_isolated_directory(self):
        with patch.object(r12, "render_branch", side_effect=self.base.copy):
            # Checkouts without a native build must fail before writing a package.
            if not all((r12.ROOT / ".build/out" / dll).is_file()
                       for dll in (r12.JOG_DLL, r12.COLLISION_DLL)):
                with self.assertRaises(FileNotFoundError):
                    r13.package_files()
                return
            previous, parts = r12.package_files(), r13.package_files()
        shared = set(previous) - {r12.CORE, r12.LOADER, "START_HERE.txt"}
        self.assertEqual(set(parts), shared | {r13.CORE, r13.LOADER, "START_HERE.txt", "C3DEX12_MERGE.dxf"})
        for name in shared:
            self.assertEqual(parts[name], previous[name], name)
        self.assertEqual({name for name in parts if name.endswith(".dll")},
                         {"native2022/C3D_JogInput_23.dll", "native2022/C3D_Collision_7.dll"})
        self.assertIn(b"-p:JogR12=true", parts["Source/BUILD.txt"])
        self.assertIn(b"-p:CollisionR10=true", parts["Source/BUILD.txt"])
        for name, data in self.files.items():
            self.assertEqual(parts[name], data)
        samples = r13.ROOT / "samples"
        guide = (samples / "JOG_2022_R13.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(parts["START_HERE.txt"].decode("utf-8-sig").replace("\r\n", "\n"), guide)
        self.assertEqual(parts["C3DEX12_MERGE.dxf"], (samples / "C3DEX12_MERGE.dxf").read_bytes())
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            root = workspace / "C3DMOVE"
            root.mkdir()
            with patch.multiple(r13, ROOT=root, DIST=root / "dist"), \
                    patch.object(archives, "DIST", root / "dist"), \
                    patch.object(r13, "package_files", return_value=parts), patch("builtins.print"):
                archive = r13.package()
            self.assertEqual(archive, root / "dist/C3DMOVE_R13.zip")
            with ZipFile(archive) as bundle:
                self.assertIsNone(bundle.testzip())
                self.assertEqual(bundle.namelist(), list(parts))
                for name, data in parts.items():
                    self.assertEqual(bundle.read(name), data, name)
            self.assertEqual((workspace / "C3DMOVE_R13.zip").read_bytes(), archive.read_bytes())
            self.assertEqual((workspace / "C3DEX12_MERGE.dxf").read_bytes(), parts[r13.EXAMPLE])
            self.assertEqual((workspace / "C3DMOVE_R13_START.txt").read_bytes(), parts["START_HERE.txt"])
