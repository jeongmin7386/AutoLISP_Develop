"""R19O: behind its first read the match after Undo compares the codes and values of the stored record, not its types.

R19N took the types of every read. test_profile_typed_undo.py runs the match on complete drawings.
"""
from unittest import TestCase, TestSuite

import cells
import test_profile_match as matched
from lisp import Sym, TRUE, cons
from onmatch import match_core
from ontyped import typed_core
from test_profile_once import edits
from test_profile_quick import exact

HOLD, PROVED, STILL, TYPED = "*r19h-record*", "*r19g-proved*", "*r19e-still*", "c3d-r19o-typed"


class SourceTests(TestCase):
    """What is read, decoded and compared, how often and when stands in functions that are not changed."""
    def test_only_one_function_differs_from_r19n(self):
        old, new = match_core().functions, typed_core().functions
        plain = lambda form: repr(form).replace("R19N", "R19O")
        self.assertEqual((set(new) - set(old), set(old) - set(new)), ({TYPED}, set()))
        differ = {str(name) for name in old if plain(old[name]) != plain(new[name])}
        self.assertEqual(differ, {"c3d-g6b-reconcile-core"})

    def test_it_hands_its_first_read_over_as_soon_as_that_was_decoded(self):
        old, new = (core().functions[Sym("c3d-g6b-reconcile-core")] for core in (match_core, typed_core))
        self.assertEqual(new[0], old[0], "the same arguments and local variables")
        old, new = old[1], new[1]
        self.assertEqual([new[0], *new[2:]], [old[0], *old[2:]])
        self.assertEqual((old[1], new[1]), (["if", ["c3d-r19h-fast-p"], ["setq", HOLD, "gx-raw"]], [TYPED, "gx-raw"]))
        self.assertEqual(new[0], ["setq", "gx-raw", ["c3d-g6b-raw"], "gx-envelope", ["c3d-g6b-envelope", "gx-raw"]])

    def test_its_switches_are_locals_of_the_match(self):
        """After the match, and after an error in it, the start finds its own values again."""
        self.assertLessEqual({HOLD, PROVED, STILL, "*r19h-fast*", "*c3d-bi-profile*"},
                             set(typed_core().functions[Sym("c3d-r19l-match")][0]))


class SwitchTests(matched.SwitchTests):
    """The match begins and ends with the switches of R19N: until its first read has passed nothing is proved."""
    core = staticmethod(typed_core)


class ReadTests(matched.ReadTests):
    """The reads up to that point, and the first read of the start behind the match, as in R19N."""
    core = staticmethod(typed_core)


class LaterReadTests(matched.ReadTests):
    """The reads behind the first one. The cases of R19N run in ReadTests."""
    core = staticmethod(typed_core)
    WORK = "c3d-r19c-row-types", "c3d-r19c-row-match", "c3d-r19d-compare"

    def setUp(self):
        super().setUp()
        self.g.update({"*c3d-bi-timing*": TRUE, "*c3d-bi-profile*": None})
        self.held = self.read()
        self.call(TYPED, self.held)

    def test_they_are_compared_without_their_types(self):
        for _ in range(10):
            self.assertIs(self.read(), self.held)
        self.assertEqual([self.count[x] for x in self.WORK], [0, 0, 10])
        self.assertIs(self.g[HOLD], self.held)

    def test_every_other_difference_still_shows(self):
        """Each row in turn with another value, with another code, without its value, twice and missing."""
        whole = self.rows
        first = next(i for i, row in enumerate(whole) if row.car == 100)
        other = {int: lambda x: x+1, float: lambda x: x+1e-7, str: lambda x: x+"x"}
        for i in range(first+1, len(whole)):
            row = whole[i]
            for rows in ([cons(row.car, other[type(row.cdr)](row.cdr))], [cons(row.car+1, row.cdr)],
                         [cons(row.car, None)], [row, row], []):
                self.rows = [*whole[:i], *rows, *whole[i+1:]]
                live = self.read()
                self.assertIsNot(live, self.held, (i, rows))
                self.assertEqual(exact(live), exact(self.rows))
                self.assertIs(self.g[HOLD], self.held)
        self.rows = whole
        self.assertIs(self.read(), self.held)

    def test_only_a_change_of_types_goes_unseen(self):
        """Then the held record is handed out, whose types have been checked."""
        whole = self.rows
        for name, rows in edits(whole)[1].items():
            with self.subTest(name):
                self.rows = rows
                self.assertIs(self.read(), self.held)
        self.assertEqual(len(edits(whole)[1]), 3)

    def test_other_lists_keep_their_types(self):
        """Solids, short and long. Only the held record itself is taken without types."""
        same = lambda a, b: self.call("c3d-g6n-flat-equal-p", cells.deep(a), cells.deep(b)) is TRUE
        for count in (12, 40):
            solid = [cons(-1, "33"), cons(0, "3DSOLID"), cons(70, 1), *[cons(1, f"SAT {i}") for i in range(count)]]
            changed = [*solid[:2], cons(70, 1.), *solid[3:]]
            with self.subTest(rows=len(solid)):
                self.assertTrue(same(solid, solid))
                self.assertFalse(same(solid, changed) or same(changed, solid))
        self.assertTrue(same(self.rows, self.rows))
        for rows in edits(self.rows)[1].values():
            self.assertFalse(same(self.rows, rows), "another list with the content of the record")

    def test_it_is_counted_once(self):
        """As the commit counts the records whose types it has proved."""
        rows = {str(x[0]): x[1:] for x in self.g["*c3d-bi-profile*"] if isinstance(x, list)}
        self.assertEqual({str(x.car): x.cdr for x in rows["record-types"]}["calls"], 1)

    def test_outside_of_the_match_nothing_happens(self):
        """C3DMATE matches the session with the same function."""
        before = {HOLD: ["held"], PROVED: ["proved"], STILL: Sym("off"), "*c3d-bi-profile*": None}
        self.g.update({**before, "*r19h-fast*": None})
        self.call(TYPED, self.held)
        self.assertEqual({name: self.g[name] for name in before}, before)


def load_tests(loader, tests, pattern):
    """LaterReadTests takes the reading from R19N, not its cases."""
    suite = TestSuite(loader.loadTestsFromTestCase(case) for case in (SourceTests, SwitchTests, ReadTests))
    suite.addTests(LaterReadTests(name) for name in vars(LaterReadTests) if name.startswith("test_"))
    return suite


if __name__ == "__main__":
    from unittest import main
    main()
