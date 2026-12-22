"""Shared list tails for tests that depend on AutoLISP object identity.

The small interpreter stores a list as one Python list, so CDR of a stored
record would be a new object on every read. AutoLISP returns the same tail,
and the release relies on EQ for its immutable references. Within shared()
CONS keeps its tail, CDR returns it again and a quoted constant is one object.
"""
from contextlib import contextmanager
from unittest.mock import patch

import lisp


class Cells(list):
    __slots__ = ("tail",)


def cells(value):
    return Cells(value) if type(value) is list else value


def deep(value):
    """Give a value built by Python the same shared tails as Lisp data."""
    if isinstance(value, list):
        return Cells(map(deep, value))
    if isinstance(value, lisp.Pair):
        return lisp.Pair(deep(value.car), deep(value.cdr))
    return value


def cons(a, b):
    if b is None or isinstance(b, list):
        out = Cells((a, *lisp.seq(b)))
        out.tail = b if b else None
        return out
    return lisp.Pair(a, b)


def cdr(value):
    if isinstance(value, Cells):
        try:
            return value.tail
        except AttributeError:
            value.tail = Cells(value[1:]) if len(value) > 1 else None
            return value.tail
    if isinstance(value, lisp.Pair):
        return value.cdr
    return cells(lisp.seq(value)[1:]) or None


def equal(a, b, fuzz=0):
    if a is b:
        return True
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(equal(x, y, fuzz) for x, y in zip(a, b))
    if isinstance(a, lisp.Pair) and isinstance(b, lisp.Pair):
        return equal(a.car, b.car, fuzz) and equal(a.cdr, b.cdr, fuzz)
    if isinstance(a, list) or isinstance(b, list):
        return not lisp.truth(a) and not lisp.truth(b)
    return _equal(a, b, fuzz)


_equal, _ltype, _quote = lisp.equal, lisp.ltype, lisp.quote


def ltype(value):
    if isinstance(value, list):
        return lisp.LIST_TYPE if value else None
    return _ltype(value)


@contextmanager
def shared():
    """Run every Lisp call inside the block with identity-preserving lists."""
    constants, plain = {}, lisp.Runtime._apply

    def quote(value):
        if not isinstance(value, (list, lisp.Pair)):
            return _quote(value)
        if id(value) not in constants:
            constants[id(value)] = (value, cells(_quote(value)))
        return constants[id(value)][1]

    def apply(self, name, args):
        return cells(plain(self, name, args))

    builtins = {"cons": cons, "cdr": cdr, "type": ltype,
                "equal": lambda *xs: lisp.boolean(equal(*xs))}
    with patch.dict(lisp.BUILTINS, builtins), patch.multiple(
            lisp, cons=cons, cdr=cdr, equal=equal, quote=quote, ltype=ltype), \
            patch.object(lisp.Runtime, "_apply", apply):
        yield
