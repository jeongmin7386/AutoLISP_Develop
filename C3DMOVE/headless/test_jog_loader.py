"""Exercise the actual R7 loader plus its Jog and collision readiness checks."""
from pathlib import PurePosixPath
import unittest
from unittest.mock import Mock

from lisp import Runtime, Sym, TRUE
from support import orbit_core
from build_orbit import CORE, LOADER, JOG_DLL, JOG_FUNCTIONS, PRODUCT, render_orbit


class JogLoaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = render_orbit()
        cls.lines = cls.files[CORE].decode("utf-8-sig").splitlines()

    def setUp(self):
        self.vm = Runtime(self.files[LOADER])
        self.root = "C:/작업 폴더/AutoLISP 2022"
        self.core = self.root + "/" + CORE
        self.loader = self.root + "/" + LOADER
        self.jog = self.root + "/native2022/" + JOG_DLL
        self.collision = self.root + "/native2022/C3D_Collision_5.dll"
        self.paths = {self.loader, self.core, self.jog, self.collision}
        self.dialog = self.root.replace("/", chr(92)) + chr(92)
        self.pick = Mock(side_effect=AssertionError("No selection is required for a unique loader"))
        self.vars = {"ACADVER":"24.1s (LMS Tech)", "CPROFILE":"도면", "DWGNAME":"Drawing1.dwg", "DWGPREFIX":"D:/models/"}
        self.status = ["C3D_JOG_17", "ACAD2022", "L27-R7"]
        self.info = Mock(return_value=self.status)
        self.requested = []
        self.output = []
        # R1 has the ten shared v9 functions. The R2 orbit name must not
        # satisfy R7's check either.
        legacy = JOG_FUNCTIONS - {"C3D_PV_BOUNDARY_17"}
        self.v9 = {name.replace("_17", "_9") for name in legacy if "ORBIT" not in name and "ALERT" not in name and "INSPECT" not in name}
        self.ci = {"C3D_CI22_" + op + "_5" for op in ("SCAN", "SELECTED", "PAIR", "TEST", "PREVIEW", "PROOF")}
        self.ci3 = {n.replace("_5", "_3") for n in self.ci if "PREVIEW" not in n and "PROOF" not in n}
        self.ci4 = {n.replace("_5", "_4") for n in self.ci if "PROOF" not in n}
        prior = {name.replace("_17", f"_{abi}") for abi in range(12, 17) for name in legacy}
        self.v11 = {name.replace("_17", "_11") for name in legacy if "INSPECT" not in name}
        self.v10 = {name.replace("_17", "_10") for name in legacy if "ALERT" not in name and "INSPECT" not in name}
        self.available = self.v9 | self.v10 | self.v11 | prior | self.ci3 | self.ci4 | self.ci
        self.exported = set(JOG_FUNCTIONS)
        env = self.vm.globals

        def load(path):
            self.assertEqual(path, self.core)
            self.vm.functions.update(orbit_core().functions)
            env["*c3d-jb-loaded-product*"] = PRODUCT

        def netload(path):
            self.requested.append(path)
            if path == self.jog:
                self.available.update(self.exported)
            elif path == self.collision:
                self.available.update(self.ci)
            else:
                self.fail(f"Unrecognized DLL path: {path}")

        env.update({
            "*c3d-jb-loaded-product*": None,
            "*c3d-l27-r6c-file*": "/previous/C3D_Core_1_86_2_L27_R6C.lsp",
            "getfiled": self.pick,
            "getvar": self.vars.get,
            "vl-load-com": lambda: None,
            "vlax-user-product-key": lambda: "Software/Autodesk/AutoCAD/R24.1",
            "vlax-product-key": lambda: "Software/Autodesk/AutoCAD/R24.1",
            "vl-registry-read": lambda k, v: self.dialog if v == "MainDialog" and k.endswith(
                r"\Profiles\도면\Dialogs\Appload") else None,
            "vl-filename-directory": lambda p: str(PurePosixPath(p).parent),
            "vl-filename-base": lambda p: PurePosixPath(p).stem,
            "vl-filename-extension": lambda p: PurePosixPath(p).suffix,
            "vl-string-translate": lambda a, b, s: s.replace(a, b),
            "vl-string-right-trim": lambda chars, s: s.rstrip(chars),
            "strcase": str.upper, "substr": lambda s, i, n: s[i-1:i-1+n],
            "vl-catch-all-apply": lambda fn, args: self.vm.call(fn, *(args or [])),
            "vl-catch-all-error-p": lambda result: None,
            "vl-princ-to-string": repr, "princ": lambda s="": self.output.append(s),
            "findfile": lambda p: p if p in self.paths else None,
            "vl-file-size": lambda p: len(self.files[PurePosixPath(p).name]),
            "open": lambda p, mode: iter(self.lines),
            "read-line": lambda stream: next(stream, None),
            "close": lambda stream: None,
            "load": load, "c3d-jm-netload": netload,
            "c3d-jm-load-observe": lambda stage: stage,
            "c3d-jm-command-p": lambda name: TRUE if name in self.vm.functions else None,
            "c3d-jb-symbol-type": lambda n: Sym("exrxsubr") if n.upper() in self.available else None,
            "c3d_jog_info_17": self.info,
        })

    def check_load(self, jog="READY", collision="READY"):
        self.assertEqual(self.vm.call("c3d-jm-load"), TRUE)
        status = self.vm.globals["*c3d-jm-loader-status*"]
        def field(name):
            return self.vm.call("c3d-get", Sym(name), status)
        self.assertEqual(field("core"), "READY")
        self.assertEqual(field("native-dll"), self.jog)
        self.assertEqual(field("collision-dll"), collision)
        self.assertEqual(field("jog"), jog)
        flag = "READY" if jog == "READY" else "HOLD"
        self.assertIn(f"[C3D L27-R7] JOG={flag} / COLLISION={collision}", "".join(self.output))
        return field("jog-error")

    def assert_source(self, source):
        status = self.vm.globals["*c3d-jm-loader-status*"]
        self.assertEqual(self.vm.call("c3d-get", Sym("path-source"), status), source)
        self.assertEqual(self.vm.call("c3d-get", Sym("resolved-lsp"), status), self.core)

    def test_appload_uses_korean_directory_despite_last_session(self):
        old = "D:/old/" + CORE
        self.vm.globals["*c3d-l27-r7-file*"] = old
        self.paths.add(old)
        self.check_load()
        self.assert_source("APPLOAD")
        self.pick.assert_not_called()

    def test_profile_may_return_full_loader_name(self):
        self.dialog = self.loader
        self.check_load()
        self.assert_source("APPLOAD")

    def test_enter_confirms_motion_but_still_cancels_selection(self):
        self.check_load()
        keys = "좌클릭/Enter 확정 · Esc 원복"
        self.assertIn(keys, "".join(self.output))
        core = "\n".join(self.lines)
        self.assertIn("움직일 메이트 부품을 클릭하세요 <Enter: 취소>", core)
        self.assertIn(keys, next(line for line in self.lines if "부품 이동: 마우스 이동" in line))
        self.assertIn(keys, next(line for line in self.lines if "C3DMOVE: 메이트 부품 클릭" in line))
        self.assertIn("마지막 허용 위치를 확정", core)

    def test_example_needs_no_dialog_when_registry_empty(self):
        self.dialog = None
        self.vars.update(DWGNAME="C3DEX01_SLIDER.dxf", DWGPREFIX=self.root + "/")
        self.check_load()
        self.assert_source("EXAMPLE")

    def test_support_path_resolves_loader_and_never_bare_core(self):
        self.dialog = None
        def find(p):
            self.assertNotEqual(p, CORE)
            return self.loader if p == LOADER else p if p in self.paths else None
        self.vm.globals["findfile"] = find
        self.check_load()
        self.assert_source("LOADER")

    def test_missing_sibling_does_not_borrow_another_core(self):
        self.paths.remove(self.core)
        self.paths.add("D:/old/" + CORE)
        self.vm.globals["*c3d-l27-r7-file*"] = "D:/old/" + CORE
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn(self.core, "".join(self.output))
        self.assertFalse(self.requested)
        self.info.assert_not_called()

    def test_multiple_copies_require_only_loader_disambiguation(self):
        self.vars.update(DWGNAME="C3DEX06_COVER.dxf", DWGPREFIX="D:/backup/")
        self.paths.add("D:/backup/" + LOADER)
        self.pick.side_effect = None
        self.pick.return_value = self.loader
        self.check_load()
        self.assert_source("LOADER_SELECTED")
        self.assertEqual(self.pick.call_args.args[1], LOADER)

    def test_no_automatic_use_of_a_loader_with_an_unexpected_byte_count(self):
        self.vm.globals["vl-file-size"] = lambda p: len(self.files[LOADER]) - 1
        self.pick.side_effect = None
        self.pick.return_value = self.loader
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertFalse(self.requested)
        self.info.assert_not_called()

    def test_registry_product_fallback_and_duplicate_same_path(self):
        self.vm.globals["vlax-user-product-key"] = lambda: None
        self.vars.update(DWGNAME="C3DEX06_COVER.dxf", DWGPREFIX=self.root + "/")
        self.check_load()
        self.assert_source("APPLOAD")
        self.pick.assert_not_called()

    def test_no_core_selection_even_if_user_picks_core_during_disambiguation(self):
        self.dialog = None
        self.pick.side_effect = None
        self.pick.return_value = self.core
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertFalse(self.requested)
        self.info.assert_not_called()

    def test_unresolved_and_cancelled_picker_never_loads(self):
        self.dialog = None
        self.pick.side_effect = None
        self.pick.return_value = None
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertFalse(self.requested)
        self.info.assert_not_called()

    def test_bad_sibling_version_is_blocked_before_load(self):
        self.lines = list(self.lines)
        self.lines[1] = self.lines[1].replace("R7", "R6C").replace("INPUT-ABI=17", "INPUT-ABI=16")
        self.assertIsNone(self.vm.call("c3d-jm-load"))
        self.assertIn("PACKAGE_HEADER_MISMATCH", "".join(self.output))
        self.assertFalse(self.requested)

    def test_old_input_cannot_suppress_new_netload(self):
        self.assertIsNone(self.vm.call("c3d-jm-product-file-p", self.vm.globals["*c3d-l27-r6c-file*"]))
        self.assertIsNone(self.check_load())
        self.assertEqual(self.requested, [self.jog])
        self.info.assert_called_once_with()
        self.assertIsNone(self.check_load())
        self.assertEqual(self.requested, [self.jog])

    def test_fresh_install_loads_both_dlls(self):
        self.available.clear()
        self.assertIsNone(self.check_load())
        self.assertEqual(self.requested, [self.jog, self.collision])

    def test_matching_r7_dll_is_not_loaded_twice(self):
        self.available.update(JOG_FUNCTIONS)
        self.assertEqual(CORE, "C3D_Core_1_86_2_L27_R7.lsp")
        self.assertEqual(LOADER, "C3D_Load_1_86_2_L27_R7.lsp")
        self.assertEqual(JOG_DLL, "C3D_JogInput_17.dll")
        self.assertIsNone(self.check_load())
        self.info.assert_called_once_with()
        self.assertFalse(self.requested)

    def test_boundary_export_is_required_even_with_all_r6c_exports(self):
        self.exported.remove("C3D_PV_BOUNDARY_17")
        self.assertIn("C3D_PV_BOUNDARY_17", self.check_load(jog="UNAVAILABLE").upper())
        self.info.assert_not_called()

    def test_boundary_dispatch_requires_exactly_thirteen_arguments(self):
        self.check_load()
        symbol = Sym("c3d_pv_boundary_17")
        request = ["tok", 3, 2, [["36", 1.]], "BOUND_HOLD", "36/35", "38", 1., 2., 3., 4., 5., 6.]
        boundary = Mock(return_value="receipt")
        self.vm.globals[symbol] = boundary
        def abort(message):
            raise ValueError(message)
        self.vm.globals["c3d-d6c-fail"] = abort
        self.assertEqual(self.vm.call("c3d-jm-native", symbol, request), "receipt")
        for invalid in (request[:-1], request + [7.]):
            with self.assertRaisesRegex(ValueError, "JOG_NATIVE_CALL_INVALID"):
                self.vm.call("c3d-jm-native", symbol, invalid)
        boundary.assert_called_once_with(*request)

    def test_partial_dll_cannot_borrow_the_r2_orbit_function(self):
        self.available.add("C3D_JOG_ORBIT_R2")
        self.exported.remove("C3D_JOG_ORBIT_17")
        reason = self.check_load(jog="UNAVAILABLE")
        self.assertIn("JOG_FUNCTIONS_UNAVAILABLE", reason)
        self.assertIn("C3D_JOG_ORBIT_17", reason.upper())
        self.info.assert_not_called()

    def test_missing_alert_export_is_rejected_even_with_all_r3_exports(self):
        self.exported.remove("C3D_PV_ALERT_17")
        self.assertIn("C3D_PV_ALERT_17", self.check_load(jog="UNAVAILABLE").upper())
        self.info.assert_not_called()

    def test_missing_inspect_export_is_rejected(self):
        self.exported.remove("C3D_PV_INSPECT_17")
        self.assertIn("C3D_PV_INSPECT_17", self.check_load(jog="UNAVAILABLE").upper())

    def test_old_collision_dll_cannot_replace_preview_reader(self):
        self.available.remove("C3D_CI22_PREVIEW_5")
        self.paths.remove(self.collision)
        self.assertIsNone(self.check_load(collision="UNAVAILABLE"))

    def test_old_collision_dll_cannot_replace_target_proof(self):
        self.available.remove("C3D_CI22_PROOF_5")
        self.paths.remove(self.collision)
        self.assertIsNone(self.check_load(collision="UNAVAILABLE"))

    def test_wrong_build_tag_rejected_even_if_all_symbols_resolve(self):
        self.info.return_value = self.status[:2] + ["L27-R6C"]
        self.assertIn("JOG_PROTOCOL_MISMATCH", self.check_load(jog="UNAVAILABLE"))

    def test_missing_jog_file_does_not_block_collision(self):
        self.paths.remove(self.jog)
        self.assertIn(self.jog, self.check_load(jog="UNAVAILABLE"))
        self.assertFalse(self.requested)

    def test_missing_collision_file_is_reported_separately(self):
        self.available.difference_update(self.ci)
        self.paths.remove(self.collision)
        self.assertIsNone(self.check_load(collision="UNAVAILABLE"))
        self.assertNotIn("C3DMOVEPREP를 실행", "".join(self.output))
