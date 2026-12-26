"""Reduce repeated reads inside one fresh CMOVE publication, never across writes."""
from build import ROOT, replace_one


def wire_perf_io(text):
    helpers = (ROOT / "src" / "perf_io.lsp").read_text(encoding="utf-8-sig").strip()
    # Reuse the exact seven source fields. The motion-only packer derives
    # extension presence from a single read of the existing ledger.
    start = text.index('(list "C3D_G6_LEGACY_V1" gb-record (c3d-g6b-canonical *c3d-session*)')
    end = text.index('\n(defun c3d-g6b-envelope-check ', start)
    base = text[start:end].rstrip()
    if not base.endswith(')))'):
        raise ValueError("Missing binding envelope")
    helpers = replace_one(helpers, ";; @BASE_FIELDS@", base[:-2])
    hook = "(defun c3d-pd-block-tree (pd-name pd-stack / pd-def pd-entity pd-data pd-kind pd-rows pd-child)"
    text = replace_one(text, hook, helpers + "\n\n" + hook[:-1] + """ pd-fast)
  (setq pd-fast (and (boundp '*r19b-io*) (eq *r19b-io* T)))""")
    text = replace_one(text, "pd-data (entget pd-entity) pd-kind",
                       """pd-data (if pd-fast (entget pd-entity '("*")) (entget pd-entity)) pd-kind""")
    text = replace_one(text, """(setq pd-rows (cons (list (c3d-pd-raw pd-entity) pd-child)""",
                       """(if (and pd-fast (null pd-rows))
          (setq pd-def (c3d-r19b-io-first pd-def pd-entity pd-data)))
        (setq pd-rows (cons (list (if pd-fast (c3d-r19b-io-raw pd-data) (c3d-pd-raw pd-entity)) pd-child)""")
    text = replace_one(text, """(if (and gn-ok (eq gn-left gn-right)) T
    (progn
      (while (and gn-ok gn-left gn-right)""",
                       """(cond
    ((and gn-ok (eq gn-left gn-right)) T)
    ((and gn-ok (boundp '*r19b-io*) (eq *r19b-io* T))
      (and (= (length gn-left) (length gn-right))
           (vl-every 'c3d-r19b-io-row-p gn-left gn-right)))
    (T
      (while (and gn-ok gn-left gn-right)""")
    return replace_one(text, """(c3d-g6b-pack gn-record))) (c3d-g6n-fail "NATIVE_LEDGER_WRITE_FAILED"))""",
                       """(if (and (boundp '*r19b-io*) (eq *r19b-io* T)
          (member (c3d-get 'OPERATION gn-frame) '("STEP" "FINISH")))
        (c3d-r19b-io-pack gn-record gn-capture)
        (c3d-g6b-pack gn-record)))) (c3d-g6n-fail "NATIVE_LEDGER_WRITE_FAILED"))""")
