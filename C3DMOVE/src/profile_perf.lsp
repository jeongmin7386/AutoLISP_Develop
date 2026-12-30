;;; R19B numeric profile accelerator. No database entities, transforms,
;;; ownership decisions or collision verdicts are cached by the sampler.
(defun c3d-r19b-start (/ rb-key rb-ms)
  (if (c3d-r19-active)
    (progn
      (if (not (equal "CAM" (c3d-get 'INPUT *r17-pair*)))
        (progn
          (setq *r8-detail* (c3d-put 'STATUS "HOLD" *r8-detail*))
          (c3d-d6c-fail "PROFILE_DRIVE_CAM_ONLY / CMOVE에서 하늘색 캠을 선택하세요.")))
      (setq rb-ms (getvar "MILLISECS")
            *r19b-points* (nth 6 *r17-profile*) *r19b-radius* (nth 3 *r17-profile*)
            rb-key (c3d-r19-reply (C3D_CI22_PRIME_12 *r19b-points* (float *r19b-radius*) 0.0)))
      (if (not (and (eq (type rb-key) 'STR) (= (strlen rb-key) 38)
                    (equal (substr rb-key 1 6) "TRACK:")))
        (c3d-d6c-fail "PROFILE_PRIME_INVALID"))
      (setq *r19b-key* rb-key *r19b-last* nil *r19b-fast* 0 *r19b-full* 0 *r19b-hits* 0
            *r19b-prime-ms* (c3d-g6af-elapsed rb-ms)))))

(defun c3d-r19b-same (rb-pts rb-r)
  (and (boundp '*r19b-key*) *r19b-key* (eq rb-pts *r19b-points*) (= rb-r *r19b-radius*)))

;;; A stale key can occur after nested drawing activity. Recompute that very
;;; request via the original full path, and stay there for the rest of CMOVE.
;;; Other malformed or failed native results go to the normal strict validator.
(defun c3d-r19b-track (rb-pts rb-r rb-a / rb-answer rb-used rb-ms)
  (if (and (boundp '*r19b-preview*) *r19b-preview* (c3d-r19b-same rb-pts rb-r))
    (progn
      (setq rb-answer (C3D_CI22_SAMPLEAT_12 *r19b-key* (float rb-a)))
      (if (or (equal rb-answer "CI22_ERROR TRACK_STALE")
              (equal rb-answer '("CI22_ERROR TRACK_STALE")))
        (setq *r19b-key* nil *r19b-last* nil)
        (setq rb-used T *r19b-fast* (1+ *r19b-fast*)))))
  (if rb-used rb-answer
    (progn
      (if (and (boundp '*r19b-preview*) *r19b-preview*
               (boundp '*r19b-full*) *r19b-full*)
        (setq *r19b-full* (1+ *r19b-full*)))
      (setq rb-ms (c3d-bi-clock)
            rb-answer (C3D_CI22_TRACK_12 rb-pts (float rb-r) (float rb-a)))
      (if rb-ms (c3d-bi-time 'TRACK rb-ms))
      rb-answer)))

(defun c3d-r19b-prism (rb-id / rb-ms rb-prism)
  (setq rb-ms (c3d-bi-clock) rb-prism (C3D_CI22_PRISM_12 rb-id))
  (if rb-ms (c3d-bi-time 'PRISM rb-ms))
  rb-prism)

;;; Reuse only the previous displayed angle's numeric row. The actual pose,
;;; receipt, guard and clearance checks still run in c3d-r19-run/check.
(defun c3d-r19b-seed ()
  (if (and (c3d-r19b-same (nth 6 *r17-profile*) (nth 3 *r17-profile*))
           *r19b-last* (equal (car *r19b-last*) *r18-ack*)
           (equal (car *r18-ack*) *c3d-pv-sequence*))
    (progn (setq *r19b-hits* (1+ *r19b-hits*)) (list T (cdr *r19b-last*)))
    (list T)))

(defun c3d-r19b-proof (rb-pair / rb-ms rb-ok)
  (setq rb-ms (c3d-bi-clock) rb-ok (c3d-r17-proof rb-pair))
  (if rb-ms (setq *r19b-proof-ms* (c3d-g6af-elapsed rb-ms)))
  rb-ok)

;;; Restrict fast I/O to this confirmed PROFILE publication. Cancellation,
;;; recovery and other mechanism types keep the original reader and writer.
(defun c3d-r19b-publish (/ *r19b-io* *c3d-bi-timing* *c3d-bi-profile*
    *r19b-verify-ms* *r19b-ci-ms* *r19b-write-ms* *r19b-proof-ms*
    *r19b-preview* *r19b-key* *r19b-last* rb-all rb-end rb-result rb-ms)
  (setq *r19b-io* T *c3d-bi-timing* T *c3d-bi-profile* '((TIMING . "INCLUSIVE"))
        *r19b-verify-ms* 0.0 *r19b-ci-ms* 0.0 *r19b-write-ms* 0.0 *r19b-proof-ms* 0.0
        rb-all (getvar "MILLISECS"))
  (c3d-pv-commit)
  (setq rb-end (getvar "MILLISECS") rb-result (c3d-g6u-end nil)
        rb-ms (c3d-g6af-elapsed rb-end)
        *c3d-if-profile* (append *c3d-if-profile* (list
          (cons 'COMMIT-TOTAL-MS (c3d-g6af-elapsed rb-all))
          (cons 'COMMIT-FINISH-MS rb-ms)
          (cons 'COMMIT-VERIFY-MS *r19b-verify-ms*)
          (cons 'COMMIT-COLLISION-MS *r19b-ci-ms*)
          (cons 'COMMIT-PROFILE-MS *r19b-proof-ms*)
          (cons 'COMMIT-TRANSACT-MS *r19b-write-ms*)
          (cons 'COMMIT-IO *c3d-bi-profile*))))
  rb-result)
