"""Target only the polygonal profile path of the reproducible R19A assembly."""
from build import ROOT, replace_one
from perf_io_patch import wire_perf_io


def wire_profile_perf(text):
    text = wire_perf_io(text)
    marker = '(setq *c3d-jb-loaded-product* "1.86.2-COLLISION-R19A")'
    source = (ROOT / "src" / "profile_perf.lsp").read_text(encoding="utf-8-sig").strip()
    text = replace_one(text, marker, source + "\n\n" + marker)
    text = replace_one(text, "C3D_CI22_BUILDER_12 C3D_CI22_PREFLIGHT_12)",
                       "C3D_CI22_BUILDER_12 C3D_CI22_PREFLIGHT_12 C3D_CI22_PRIME_12 C3D_CI22_SAMPLEAT_12)")
    text = replace_one(text, "(= (length (nth 6 (c3d-get 'PROFILE pc-l))) 360)",
                       "(member (length (nth 6 (c3d-get 'PROFILE pc-l))) '(90 360))")
    text = text.replace("18, 18B, 18C 또는", "19, 19B, 19C, 18, 18B, 18C 또는")
    text = text.replace("18·18B·18C를 직접", "19·19B·19C 또는 18·18B·18C를 직접")
    text = text.replace("18·18B·18C는 비원형", "18·18B·18C와 19·19B·19C는 비원형")
    text = replace_one(text, "비원형 캠은 캠에서 구동합니다. Esc 후 하늘색 캠을 선택하세요.",
                       "팔로워는 자동으로 따라갑니다. CMOVE에서 하늘색 캠을 선택하세요.")
    text = replace_one(text, r'  (princ (strcat "\n[C3DPUSH] PROFILE READY / " (car *r17-profile*) " / "',
                       r'''  (princ (strcat (if (equal "CAM" (c3d-get 'INPUT *r17-pair*))
    "\n[C3DPUSH] PROFILE READY / " "\n[C3DPUSH] PROFILE_DRIVE_CAM_ONLY / ")
    (car *r17-profile*) " / "''')
    text = replace_one(text, "(defun c3d-ik-events (/ jm-start", """(defun c3d-ik-events (/
    *r19b-key* *r19b-points* *r19b-radius* *r19b-last* *r19b-fast* *r19b-full*
    *r19b-hits* *r19b-prime-ms* jm-start""")
    text = replace_one(text, "  (c3d-jm-diag-start)\n  ;; Verify",
                       "  (setq *c3d-if-profile* nil)\n  (c3d-jm-diag-start)\n  ;; Verify")
    text = replace_one(text, "  (c3d-r17-start)\n  (setq jm-doc",
                       "  (c3d-r17-start)\n  (c3d-r19b-start)\n  (setq jm-doc")
    text = replace_one(text, "  (c3d-pv-commit) (setq jm-r (c3d-g6u-end nil))", """  (if *r19b-prime-ms*
    (setq jm-r (c3d-r19b-publish))
    (progn (c3d-pv-commit) (setq jm-r (c3d-g6u-end nil))))""")
    text = replace_one(text, "  ;; Closing input remains mandatory.", """  (if *r19b-prime-ms*
    (setq *c3d-if-profile* (append *c3d-if-profile* (list
      (cons 'PROFILE-PRIME-MS *r19b-prime-ms*) (cons 'PREVIEW-SAMPLEAT *r19b-fast*)
      (cons 'PREVIEW-TRACK *r19b-full*) (cons 'PREVIEW-REUSE *r19b-hits*)))))
  ;; Closing input remains mandatory.""")
    text = replace_one(text, "(C3D_CI22_TRACK_12 pk-loop (float pk-r) (float pk-a))",
                       "(c3d-r19b-track pk-loop pk-r pk-a)")
    text = replace_one(text, "(C3D_CI22_PRISM_12 (c3d-get 'ID pk-cam))",
                       "(c3d-r19b-prism (c3d-get 'ID pk-cam))")
    text = replace_one(text, "(member bi-key '(ALL-BODIES BLOCK-TYPES LEGACY-COM PACK LEDGER-WRITE))",
                       "(member bi-key '(ALL-BODIES BLOCK-TYPES LEGACY-COM PACK LEDGER-WRITE SCAN PRISM TRACK))")
    text = replace_one(text, """(defun c3d-ci-recheck (ci-bound)
  (if (not (equal *ci-source* (c3d-ci-capture ci-bound)))
    (c3d-d6c-fail "COLLISION_SOURCE_CHANGED")))""",
                       """(defun c3d-ci-recheck (ci-bound / rb-ms)
  (setq rb-ms (c3d-bi-clock))
  (if (not (equal *ci-source* (c3d-ci-capture ci-bound)))
    (c3d-d6c-fail "COLLISION_SOURCE_CHANGED"))
  (if rb-ms (c3d-bi-time 'SCAN rb-ms)) nil)""")
    text = replace_one(text, "    *r18-frame* *r19-cache* pk-driver",
                       "    *r18-frame* *r19-cache* *r19b-preview* pk-driver")
    text = replace_one(text, "*r19-cache* (list T))\n  (cond",
                       "*r19b-preview* T *r19-cache* (c3d-r19b-seed))\n  (cond")
    text = replace_one(text, """        (setq *r18-ack* (list (1+ *c3d-pv-sequence*) pk-resolved)))""",
                       """        (progn
          (setq *r18-ack* (list (1+ *c3d-pv-sequence*) pk-resolved))
          (if (c3d-r19b-same (nth 6 *r17-profile*) (nth 3 *r17-profile*))
            (setq *r19b-last* (cons *r18-ack* (cons pk-a pk-s))))))""")
    # COMMIT always uses the full API with a new, initially empty sample set.
    text = replace_one(text, "(defun c3d-ci-commit (ci-source ci-next / ci-poses ci-bound)",
                       """(defun c3d-ci-commit (ci-source ci-next / ci-poses ci-bound *r19-cache* *r19b-preview*)
  (if (c3d-r19-active) (setq *r19-cache* (list T)))""")
    text = replace_one(text, """    (c3d-r17-dimensions (c3d-get 'LEVER cl-pair) (c3d-get 'SLIDER cl-pair)
      (c3d-get 'STOP cl-pair) *ci-source* (c3d-get 'PIVOT cl-pair)
      (c3d-get 'BASE cl-pair) (car cl-q) (cadr cl-q))))""", """    (apply (if (c3d-get 'POLYGON (c3d-get 'LAYOUT cl-pair))
             'c3d-r19-dimensions 'c3d-r17-dimensions)
      (list (c3d-get 'LEVER cl-pair) (c3d-get 'SLIDER cl-pair)
            (c3d-get 'STOP cl-pair) *ci-source* (c3d-get 'PIVOT cl-pair)
            (c3d-get 'BASE cl-pair) (car cl-q) (cadr cl-q)))))""")
    text = replace_one(text, """(c3d-r17-proof *r17-pair*)) (c3d-d6c-fail "CAM_SOURCE_CHANGED"))
      (setq pk-u""", """(c3d-r19b-proof *r17-pair*)) (c3d-d6c-fail "CAM_SOURCE_CHANGED"))
      (setq pk-u""")
    start = text.index("(defun c3d-pv-commit ")
    stop = text.index("\n(defun ", start+1)
    step = text[start:stop]
    step = replace_one(step, "pv-ms pv-source", "pv-ms pv-mark pv-source")
    step = replace_one(step, "      (c3d-ci-commit pv-source pv-next)", """      (if (c3d-bi-clock)
        (setq *r19b-verify-ms* (c3d-g6af-elapsed pv-ms) pv-mark (c3d-bi-clock)))
      (c3d-ci-commit pv-source pv-next)""")
    step = replace_one(step, "      (setq pv-r (c3d-g6-motion-transact",
                       """      (if pv-mark
        (setq *r19b-ci-ms* (c3d-g6af-elapsed pv-mark) pv-mark (c3d-bi-clock)))
      (setq pv-r (c3d-g6-motion-transact""")
    step = replace_one(step, "      (if (c3d-get 'STATE pv-r)",
                       """      (if pv-mark (setq *r19b-write-ms* (c3d-g6af-elapsed pv-mark)))
      (if (c3d-get 'STATE pv-r)""")
    return text[:start] + step + text[stop:]
