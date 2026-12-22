"""R19C: one PROFILE publication, scoped fast I/O and preview timing means.

Input is the assembled R19B core with LF line endings. Every replacement must
match exactly once, so a changed base fails the build instead of shipping a
partially patched commit path.
"""
from build import ROOT, replace_one
from fast_io_patch import wire_fast_io

PUBLISH_MARKER = '(setq *c3d-jb-loaded-product* "1.86.2-COLLISION-R19B")'


def _frame_capture(text):
    old = """    (= (c3d-get 'SERIAL gn-next) (1+ (c3d-get 'SERIAL gn-last)))
    (member gn-op '("STEP" "FINISH" "CANCEL"))
    (eq (c3d-get 'OPEN gn-next) (equal gn-op "STEP"))
    (or (equal gn-op "STEP")
      (and (equal (c3d-get 'COORDINATES gn-next) (c3d-get 'COORDINATES (if (equal gn-op "CANCEL") (c3d-get 'START gn-frame) gn-last)))
        (c3d-g6-motion-poses-equal-p (c3d-get 'POSES gn-next) (c3d-get 'POSES (if (equal gn-op "CANCEL") (c3d-get 'START gn-frame) gn-last)))))))
    (c3d-g6n-fail "NATIVE_FRAME_CHANGED"))
  (if (and (c3d-get 'FRAME *c3d-g6b-context*)"""
    new = """    (if (equal gn-op "PROFILE_COMMIT")
      (c3d-r19c-frame-p gn-frame)
      (and (= (c3d-get 'SERIAL gn-next) (1+ (c3d-get 'SERIAL gn-last)))
        (member gn-op '("STEP" "FINISH" "CANCEL"))
        (eq (c3d-get 'OPEN gn-next) (equal gn-op "STEP"))
        (or (equal gn-op "STEP")
          (and (equal (c3d-get 'COORDINATES gn-next) (c3d-get 'COORDINATES (if (equal gn-op "CANCEL") (c3d-get 'START gn-frame) gn-last)))
            (c3d-g6-motion-poses-equal-p (c3d-get 'POSES gn-next) (c3d-get 'POSES (if (equal gn-op "CANCEL") (c3d-get 'START gn-frame) gn-last)))))))))
    (c3d-g6n-fail "NATIVE_FRAME_CHANGED"))
  (if (and (c3d-get 'FRAME *c3d-g6b-context*)"""
    return replace_one(text, old, new)


def _publication(text):
    # The STEP input permit also gates the dedicated frame's entity writes.
    text = replace_one(text, '(setq *c3d-li-write* (equal (c3d-get \'OPERATION gm-frame) "STEP")',
                       """(setq *c3d-li-write* (or (equal (c3d-get 'OPERATION gm-frame) "STEP")
                               (equal (c3d-get 'OPERATION gm-frame) "PROFILE_COMMIT"))""")
    text = replace_one(text, """(member (c3d-get 'OPERATION gn-frame) '("STEP" "FINISH")))""",
                       """(member (c3d-get 'OPERATION gn-frame) '("STEP" "FINISH" "PROFILE_COMMIT")))""")
    # SYNC ends with a fresh guard; hand that packet to the open-group check.
    text = replace_one(text, """  (setq *c3d-sync* gb-sync *c3d-g6b-context* (c3d-put 'ENV gb-env *c3d-g6b-context*))
  (c3d-g6b-guard) T)""", """  (setq *c3d-sync* gb-sync *c3d-g6b-context* (c3d-put 'ENV gb-env *c3d-g6b-context*))
  (c3d-g6b-guard))""")
    return replace_one(text, """  (c3d-g6b-sync-publish)
  (if (not (c3d-get 'OPEN gn-next)) (c3d-g6b-close-undo))
  ;; Keep FRAME until""", """  (setq gn-capture (c3d-g6b-sync-publish))
  ;; A single PROFILE publication proves the result while its group is open.
  (if (equal (c3d-get 'OPERATION gn-frame) "PROFILE_COMMIT")
    (progn (c3d-r19c-open-check gn-frame gn-capture) (setq *r19c-closing* T)))
  (if (not (c3d-get 'OPEN gn-next)) (c3d-g6b-close-undo))
  ;; Keep FRAME until""")


def _recovery(text):
    text = replace_one(text, """  ;; Cannot reopen an ended group to claim the old transaction was restored.
  (if (and (c3d-get 'OPEN gn-last) (not (c3d-get 'OPEN *c3d-g6b-context*))) (c3d-g6n-fail "NATIVE_ROLLBACK_GROUP_LOST"))
  (c3d-g6b-apply-poses (c3d-get 'POSES gn-last))
  (setq gn-record (c3d-g6b-ledger-target gn-last))
  (if (not (c3d-g6b-store-write (c3d-get 'RAW *c3d-g6b-context*) (c3d-g6b-pack gn-record))) (c3d-g6n-fail "NATIVE_ROLLBACK_LEDGER_FAILED"))
  (c3d-g6b-sync-publish)
  (if (and (not (c3d-get 'OPEN gn-last)) (c3d-get 'OPEN *c3d-g6b-context*)) (c3d-g6b-close-undo))
""", """  ;; Cannot reopen an ended group to claim the old transaction was restored.
  (if (and (c3d-get 'OPEN gn-last) (not (c3d-get 'OPEN *c3d-g6b-context*))) (c3d-g6n-fail "NATIVE_ROLLBACK_GROUP_LOST"))
  (if (c3d-r19c-rollback-admit gn-frame)
    (progn
      (c3d-g6b-apply-poses (c3d-get 'POSES gn-last))
      (setq gn-record (c3d-g6b-ledger-target gn-last))
      (if (not (c3d-g6b-store-write (c3d-get 'RAW *c3d-g6b-context*) (c3d-g6b-pack gn-record))) (c3d-g6n-fail "NATIVE_ROLLBACK_LEDGER_FAILED"))
      (c3d-g6b-sync-publish)
      (if (and (not (c3d-get 'OPEN gn-last)) (c3d-get 'OPEN *c3d-g6b-context*))
        (progn
          (if (equal (c3d-get 'OPERATION gn-frame) "PROFILE_COMMIT") (setq *r19c-closing* T))
          (c3d-g6b-close-undo)))))
""")
    text = replace_one(text, """    (if (and (c3d-au1-same-p (c3d-g6b-environment) (c3d-get 'ENV *c3d-g6b-context*))
      (c3d-g6n-flat-equal-p (setq gn-raw (c3d-g6b-raw)) (c3d-get 'RAW *c3d-g6b-context*)))""",
                       """    (if (and (c3d-r19c-block-write-p)
      (c3d-au1-same-p (c3d-g6b-environment) (c3d-get 'ENV *c3d-g6b-context*))
      (c3d-g6n-flat-equal-p (setq gn-raw (c3d-g6b-raw)) (c3d-get 'RAW *c3d-g6b-context*)))""")
    # The recovery at the next CMOVE or CMATE also accepts a PROFILE capsule.
    text = replace_one(text, """      (equal (c3d-get 'OPERATION rr-frame) "STEP")
      (c3d-g6-motion-check rr-start) (c3d-g6-motion-check rr-last) (c3d-g6-motion-check rr-next)
      (null (c3d-get 'OPEN rr-start)) (eq T (c3d-get 'OPEN rr-next))""",
                       """      (member (c3d-get 'OPERATION rr-frame) '("STEP" "PROFILE_COMMIT"))
      (c3d-g6-motion-check rr-start) (c3d-g6-motion-check rr-last) (c3d-g6-motion-check rr-next)
      (null (c3d-get 'OPEN rr-start)) (c3d-r19c-brr-shape-p rr-frame)""")
    return replace_one(text, """      (= (c3d-get 'SERIAL rr-next) (1+ (c3d-get 'SERIAL rr-last)))
""", "")


def _events(text):
    text = replace_one(text, "*r19b-hits* *r19b-prime-ms* jm-start",
                       "*r19b-hits* *r19b-prime-ms* *r19c-tally* *r19c-show-ms* rc-drive-ms jm-start")
    text = replace_one(text, "  (setq *c3d-if-profile* nil)\n  (c3d-jm-diag-start)",
                       "  (setq *c3d-if-profile* nil rc-drive-ms (getvar \"MILLISECS\"))\n  (c3d-jm-diag-start)")
    text = replace_one(text, "  (c3d-pv-start)\n  (setq jm-r (c3d-jm-event-call jm-start)",
                       """  (c3d-pv-start)
  (if *r19b-prime-ms*
    (setq *r19c-tally* '(0 0.0 0.0 0.0 0.0) *r19c-show-ms* 0.0
          rc-drive-ms (c3d-g6af-elapsed rc-drive-ms)))
  (setq jm-r (c3d-jm-event-call jm-start)""")
    text = replace_one(text, """      (cons 'PREVIEW-TRACK *r19b-full*) (cons 'PREVIEW-REUSE *r19b-hits*)))))""",
                       """      (cons 'PREVIEW-TRACK *r19b-full*) (cons 'PREVIEW-REUSE *r19b-hits*)
      (cons 'DRIVE-START-MS rc-drive-ms)) (c3d-r19c-means) (c3d-r19c-model))))""")
    text = replace_one(text, "(setq jm-r (c3d-r19b-publish))", "(setq jm-r (c3d-r19c-commit))")
    text = replace_one(text, """    (cons 'MATE-CHECK-RUNS *c3d-if-check-runs*) (cons 'MATE-CHECK-HITS *c3d-if-check-hits*))))
  (list (cons 'RESULT pv-r) (cons 'PLAN pv-plan)))""",
                       """    (cons 'MATE-CHECK-RUNS *c3d-if-check-runs*) (cons 'MATE-CHECK-HITS *c3d-if-check-hits*))))
  (c3d-r19c-tally *c3d-if-profile*)
  (list (cons 'RESULT pv-r) (cons 'PLAN pv-plan)))""")
    return replace_one(text, """      (setq rp-reply (c3d-jm-native 'C3D_PV_SHOW_25
        (c3d-r18-show-args (list *c3d-jm-token* rp-seq *c3d-jm-mask* (c3d-pv-rows rp-poses)))))""",
                       """      (setq rp-reply (c3d-r19c-show
        (c3d-r18-show-args (list *c3d-jm-token* rp-seq *c3d-jm-mask* (c3d-pv-rows rp-poses)))))""")


def wire_profile_fast(text):
    text = wire_fast_io(text)
    source = (ROOT / "src" / "profile_fast.lsp").read_text(encoding="utf-8-sig").strip()
    text = replace_one(text, PUBLISH_MARKER, source + "\n\n" + PUBLISH_MARKER)
    for patch in (_frame_capture, _publication, _recovery, _events):
        text = patch(text)
    return text
