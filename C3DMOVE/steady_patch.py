"""R19F: guards that follow a guard with no outside call in between, and one encode less.

Input is the assembled R19D core with LF line endings. The c3d-r19e-* names come
from R19E, which had one more change: integer group codes were proved with
vl-list->string. In AutoCAD 2022 that cost about 0.5 s per ledger comparison.
"""
from build import replace_one
from quick_patch import replace_functions

# The seven guards of a PROFILE commit that may stand on the one before them.
PLACES = (
    # BEGIN: after the CHECK read of the closed source.
    ("""(defun c3d-g6b-begin (gn-frame / gn-r)
  (c3d-g6b-frame-check gn-frame)""", """(defun c3d-g6b-begin (gn-frame / gn-r)
  (c3d-r19e-keep 'c3d-g6b-frame-check (list gn-frame))"""),
    # APPLY: after the read behind UNDO BEGIN. A native input check in between ends it.
    ("""      (if (car gm-r)
        (setq gm-r (c3d-g6-motion-observe *g6m-backend* gm-frame gm-open gm-last)))""", """      (if (car gm-r)
        (setq gm-r (c3d-r19e-keep 'c3d-g6-motion-observe (list *g6m-backend* gm-frame gm-open gm-last))))"""),
    ("""      (c3d-g6b-frame-check gn-frame)
      (if (not (c3d-get 'OPEN *c3d-g6b-context*)) (c3d-g6n-fail "NATIVE_APPLY_WITHOUT_UNDO"))""",
     """      (c3d-r19e-keep 'c3d-g6b-frame-check (list gn-frame))
      (if (not (c3d-get 'OPEN *c3d-g6b-context*)) (c3d-g6n-fail "NATIVE_APPLY_WITHOUT_UNDO"))"""),
    ("""  ;; Prepare all targets before the first entity write.
  (c3d-g6b-guard)""", """  ;; Prepare all targets before the first entity write. Each write below has
  ;; its own full guard.
  (c3d-r19e-keep 'c3d-g6b-guard nil)"""),
    # PUBLISH: after the VERIFY read of both written blocks.
    ("""    ((eq gm-stage 'PUBLISH)
      (setq gm-r (c3d-g6-motion-observe *g6m-backend* gm-frame gm-mid gm-next))""", """    ((eq gm-stage 'PUBLISH)
      (setq gm-r (c3d-r19e-keep 'c3d-g6-motion-observe (list *g6m-backend* gm-frame gm-mid gm-next)))"""),
    ("""  (setq gn-capture (c3d-fio-frame-capture gn-frame))
  (if (not (and (c3d-get 'OPEN *c3d-g6b-context*) (equal gn-frame""",
     """  (setq gn-capture (c3d-r19e-keep 'c3d-fio-frame-capture (list gn-frame)))
  (if (not (and (c3d-get 'OPEN *c3d-g6b-context*) (equal gn-frame"""),
    # Sync: only the two memory assignments above it are new.
    ("""*c3d-g6b-context* (c3d-put 'ENV gb-env *c3d-g6b-context*))
  (c3d-g6b-guard))""", """*c3d-g6b-context* (c3d-put 'ENV gb-env *c3d-g6b-context*))
  (c3d-r19e-keep 'c3d-g6b-guard nil))"""),
)

# Every write, command, COM and DLL route of the commit drops the kept guard.
MOVES = (
    ("(defun c3d-jb-dispatch (jb-name jb-args)\n", "(defun c3d-jb-dispatch (jb-name jb-args)\n  (c3d-r19e-moved)\n"),
    ("(defun c3d-owned-undo-command (option / qu-previous qu-echo qu-set qu-result qu-restore)\n",
     "(defun c3d-owned-undo-command (option / qu-previous qu-echo qu-set qu-result qu-restore)\n  (c3d-r19e-moved)\n"),
    # Entity write. Its own unmarked guard is full and proves only this write.
    ("""  (c3d-g6b-guard)
  (setq gn-before (entget (c3d-get 'ENTITY gn-body) '("*")))
""", """  (c3d-g6b-guard)
  (c3d-r19e-moved)
  (setq gn-before (entget (c3d-get 'ENTITY gn-body) '("*")))
"""),
    ("(defun c3d-g6b-set-core (gn-before gn-payload / gn-types gn-values gn-pair)\n",
     "(defun c3d-g6b-set-core (gn-before gn-payload / gn-types gn-values gn-pair)\n  (c3d-r19e-moved)\n"),
    ("(defun c3d-g6b-close-undo (/ gn-r)\n", "(defun c3d-g6b-close-undo (/ gn-r)\n  (c3d-r19e-moved)\n"),
    # The collision DLL is only used before CHECK. These keep that true for the kept guard.
    *((head, head + "  (c3d-r19e-moved)\n") for head in (
        "(defun c3d-ci22-capture (ci-handles)\n",
        "(defun c3d-ci22-static-scene (ci-handles ci-local / ci-scene)\n",
        "(defun c3d-ci22-probe (ci-pairs / ci-a ci-b ci-state ci-hit)\n",
        "(defun c3d-r19b-track (rb-pts rb-r rb-a / rb-answer rb-used rb-ms)\n",
        "(defun c3d-r19b-prism (rb-id / rb-ms rb-prism)\n")),
)

# Recovery never stands on an earlier guard.
STOPS = (
    ("(defun c3d-g6b-rollback (gn-frame / gn-last gn-record)\n",
     "(defun c3d-g6b-rollback (gn-frame / gn-last gn-record)\n  (c3d-r19e-stop)\n"),
    ("(defun c3d-g6b-block (/ gn-raw gn-record)\n", "(defun c3d-g6b-block (/ gn-raw gn-record)\n  (c3d-r19e-stop)\n"),
)

CODEC = (
    # The record written by this commit, read back and matched with types.
    ("""    (progn (if *c3d-g6b-context* (setq *c3d-g6b-context* (c3d-put 'RAW gn-after *c3d-g6b-context*)))
""", """    (progn (if *c3d-g6b-context* (setq *c3d-g6b-context* (c3d-put 'RAW gn-after *c3d-g6b-context*)))
      (c3d-r19e-stored gn-after gn-payload)
"""),
    ("      (c3d-g6n-flat-equal-p (c3d-g6n-pack gb-data) (c3d-g6n-payload gb-raw)))) (c3d-g6n-fail \"BIND_STORE_SCHEMA\"))\n"
     "  (c3d-bi-time 'DECODE bi-ms)",
     "      (c3d-r19e-exact-p gb-data gb-raw))) (c3d-g6n-fail \"BIND_STORE_SCHEMA\"))\n"
     "  (c3d-bi-time 'DECODE bi-ms)"),
    ("gn-value (if (c3d-r19d-typed-p *g6n-stream*) (c3d-r19d-decode 0) (c3d-g6n-decode-node 0)))",
     "gn-value (if (or (and (boundp '*r19e-typed*) *r19e-typed*) (c3d-r19d-typed-p *g6n-stream*))\n"
     "          (c3d-r19d-decode 0) (c3d-g6n-decode-node 0)))"),
    ("  (if (and (c3d-r19d-typed-p rd-payload)\n",
     "  (if (and (or (c3d-r19e-own-p rd-payload) (c3d-r19d-typed-p rd-payload))\n"),
    # RI-BEFORE was just proved equal to this object, which the cache already holds.
    ("  (setq ri-old (c3d-g6b-unpack ri-before))\n", "  (setq ri-old (c3d-g6b-unpack (c3d-get 'RAW *c3d-g6b-context*)))\n"),
)

SCOPE = (
    ("        LEDGER-READ COMPARE DECODE GUARD)", "        LEDGER-READ COMPARE DECODE GUARD GUARD-SAME)"),
    ("*r19c-io* *r19c-io-cache* *r19d-live*\n    rc-all",
     "*r19c-io* *r19c-io-cache* *r19d-live*\n    *r19e-still* *r19e-stored*\n    rc-all"),
)


def wire_steady(text):
    text = replace_functions(text, "steady_commit.lsp")
    for old, new in PLACES + MOVES + STOPS + CODEC + SCOPE:
        text = replace_one(text, old, new)
    return text
