;;; R19C: one journaled publication for a confirmed, direct-drive PROFILE pose.
;;; START = LAST is the closed source of this CMOVE. NEXT is the closed approved
;;; result with SERIAL + 2, the same end state the two-step path produced.
;;; CHECK, BEGIN, APPLY, VERIFY, PUBLISH, rollback and every fresh read remain.

;;; The only additional frame shape accepted by the native capture guard. It is
;;; admitted solely inside the commit that bound *r19c-single*.
(defun c3d-r19c-frame-p (rc-frame / rc-last rc-next)
  (setq rc-last (c3d-get 'LAST rc-frame) rc-next (c3d-get 'NEXT rc-frame))
  (and (boundp '*r19c-single*) *r19c-single*
       (c3d-r19-active)
       (c3d-g6-motion-snapshot-equal-p (c3d-get 'START rc-frame) rc-last)
       (not (c3d-get 'OPEN rc-last)) (not (c3d-get 'OPEN rc-next))
       (< (c3d-get 'SERIAL rc-last) 2147483645)
       (= (c3d-get 'SERIAL rc-next) (+ 2 (c3d-get 'SERIAL rc-last)))))

;;; PROFILE publication only: compare the drawing poses, ledger coordinates,
;;; mates and serial with NEXT while the owned Undo group is still open. The
;;; packet is the fresh guard that ends SYNC, so no additional CAD read is made.
(defun c3d-r19c-open-check (rc-frame rc-packet / rc-now rc-next)
  (setq rc-next (c3d-get 'NEXT rc-frame)
        rc-now (c3d-fio-read-capture rc-packet (c3d-get 'OPEN *c3d-g6b-context*)))
  (if (not (and (c3d-get 'OPEN rc-now)
                (= (c3d-get 'SERIAL rc-now) (c3d-get 'SERIAL rc-next))
                (equal (c3d-get 'COORDINATES rc-now) (c3d-get 'COORDINATES rc-next))
                (c3d-g6-motion-poses-equal-p (c3d-get 'POSES rc-now) (c3d-get 'POSES rc-next))
                (c3d-g6-motion-check rc-now)))
    (c3d-g6n-fail "PROFILE_OPEN_READBACK_MISMATCH"))
  T)

;;; A PROFILE frame has a closed LAST, so the generic group-lost test cannot
;;; apply. T restores inside the still-open owned group. Nil means the group
;;; never opened and the untouched source was re-read: no drawing write at all.
(defun c3d-r19c-rollback-admit (rc-frame)
  (cond
    ((not (equal (c3d-get 'OPERATION rc-frame) "PROFILE_COMMIT")) T)
    ((and (boundp '*r19c-closing*) *r19c-closing*)
      (c3d-g6n-fail "PROFILE_ROLLBACK_AFTER_CLOSE"))
    ((c3d-get 'OPEN *c3d-g6b-context*) T)
    ((c3d-g6-motion-snapshot-equal-p (c3d-g6b-read-core) (c3d-get 'LAST rc-frame)) nil)
    (T (c3d-g6n-fail "NATIVE_ROLLBACK_GROUP_LOST"))))

;;; After a PROFILE close attempt, or without the open group, BLOCKED is kept
;;; in memory only. No ledger write is made outside the owned Undo group.
(defun c3d-r19c-block-write-p ()
  (or (not (and (boundp '*r19c-single*) *r19c-single*))
      (and (not (and (boundp '*r19c-closing*) *r19c-closing*))
           (c3d-get 'OPEN *c3d-g6b-context*)
           (/= 0 (logand (getvar "UNDOCTL") 8)))))

;;; Explicit recovery accepts exactly the two owned frame shapes: a STEP from
;;; LAST (NEXT open, serial + 1) or the single PROFILE frame (START = LAST
;;; closed, NEXT closed, serial + 2).
(defun c3d-r19c-brr-shape-p (rc-frame / rc-last rc-next)
  (setq rc-last (c3d-get 'LAST rc-frame) rc-next (c3d-get 'NEXT rc-frame))
  (if (equal (c3d-get 'OPERATION rc-frame) "PROFILE_COMMIT")
    (and (c3d-g6-motion-snapshot-equal-p (c3d-get 'START rc-frame) rc-last)
         (null (c3d-get 'OPEN rc-next))
         (= (c3d-get 'SERIAL rc-next) (+ 2 (c3d-get 'SERIAL rc-last))))
    (and (eq T (c3d-get 'OPEN rc-next))
         (= (c3d-get 'SERIAL rc-next) (1+ (c3d-get 'SERIAL rc-last))))))

(defun c3d-r19c-stats (rc-path rc-all)
  (setq *c3d-if-profile* (append *c3d-if-profile* (list
    (cons 'COMMIT-PATH rc-path)
    (cons 'COMMIT-TOTAL-MS (c3d-g6af-elapsed rc-all))
    '(COMMIT-FINISH-MS . 0.0)
    (cons 'COMMIT-VERIFY-MS *r19b-verify-ms*)
    (cons 'COMMIT-COLLISION-MS *r19b-ci-ms*)
    (cons 'COMMIT-PROFILE-MS *r19b-proof-ms*)
    (cons 'COMMIT-TRANSACT-MS *r19b-write-ms*)
    (cons 'COMMIT-IO *c3d-bi-profile*)))))

;;; Every check of the two-step path runs on the same independent data: source
;;; re-read, static obstacles, the full cam contour, and the mode guards. No
;;; preview value is reused as authorization.
(defun c3d-r19c-publish (rc-source rc-all / rc-next rc-mark rc-r rc-status)
  (if (>= (c3d-get 'SERIAL rc-source) 2147483645) (c3d-d6c-fail "SERIAL_EXHAUSTED"))
  (setq rc-next (c3d-put 'OPEN nil
                  (c3d-put 'SERIAL (+ 2 (c3d-get 'SERIAL rc-source)) *c3d-pv-last*)))
  (if (not (c3d-g6-motion-check rc-next)) (c3d-d6c-fail "PREVIEW_COMMIT_CONSTRAINT"))
  (setq *r19b-verify-ms* (c3d-g6af-elapsed rc-all) rc-mark (getvar "MILLISECS"))
  (c3d-ci-commit rc-source rc-next)
  (c3d-r12-guard)
  (c3d-r14-guard)
  (c3d-r15-guard)
  (c3d-r16-guard)
  (c3d-r17-guard)
  (setq *r19b-ci-ms* (c3d-g6af-elapsed rc-mark) rc-mark (getvar "MILLISECS"))
  (setq *r19c-single* T
        rc-r (c3d-g6-motion-transact *sm-g6-state* rc-next "PROFILE_COMMIT" 'c3d-g6b-io)
        rc-status (c3d-get 'STATUS rc-r))
  (setq *r19b-write-ms* (c3d-g6af-elapsed rc-mark))
  (setq *c3d-br-last-end* (list (cons 'DOC (tblobjname "BLOCK" "*Model_Space"))
    '(CANCEL) (cons 'FIRST (c3d-br-end-record rc-r)) '(RETRIED) '(RETRY-CHECK)
    (cons 'FINAL (c3d-br-end-record rc-r))))
  (if (c3d-get 'STATE rc-r) (setq *sm-g6-state* (c3d-get 'STATE rc-r)))
  (cond
    ((equal rc-status "COMMITTED")
      (setq *sm-g6-written* T *sm-g6-ended* T))
    ((member rc-status '("HOLD" "INPUT_CANCELLED"))
      (c3d-d6c-fail (c3d-get 'REASON rc-r)))
    ((equal rc-status "ROLLED_BACK")
      ;; The owned group restored and re-read the closed source: no second CANCEL.
      (setq *sm-g6-written* T *sm-g6-ended* T)
      (c3d-d6c-fail (c3d-get 'REASON rc-r)))
    (T
      (setq *sm-g6-blocked* T)
      (c3d-d6c-fail (c3d-get 'REASON rc-r))))
  (c3d-r19c-stats "PROFILE_SINGLE_PUBLISH" rc-all)
  '(T))

;;; Replaces STEP + FINISH for a confirmed PROFILE cam. An unmoved click keeps
;;; the no-write ending: re-read the source and close without an Undo group.
(defun c3d-r19c-commit (/ *r19b-io* *c3d-bi-timing* *c3d-bi-profile*
    *r19b-verify-ms* *r19b-ci-ms* *r19b-write-ms* *r19b-proof-ms*
    *r19b-preview* *r19b-key* *r19b-last*
    *r19c-single* *r19c-closing* *r19c-io* *r19c-io-cache*
    rc-all rc-source rc-result)
  (if (not (and *c3d-pv-active* (null *c3d-jm-token*) (not (c3d-jm-pending-p))
      (equal (car *c3d-pv-confirmed*) "PREVIEW_CONFIRMED")
      (= (nth 2 *c3d-pv-confirmed*) *c3d-pv-sequence*)))
    (c3d-d6c-fail "PREVIEW_COMMIT_RECEIPT_REQUIRED"))
  ;; Fast typed comparisons live only inside this commit.
  (setq *r19b-io* T *r19c-io* T *c3d-bi-timing* T *c3d-bi-profile* '((TIMING . "INCLUSIVE"))
        *r19b-verify-ms* 0.0 *r19b-ci-ms* 0.0 *r19b-write-ms* 0.0 *r19b-proof-ms* 0.0
        rc-all (getvar "MILLISECS"))
  ;; The click closed input and graphics. Re-read the real source.
  (c3d-g6u-verify)
  (setq rc-source (c3d-get 'LAST *sm-g6-state*))
  (if (and (c3d-g6-motion-poses-equal-p (c3d-get 'POSES rc-source) (c3d-get 'POSES *c3d-pv-last*))
           (equal (c3d-get 'COORDINATES rc-source) (c3d-get 'COORDINATES *c3d-pv-last*)))
    (progn
      (setq *r19b-verify-ms* (c3d-g6af-elapsed rc-all) rc-result (c3d-g6u-end nil))
      (c3d-r19c-stats "PROFILE_NO_CHANGE" rc-all)
      rc-result)
    (c3d-r19c-publish rc-source rc-all)))

;;; Preview timing means for the next profile of CMOVE. These only add the
;;; values each attempt already measured, plus the native show call.
(defun c3d-r19c-tally (rc-profile)
  (if (and (boundp '*r19c-tally*) *r19c-tally*)
    (setq *r19c-tally*
      (cons (1+ (car *r19c-tally*))
        (mapcar '(lambda (rc-sum rc-key / rc-v)
                   (+ rc-sum (if (setq rc-v (c3d-get rc-key rc-profile)) rc-v 0.0)))
          (cdr *r19c-tally*) '(PLAN-MS INPUT-CHECK-MS FINAL-CHECK-MS DISPLAY-MS))))))

(defun c3d-r19c-means (/ rc-n)
  (if (and (boundp '*r19c-tally*) *r19c-tally* (> (setq rc-n (car *r19c-tally*)) 0))
    (append
      (mapcar '(lambda (rc-key rc-sum) (cons rc-key (/ rc-sum rc-n)))
        '(MEAN-PLAN-MS MEAN-INPUT-CHECK-MS MEAN-FINAL-CHECK-MS MEAN-DISPLAY-MS)
        (cdr *r19c-tally*))
      (list (cons 'MEAN-SHOW-MS (/ *r19c-show-ms* rc-n))))))

(defun c3d-r19c-show (rc-args / rc-ms rc-reply)
  (if (and (boundp '*r19c-tally*) *r19c-tally*) (setq rc-ms (getvar "MILLISECS")))
  (setq rc-reply (c3d-jm-native 'C3D_PV_SHOW_25 rc-args))
  (if rc-ms (setq *r19c-show-ms* (+ *r19c-show-ms* (c3d-g6af-elapsed rc-ms))))
  rc-reply)

;;; Drawing identity for comparing runs of different sample models.
(defun c3d-r19c-model ()
  (list (cons 'DRAWING (getvar "DWGNAME"))
    (cons 'KIND (car *r17-profile*))
    (cons 'FACETS (length (nth 6 *r17-profile*)))))
