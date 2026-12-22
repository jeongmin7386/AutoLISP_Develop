"""Check R18 sibling lookup, the Jog 24 input protocol and release contents."""
from codecs import BOM_UTF8
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, call, patch
from zipfile import ZipFile

import test_jog_loader as host
from lisp import Runtime, Sym, TRUE
import build_cam as r17
import build_spring as r18
from samples import package as archives


class SpringPackageTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = r17.render_cam()
        with patch.object(r17, "render_cam", return_value=cls.base):
            cls.files = r18.render_spring()
        cls.core = Runtime(cls.files[r18.CORE])
        cls.lines = cls.files[r18.CORE].decode("utf-8-sig").splitlines()

    def setUp(self):
        self.enterContext(patch.multiple(host, CORE=r18.CORE, LOADER=r18.LOADER,
                                         PRODUCT=r18.PRODUCT, orbit_core=lambda: self.core))
        f = self.fixture = host.JogLoaderTests()
        f.files, f.lines = self.files, self.lines
        f.setUp()
        f.available.update(r17.COLLISION_FUNCTIONS | r17.JOG_FUNCTIONS)
        f.exported, f.ci = set(r18.JOG_FUNCTIONS), set(r18.COLLISION_FUNCTIONS)
        f.jog = f.root + "/native2022/C3D_JogInput_24.dll"
        f.collision = f.root + "/native2022/C3D_Collision_10.dll"
        f.paths.update((f.jog, f.collision, f.root + "/native2022/C3D_Collision_9.dll",
                        f.root + "/native2022/C3D_JogInput_23.dll"))
        f.info.return_value = ["C3D_JOG_24", "ACAD2022", "L27-R18"]
        self.vm = f.vm
        self.vm.globals["c3d_jog_info_24"] = f.info
        self.vm.globals["*c3d-l27-r17-file*"] = "D:/previous/" + r17.CORE

    def field(self, key):
        return self.vm.call("c3d-get", Sym(key), self.vm.globals["*c3d-jm-loader-status*"])

    def test_release_markers_preflight_and_r12a_diagnostics(self):
        self.assertEqual(set(self.files), {"C3D_Core_1_86_2_L27_R18.lsp", "C3D_Load_1_86_2_L27_R18.lsp"})
        self.assertEqual(self.lines[1], ";;; C3D-PACKAGE 1.86.2-COLLISION-R18 LOADER=27 INPUT-ABI=24")
        self.assertEqual(self.lines[-1], ";;; C3D-PACKAGE-END 1.86.2-COLLISION-R18 LOADER=27")
        self.assertEqual(self.core.globals["*c3d-jb-loaded-product*"], r18.PRODUCT)
        expected = {"C3D_CI22_" + op + "_10" for op in
                    ("SCAN", "SELECTED", "PAIR", "TEST", "PREVIEW", "PROOF",
                     "BOX", "RAMP", "LEVER", "CYLINDER", "SAMPLE")}
        self.assertEqual(r18.COLLISION_FUNCTIONS, expected)
        self.assertEqual(r18.JOG_FUNCTIONS, {fn.replace("_23", "_24") for fn in r17.JOG_FUNCTIONS})
        self.assertEqual(len(r18.JOG_FUNCTIONS), 14)
        self.assertEqual(r18._symbols(self.files[r18.CORE]), r18.JOG_FUNCTIONS | expected)
        self.assertIn("c3d-r12g-test-stage", self.core.functions)
        for data in self.files.values():
            self.assertTrue(data.startswith(BOM_UTF8))
            self.assertEqual(data.count(b"\r\n"), len(data.splitlines()))
            self.assertNotIn(b"_L27_R17.lsp", data)
            self.assertNotIn(b"C3D_Collision_9.dll", data)
            self.assertNotIn(b"C3D_JogInput_23.dll", data)
            self.assertNotIn(b"L27-R12", data)
            self.assertNotIn(b"INPUT-ABI=23", data)
            self.assertNotIn(b"Collision 9", data)
            self.assertNotIn(b"*c3d-l27-r17-file*", data)
        loader = self.files[r18.LOADER].lower()
        for name in ("c:c3dspringtest", "c:c3dspringprep", "c:c3dspringset", "c:c3dspringbuild",
                     "c3d-r18-solve", "c3d-r18-run", "c3d-r18-dimensions", "c3d-r18-demo", "c3d-springp-scene",
                     "c3d-r18-active", "c3d-r18-start", "c3d-r18-receipt", "c3d-r18-result", "c3d-r18-check",
                     "c3d-r18-show-args", "c3d-springp-layout", "c3d-springp-command-p",
                     "c:c3dcamtest", "c:c3dcamprep", "c:c3dcamset", "c:c3dcambuild", "c3d-r17-solve",
                     "c3d-r17-start", "c3d-r17-run", "c3d-r17-layout", "c3d-r17-check",
                     "c3d-r17-preview", "c3d-r17-verify-pair", "c3d-r17-result",
                     "c3d-r17-commit-guard", "c3d-r17-guard",
                     "c3d-pin-slide-config", "c3d-pin-slide-state", "c3d-pin-slide-wall", "c3d-camp-scene",
                     "c:c3dlevertest", "c:c3dleverprep", "c:c3dleverset", "c3d-r16-layout",
                     "c3d-r16-solve", "c3d-r16-verify-pair", "c:c3dmergetest", "c3d-r13-solve"):
            self.assertIn(name, self.core.functions)
            self.assertIn(name.encode(), loader)

    def test_example_17_resolves_loader_and_loads_both_dlls(self):
        f = self.fixture
        f.dialog = None
        f.vars.update(DWGNAME="C3DEX17_SPRING.dxf", DWGPREFIX=f.root + "/")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        f.pick.assert_not_called()
        self.assertEqual(f.requested, [f.jog, f.collision])
        output = "".join(f.output)
        self.assertIn("[C3D L27-R18] JOG=READY / COLLISION=READY", output)
        for command in ("C3DSPRINGTEST", "C3DSPRINGPREP", "C3DSPRINGSET", "C3DSPRINGBUILD",
                        "C3DCAMTEST", "C3DCAMPREP", "C3DCAMSET", "C3DCAMBUILD", "C3DLEVERTEST", "C3DLEVERSET"):
            self.assertIn(command, output)
        for symbol in f.ci:
            with self.subTest(missing=symbol):
                f.available.remove(symbol)
                self.assertIsNone(self.vm.call("c3d-ci22-ready"))
                f.available.add(symbol)

    def test_example_17b_with_jog_24_already_loaded_requests_only_collision_10(self):
        f = self.fixture
        f.dialog = None
        f.available.update(f.exported)
        f.vars.update(DWGNAME="C3DEX17B_SPRING_ROLLER.dxf", DWGPREFIX=f.root + "/")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        f.pick.assert_not_called()
        self.assertEqual(f.requested, [f.collision])
        self.assertEqual(self.field("collision-dll"), "READY")
        self.assertIn("17·17B 준비 C3DSPRINGPREP", "".join(f.output))

    def test_no_automatic_fallback_to_collision_9(self):
        f = self.fixture
        f.paths.remove(f.collision)
        f.available.update(f.exported)
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertEqual(self.field("collision-dll"), "UNAVAILABLE")
        self.assertIsNone(self.vm.call("c3d-ci22-ready"))
        self.assertFalse(f.requested)

    def test_appload_reuses_ready_modules_without_changing_the_r17_path(self):
        f = self.fixture
        f.available.update(f.exported | f.ci)
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("APPLOAD")
        f.info.assert_called_once_with()
        self.assertFalse(f.requested)
        self.assertEqual(self.vm.globals["*c3d-l27-r18-file*"], f.core)
        self.assertEqual(self.vm.globals["*c3d-l27-r17-file*"], "D:/previous/" + r17.CORE)
        self.assertEqual(self.field("jog"), "READY")
        self.assertEqual(self.field("collision-dll"), "READY")

    def test_all_previous_examples_resolve_the_r18_sibling(self):
        f = self.fixture
        f.dialog = None
        for drawing in r17.FIXTURES:
            with self.subTest(drawing=drawing):
                f.vars.update(DWGNAME=drawing, DWGPREFIX=f.root + "/")
                self.assertEqual(self.vm.call("c3d-jm-adjacent"), ["EXAMPLE", f.core])
        f.pick.assert_not_called()

    def test_incomplete_collision_module_cannot_validate_a_cylinder(self):
        self.fixture.ci.remove("C3D_CI22_CYLINDER_10")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIsNone(self.vm.call("c3d-ci22-ready"))
        self.assertEqual(self.field("collision-dll"), "UNAVAILABLE")
        self.assertEqual(self.field("jog"), "READY")

    def test_abi_10_without_sample_builder_cannot_report_ready(self):
        self.fixture.ci.remove("C3D_CI22_SAMPLE_10")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIsNone(self.vm.call("c3d-ci22-ready"))
        self.assertEqual(self.field("collision-dll"), "UNAVAILABLE")
        self.assertEqual(self.field("jog"), "READY")

    def test_loader_and_virtual_commands_never_create_sample_bodies(self):
        sample_calls = []
        self.vm.globals["c3d_ci22_sample_10"] = sample_calls.append
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.vm.call("c:c3dspringtest")
        self.assertIn("[C3DSPRINGTEST] 가상 스프링 복귀 검사 32/32 통과", "".join(self.fixture.output))
        self.vm.call("c:c3dcamtest")
        self.assertIn("[C3DCAMTEST] 가상 캠 밀기 검사 32/32 통과", "".join(self.fixture.output))
        self.vm.call("c:c3dlevertest")
        self.assertIn("[C3DLEVERTEST] 가상 레버 밀기 검사 24/24 통과", "".join(self.fixture.output))
        self.assertFalse(sample_calls)

    def test_old_input_protocol_cannot_claim_new_symbols(self):
        self.fixture.info.return_value = ["C3D_JOG_24", "ACAD2022", "L27-R12"]
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIn("JOG_PROTOCOL_MISMATCH", self.field("jog-error"))

    def test_missing_jog_dll_cannot_borrow_jog_23(self):
        f = self.fixture
        f.available.update(f.ci)
        f.paths.remove(f.jog)
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertEqual(self.field("jog"), "UNAVAILABLE")
        self.assertEqual(self.field("collision-dll"), "READY")
        self.assertFalse(f.requested)
        f.info.assert_not_called()

    def test_missing_preview_show_cannot_borrow_older_export(self):
        self.fixture.exported.remove("C3D_PV_SHOW_24")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIn("C3D_PV_SHOW_24", self.field("jog-error").upper())
        self.fixture.info.assert_not_called()

    def test_show_keeps_four_arguments_and_allows_one_spring_packet(self):
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        symbol = Sym("c3d_pv_show_24")
        show = Mock(return_value="SHOWN")
        self.vm.globals[symbol] = show
        self.vm.globals["c3d-d6c-fail"] = Mock(side_effect=ValueError)
        ordinary = ["tok", 3, 2, [["34", 0., 0., 0., 1., 0., 0., 0., 1., 0., 0., 0., 1.]]]
        spring = ordinary + [["SPRING", 0., 15., 23., 5., 1.2, 3., 0., 10.]]
        for args in (ordinary, spring):
            self.assertEqual(self.vm.call("c3d-jm-native", symbol, args), "SHOWN")
        for args in (ordinary[:-1], spring + [1.]):
            with self.assertRaises(ValueError):
                self.vm.call("c3d-jm-native", symbol, args)
        self.assertEqual(show.call_args_list, [call(*ordinary), call(*spring)])
        self.vm.globals["c3d-d6c-fail"].assert_called_with("JOG_NATIVE_CALL_INVALID")

    def test_sample_builder_selects_the_correct_abi_10_model(self):
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.fixture.vars.update(INSUNITS=4, TILEMODE=1)
        sample = Mock(return_value="BUILT")
        self.vm.globals.update({"c3d_ci22_sample_10": sample, "initget": Mock(), "command-s": Mock()})
        for name, prefix in (("c:c3dcambuild", ""), ("c:c3dspringbuild", "SPRING_")):
            for option, kind in ((None, "FLAT"), ("Roller", "ROLLER")):
                self.vm.globals["getkword"] = Mock(return_value=option)
                self.vm.call(name)
                sample.assert_called_once_with(prefix + kind)
                sample.reset_mock()

    def test_missing_spring_dimensions_blocks_both_modules(self):
        self.vm.globals["c3d-jm-command-p"] = lambda fn: None if fn == "c3d-r18-dimensions" else TRUE
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("c3d-r18-dimensions", self.field("core-error"))
        self.assertFalse(self.fixture.requested)

    def test_missing_spring_builder_blocks_both_modules(self):
        self.vm.globals["c3d-jm-command-p"] = lambda fn: None if fn == "c:c3dspringbuild" else TRUE
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("c:c3dspringbuild", self.field("core-error"))
        self.assertFalse(self.fixture.requested)

    def test_r17_core_is_rejected_even_when_renamed_to_match(self):
        f = self.fixture
        self.assertIsNone(self.vm.call("c3d-jm-product-file-p", f.root + "/" + r17.CORE))
        f.lines = list(self.lines)
        f.lines[1] = f.lines[1].replace("R18", "R17")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_HEADER_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_earlier_revisions_cannot_supply_an_r18_loader_or_core(self):
        previous = ("R1", "R2", "R3", "R4", "R5", "R6", "R6A", "R6B", "R6C", "R7",
                    "R8", "R9", "R10", "R10A", "R11", "R12", "R12A", "R13", "R14", "R15", "R16", "R17")
        for tag in previous:
            with self.subTest(revision=tag):
                path = self.fixture.core.replace("_R18.", "_" + tag + ".")
                old_loader = self.fixture.loader.replace("_R18.", "_" + tag + ".")
                self.fixture.paths.add(old_loader)
                self.assertIsNone(self.vm.call("c3d-jm-release-dir", old_loader))
                self.assertIsNone(self.vm.call("c3d-jm-product-file-p", path))
                stream = iter([self.lines[0], self.lines[1].replace("R18", tag)])
                readback = self.vm.call("c3d-jm-file-read", stream)
                self.assertEqual(self.vm.call("cdr", readback), "PACKAGE_HEADER_MISMATCH")

    def test_wrong_footer_prevents_loading_a_partially_updated_core(self):
        f = self.fixture
        f.lines = list(self.lines)
        f.lines[-1] = self.lines[-1].replace("R18", "R17")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_END_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_old_loader_is_not_used_to_resolve_a_missing_sibling(self):
        f = self.fixture
        f.paths.remove(f.loader)
        f.paths.add(f.root + "/" + r17.LOADER)
        f.pick.side_effect = None
        f.pick.return_value = f.root + "/" + r17.LOADER
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertEqual(f.pick.call_args.args[1], r18.LOADER)
        self.assertFalse(f.requested)

    def test_wrong_core_size_blocks_loading(self):
        f = self.fixture
        sizes = {f.loader: len(self.files[r18.LOADER]), f.core: len(self.files[r18.CORE]) - 1}
        self.vm.globals["vl-file-size"] = sizes.get
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_SIZE_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_full_release_and_workspace_copies_in_an_isolated_directory(self):
        native = r18.ROOT / ".build/out"
        with patch.object(r17, "render_cam", return_value=self.base):
            if not all((native / dll).is_file() for dll in (r18.JOG_DLL, r18.COLLISION_DLL)):
                with self.assertRaises(FileNotFoundError):
                    r18.package_files()
                return
            parts = r18.package_files()
        self.assertEqual({name for name in parts if name.endswith(".lsp")}, set(self.files))
        self.assertEqual({name for name in parts if name.endswith(".dll")},
                         {"native2022/C3D_JogInput_24.dll", "native2022/C3D_Collision_10.dll"})
        self.assertIn(b"-p:JogR18=true", parts["Source/BUILD.txt"])
        self.assertIn(b"-p:CollisionR18=true", parts["Source/BUILD.txt"])
        self.assertIn(b"C3D_JOG_24 / ACAD2022 / L27-R18", parts["Source/BUILD.txt"])
        self.assertIn("Source/jog/SpringPreview.cs", parts)
        self.assertIn("Source/native/Cylinder2022.cs", parts)
        self.assertIn("Source/native/Sample2022.cs", parts)
        for folder in ("native", "jog"):
            for source in (r18.ROOT / folder).iterdir():
                if source.suffix in (".cs", ".csproj"):
                    self.assertEqual(parts[f"Source/{folder}/{source.name}"], source.read_bytes())
        for dll in (r18.JOG_DLL, r18.COLLISION_DLL):
            self.assertEqual(parts["native2022/" + dll], (native / dll).read_bytes())
        partial = parts["native2022/" + r18.JOG_DLL].replace(b"test build R18", b"test build R12")
        with patch.object(Path, "read_bytes", return_value=partial):
            with self.assertRaisesRegex(ValueError, "Jog 24"):
                r18._module(r18.JOG_DLL, r18.JOG_FUNCTIONS)
        partial = parts["native2022/" + r18.COLLISION_DLL].replace(b"C3D_CI22_CYLINDER_10", b"C3D_CI22_CYLINDER_9")
        with patch.object(Path, "read_bytes", return_value=partial):
            with self.assertRaisesRegex(ValueError, "exports"):
                r18._module(r18.COLLISION_DLL, r18.COLLISION_FUNCTIONS)
        for model in ("SPRING_FLAT", "SPRING_ROLLER"):
            key = model.encode("utf-16le")
            partial = parts["native2022/" + r18.COLLISION_DLL].replace(key, bytes(len(key)))
            with self.subTest(model=model), patch.object(Path, "read_bytes", return_value=partial):
                with self.assertRaisesRegex(ValueError, "spring return models"):
                    r18._module(r18.COLLISION_DLL, r18.COLLISION_FUNCTIONS)
        for name, data in self.files.items():
            self.assertEqual(parts[name], data)
        samples = r18.ROOT / "samples"
        guide = (samples / "JOG_2022_R18.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(parts["START_HERE.txt"].decode("utf-8-sig").replace("\r\n", "\n"), guide)
        drawings = set(r17.FIXTURES) | {"C3DEX17_SPRING.dxf", "C3DEX17B_SPRING_ROLLER.dxf"}
        self.assertEqual({name for name in parts if name.endswith(".dxf")}, drawings)
        for drawing in drawings:
            self.assertEqual(parts[drawing], (samples / drawing).read_bytes())
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            root = workspace / "C3DMOVE"
            root.mkdir()
            with patch.multiple(r18, ROOT=root, DIST=root / "dist"), \
                    patch.object(archives, "DIST", root / "dist"), \
                    patch.object(r18, "package_files", return_value=parts), patch("builtins.print"):
                archive = r18.package()
            self.assertEqual(archive, root / "dist/C3DMOVE_R18.zip")
            with ZipFile(archive) as bundle:
                self.assertIsNone(bundle.testzip())
                self.assertEqual(bundle.namelist(), list(parts))
                for name, data in parts.items():
                    self.assertEqual(bundle.read(name), data, name)
            self.assertEqual((workspace / "C3DMOVE_R18.zip").read_bytes(), archive.read_bytes())
            self.assertEqual((workspace / "C3DEX17_SPRING.dxf").read_bytes(), parts[r18.EXAMPLE])
            self.assertEqual((workspace / "C3DEX17B_SPRING_ROLLER.dxf").read_bytes(), parts[r18.ROLLER])
            self.assertEqual((workspace / "C3DMOVE_R18_START.txt").read_bytes(), parts["START_HERE.txt"])
