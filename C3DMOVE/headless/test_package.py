"""Exercise the generated package and the collision adapter's non-CAD decisions."""
from codecs import BOM_UTF8
from pathlib import PurePosixPath
import unittest
from unittest.mock import Mock, patch

from lisp import Pair, Runtime, Sym, TRUE, cons, read_forms
from support import core
from build import CORE, LOADER, render


PRODUCT = "1.86.2-COLLISION"
REQUIRED = set(("c:cmate c:cmove c:c3dmate c:c3dmates c:c3dmanage c:c3dmove "
                "c:c3dresult c:c3djogstatus c:c3dcollision c:c3dcollisiontest c:c3dsafetycheck "
                "c:c3dlocalcheck c:c3dboxdemo c3d-ci-commit c3d-jb-check c3d-jb-dispatch").split())


class PackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = render()
        cls.lines = cls.files[CORE].decode("utf-8-sig").splitlines()

    def test_reproducible_l27_package_and_completion_marker(self):
        self.assertEqual(set(self.files), {"C3D_Core_1_86_2_L27.lsp", "C3D_Load_1_86_2_L27.lsp"})
        self.assertEqual(render(), self.files)
        for data in self.files.values():
            self.assertTrue(data.startswith(BOM_UTF8))
            self.assertEqual(data.count(b"\r\n"), len(data.splitlines()))
        self.assertEqual(self.lines[1], f";;; C3D-PACKAGE {PRODUCT} LOADER=27 INPUT-ABI=9")
        self.assertEqual(self.lines[-1], f";;; C3D-PACKAGE-END {PRODUCT} LOADER=27")
        self.assertLessEqual(REQUIRED, set(core().functions))
        markers = []
        for index, form in enumerate(read_forms(self.files[CORE])):
            if form[0] == "defun":
                last_definition = index
            if form[:2] == ["setq", "*c3d-jb-loaded-product*"]:
                markers.append((index, form[2]))
        self.assertEqual(len(markers), 1)
        self.assertGreater(markers[0][0], last_definition)
        self.assertEqual(markers[0][1], PRODUCT)

    def setUp(self):
        self.loader = Runtime(self.files[LOADER])
        self.path = "/assembly/" + CORE
        self.loader.globals.update({
            "vl-filename-directory": lambda p: str(PurePosixPath(p).parent),
            "vl-filename-extension": lambda p: PurePosixPath(p).suffix,
            "vl-filename-base": lambda p: PurePosixPath(p).stem,
            "strcase": str.upper,
            "vl-catch-all-apply": lambda fn, args: self.loader.call(fn, *args),
            "vl-catch-all-error-p": lambda result: None,
            "vl-file-size": lambda p: len(self.files[CORE]),
            "open": lambda p, mode: iter(self.lines),
            "read-line": lambda stream: next(stream, None),
            "close": lambda stream: None,
        })

    def test_generated_loader_verifies_filename_size_and_line_markers(self):
        call = self.loader.call
        self.assertEqual(call("c3d-jm-file-preflight", self.path), [TRUE])
        self.assertEqual(call("c3d-jm-file-preflight", "/assembly/C3D_Core_1_85_1_L24.lsp"),
                         Pair(None, "PACKAGE_FILENAME_MISMATCH"))
        self.assertEqual(call("c3d-jm-file-preflight", "/assembly/C3D_Core_1_86_0_L25.lsp"),
                         Pair(None, "PACKAGE_FILENAME_MISMATCH"))
        self.loader.globals["vl-file-size"] = lambda p: len(self.files[CORE]) - 1
        self.assertEqual(call("c3d-jm-file-preflight", self.path), Pair(None, "PACKAGE_SIZE_MISMATCH"))
        wrong_abi = self.lines[1].replace("ABI=9", "ABI=8")
        self.assertEqual(call("c3d-jm-file-read", iter(["", wrong_abi])),
                         Pair(None, "PACKAGE_HEADER_MISMATCH"))
        for lines in (self.lines[:-1], self.lines + ["extra"], self.lines[:-1] + ["wrong end"]):
            self.assertEqual(call("c3d-jm-file-read", iter(lines)), Pair(None, "PACKAGE_END_MISMATCH"))

    def test_loader_checks_loaded_product_commands_and_dll_paths(self):
        # No files are opened here. Emulate LOAD finishing with or without
        # the product marker, and leave both hosts' optional DLLs absent.
        env = self.loader.globals
        checked = set()

        def command(name):
            checked.add(name)
            return TRUE if name in core().functions else None

        env.update({
            "*c3d-l27-file*": self.path,
            "c3d-jm-load-observe": lambda stage: stage,
            "findfile": lambda p: p if p == self.path else None,
            "vl-string-translate": lambda a, b, s: s.replace(a, b),
            "vl-string-right-trim": lambda chars, s: s.rstrip(chars),
            "substr": lambda s, i, n: s[i-1:i-1+n],
            "princ": lambda text: None,
            "c3d-jm-file-preflight": lambda p: [TRUE],
            "c3d-jm-command-p": command,
            "c3d-jb-protocol": lambda version: TRUE,
            "c3d-ci22-load": lambda root: "READY",
        })
        for host, directory in (("24.1", "native2022"), ("26.0", "native")):
            env["getvar"] = lambda key: host
            env["load"] = lambda path: env.update({"*c3d-jb-loaded-product*": PRODUCT})
            self.assertEqual(self.loader.call("c3d-jm-load-ready"), TRUE)
            status = env["*c3d-jm-loader-status*"]
            self.assertEqual(core().call("c3d-get", Sym("revision"), status), 27)
            self.assertEqual(core().call("c3d-get", Sym("native-dll"), status),
                             f"/assembly/{directory}/C3D_JogInput_9.dll")
            self.assertLessEqual(REQUIRED, checked)
            # Leaving the previous product marker in memory must not validate a failed load.
            env["load"] = lambda path: None
            self.assertIsNone(self.loader.call("c3d-jm-load-ready"))
            env["load"] = lambda path: env.update({"*c3d-jb-loaded-product*": "1.85.1-PREVIEWMOVE"})
            self.assertIsNone(self.loader.call("c3d-jm-load-ready"))


def solid(owner, leaf, offset=0):
    path = [owner, leaf]
    return [cons(Sym("id"), core().call("c3d-d6-path-id", path)),
            cons(Sym("owner"), owner), cons(Sym("path"), path),
            cons(Sym("entity"), "entity-" + leaf), cons(Sym("chain"), [offset])]


class ProbeTests(unittest.TestCase):
    def test_positive_volume_requires_matching_boolean(self):
        yes, no = Sym(":vlax-true"), Sym(":vlax-false")
        with patch.dict(core().globals, {yes: yes, no: no}):
            self.assertEqual(core().call("c3d-ci-verdict", yes, 0.25), "YES")
            self.assertEqual(core().call("c3d-ci-verdict", no, None), "NO")
            for flag, volume in ((None, None), (yes, None), (no, 0.25), (yes, 0.0),
                                 (yes, -1), (yes, float("inf")), (yes, Sym("missing_volume"))):
                self.assertEqual(core().call("c3d-ci-verdict", flag, volume), "UNKNOWN")

    def setUp(self):
        self.a, self.b, self.c = solid("A", "1"), solid("B", "2"), solid("C", "3")
        self.interference = Mock(return_value="NO")

        def reject():
            raise ValueError(core().globals["*dc-error*"])

        stubs = patch.dict(core().globals, {"exit": reject, "c3d-d6c-tick": lambda: TRUE,
            "handent": lambda h: "entity-" + h, "c3d-d6c-interference": self.interference})
        stubs.start()
        self.addCleanup(stubs.stop)

    def test_probe_stops_at_first_hit_or_uncertainty(self):
        pairs = [[self.a, self.b], [self.a, self.c], [self.b, self.c]]
        self.assertEqual(core().call("c3d-ci-probe-core", pairs), ["NO"])
        self.assertEqual(self.interference.call_count, 3)
        for result in ("YES", "UNKNOWN"):
            self.interference.side_effect = ["NO", result]
            self.assertEqual(core().call("c3d-ci-probe-core", pairs), [result, ["A", "1"], ["C", "3"]])

    def test_probe_rejects_rebound_solid_and_changed_clone_key(self):
        probe = "c3d-ci-probe-core"
        with self.assertRaisesRegex(ValueError, "COLLISION_PAIR_SAME_OWNER"):
            core().call(probe, [[self.a, solid("A", "4")]])
        with patch.dict(core().globals, {"handent": lambda h: "rebound"}):
            with self.assertRaisesRegex(ValueError, "COLLISION_SOLID_IDENTITY"):
                core().call(probe, [[self.a, self.b]])
        self.interference.assert_not_called()
        with self.assertRaisesRegex(ValueError, "COLLISION_CLONE_KEY_REUSED"):
            core().call(probe, [[self.a, self.b], [solid("A", "1", 2), self.c]])
        self.interference.assert_called_once()
