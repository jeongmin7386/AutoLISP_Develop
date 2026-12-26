"""R19L: a record is proved while it is decoded, and the match with the drawing after Undo.

R19K encoded the decoded value again and compared the result with the record.
R19L does that only if the decoder met a form that the encoder writes otherwise.
Both must accept and refuse exactly the same records with the same reason.
"""
from itertools import product
from math import inf, nan
from random import Random
from unittest import TestCase
from unittest.mock import patch

import cells
from full_drawing import Ename
from lisp import Runtime, Sym, TRUE, cons
from onevery import every_core
from onfirst import first_core
from test_profile_quick import exact
from test_profile_start import StartHost

HEAD = cons(1, "C3D_G6_TYPED_V1")
NIL, YES = [cons(90, 0)], [cons(90, 1)]


def number(value):
    return [cons(90, 2), cons(91, value)]


def real(value):
    return [cons(90, 3), cons(40, value)]


def text(value):
    return [cons(90, 4), cons(1, value)]


def symbol(name):
    return [cons(90, 5), cons(1, name)]


def items(*values):
    return [cons(90, 6), cons(92, len(values)), *(row for value in values for row in value)]


def pair(first, rest):
    return [cons(90, 7), *first, *rest]


def split(total, parts):
    if parts == 1:
        return [(total,)]
    return [(i, *rest) for i in range(1, total-parts+2) for rest in split(total-i, parts-1)]


def values(size, atoms, known):
    """Every value that takes exactly SIZE rows."""
    if size not in known:
        found = [atom for atom in atoms if len(atom) == size]
        for count in range(1, size-1):
            for sizes in split(size-2, count):
                found += [items(*x) for x in product(*(values(n, atoms, known) for n in sizes))]
        for sizes in split(size-1, 2) if size > 2 else ():
            found += [pair(*x) for x in product(*(values(n, atoms, known) for n in sizes))]
        known[size] = found
    return known[size]


def loose(payload):
    """Whether a pair of this stream is a list in fact, by the grammar alone."""
    rows = iter(payload)

    def kind():
        tag = next(rows).cdr
        if tag in (2, 3, 4, 5):
            next(rows)
        if tag == 6:
            return "list", any([kind()[1] for _ in range(next(rows).cdr)])
        if tag == 7:
            first, rest = kind(), kind()
            return ("list" if rest[0] in ("list", "nil") else "pair",
                    first[1] or rest[1] or rest[0] in ("list", "nil"))
        return "nil" if tag == 0 else "atom", False
    return kind()[1]


def plain(form):
    """A definition as text, without the release name in its messages."""
    return repr(form).replace("R19K", "R19L")


class SourceTests(TestCase):
    CHANGED = {"c3d-bi-time", "c3d-g6b-unpack", "c3d-g6n-unpack", "c3d-g6u-source", "c3d-ik-core", "c3d-r19d-decode",
               "c3d-r19h-report"}
    ADDED = {"c3d-r19l-typed-p", "c3d-r19l-pair", "c3d-r19l-exact", "c3d-r19l-reconcile", "c3d-r19l-match",
             "c3d-r19l-ms", "c3d-r19l-report"}

    def test_only_these_functions_differ_from_r19k(self):
        old, new = every_core().functions, first_core().functions
        self.assertEqual(set(new) - set(old), self.ADDED)
        self.assertEqual(set(old) - set(new), set())
        self.assertEqual({str(name) for name in old if plain(old[name]) != plain(new[name])}, self.CHANGED)

    def test_the_check_itself_and_the_match_with_the_drawing_stay_as_they_were(self):
        """What R19L calls less often, or with other comparisons, is not changed."""
        for name in ("c3d-r19e-exact-p", "c3d-r19h-exact-p", "c3d-g6b-envelope", "c3d-g6n-pack", "c3d-g6n-encode-node",
                     "c3d-g6b-reconcile", "c3d-g6b-reconcile-core", "c3d-g6x-reconcile-core", "c3d-g6b-envelope-check",
                     "c3d-g6x-reconcile-legacy-core", "c3d-r19c-commit", "c3d-r19i-check", "c3d-r19j-observe"):
            with self.subTest(name):
                self.assertEqual(plain(first_core().functions[Sym(name)]), plain(every_core().functions[Sym(name)]))

    def test_only_the_start_of_cmove_uses_the_new_match(self):
        callers = {}
        for name, (_, body) in first_core().functions.items():
            for target in ("c3d-g6b-reconcile", "c3d-r19l-reconcile"):
                if f"['{target}'" in repr(body):
                    callers.setdefault(target, set()).add(str(name))
        self.assertEqual(callers.pop("c3d-r19l-reconcile"), {"c3d-g6u-source"})
        before = {str(name) for name, (_, body) in every_core().functions.items() if "['c3d-g6b-reconcile'" in repr(body)}
        self.assertEqual(callers["c3d-g6b-reconcile"] - {"c3d-r19l-match", "c3d-r19l-reconcile"}, before - {"c3d-g6u-source"})


class Release(StartHost):
    """One core that reads, decodes and checks one stored record."""
    def setUp(self):
        super().setUp()
        self.g.update({"*r19h-fast*": TRUE, "*r19l-reconcile*": None, "*r19l-strict*": None, "~": lambda value: ~int(value)})
        self.count = self.calls("c3d-g6n-pack")
        self.head = [cons(-1, Ename("record")), cons(0, "XRECORD"), cons(330, Ename("nod")), cons(100, "AcDbXrecord"),
                     cons(280, 1)]

    def verdict(self, payload):
        """What C3D-G6B-ENVELOPE does with a record: decode it, then prove it."""
        self.g.update({"*c3d-g6b-unpack-cache*": None, "*r19h-exact*": None, "*r19c-io-cache*": None})
        self.count["c3d-g6n-pack"] = 0
        raw = cells.deep([*self.head, *payload])
        try:
            value = self.call("c3d-g6b-unpack", raw)
            accepted = self.call("c3d-r19e-exact-p", value, raw) is TRUE
        except ValueError as error:
            return ("stopped", str(error)), self.count["c3d-g6n-pack"]
        except (TypeError, IndexError, AttributeError):
            # A bad argument type ends the command in both releases.
            return ("stopped", "bad argument"), self.count["c3d-g6n-pack"]
        return (accepted, exact(value)), self.count["c3d-g6n-pack"]


class PreviousRelease(Release):
    core = staticmethod(every_core)


class NewRelease(Release):
    core = staticmethod(first_core)


class ProofTests(TestCase):
    """The same verdict for every short record and for every damaged one."""
    def setUp(self):
        self.old, self.new = PreviousRelease(), NewRelease()
        for case in (self.old, self.new):
            case.setUp()
            self.addCleanup(case.doCleanups)

    def same(self, payload):
        (old, packs), (new, again) = self.old.verdict(payload), self.new.verdict(payload)
        if old != new:
            self.fail(f"{payload[:40]}\nR19K {old}\nR19L {new}")
        if new[0] is True:
            # What the encoder accepts is accepted without it. A record that holds nothing
            # but NIL is no proved object. C3D-G6B-ENVELOPE refuses that one earlier.
            self.assertEqual((packs, again), (1, int(new[1] == exact(None))), payload[:40])
        elif new[0] is False:
            self.assertEqual((packs, again), (1, 1), payload[:40])
        return new[0]

    def every(self, limit, *atoms):
        known, result = {}, {}
        for size in range(1, limit+1):
            for value in values(size, atoms, known):
                got = self.same([HEAD, *value])
                self.assertEqual(got, not loose(value), value)
                result[got] = result.get(got, 0) + 1
        return result

    def test_every_short_record_with_all_kinds_of_values(self):
        self.assertEqual(self.every(6, NIL, YES, number(7), real(1.5), text("SCHEMA"), symbol("SCHEMA")),
                         {True: 266, False: 112})

    def test_every_longer_record_of_lists_and_pairs(self):
        self.assertEqual(sum(self.every(8, NIL, number(7), text("TEXT")).values()), 575)

    def changed(self, rows):
        seen = {}
        for i, row in enumerate(rows):
            for other in damaged(row):
                got = self.same([*rows[:i], *other, *rows[i+1:]])
                seen[got] = seen.get(got, 0) + 1
        return seen

    def test_every_change_of_one_row(self):
        """Each row of each short record gets another code, value or type, is lost or stands twice."""
        known, seen = {}, {}
        for size in range(1, 6):
            for value in values(size, (NIL, YES, number(7), text("SCHEMA")), known):
                for got, count in self.changed([HEAD, *value]).items():
                    seen[got] = seen.get(got, 0) + count
        self.assertGreater(min(seen[True], seen[False], seen["stopped"]), 50)

    def test_every_change_in_a_group_of_text_rows(self):
        """Both sides handle (code "TEXT" (strings)) in one step."""
        group = items(number(1), text("TEXT"), items(text("a"), text("b")))
        for value, accepted in ((items(group), True), (items(group, group, pair(number(40), real(2.))), True),
                                (pair(group, pair(symbol("POSES"), number(3))), True), (pair(number(3), group), False)):
            seen = self.changed([HEAD, *value])
            self.assertEqual(True in seen, accepted)
            self.assertGreater(min(seen[accepted], seen["stopped"]), 5)

    def test_every_symbol_and_every_length_of_text(self):
        names = [str(x).upper() for x in self.new.call("c3d-g6n-symbols")]
        self.assertGreater(len(names), 60)
        for name in names:
            self.assertIs(self.same([HEAD, *symbol(name)]), True, name)
        for name in ("T", "NIL", "schema", "SCHEMA ", "PROFILE", "x"*128, "x"*129):
            self.assertEqual(self.same([HEAD, *symbol(name)]), "stopped", name)
        for length, expected in ((0, True), (1, True), (128, True), (129, "stopped")):
            self.assertIs(self.same([HEAD, *text("x"*length)]) == expected, True, length)

    def test_numbers(self):
        for value in (0, 1, -1, 2**31-1, -2**31):
            self.assertIs(self.same([HEAD, *number(value)]), True, value)
        for value in (0., -0., 1e-300, 1e300, 5e-324, 1/3):
            self.assertIs(self.same([HEAD, *real(value)]), True, value)
        for value in (nan, inf, -inf):
            self.assertEqual(self.same([HEAD, *real(value)]), "stopped", value)

    def test_depth(self):
        """The limit of 32 levels for lists and pairs, and for a group of text rows near it."""
        group = items(number(1), text("TEXT"), items(text("a")))
        wraps = {"list": items, "pair": lambda x: pair(x, number(1)), "tail": lambda x: pair(number(1), x)}
        for name, wrap in wraps.items():
            for core, inside in ((number(1), 0), (group, 2)):
                value = core
                for depth in range(1, 35):
                    value = wrap(value)
                    if depth > 27:
                        with self.subTest(wrap=name, inside=inside, depth=depth):
                            self.assertEqual(self.same([HEAD, *value]),
                                             not loose(value) if depth+inside <= 32 else "stopped")

    def test_the_heading(self):
        for head, expected in ((HEAD, True), (cons(1., "C3D_G6_TYPED_V1"), False), (cons(1, "C3D_G6_TYPED_V2"), "stopped"),
                               (cons(1, "c3d_g6_typed_v1"), "stopped"), (cons(3, "C3D_G6_TYPED_V1"), "stopped")):
            with self.subTest(str(head)):
                self.assertEqual(self.same([head, *items(number(1))]), expected)
        self.assertEqual(self.same([]), "stopped")
        self.assertEqual(self.same([HEAD]), "stopped")

    def test_a_record_with_too_many_rows(self):
        """The decoder allows 100,000 rows after the heading, so the encoder never met more than its own limit."""
        self.assertEqual(self.same([HEAD, cons(90, 6), cons(92, 99999), *NIL*99999]), "stopped")

    def test_random_records(self):
        pick = Random(12)

        def some(depth):
            kind = pick.choice("nyirtsllpppg") if depth < 6 else pick.choice("nyirts")
            if kind == "l":
                return items(*(some(depth+1) for _ in range(pick.randint(1, 5))))
            if kind == "p":
                return pair(some(depth+1), some(depth+1))
            return {"n": NIL, "y": YES, "i": number(pick.randint(-9, 9)), "r": real(pick.uniform(-9, 9)),
                    "t": text("t"*pick.randint(0, 5)), "s": symbol(pick.choice(("POSES", "ID", "HANDLE"))),
                    "g": items(number(1), text("TEXT"), items(text("ab")))}[kind]
        seen = {}
        for _ in range(400):
            value = some(0)
            got = self.same([HEAD, *value])
            self.assertEqual(got, not loose(value))
            seen[got] = seen.get(got, 0) + 1
            i = pick.randrange(len(value))
            self.same([HEAD, *value[:i], *pick.choice(damaged(value[i])), *value[i+1:]])
        self.assertGreater(min(seen.values()), 40)


def damaged(row):
    """Other rows in the place of this one."""
    code, value = row.car, row.cdr
    changed = [[], [row, row], [cons(float(code), value)], [cons(code, None)], [None], [[code, value]], [cons(code, [value])]]
    if code == 90:
        return changed + [[cons(90, tag)] for tag in (*range(9), -1) if tag != value] + [[cons(90, float(value))], [cons(91, value)]]
    if code == 92:
        return changed + [[cons(92, n)] for n in (value-1, value+1, 0, -1, 100000, 100001)] + [[cons(92, float(value))], [cons(91, value)]]
    if code == 91:
        return changed + [[cons(91, 8)], [cons(91, 7.)], [cons(40, 7.)], [cons(92, value)], [cons(91, "7")]]
    return changed + [[cons(1, "MODEL")], [cons(1, "no symbol")], [cons(1, "x"*129)], [cons(1, "")], [cons(1, 5)], [cons(3, value)]]


class StartHostL(StartHost):
    core = staticmethod(first_core)

    def setUp(self):
        super().setUp()
        self.g.update({"*r19l-reconcile*": None, "*r19l-strict*": None})

    def value(self, name):
        return next((f[Sym(name)] for f in reversed(self.vm.frames) if name in f), self.g.get(name))


class OutsideTests(StartHostL):
    """Every other command decodes and encodes as in R19K."""
    def setUp(self):
        super().setUp()
        self.count = self.calls("c3d-g6n-pack", "c3d-r19h-exact")
        self.raw = cells.deep([cons(-1, Ename("record")), cons(0, "XRECORD"), cons(100, "AcDbXrecord"), cons(280, 1),
                               HEAD, *items(number(1), pair(number(3), real(2.)))])

    def check(self):
        self.count.update(dict.fromkeys(self.count, 0))
        value = self.call("c3d-g6b-unpack", self.raw)
        proved = self.count["c3d-r19h-exact"]
        return proved, self.call("c3d-r19e-exact-p", value, self.raw), self.count["c3d-g6n-pack"]

    def test_the_value_is_encoded_outside_the_start(self):
        for fast, expected in ((None, [(0, TRUE, 1), (0, TRUE, 1)]), (TRUE, [(1, TRUE, 0), (0, TRUE, 0)])):
            with self.subTest(start=bool(fast)):
                self.g.update({"*r19h-fast*": fast, "*c3d-g6b-unpack-cache*": None, "*r19h-exact*": None})
                self.assertEqual([self.check() for _ in range(2)], expected)

    def test_a_note_of_an_earlier_decoding_does_not_count(self):
        """The note is a local of one C3D-G6B-UNPACK. Whatever stands in the global is never read."""
        self.g["*r19l-strict*"] = TRUE
        self.assertEqual(self.check(), (0, TRUE, 1))
        self.g.update({"*r19h-fast*": TRUE, "*c3d-g6b-unpack-cache*": None})
        self.raw = cells.deep([*self.raw[:5], *pair(number(1), items(number(2)))])
        self.assertEqual(self.check(), (0, None, 1))
        self.assertIs(self.g["*r19l-strict*"], TRUE)

    def test_a_value_known_from_the_encoder_is_not_noted(self):
        """The commit decodes the record it has just written and compares it with the value it encoded."""
        self.g["*r19h-fast*"] = TRUE
        with patch.dict(self.vm.functions, {Sym("c3d-r19e-stored-p"): (["raw"], [True])}):
            self.count["c3d-r19h-exact"] = 0
            self.call("c3d-g6b-unpack", self.raw)
        self.assertEqual(self.count["c3d-r19h-exact"], 0)

    def test_a_record_that_fails_leaves_no_value_behind(self):
        self.g["*r19h-fast*"] = TRUE
        self.check()
        self.raw = cells.deep(self.raw[:-1])
        with self.assertRaises((ValueError, AttributeError)):
            self.check()
        self.assertIsNone(self.g["*c3d-g6b-unpack-cache*"])


class MatchTests(StartHostL):
    """The switches around C3D-G6B-RECONCILE."""
    NAMES = ("*r19h-fast*", "*r19h-record*", "*r19b-io*", "*r19c-io*", "*r19e-still*", "*r19e-stored*", "*r19g-proved*",
             "*c3d-bi-timing*", "*c3d-bi-profile*")
    INSIDE = [TRUE, None, TRUE, TRUE, "off", None, None, TRUE, [cons(Sym("timing"), "INCLUSIVE")]]

    def setUp(self):
        super().setUp()
        self.seen, self.answer = [], cells.deep(["answer"])
        # Values of a surrounding start, as they stand when a slider reads its source again.
        self.before = cells.deep([None, ["proved record"], None, None, None, ["stored"], ["proved record"], None, ["work"]])
        self.g.update(dict(zip(self.NAMES, self.before)))

        def work():
            self.seen.append([self.value(x) for x in self.NAMES])
            self.clock += 1000
            self.call("c3d-bi-time", Sym("decode"), None)
            self.call("c3d-bi-time", Sym("decode-exact"), None)
            if isinstance(self.answer, Exception):
                raise self.answer
            return self.answer
        self.g["c3d-g6b-reconcile"] = work
        self.enterContext(patch.dict(self.vm.functions))
        self.vm.functions.pop(Sym("c3d-g6b-reconcile"))

    def after(self):
        return [self.g[x] for x in self.NAMES]

    def test_in_the_start_every_type_is_compared(self):
        self.g["*r19h-scope*"] = TRUE
        self.assertIs(self.call("c3d-r19l-reconcile"), self.answer)
        self.assertEqual([[str(x) if isinstance(x, Sym) and x != TRUE else x for x in row] for row in self.seen], [self.INSIDE])
        self.assertEqual(self.after(), self.before)
        ms, rows = self.g["*r19l-reconcile*"]
        self.assertTrue(1000. < ms < 1100., ms)
        self.assertEqual([str(x[0]) for x in rows if isinstance(x, list)], ["decode-exact", "decode"])
        # OFF turns the approved exception of the commit off, so no comparison may rely on a proved record.
        self.g.update({"*r19c-io*": TRUE, "*r19e-still*": Sym("off"), "*r19g-proved*": self.answer})
        self.assertIsNone(self.call("c3d-r19e-commit-p"))
        self.assertIsNone(self.call("c3d-r19g-proved-p", self.answer, self.answer))

    def test_outside_the_start_it_is_the_old_call(self):
        self.assertIs(self.call("c3d-r19l-reconcile"), self.answer)
        self.assertEqual(self.seen, [self.before])
        self.assertIsNone(self.g["*r19l-reconcile*"])

    def test_an_error_restores_the_switches(self):
        self.g["*r19h-scope*"], self.answer = TRUE, ValueError("stopped")
        with self.assertRaisesRegex(ValueError, "stopped"):
            self.call("c3d-r19l-reconcile")
        self.assertEqual(self.after(), self.before)
        self.assertIsNone(self.g["*r19l-reconcile*"])


class ReportTests(StartHostL):
    NAMES = ["start-total-ms", "start-source-ms", "start-open-ms", "start-verify-ms", "start-io"]

    def rows(self, value=None):
        self.g.update({"*r19h-ms*": cells.deep([cons(Sym("source"), 10.), cons(Sym("open"), 20.), cons(Sym("verify"), 5.)]),
                       "*r19h-io*": ["io"], "*r19l-reconcile*": value})
        return {str(x[0] if isinstance(x, list) else x.car): (x[1:] if isinstance(x, list) else x.cdr)
                for x in self.call("c3d-r19h-report", 40.)}

    def test_only_a_start_with_a_match_shows_it(self):
        rows = self.rows()
        self.assertEqual(list(rows), self.NAMES)
        self.assertEqual(rows["start-total-ms"], 70.)
        rows = self.rows([500., ["match io"]])
        self.assertEqual(list(rows), [*self.NAMES, "start-reconcile-ms", "reconcile-io"])
        self.assertEqual((rows["start-total-ms"], rows["start-reconcile-ms"], rows["reconcile-io"]), (570., 500., ["match io"]))

    def test_without_a_start_nothing_is_shown(self):
        self.g.update({"*r19h-ms*": None, "*r19l-reconcile*": [500., None]})
        self.assertIsNone(self.call("c3d-r19h-report", 40.))


if __name__ == "__main__":
    from unittest import main
    main()
