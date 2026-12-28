"""R19N: the match after Undo holds on to one record and compares every read with it.

R19M compared each read with the one before it, so nearly every comparison collected the types of a new list.
Both must accept and refuse the same reads. test_profile_match_undo.py runs the match on complete drawings.
"""
from unittest import TestCase

import cells
from full_drawing import Ename
from lisp import Sym, TRUE, cons
from onmatch import match_core
from onreport import report_core
from test_profile_first import MatchTests as FirstMatchTests
from test_profile_first import StartHostL
from test_profile_once import edits, ledger
from test_profile_quick import exact

HOLD, HELD = "*r19h-record*", ["c3d-r19n-held"]


def plain(form):
    """A definition as text, without the release name in its messages."""
    return repr(form).replace("R19M", "R19N")


def differences(old, new):
    """The smallest forms in which two definitions differ. A longer list counts as a whole."""
    if old == new:
        return []
    if isinstance(old, list) and isinstance(new, list) and len(old) == len(new):
        return [x for a, b in zip(old, new) for x in differences(a, b)]
    return [(old, new)]


class SourceTests(TestCase):
    """What is read, decoded and compared, how often, when and with which types stands in functions that are not changed."""
    CHANGED = {"c3d-r19l-match", "c3d-g6b-reconcile-core", "c3d-r19h-source"}

    def test_only_three_functions_differ_from_r19m(self):
        old, new = report_core().functions, match_core().functions
        self.assertEqual((set(new) - set(old), set(old) - set(new)), (set(HELD), set()))
        self.assertEqual({str(name) for name in old if plain(old[name]) != plain(new[name])}, self.CHANGED)

    def changed(self, name):
        old, new = (core().functions[Sym(name)] for core in (report_core, match_core))
        self.assertEqual(new[0], old[0], "the same arguments and local variables")
        return old[1], new[1]

    def test_they_only_choose_the_record_that_is_held(self):
        old, new = self.changed("c3d-r19l-match")
        at = new[0].index(HOLD)
        self.assertEqual(new[0][at:at+2], [HOLD, HELD])
        self.assertEqual([new[0][:at] + new[0][at+2:], *new[1:]], old)
        old, new = self.changed("c3d-g6b-reconcile-core")
        self.assertEqual(new[1], ["if", ["c3d-r19h-fast-p"], ["setq", HOLD, "gx-raw"]])
        self.assertEqual([new[0], *new[2:]], old)
        old, new = self.changed("c3d-r19h-source")
        self.assertEqual(differences(old, new), [("nil", ["if", "*r19l-reconcile*", HELD])])
        self.assertEqual(old[0][2][:3], ["setq", HOLD, "nil"])

    def test_the_held_record_is_a_local_of_the_match(self):
        """After the match, and after an error in it, the start finds its own value again."""
        self.assertIn(HOLD, match_core().functions[Sym("c3d-r19l-match")][0])


class MatchHost(StartHostL):
    core = staticmethod(match_core)


class SwitchTests(FirstMatchTests):
    """The switches around the match are those of R19L. It begins with the record that was decoded last."""
    core = staticmethod(match_core)

    def test_the_record_decoded_last_is_held(self):
        record, value = cells.deep([["record"], ["value"]])
        self.g.update({"*r19h-scope*": TRUE, "*c3d-g6b-unpack-cache*": cells.Cells([Ename("space"), record, value])})
        self.assertIs(self.call("c3d-r19l-reconcile"), self.answer)
        seen = dict(zip(self.NAMES, self.seen[0]))
        self.assertIs(seen.pop(HOLD), record)
        expected = dict(zip(self.NAMES, self.INSIDE))
        self.assertIsNone(expected.pop(HOLD))
        self.assertEqual({k: str(v) if k == "*r19e-still*" else v for k, v in seen.items()}, expected)
        self.assertEqual(self.after(), self.before)


class ReadTests(MatchHost):
    """The stored record is read again and again, as the match does it."""
    def setUp(self):
        super().setUp()
        self.rows = [cons(-1, Ename("record")), cons(0, "XRECORD"), cons(330, Ename("nod")), *ledger()[2:]]
        nod = [cons(-1, Ename("nod")), cons(0, "DICTIONARY"), cons(3, "C3D_G6_LEGACY_V1"), cons(350, Ename("record"))]
        self.g.update({
            "entget": lambda name, *_: cells.deep(self.rows if str(name) == "record" else nod),
            "namedobjdict": lambda: Ename("nod"), "*r19h-fast*": TRUE, "*r19e-still*": Sym("off")})
        self.count = self.calls("c3d-r19c-row-types", "c3d-r19c-row-match", "c3d-r19d-compare")

    def read(self):
        return self.call("c3d-g6b-raw")

    @staticmethod
    def changes(rows):
        """Name, changed rows. An object of another kind ends the reading itself, before any comparison."""
        for kind in edits(rows):
            for name, other in kind.items():
                if name != "text":
                    yield name, other

    def test_every_read_is_compared_with_its_types_but_they_are_collected_once(self):
        held = self.g[HOLD] = self.read()
        self.assertEqual(sum(self.count.values()), 0)
        for _ in range(10):
            self.assertIs(self.read(), held)
        self.assertEqual(self.count, {"c3d-r19c-row-types": 1, "c3d-r19c-row-match": 10, "c3d-r19d-compare": 10})

    def test_a_read_that_differs_is_handed_on_as_it_is(self):
        """And the next read, when the record is again as it was, is the held one."""
        held = self.g[HOLD] = self.read()
        whole, names = self.rows, []
        for name, rows in self.changes(whole):
            with self.subTest(name):
                self.rows = rows
                live = self.read()
                self.assertIsNot(live, held)
                self.assertEqual(exact(live), exact(rows))
                self.assertIs(self.g[HOLD], held, "only the match itself takes another record")
                self.rows = whole
                self.assertIs(self.read(), held)
            names.append(name)
        self.assertGreater(len(names), 10)

    def start(self, held, matched):
        """The first read of the start. The caches hold what the match decoded last."""
        self.g["c3d-g6b-envelope"] = lambda raw: ["C3D_G6_LEGACY_V1", ["the record"]]
        self.g.update({"*c3d-g6b-unpack-cache*": cells.Cells([Ename("space"), held, cells.deep(["the value"])]),
                       "*c3d-g6b-record-cache*": None, "*r19l-reconcile*": [1., None] if matched else None,
                       # What an earlier part of this command left must not count.
                       HOLD: cells.deep(self.rows), "*r19g-proved*": held, "*r19c-io-cache*": None})
        self.count.update(dict.fromkeys(self.count, 0))
        raw, record = self.call("c3d-r19h-source")
        self.assertEqual((exact(raw), record), (exact(self.rows), ["the record"]))
        self.assertIs(self.g[HOLD], raw)
        self.assertIsNone(self.g["*r19g-proved*"])
        return raw

    def test_the_start_goes_on_with_the_record_of_the_match(self):
        """Its first read is compared with that record, types included. Without a match nothing changes."""
        held = self.read()
        self.assertIs(self.start(held, True), held)
        self.assertEqual(self.count["c3d-r19c-row-match"], 1)
        self.assertIsNot(self.start(held, False), held)
        self.assertEqual(sum(self.count.values()), 0)

    def test_a_change_right_after_the_match_reaches_the_start(self):
        whole, held = self.rows, self.read()
        for name, rows in self.changes(whole):
            with self.subTest(name):
                self.rows = rows
                self.assertIsNot(self.start(held, True), held)
                self.assertEqual(self.count["c3d-r19d-compare"], 1)


if __name__ == "__main__":
    from unittest import main
    main()
