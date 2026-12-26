"""R19I: the full check after the confirming click compares as fast as a commit.

Input is the assembled R19H core with LF line endings. No read and no type check is left out.
"""
from build import ROOT, replace_one

HOOKS = (
    # The two full checks that remain between the first frame and the commit.
    ("  (c3d-g6u-verify) '(T))", "  (c3d-r19i-check 'CLICK) '(T))"),
    ("  (c3d-g6u-verify)\n  (setq or-count ", "  (c3d-r19i-check 'ORBIT)\n  (setq or-count "),
    # The wait of the user: from the accepted click to the finished commit.
    ("        (c3d-pv-confirm) (setq jm-done T))",
     "        (setq *r19i-click* (getvar \"MILLISECS\"))\n        (c3d-pv-confirm) (setq jm-done T))"),
    ("rc-drive-ms jm-start jm-r jm-close jm-error jm-doc ",
     "rc-drive-ms *r19i-click* *r19i-check* jm-start jm-r jm-close jm-error jm-doc "),
    ("    (progn (c3d-pv-commit) (setq jm-r (c3d-g6u-end nil))))\n",
     "    (progn (c3d-pv-commit) (setq jm-r (c3d-g6u-end nil))))\n  (c3d-r19i-report)\n"),
    # Type tables and portable solid rows belong to c3d-ik-core. The commit goes
    # on with them instead of building its own. It compares each live read as before.
    ("*r19c-io* *r19c-io-cache* *r19d-live*\n    *r19e-still* *r19e-stored*", "*r19c-io*\n    *r19e-still* *r19e-stored*"),
    ("rh-record (c3d-g6b-record rh-raw))", "rh-record (c3d-r19i-first rh-raw))"),
)


def wire_click(text):
    for old, new in HOOKS:
        text = replace_one(text, old, new)
    layer = (ROOT / "src/click_check.lsp").read_text(encoding="utf-8")
    # The layer stands before the first function that calls it.
    hook = ";;; The first read of a CMOVE. It passes only when all of its codes, values and\n"
    return replace_one(text, hook, layer + "\n" + hook)
