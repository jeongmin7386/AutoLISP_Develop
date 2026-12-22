"""R19D: the same checks with fewer evaluations and one full read per guard.

Input is the assembled R19C core with LF line endings. A replaced function must
exist exactly once and keeps its place in the file, so a changed base fails the
build.
"""
import re

from build import ROOT, replace_one


def _top_level(text):
    """Yield (name, start, end) for every top-level form of a Lisp source."""
    depth = start = 0
    i, size = 0, len(text)
    while i < size:
        c = text[i]
        if c == ";":
            i = text.find("\n", i)
            if i < 0:
                break
        elif c == '"':
            i += 1
            while text[i] != '"':
                i += 2 if text[i] == "\\" else 1
        elif c == "(":
            if depth == 0:
                start = i
            depth += 1
        elif c == ")":
            depth -= 1
            if depth < 0:
                raise ValueError("Unbalanced Lisp source")
            if depth == 0:
                yield re.match(r"\((?:defun\s+)?([^\s()]*)", text[start:]).group(1).lower(), start, i + 1
        i += 1
    if depth:
        raise ValueError("Unbalanced Lisp source")


def replace_functions(text, name):
    """Install the functions of one source file at the place of their originals.

    A new function goes in front of the next replaced one of its source file,
    or behind the last.
    """
    source = (ROOT / "src" / name).read_text(encoding="utf-8-sig")
    places = {}
    for fn, start, end in _top_level(text):
        if text.startswith("(defun", start):
            places.setdefault(fn, []).append((start, end))
    edits, added, names, last = [], [], [], 0
    for fn, _, end in _top_level(source):
        block = source[last:end].strip()
        if last == 0:
            # The first paragraph describes the source file, not its first function.
            block = block[block.index("\n\n") + 2:]
        last = end
        names.append(fn)
        if fn not in places:
            added.append(block)
            continue
        if len(places[fn]) != 1:
            raise ValueError(f"Expected one original of {fn}")
        start, end = places[fn][0]
        if added:
            # Keep the comment above the original next to its own function.
            lines = text[:start].splitlines(keepends=True)
            while lines and lines[-1].startswith(";"):
                start -= len(lines.pop())
            edits.append((start, start, "\n\n".join(added) + "\n\n"))
        edits.append((*places[fn][0], block))
        added = []
    if len(set(names)) != len(names) or not edits:
        raise ValueError(f"Repeated or missing replacement in {name}")
    if added:
        start, end, block = edits[-1]
        edits[-1] = (start, end, "\n\n".join([block] + added))
    for start, end, block in sorted(edits, reverse=True):
        text = text[:start] + block + text[end:]
    return text


def _proofs(text):
    # The complete original rules stay; only their proof is kept per model.
    for old, new in (("c3d-g6-assembly-schema-reason (ge-model /", "c3d-r19d-schema-reason (ge-model /"),
                     ("c3d-mate-data-reason\n  (database /", "c3d-r19d-data-reason\n  (database /")):
        text = replace_one(text, "(defun " + old, "(defun " + new)
    before = """      ;; A relation cannot ground the six rigid motions of a floating
      ;; joint component. Test grounding WITHOUT using relation edges.
      (foreach ge-id ge-ids"""
    after = """          (setq ge-errors (append ge-errors (list (c3d-g6-assembly-error (c3d-get 'ID ge-item) "REGISTRATION_MISMATCH" nil "STRUCTURE"))))))
      (foreach ge-id ge-fixed"""
    start = text.index("(defun c3d-if-check-raw (")
    body = text[start:text.index("\n(defun ", start + 1)]
    new = replace_one(body, before, """      ;; Both structure checks read only this model and the tolerances.
      (if (not (c3d-r19d-proved-p ge-model 'STRUCTURE)) (progn
""" + before)
    new = replace_one(new, after, after.replace("\n      (foreach", """
      (if (null ge-errors) (c3d-r19d-prove ge-model 'STRUCTURE))))
      (foreach"""))
    return replace_one(text, body, new)


def _new_reasons(text):
    source = (ROOT / "src" / "quick_proofs.lsp").read_text(encoding="utf-8-sig").strip()
    anchor = "(defun c3d-r19d-schema-reason ("
    return replace_one(text, anchor, source + "\n\n" + anchor)


def _ledger(text):
    start = text.index("(defun c3d-g6b-set-core (")
    body = text[start:text.index("\n(defun ", start + 1)]
    new = replace_one(body, """(mapcar '(lambda (gn-pair)
    (vlax-make-variant (cdr gn-pair) (cond ((= (car gn-pair) 1) vlax-vbString) ((= (car gn-pair) 40) vlax-vbDouble) (T vlax-vbLong)))) gn-payload)""",
                      "(c3d-r19d-variants gn-payload)")
    text = replace_one(text, body, new)
    return replace_one(text, "      (c3d-r19c-rows-p gn-left gn-right))", "      (c3d-r19d-compare gn-left gn-right))")


def _timers(text):
    text = replace_one(text, "'(ALL-BODIES BLOCK-TYPES LEGACY-COM PACK LEDGER-WRITE SCAN PRISM TRACK)",
                       "'(ALL-BODIES BLOCK-TYPES LEGACY-COM PACK LEDGER-WRITE SCAN PRISM TRACK\n"
                       "        LEDGER-READ COMPARE DECODE GUARD)")
    text = replace_one(text, "(defun c3d-g6b-guard (/ gb-record gb-body gb-old gb-bodies gb-all)\n",
                       "(defun c3d-g6b-guard (/ gb-record gb-body gb-old gb-bodies gb-all bi-ms)\n"
                       "  (setq bi-ms (c3d-bi-clock))\n")
    text = replace_one(text, "  (list (cons 'RECORD gb-record) (cons 'BODIES (reverse gb-bodies)) (cons 'ALL-BODIES gb-all)))",
                       "  (c3d-bi-time 'GUARD bi-ms)\n"
                       "  (list (cons 'RECORD gb-record) (cons 'BODIES (reverse gb-bodies)) (cons 'ALL-BODIES gb-all)))")
    text = replace_one(text, "(defun c3d-g6b-envelope (gb-raw / gb-data)\n",
                       "(defun c3d-g6b-envelope (gb-raw / gb-data bi-ms)\n  (setq bi-ms (c3d-bi-clock))\n")
    return replace_one(text, """      (c3d-g6n-flat-equal-p (c3d-g6n-pack gb-data) (c3d-g6n-payload gb-raw)))) (c3d-g6n-fail "BIND_STORE_SCHEMA")) gb-data)""",
                       """      (c3d-g6n-flat-equal-p (c3d-g6n-pack gb-data) (c3d-g6n-payload gb-raw)))) (c3d-g6n-fail "BIND_STORE_SCHEMA"))
  (c3d-bi-time 'DECODE bi-ms)
  gb-data)""")


def _scope(text):
    # One CMOVE owns the proofs; one commit owns the live block rows.
    text = replace_one(text, "*r19c-tally* *r19c-show-ms* rc-drive-ms jm-start",
                       "*r19c-tally* *r19c-show-ms* *r19d-active* *r19d-proofs* rc-drive-ms jm-start")
    text = replace_one(text, "  (setq *c3d-if-profile* nil rc-drive-ms (getvar \"MILLISECS\"))",
                       "  (setq *c3d-if-profile* nil *r19d-active* T rc-drive-ms (getvar \"MILLISECS\"))")
    return replace_one(text, "*r19c-io* *r19c-io-cache*\n    rc-all", "*r19c-io* *r19c-io-cache* *r19d-live*\n    rc-all")


def wire_quick(text):
    text = _new_reasons(_proofs(text))
    for name in ("quick_math.lsp", "quick_ledger.lsp"):
        text = replace_functions(text, name)
    for patch in (_ledger, _timers, _scope):
        text = patch(text)
    return text
