"""Exercise the real R19 sibling loader, ABI checks and isolated archive copies."""
from codecs import BOM_UTF8
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, call, patch
from zipfile import ZipFile

import test_jog_loader as host
from lisp import Runtime, Sym, TRUE
import build_spring as r18
import build_profile as r19
from samples import package as archives


class ProfilePackageTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = r18.render_spring()
        with patch.object(r18, "render_spring", return_value=cls.base):
            cls.files = r19.render_profile()
        cls.core = Runtime(cls.files[r19.CORE])
        cls.lines = cls.files[r19.CORE].decode("utf-8-sig").splitlines()

    def setUp(self):
        self.enterContext(patch.multiple(host, CORE=r19.CORE, LOADER=r19.LOADER,
                                         PRODUCT=r19.PRODUCT, orbit_core=lambda: self.core))
        f = self.fixture = host.JogLoaderTests()
        f.files, f.lines = self.files, self.lines
        f.setUp()
        f.available.update(r18.COLLISION_FUNCTIONS | r18.JOG_FUNCTIONS)
        f.exported, f.ci = set(r19.JOG_FUNCTIONS), set(r19.COLLISION_FUNCTIONS)
        f.jog = f.root + "/native2022/C3D_JogInput_25.dll"
        f.collision = f.root + "/native2022/C3D_Collision_11.dll"
        f.paths.update((f.jog, f.collision, f.root + "/native2022/C3D_Collision_10.dll",
                        f.root + "/native2022/C3D_JogInput_24.dll"))
        f.info.return_value = ["C3D_JOG_25", "ACAD2022", "L27-R19"]
        self.vm = f.vm
        self.vm.globals["c3d_jog_info_25"] = f.info
        self.vm.globals["*c3d-l27-r18-file*"] = "D:/previous/" + r18.CORE

    def field(self, key):
        return self.vm.call("c3d-get", Sym(key), self.vm.globals["*c3d-jm-loader-status*"])

    def test_release_markers_required_commands_and_new_input_protocol(self):
        self.assertEqual(set(self.files), {"C3D_Core_1_86_2_L27_R19.lsp", "C3D_Load_1_86_2_L27_R19.lsp"})
        self.assertEqual(self.lines[1], ";;; C3D-PACKAGE 1.86.2-COLLISION-R19 LOADER=27 INPUT-ABI=25")
        self.assertEqual(self.lines[-1], ";;; C3D-PACKAGE-END 1.86.2-COLLISION-R19 LOADER=27")
        self.assertEqual(self.core.globals["*c3d-jb-loaded-product*"], r19.PRODUCT)
        expected = {"C3D_CI22_" + op + "_11" for op in
                    ("SCAN", "SELECTED", "PAIR", "TEST", "PREVIEW", "PROOF", "BOX",
                     "RAMP", "LEVER", "CYLINDER", "SAMPLE", "PRISM", "TRACK", "BUILDER")}
        self.assertEqual(r19.COLLISION_FUNCTIONS, expected)
        self.assertEqual(r19.JOG_INFO, ("C3D_JOG_25", "ACAD2022", "L27-R19"))
        self.assertEqual(r19.JOG_FUNCTIONS, {fn.replace("_24", "_25") for fn in r18.JOG_FUNCTIONS})
        self.assertEqual(r19._symbols(self.files[r19.CORE]), r19.JOG_FUNCTIONS | expected)
        self.assertIn("c3d-r12g-test-stage", self.core.functions)
        for data in self.files.values():
            self.assertTrue(data.startswith(BOM_UTF8))
            self.assertEqual(data.count(b"\r\n"), len(data.splitlines()))
            for stale in (b"_L27_R18.lsp", b"C3D_Collision_10.dll", b"Collision 10",
                          b"C3D_JogInput_24.dll", b"L27-R18", b"INPUT-ABI=24",
                          b"*c3d-l27-r18-file*", b"1.86.2-COLLISION-R18"):
                self.assertNotIn(stale, data)
        required = r19._required(self.files[r19.LOADER])
        self.assertTrue(r19._required(self.base[r18.LOADER]) <= required)
        for name in ("c:c3dprofiletest", "c:c3dprofileprep", "c:c3dprofileset", "c:c3dprofilebuild",
                     "c3d-r19-active", "c3d-r19-run", "c3d-r19-dimensions", "c3d-r19-check",
                     "c3d-r19-demo", "c3d-r19-metrics", "c3d-r19-track", "c3d-r19-start",
                     "c3d-r19-sample", "c3d-r19-receipt", "c3d-r19-result", "c3d-r19-safe",
                     "c3d-r19-spin", "c3d-r19-ring", "c3d-r19-reply", "c3d-r18-show-args",
                     "c3d-round-dimensions", "c3d-profilep-layout", "c3d-profilep-scene", "c3d-profilep-command-p",
                     "c3d-profilep-build", "c3d-profilep-input",
                     "c3d-r18-run", "c3d-r18-dimensions", "c3d-r18-check", "c:c3dspringtest"):
            self.assertIn(name, self.core.functions)
            self.assertIn(name.encode(), required)

    def test_ellipse_resolves_loader_and_loads_both_dlls(self):
        f = self.fixture
        f.dialog = None
        f.vars.update(DWGNAME="C3DEX18_ELLIPSE.dxf", DWGPREFIX=f.root + "/")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        f.pick.assert_not_called()
        self.assertEqual(f.requested, [f.jog, f.collision])
        output = "".join(f.output)
        self.assertIn("[C3D L27-R19] JOG=READY / COLLISION=READY", output)
        for command in ("C3DPROFILETEST", "C3DPROFILEPREP", "C3DPROFILESET", "C3DPROFILEBUILD",
                        "C3DSPRINGTEST", "C3DSPRINGPREP", "C3DSPRINGSET", "C3DSPRINGBUILD"):
            self.assertIn(command, output)
        for symbol in f.ci:
            with self.subTest(missing=symbol):
                f.available.remove(symbol)
                self.assertIsNone(self.vm.call("c3d-ci22-ready"))
                f.available.add(symbol)

    def test_trilobe_with_jog_25_loaded_requests_only_collision_11(self):
        f = self.fixture
        f.dialog = None
        f.available.update(f.exported)
        f.vars.update(DWGNAME="C3DEX18B_TRILOBE.dxf", DWGPREFIX=f.root + "/")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        f.pick.assert_not_called()
        self.assertEqual(f.requested, [f.collision])
        self.assertEqual(self.field("collision-dll"), "READY")

    def test_custom_requires_no_dialog_with_existing_modules(self):
        f = self.fixture
        f.dialog = None
        f.available.update(f.exported | f.ci)
        f.vars.update(DWGNAME="C3DEX18C_CUSTOM.dxf", DWGPREFIX=f.root + "/")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("EXAMPLE")
        f.pick.assert_not_called()
        self.assertFalse(f.requested)
        self.assertIn("18·18B·18C 준비 C3DPROFILEPREP", "".join(f.output))

    def test_all_previous_examples_resolve_the_r19_sibling(self):
        f = self.fixture
        f.dialog = None
        for drawing in r18.FIXTURES:
            with self.subTest(drawing=drawing):
                f.vars.update(DWGNAME=drawing, DWGPREFIX=f.root + "/")
                self.assertEqual(self.vm.call("c3d-jm-adjacent"), ["EXAMPLE", f.core])
        f.pick.assert_not_called()

    def test_appload_keeps_the_previous_release_path_separate(self):
        f = self.fixture
        f.available.update(f.exported | f.ci)
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        f.assert_source("APPLOAD")
        f.info.assert_called_once_with()
        self.assertFalse(f.requested)
        self.assertEqual(self.vm.globals["*c3d-l27-r19-file*"], f.core)
        self.assertEqual(self.vm.globals["*c3d-l27-r18-file*"], "D:/previous/" + r18.CORE)
        self.assertEqual(self.field("jog"), "READY")
        self.assertEqual(self.field("collision-dll"), "READY")

    def test_no_automatic_fallback_to_collision_10(self):
        f = self.fixture
        f.paths.remove(f.collision)
        f.available.update(f.exported)
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertEqual(self.field("collision-dll"), "UNAVAILABLE")
        self.assertIsNone(self.vm.call("c3d-ci22-ready"))
        self.assertFalse(f.requested)

    def test_partial_collision_module_cannot_track_profiles(self):
        self.fixture.ci.remove("C3D_CI22_TRACK_11")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIsNone(self.vm.call("c3d-ci22-ready"))
        self.assertEqual(self.field("collision-dll"), "UNAVAILABLE")
        self.assertEqual(self.field("jog"), "READY")
        self.vm.call("c:c3dprofiletest")
        self.assertIn("NETLOAD로 C3D_Collision_11.dll", "".join(self.fixture.output))

    def test_loader_and_virtual_commands_never_create_sample_bodies(self):
        writes = Mock()
        self.vm.globals.update({"c3d_ci22_sample_11": writes, "c3d_ci22_builder_11": writes})
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.vm.call("c:c3dspringtest")
        self.assertIn("[C3DSPRINGTEST] 가상 스프링 복귀 검사 32/32 통과", "".join(self.fixture.output))
        self.vm.call("c:c3dcamtest")
        self.assertIn("[C3DCAMTEST] 가상 캠 밀기 검사 32/32 통과", "".join(self.fixture.output))
        writes.assert_not_called()

    def test_r18_input_protocol_cannot_claim_jog_25_symbols(self):
        self.fixture.info.return_value = ["C3D_JOG_25", "ACAD2022", "L27-R18"]
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIn("JOG_PROTOCOL_MISMATCH", self.field("jog-error"))

    def test_missing_jog_dll_cannot_borrow_jog_24(self):
        f = self.fixture
        f.available.update(f.ci)
        f.paths.remove(f.jog)
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertEqual(self.field("jog"), "UNAVAILABLE")
        self.assertEqual(self.field("collision-dll"), "READY")
        self.assertFalse(f.requested)
        f.info.assert_not_called()

    def test_missing_preview_show_cannot_borrow_older_export(self):
        self.fixture.exported.remove("C3D_PV_SHOW_25")
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.assertIn("C3D_PV_SHOW_25", self.field("jog-error").upper())
        self.fixture.info.assert_not_called()

    def test_show_keeps_four_arguments_and_allows_one_spring_packet(self):
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        symbol = Sym("c3d_pv_show_25")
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

    def test_missing_profile_track_blocks_both_modules(self):
        self.vm.globals["c3d-jm-command-p"] = lambda fn: None if fn == "c3d-r19-track" else TRUE
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("c3d-r19-track", self.field("core-error"))
        self.assertFalse(self.fixture.requested)

    def test_profile_builder_dispatches_each_example_to_abi_11(self):
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        self.fixture.vars.update(INSUNITS=4, TILEMODE=1)
        build = Mock(return_value="BUILT")
        self.vm.globals.update({"c3d_ci22_builder_11": build, "initget": Mock(), "command-s": Mock(),
                                "getreal": Mock(return_value=None), "getint": Mock(return_value=None)})
        for option, kind, roller in ((None, "ELLIPSE", 0.), ("Trilobe", "TRILOBE", 3.),
                                     ("Custom", "CUSTOM", 0.)):
            with self.subTest(example=kind):
                self.vm.globals["getkword"] = Mock(side_effect=[option, None])
                self.vm.call("c:c3dprofilebuild")
                build.assert_called_once_with(kind, 10., 4., 140., 40., 140., roller)
                build.reset_mock()

    def test_missing_profile_builder_blocks_both_modules(self):
        self.vm.globals["c3d-jm-command-p"] = lambda fn: None if fn == "c:c3dprofilebuild" else TRUE
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("c:c3dprofilebuild", self.field("core-error"))
        self.assertFalse(self.fixture.requested)

    def test_r18_core_is_rejected_even_when_renamed_to_match(self):
        f = self.fixture
        self.assertIsNone(self.vm.call("c3d-jm-product-file-p", f.root + "/" + r18.CORE))
        f.lines = list(self.lines)
        f.lines[1] = f.lines[1].replace("R19", "R18")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_HEADER_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_earlier_revisions_cannot_supply_an_r19_loader_or_core(self):
        previous = ("R1", "R2", "R3", "R4", "R5", "R6", "R6A", "R6B", "R6C", "R7",
                    "R8", "R9", "R10", "R10A", "R11", "R12", "R12A", "R13", "R14", "R15", "R16", "R17", "R18")
        for tag in previous:
            with self.subTest(revision=tag):
                path = self.fixture.core.replace("_R19.", "_" + tag + ".")
                old_loader = self.fixture.loader.replace("_R19.", "_" + tag + ".")
                self.fixture.paths.add(old_loader)
                self.assertIsNone(self.vm.call("c3d-jm-release-dir", old_loader))
                self.assertIsNone(self.vm.call("c3d-jm-product-file-p", path))
                stream = iter([self.lines[0], self.lines[1].replace("R19", tag)])
                readback = self.vm.call("c3d-jm-file-read", stream)
                self.assertEqual(self.vm.call("cdr", readback), "PACKAGE_HEADER_MISMATCH")

    def test_wrong_footer_prevents_loading_a_partially_updated_core(self):
        f = self.fixture
        f.lines = list(self.lines)
        f.lines[-1] = self.lines[-1].replace("R19", "R18")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_END_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_old_loader_is_not_used_to_resolve_a_missing_sibling(self):
        f = self.fixture
        f.paths.remove(f.loader)
        f.paths.add(f.root + "/" + r18.LOADER)
        f.pick.side_effect = None
        f.pick.return_value = f.root + "/" + r18.LOADER
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertEqual(f.pick.call_args.args[1], r19.LOADER)
        self.assertFalse(f.requested)

    def test_wrong_core_size_blocks_loading(self):
        f = self.fixture
        sizes = {f.loader: len(self.files[r19.LOADER]), f.core: len(self.files[r19.CORE]) - 1}
        self.vm.globals["vl-file-size"] = sizes.get
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_SIZE_MISMATCH", "".join(f.output))
        self.assertFalse(f.requested)

    def test_full_release_and_workspace_copies_in_an_isolated_directory(self):
        native = r19.ROOT / ".build/out"
        with patch.object(r18, "render_spring", return_value=self.base):
            if not all((native / dll).is_file() for dll in (r19.JOG_DLL, r19.COLLISION_DLL)):
                with self.assertRaises(FileNotFoundError):
                    r19.package_files()
                return
            parts = r19.package_files()
        self.assertEqual({name for name in parts if name.endswith(".lsp")}, set(self.files))
        self.assertEqual({name for name in parts if name.endswith(".dll")},
                         {"native2022/C3D_JogInput_25.dll", "native2022/C3D_Collision_11.dll"})
        self.assertIn(b"-p:JogR19=true", parts["Source/BUILD.txt"])
        self.assertIn(b"-p:CollisionR19=true", parts["Source/BUILD.txt"])
        self.assertIn(b"C3D_JOG_25 / ACAD2022 / L27-R19", parts["Source/BUILD.txt"])
        self.assertIn("Source/jog/SpringPreview.cs", parts)
        self.assertIn("Source/jog/ProfilePreview.cs", parts)
        self.assertIn("Source/native/Cylinder2022.cs", parts)
        self.assertIn("Source/native/Sample2022.cs", parts)
        self.assertIn("Source/native/Prism2022.cs", parts)
        self.assertIn("Source/native/ProfileBuilder2022.cs", parts)
        self.assertIn("Source/native/Track2022.cs", parts)
        for folder in ("native", "jog"):
            for source in (r19.ROOT / folder).iterdir():
                if source.suffix in (".cs", ".csproj"):
                    self.assertEqual(parts[f"Source/{folder}/{source.name}"], source.read_bytes())
        for dll in (r19.JOG_DLL, r19.COLLISION_DLL):
            self.assertEqual(parts["native2022/" + dll], (native / dll).read_bytes())
        partial = parts["native2022/" + r19.JOG_DLL].replace(b"test build R19", b"test build R18")
        with patch.object(Path, "read_bytes", return_value=partial):
            with self.assertRaisesRegex(ValueError, "Jog 25"):
                r19._module(r19.JOG_DLL, r19.JOG_FUNCTIONS)
        partial = parts["native2022/" + r19.COLLISION_DLL].replace(b"C3D_CI22_PRISM_11", b"C3D_CI22_PRISM_10")
        with patch.object(Path, "read_bytes", return_value=partial):
            with self.assertRaisesRegex(ValueError, "exports"):
                r19._module(r19.COLLISION_DLL, r19.COLLISION_FUNCTIONS)
        for model in ("PRISM", "TRACK", "BUILT"):
            key = model.encode("utf-16le")
            partial = parts["native2022/" + r19.COLLISION_DLL].replace(key, bytes(len(key)))
            with self.subTest(model=model), patch.object(Path, "read_bytes", return_value=partial):
                with self.assertRaisesRegex(ValueError, "PRISM, TRACK and BUILT"):
                    r19._module(r19.COLLISION_DLL, r19.COLLISION_FUNCTIONS)
        for name, data in self.files.items():
            self.assertEqual(parts[name], data)
        samples = r19.ROOT / "samples"
        guide = (samples / "JOG_2022_R19.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(parts["START_HERE.txt"].decode("utf-8-sig").replace("\r\n", "\n"), guide)
        drawings = set(r18.FIXTURES) | {"C3DEX18_ELLIPSE.dxf", "C3DEX18B_TRILOBE.dxf", "C3DEX18C_CUSTOM.dxf"}
        self.assertEqual({name for name in parts if name.endswith(".dxf")}, drawings)
        for drawing in drawings:
            self.assertEqual(parts[drawing], (samples / drawing).read_bytes())
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            root = workspace / "C3DMOVE"
            root.mkdir()
            with patch.multiple(r19, ROOT=root, DIST=root / "dist"), \
                    patch.object(archives, "DIST", root / "dist"), \
                    patch.object(r19, "package_files", return_value=parts), patch("builtins.print"):
                archive = r19.package()
            self.assertEqual(archive, root / "dist/C3DMOVE_R19.zip")
            with ZipFile(archive) as bundle:
                self.assertIsNone(bundle.testzip())
                self.assertEqual(bundle.namelist(), list(parts))
                for name, data in parts.items():
                    self.assertEqual(bundle.read(name), data, name)
            self.assertEqual((workspace / "C3DMOVE_R19.zip").read_bytes(), archive.read_bytes())
            self.assertEqual((workspace / "C3DEX18_ELLIPSE.dxf").read_bytes(), parts[r19.EXAMPLE])
            self.assertEqual((workspace / "C3DEX18B_TRILOBE.dxf").read_bytes(), parts[r19.ROLLER])
            self.assertEqual((workspace / "C3DEX18C_CUSTOM.dxf").read_bytes(), parts[r19.CUSTOM])
            self.assertEqual((workspace / "C3DMOVE_R19_START.txt").read_bytes(), parts["START_HERE.txt"])
