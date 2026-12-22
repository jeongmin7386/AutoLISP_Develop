"""Small AutoLISP subset for numeric tests of the pinned C3DMOVE release.

Read DEFUNs in source order. Only literal global initializers are imported.
Tests can inject explicit host fixtures. Unknown APIs fail by default.
"""
from dataclasses import dataclass
from functools import reduce
import math
import operator
from pathlib import Path
import re
import sys


class Sym(str):
    def __new__(cls, name):
        return super().__new__(cls, sys.intern(name.lower()))


@dataclass(frozen=True)
class Pair:
    car: object
    cdr: object


class Unsupported(RuntimeError):
    """Outside the tested dialect, including AutoCAD functions."""


TOKEN = re.compile(r""";\|[\s\S]*?\|;|;[^\n]*|\s+|"(?:\\[\s\S]|[^"\\])*"|[()']|[^;\s"'()]+""")
TRUE = Sym("t")
ESCAPES = {"n": "\n", "r": "\r", "t": "\t", "e": "\x1b"}


def read_forms(path):
    text = (path.decode("utf-8-sig") if isinstance(path, bytes)
            else Path(path).read_text(encoding="utf-8-sig"))
    end = 0
    tokens = []
    symbols = {}
    for match in TOKEN.finditer(text):
        if match.start() != end:
            raise ValueError(f"Unreadable source at offset {end}")
        end = match.end()
        tok = match.group()
        if not tok.isspace() and not tok.startswith(";"):
            tokens.append(tok)
    if end != len(text):
        raise ValueError(f"Unreadable source at offset {end}")
    i = 0

    def read():
        nonlocal i
        tok = tokens[i]
        i += 1
        if tok == "'":
            return [Sym("quote"), read()]
        if tok == "(":
            items = []
            while tokens[i] != ")":
                if tokens[i] == ".":
                    i += 1
                    tail = read()
                    if not items or tokens[i] != ")":
                        raise ValueError("Malformed dotted list")
                    for item in reversed(items):
                        tail = cons(item, tail)
                    i += 1
                    return tail
                items.append(read())
            i += 1
            return items
        if tok in (".", ")"):
            raise ValueError(f"Unexpected {tok}")
        if tok.startswith('"'):
            return re.sub(r"\\(.)", lambda m: ESCAPES.get(m[1], m[1]), tok[1:-1])
        if tok[0] in ".0123456789+-":
            try:
                return float(tok) if any(c in tok for c in ".eE") else int(tok)
            except ValueError:
                pass
        if tok not in symbols:
            symbols[tok] = Sym(tok)
        return symbols[tok]

    while i < len(tokens):
        yield read()


def seq(value):
    if value is None:
        return []
    if not isinstance(value, list):
        raise TypeError(f"Expected proper list, got {value!r}")
    return value


def truth(value):
    return value is not None and value != []


def boolean(condition):
    return TRUE if condition else None


def numeric(value):
    return type(value) in (float, int)


def cons(a, b):
    if b is None or isinstance(b, list):
        return [a, *seq(b)]
    return Pair(a, b)


def car(value):
    if isinstance(value, Pair):
        return value.car
    items = seq(value)
    return items[0] if items else None


def cdr(value):
    if isinstance(value, Pair):
        return value.cdr
    return seq(value)[1:] or None


def equal(a, b, fuzz=0):
    if numeric(a) and numeric(b):
        return abs(a - b) <= fuzz
    if not truth(a) and not truth(b):
        return True
    if type(a) is not type(b):
        return False
    if isinstance(a, list):
        return len(a) == len(b) and all(equal(x, y, fuzz) for x, y in zip(a, b))
    if isinstance(a, Pair):
        return equal(a.car, b.car, fuzz) and equal(a.cdr, b.cdr, fuzz)
    return a == b


def quote(value):
    if isinstance(value, list):
        return [quote(x) for x in value] or None
    if isinstance(value, Pair):
        return cons(quote(value.car), quote(value.cdr))
    return None if isinstance(value, Sym) and value == "nil" else value


def nth(index, value):
    if index < 0:
        raise ValueError("Negative list index")
    items = seq(value)
    return items[index] if index < len(items) else None


def divide(a, *more):
    # AutoLISP keeps integer quotient (truncated toward zero) when all
    # arguments are integers. A real argument selects real division.
    if not more:
        return a
    if all(type(v) is int for v in (a, *more)):
        for b in more:
            a = math.trunc(a / b)
        return a
    return reduce(operator.truediv, more, float(a))


LIST_TYPE = Sym("list")
TYPES = {list: LIST_TYPE, Pair: LIST_TYPE, int: Sym("int"), float: Sym("real"), Sym: Sym("sym"), str: Sym("str")}


def ltype(x):
    if isinstance(x, Exception):
        return Sym("vl-catch-all-apply-error")
    return TYPES[type(x)] if truth(x) else None


def same_object(a, b):
    if isinstance(a, (list, Pair)) or isinstance(b, (list, Pair)):
        return boolean(a is b or (not truth(a) and not truth(b)))
    return boolean(type(a) is type(b) and a == b)


def member(value, items):
    items = seq(items)
    return next((items[i:] for i, old in enumerate(items) if equal(value, old)), None)


def subst(new, old, items):
    return [new if equal(value, old) else value for value in seq(items)] or None


def chain(fn):
    return lambda *xs: boolean(all(fn(a, b) for a, b in zip(xs, xs[1:])))


def codes_text(codes):
    """Characters of integer codes; a real number is a bad argument, never rounded."""
    if any(type(c) is not int or not 0 < c < 256 for c in seq(codes)):
        raise ValueError("bad argument type: vl-list->string")
    return "".join(map(chr, seq(codes)))


BUILTINS = {
    "+": lambda *xs: sum(xs), "*": lambda *xs: math.prod(xs),
    "-": lambda x, *xs: reduce(operator.sub, xs, x) if xs else -x, "/": divide,
    "1+": lambda x: x + 1, "1-": lambda x: x - 1,
    "min": lambda *xs: min(xs), "max": lambda *xs: max(xs), "abs": abs, "sqrt": math.sqrt, "sin": math.sin,
    "cos": math.cos, "atan": lambda y, x=None: math.atan(y) if x is None else math.atan2(y, x),
    "expt": pow, "fix": math.trunc, "float": float, "rem": math.fmod,
    "=": chain(operator.eq), "/=": chain(operator.ne), ">": chain(operator.gt),
    "<": chain(operator.lt), ">=": chain(operator.ge), "<=": chain(operator.le),
    "eq": same_object, "equal": lambda *xs: boolean(equal(*xs)), "null": lambda x: boolean(not truth(x)),
    "not": lambda x: boolean(not truth(x)), "numberp": lambda x: boolean(numeric(x)),
    "zerop": lambda x: boolean(x == 0), "minusp": lambda x: boolean(x < 0),
    "listp": lambda x: boolean(x is None or isinstance(x, (list, Pair))),
    "atom": lambda x: boolean(not truth(x) or not isinstance(x, (list, Pair))),
    "type": ltype, "list": lambda *xs: list(xs) or None, "cons": cons, "car": car, "cdr": cdr,
    "append": lambda *xs: [v for items in xs for v in seq(items)] or None,
    "length": lambda xs: len(seq(xs)), "vl-list-length": lambda xs: None if isinstance(xs, Pair) else len(seq(xs)),
    "nth": nth, "reverse": lambda xs: seq(xs)[::-1] or None, "member": member, "subst": subst,
    "vl-remove": lambda item, xs: [x for x in seq(xs) if not equal(x, item)] or None,
    "assoc": lambda key, xs: next((row for row in seq(xs) if equal(car(row), key)), None),
    "last": lambda xs: seq(xs)[-1] if seq(xs) else None,
    "strcat": lambda *xs: "".join(xs), "itoa": str, "strlen": len, "vl-list->string": codes_text,
}


SPECIAL_FORMS = frozenset(map(Sym, (
    "quote", "function", "if", "cond", "and", "or", "progn", "setq", "defun", "while", "repeat", "foreach")))


class Runtime:
    def __init__(self, core_path):
        self.functions = {}
        self.globals = {"nil": None, "t": TRUE, "pi": math.pi}
        self.frames = [self.globals]
        for form in read_forms(core_path):
            if isinstance(form, list) and form:
                if form[0] == "defun":
                    self.functions[form[1]] = (form[2], form[3:])
                else:
                    self._load_literal_defaults(form)

    def _load_literal_defaults(self, form):
        # Recognize the release's (if (not (boundp 'x)) (setq x literal)).
        if form[0] == "if" and len(form) == 3:
            body = form[2]
            if not (isinstance(body, list) and len(body) == 3 and body[0] == "setq"):
                return
            name = body[1]
            if not isinstance(name, Sym) or name in self.globals:
                return
            if form[1] != ["not", ["boundp", ["quote", name]]]:
                return
            form = body
        if form[0] == "setq":
            for name, val in zip(form[1::2], form[2::2]):
                if type(val) in (str, int, float):
                    self.globals[name] = val
                elif isinstance(val, Sym) and val in ("nil", "t"):
                    self.globals[name] = self.globals[val]

    def call(self, name, *args):
        return self._apply(Sym(name), args)

    def _get(self, name):
        for frame in reversed(self.frames):
            if name in frame:
                return frame[name]
        raise Unsupported(f"Variable has no numeric-test binding: {name}")

    def _set(self, name, value):
        for frame in reversed(self.frames):
            if name in frame:
                frame[name] = value
                break
        else:
            self.globals[name] = value
        return value

    def _sequence(self, forms):
        value = None
        for form in forms:
            value = self._eval(form)
        return value

    def _eval(self, form):
        if isinstance(form, Sym):
            return self._get(form)
        if not isinstance(form, list) or not form:
            return form if form != [] else None
        op, *args = form
        if not isinstance(op, Sym) or op not in SPECIAL_FORMS:
            return self._apply(op, [self._eval(a) for a in args])
        if op in ("quote", "function"):
            return quote(args[0])
        if op == "if":
            if truth(self._eval(args[0])):
                return self._eval(args[1])
            return self._eval(args[2]) if len(args) > 2 else None
        if op == "cond":
            for test, *body in args:
                val = self._eval(test)
                if truth(val):
                    return self._sequence(body) if body else val
            return None
        if op == "and":
            return boolean(all(truth(self._eval(arg)) for arg in args))
        if op == "or":
            return boolean(any(truth(self._eval(arg)) for arg in args))
        if op == "progn":
            return self._sequence(args)
        if op == "setq":
            value = None
            for name, expr in zip(args[::2], args[1::2]):
                value = self._set(name, self._eval(expr))
            return value
        if op == "defun":
            # A nested handler such as *error* is a value of its (often local) name.
            self._set(args[0], ["lambda", *args[1:]])
            return args[0]
        if op == "while":
            value = None
            while truth(self._eval(args[0])):
                value = self._sequence(args[1:])
            return value
        if op == "repeat":
            value = None
            for _ in range(self._eval(args[0])):
                value = self._sequence(args[1:])
            return value
        if op == "foreach":
            name, source, *body = args
            items = seq(self._eval(source))
            frame = {name: None}
            self.frames.append(frame)
            try:
                value = None
                for item in items:
                    frame[name] = item
                    value = self._sequence(body)
                return value
            finally:
                self.frames.pop()
        raise Unsupported(f"Unhandled special form: {op}")

    def _apply(self, name, args):
        if callable(name):
            return name(*args)
        if isinstance(name, list) and name[0] == "lambda":
            return self._run(name[1], name[2:], args)
        if not isinstance(name, Sym):
            raise Unsupported(f"Invalid AutoLISP function designator: {name!r}")
        # AutoLISP has a shared function/value namespace. A dynamically
        # bound local can mask a function and must not be silently ignored.
        for frame in reversed(self.frames):
            if name in frame:
                target = frame[name]
                if callable(target) or (isinstance(target, list) and target and target[0] == "lambda"):
                    return self._apply(target, args)
                raise Unsupported(f"Non-callable binding shadows AutoLISP function: {name}")
        if name == "apply":
            return self._apply(args[0], seq(args[1]))
        if name == "mapcar":
            fn, *cols = args
            return [self._apply(fn, row) for row in zip(*(seq(col) for col in cols))] or None
        if name == "vl-remove-if":
            fn, items = args
            return [x for x in seq(items) if not truth(self._apply(fn, (x,)))] or None
        if name in ("vl-every", "vl-some"):
            fn, *cols = args
            for row in zip(*(seq(col) for col in cols)):
                value = self._apply(fn, row)
                if name == "vl-every" and not truth(value):
                    return None
                if name == "vl-some" and truth(value):
                    return value
            return TRUE if name == "vl-every" else None
        if name == "boundp":
            return boolean(any(args[0] in frame and truth(frame[args[0]]) for frame in self.frames))
        if name in self.functions:
            params, body = self.functions[name]
            return self._run(params, body, args)
        if name in BUILTINS:
            return BUILTINS[name](*args)
        if re.fullmatch(r"c[ad]{2,4}r", name):
            val, = args
            for ch in reversed(name[1:-1]):
                val = car(val) if ch == "a" else cdr(val)
            return val
        raise Unsupported(f"Unsupported AutoLISP or AutoCAD function: {name}")

    def _run(self, params, body, args):
        n = params.index("/") if "/" in params else len(params)
        if len(args) != n:
            raise TypeError(f"Expected {n} arguments {params[:n]}, received {len(args)}")
        frame = dict.fromkeys(params[n + 1:])
        frame.update(zip(params, args))
        self.frames.append(frame)
        try:
            return self._sequence(body)
        finally:
            self.frames.pop()
