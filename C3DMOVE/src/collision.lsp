;;; CMOVE collision policy. Per-document settings never enter the DWG or the
;;; motion ledger. All *ci-...* variables below are local to c3d-g6u-run.
(if (not (boundp '*c3d-ci-setting*)) (setq *c3d-ci-setting* nil))

(defun c3d-ci-setting (/ ci-doc)
  (setq ci-doc (tblobjname "BLOCK" "*Model_Space"))
  (if (and *c3d-ci-setting* (eq ci-doc (car *c3d-ci-setting*)))
    (cdr *c3d-ci-setting*) '("Off" 0.0)))

(defun c3d-ci-info (/ ci-current)
  (setq ci-current (c3d-ci-setting))
  (princ (strcat "\n[CMOVE] 3D 솔리드 간섭 검사 " (car ci-current)))
  (cond
    ((equal (car ci-current) "On")
      (princ (strcat " / 최소 간격 " (vl-princ-to-string (cadr ci-current))
        " / 프레임 사이의 이동 경계가 겹치거나 간격이 불확실해도 이동을 보류합니다.")))
    ((equal (car ci-current) "Frame")
      (princ " / 표시할 자세의 체적 간섭만 검사합니다. 프레임 사이의 얇은 장애물은 통과할 수 있습니다."))
    (T (princ " / 충돌 검사 없이 메이트만 유지합니다.")))
  (princ))

(defun c:C3DCOLLISION (/ ci-choice ci-clearance)
  (if (c3d-jm-entry "C3DCOLLISION")
    (progn
      (c3d-ci-info)
      (princ "\nOn = 이동 경계와 간격 검사 / Frame = 각 자세의 체적 간섭 검사 / Off = 끄기")
      (initget "ON Frame OFF")
      (setq ci-choice (getkword "\nCMOVE 간섭 검사 [ON/Frame/OFF] <현재 설정 유지> "))
      (if ci-choice
        (progn
          (setq ci-choice (cond ((equal ci-choice "ON") "On")
                                ((equal ci-choice "OFF") "Off") (T ci-choice)))
          (if (equal ci-choice "On")
            (progn (initget 4)
              (setq ci-clearance (getreal "\n최소 간격 (도면 단위, 0 이상) <0> "))))
          (setq *c3d-ci-setting* (list (tblobjname "BLOCK" "*Model_Space") ci-choice
            (if ci-clearance ci-clearance 0.0)))
          (c3d-ci-info)))))
  (princ))

;;; D6C inventories identify root inserts by handle. A single insert may have
;;; many leaf solids; bind every one, including nested block instances.
(defun c3d-ci-bind (ci-capture ci-bound / ci-map ci-entry ci-owner ci-body ci-link ci-seen ci-out)
  (foreach ci-entry ci-bound
    (setq ci-owner (c3d-get 'HANDLE ci-entry))
    (if (or (null ci-owner) (assoc ci-owner ci-map) (null (c3d-get 'ID ci-entry))
            (not (c3d-g6-screw-pose-p (c3d-get 'POSE ci-entry))))
      (c3d-d6c-fail "COLLISION_OWNER_INVALID"))
    (setq ci-map (cons (cons ci-owner ci-entry) ci-map)))
  (foreach ci-body (c3d-get 'BODIES ci-capture)
    (setq ci-owner (c3d-get 'OWNER ci-body) ci-link (cdr (assoc ci-owner ci-map)))
    (if (not (and ci-owner (c3d-get 'PATH ci-body) (c3d-d6-box-p (c3d-get 'BOX ci-body))
                  (eq (c3d-get 'MOVING ci-body) (if ci-link T))))
      (c3d-d6c-fail "COLLISION_BODY_MISMATCH"))
    (if ci-link
      (progn
        (if (not (member ci-owner ci-seen)) (setq ci-seen (cons ci-owner ci-seen)))
        (setq ci-body (cons (cons 'PART (c3d-get 'ID ci-link))
          (cons (cons 'BASE (c3d-get 'POSE ci-link)) ci-body)))))
    (c3d-ci-geometry-base ci-body)
    (setq ci-out (cons ci-body ci-out)))
  (if (or (null ci-map) (/= (length ci-map) (length ci-seen)))
    (c3d-d6c-fail "COLLISION_MISSING_SOLID"))
  (reverse ci-out))

;;; Each row is (placed-solid changed swept-box). Different owners, including
;;; two moving links, are always compared when either owner changes pose.
(defun c3d-ci-rows (ci-bodies ci-from ci-to ci-sweep-p /
    ci-body ci-part ci-a ci-b ci-placed ci-changed ci-row ci-moving ci-static)
  (foreach ci-body ci-bodies
    (setq ci-part (c3d-get 'PART ci-body)
          ci-a (if ci-part (cdr (assoc ci-part ci-from)))
          ci-b (if ci-part (cdr (assoc ci-part ci-to))))
    (if (and ci-part (not (and ci-a ci-b))) (c3d-d6c-fail "COLLISION_MISSING_POSE"))
    (setq ci-changed (not (equal ci-a ci-b))
          ci-placed (if ci-part (c3d-ci-placed ci-body ci-b) ci-body)
          ci-row (list ci-placed ci-changed
            (if (and ci-sweep-p ci-changed) (c3d-ci-sweep ci-body ci-a ci-b)
              (c3d-get 'BOX ci-placed))))
    (if ci-changed (setq ci-moving (cons ci-row ci-moving))
      (setq ci-static (cons ci-row ci-static))))
  ;; Stop the outer pair scan at the first stationary row.
  (append (reverse ci-moving) (reverse ci-static)))

(defun c3d-ci-evaluate (ci-mode ci-margin ci-bodies ci-from ci-to ci-phase)
  (if (not (and ci-bodies (member ci-mode '("On" "Frame"))
                (c3d-d6-number-p ci-margin) (>= ci-margin 0.0)
                (member ci-phase '("PREVIEW" "COMMIT"))))
    (c3d-d6c-fail "COLLISION_POLICY_INVALID"))
  ;; Recheck the confirmed endpoint, not a fictitious straight path from the
  ;; initial pose. Every previously shown segment passed its own preview gate.
  (c3d-ci-assess ci-mode ci-margin
    (c3d-ci-rows ci-bodies ci-from ci-to (and (equal ci-mode "On") (equal ci-phase "PREVIEW"))) ci-phase))

(defun c3d-ci-assess (ci-mode ci-margin ci-rows ci-phase /
    ci-strict ci-local ci-left ci-right ci-a ci-b ci-gap ci-near ci-pairs ci-count ci-narrow ci-hit ci-status ci-pair)
  (setq ci-strict (equal ci-mode "On") ci-count 0 ci-narrow 0 ci-local (equal ci-phase "LOCAL"))
  (while (and ci-rows (cadar ci-rows))
    (setq ci-left (car ci-rows) ci-rows (cdr ci-rows) ci-a (car ci-left))
    (foreach ci-right ci-rows
      (setq ci-b (car ci-right))
      ;; Only an explicit, selection-only static check compares internal leaves.
      ;; The moving and full-scene checks keep rigid groups intact.
      (if (or ci-local (not (equal (c3d-get 'OWNER ci-a) (c3d-get 'OWNER ci-b))))
        (progn
          (setq ci-count (1+ ci-count))
          (if (> ci-count (if ci-local 32640 4096)) (c3d-d6c-fail "COLLISION_PAIR_BUDGET"))
          (setq ci-gap (c3d-d6-gap (c3d-get 'BOX ci-a) (c3d-get 'BOX ci-b)))
          (if (not (c3d-d6-number-p ci-gap)) (c3d-d6c-fail "COLLISION_INVALID_GAP"))
          (if (= ci-gap 0.0)
            (progn
              (setq ci-narrow (1+ ci-narrow))
              (if (> ci-narrow 4096) (c3d-d6c-fail "COLLISION_SOLID_PAIR_BUDGET"))
              (setq ci-pairs (cons (list ci-a ci-b) ci-pairs))))
          (if (and ci-strict (not ci-near)
                   (or (<= ci-gap ci-margin)
                       (<= (c3d-d6-gap (caddr ci-left) (caddr ci-right)) ci-margin)))
            (setq ci-near (list (c3d-get 'PATH ci-a) (c3d-get 'PATH ci-b))))))))
  ;; Only an actual solid intersection is INTERFERENCE.
  ;; A negative endpoint result never clears an ambiguous swept bound in On.
  (setq ci-hit (if ci-pairs (c3d-ci-probe (reverse ci-pairs)) '("NO")))
  (cond
    ((member (car ci-hit) '("YES" "YES_VOLUME")) (setq ci-status "INTERFERENCE" ci-pair (cdr ci-hit)))
    ((not (equal ci-hit '("NO"))) (setq ci-status "SOLID_UNRESOLVED" ci-pair (cdr ci-hit)))
    (ci-near (setq ci-status "BOUND_HOLD" ci-pair ci-near))
    (T (setq ci-status "PASS")))
  (list (cons 'STATUS ci-status) (cons 'PHASE ci-phase) (cons 'MODE ci-mode)
        (cons 'CLEARANCE ci-margin) (cons 'PAIR ci-pair) (cons 'PAIRS ci-count)
        (cons 'VOLUME-BOUND (equal (car ci-hit) "YES_VOLUME"))
        (cons 'NARROW-CANDIDATES ci-narrow)))

(defun c3d-ci-reason (ci-report / ci-status)
  (setq ci-status (c3d-get 'STATUS ci-report))
  (strcat ci-status " / "
    (cond ((c3d-get 'VOLUME-BOUND ci-report) "VOLUME_BOUND / 체적 하한으로 간섭 확인")
          ((equal ci-status "INTERFERENCE") "솔리드 체적 간섭")
          ((equal ci-status "BOUND_HOLD") "이동 경계 또는 최소 간격 미확인")
          (T "솔리드 검사 미확인"))
    " / " (vl-princ-to-string (c3d-get 'PAIR ci-report))))

(defun c3d-ci-begin (/ ci-setting ci-bound)
  (setq ci-setting (c3d-ci-setting) *ci-mode* (car ci-setting) *ci-margin* (cadr ci-setting))
  (c3d-ci-info)
  (if (not (equal *ci-mode* "Off"))
    (progn
      (setq ci-bound (c3d-get 'BODIES *c3d-g6b-context*)
            *ci-source* (c3d-ci-capture ci-bound)
            *ci-bodies* (c3d-ci-bind *ci-source* ci-bound))
      (princ (strcat "\n모형 공간 솔리드 " (itoa (length *ci-bodies*))
        "개 / 검사에서 제외한 참고 객체 " (itoa (if (assoc 'REFERENCE-COUNT *ci-source*)
          (c3d-get 'REFERENCE-COUNT *ci-source*) (length (c3d-get 'CANDIDATES *ci-source*)))) "개"))
      (c3d-g6u-verify))))

(defun c3d-ci-show (ci-next / ci-poses ci-seq ci-reply)
  (setq ci-poses (c3d-get 'POSES ci-next) ci-seq (1+ *c3d-pv-sequence*))
  (if (not (equal *ci-mode* "Off"))
    (setq *ci-check* (c3d-ci-evaluate *ci-mode* *ci-margin* *ci-bodies*
      (c3d-get 'POSES *c3d-pv-last*) ci-poses "PREVIEW")))
  (cond
    ((and *ci-check* (not (equal (c3d-get 'STATUS *ci-check*) "PASS")))
      (setq *ci-hold* *ci-check*)
      (list "COLLISION_HOLD" (c3d-ci-reason *ci-check*)))
    ;; A slow solid query may outlive the input event that requested it.
    ((and *ci-check* (not (c3d-jm-permit))) '("STOP"))
    (T
      (setq ci-reply (c3d-jm-native 'C3D_PV_SHOW_9
        (list *c3d-jm-token* ci-seq *c3d-jm-mask* (c3d-pv-rows ci-poses))))
      (if (and *ci-check* (equal ci-reply (list "PREVIEW_SHOWN" *c3d-jm-token* ci-seq)))
        (setq *ci-accepted* (list ci-seq ci-poses)))
      ci-reply)))

(defun c3d-ci-recheck (ci-bound)
  (if (not (equal *ci-source* (c3d-ci-capture ci-bound)))
    (c3d-d6c-fail "COLLISION_SOURCE_CHANGED")))

(defun c3d-ci-commit (ci-source ci-next / ci-poses ci-bound)
  (if (not (equal *ci-mode* "Off"))
    (progn
      (setq ci-poses (c3d-get 'POSES ci-next) ci-bound (c3d-get 'BODIES *c3d-g6b-context*))
      (if (not (equal *ci-accepted* (list *c3d-pv-sequence* ci-poses)))
        (c3d-d6c-fail "COLLISION_PREVIEW_MISMATCH"))
      ;; Includes static unregistered obstacles outside the binding guard.
      (c3d-ci-recheck ci-bound)
      (setq *ci-check* (c3d-ci-evaluate *ci-mode* *ci-margin* *ci-bodies*
        (c3d-get 'POSES ci-source) ci-poses "COMMIT"))
      (if (not (equal (c3d-get 'STATUS *ci-check*) "PASS"))
        (progn (setq *ci-hold* *ci-check*) (c3d-d6c-fail (c3d-ci-reason *ci-check*))))
      (c3d-ci-recheck ci-bound)
      (c3d-g6u-verify))))
