;;; Only the direct, single-degree-of-freedom solver has proved that the
;;; intervening configurations are translations of this one rigid part.
(defun c3d-r7-slider (rs-from rs-to rs-part rs-plan /
    rs-model rs-j rs-a rs-b rs-p rs-q rs-axis rs-ref rs-v0 rs-v1 rs-step)
  (setq rs-model (c3d-get 'MODEL rs-from))
  (if (and (equal (c3d-get 'PLANNER rs-plan) "FAST_SLIDER")
           (= (length (c3d-get 'PARTS rs-model)) 1)
           (assoc rs-part (c3d-get 'PARTS rs-model))
           (not (c3d-get 'FIXED rs-model)) (not (c3d-get 'RELATIONS rs-model))
           (= (length (c3d-get 'JOINTS rs-model)) 1)
           (setq rs-j (car (c3d-get 'JOINTS rs-model)))
           (equal (c3d-get 'TYPE rs-j) "SLIDER")
           (setq rs-a (c3d-get 'A rs-j) rs-b (c3d-get 'B rs-j))
           (or (and (equal rs-a "WORLD") (equal rs-b rs-part))
               (and (equal rs-b "WORLD") (equal rs-a rs-part))))
    (progn
      (setq rs-p (c3d-get 'POSES rs-from) rs-q (c3d-get 'POSES rs-to)
            rs-axis (c3d-if-axis rs-j rs-p)
            rs-ref (c3d-g6-coordinate-ref rs-j "LINEAR")
            rs-v0 (c3d-g6-coordinate-value rs-ref (c3d-get 'COORDINATES rs-from))
            rs-v1 (c3d-g6-coordinate-value rs-ref (c3d-get 'COORDINATES rs-to))
            rs-step (c3d-v- (c3d-get 'POSITION (cdr (assoc rs-part rs-q)))
                            (c3d-get 'POSITION (cdr (assoc rs-part rs-p)))))
      (if (and (equal (c3d-vdot rs-axis rs-axis) 1.0 1.0e-8)
               (c3d-d6-number-p rs-v0) (c3d-d6-number-p rs-v1)
               (> (c3d-vlength rs-step) 1.0e-7)
               (equal rs-step (c3d-vscale rs-axis
                 (if (equal rs-a "WORLD") (- rs-v1 rs-v0) (- rs-v0 rs-v1))) 1.0e-7))
        (list rs-ref rs-v0 (- rs-v1 rs-v0) rs-step)))))

;;; Interpolate the signed joint value as well as the WCS translation.
;;; WORLD may be either end of the joint. Never use the raw mouse target.
(defun c3d-r7-at (ra-from ra-part ra-slide ra-f / ra-p ra-q ra-position)
  (setq ra-p (cdr (assoc ra-part (c3d-get 'POSES ra-from)))
        ra-position (c3d-v+ (c3d-get 'POSITION ra-p) (c3d-vscale (nth 3 ra-slide) ra-f))
        ra-q (c3d-g6-coordinate-write (car ra-slide)
          (+ (cadr ra-slide) (* (caddr ra-slide) ra-f)) (c3d-get 'COORDINATES ra-from)))
  (c3d-put 'COORDINATES ra-q
    (c3d-put 'POSES (list (cons ra-part
      (c3d-g6-pose ra-position (c3d-get 'ROTATION ra-p)))) ra-from)))

;;; One native request shows the clipped part and the upper boundary marker.
;;; Either the exact same sequence is acknowledged or no pose is accepted.
(defun c3d-r7-show (rw-next rw-dir rw-hit rw-check rw-packet / rw-seq rw-poses rw-reply)
  (setq rw-seq (1+ *c3d-pv-sequence*) rw-poses (c3d-get 'POSES rw-next))
  (c3d-pv-environment)
  (if (not (c3d-jm-permit))
    (list nil '("STOP" "INPUT_CHANGED"))
    (progn
      (setq rw-reply (c3d-jm-native 'C3D_PV_BOUNDARY_17
        (append (list *c3d-jm-token* rw-seq *c3d-jm-mask* (c3d-pv-rows rw-poses)) rw-packet)))
      (cond
        ((or (equal rw-reply (list "BOUNDARY_SHOWN" *c3d-jm-token* rw-seq "SHOWN"))
             (equal rw-reply (list "BOUNDARY_SHOWN" *c3d-jm-token* rw-seq "UNAVAILABLE")))
          (setq *ci-accepted* (list rw-seq rw-poses) *ci-model-pair* nil
                *ci-check* rw-check
                *ci-hold* (c3d-put 'ALERT (nth 3 rw-reply)
                  (c3d-put 'MARKER "BOUND" (c3d-put 'MARKER-REGION (c3d-get 'REGION rw-hit) rw-hit))))
          (list rw-next (list "PREVIEW_SHOWN" *c3d-jm-token* rw-seq) rw-dir))
        ((equal rw-reply '("STOP" "INPUT_CHANGED")) (list nil rw-reply))
        ((equal (car rw-reply) "CANCEL")
          (c3d-d6c-fail (strcat "JOG_INPUT_CANCEL: " (vl-princ-to-string rw-reply))))
        (T (c3d-d6c-fail (strcat "BOUNDARY_RECEIPT_INVALID / " (vl-princ-to-string rw-reply))))))))

(defun c3d-r7-block (rc-next rc-part rc-local rc-request rc-plan /
    rc-slide rc-result rc-status rc-low rc-check rc-model rc-poses rc-hit rc-alert rc-dir)
  (if (and (equal *ci-mode* "On")
           (member (c3d-get 'STATUS *ci-check*) '("BOUND_HOLD" "INTERFERENCE"))
           (not (equal (c3d-get 'BOUND-SOURCE *ci-check*) "BOUND_MODEL"))
           (setq rc-slide (c3d-r7-slider *c3d-pv-last* rc-next rc-part rc-plan)))
    (progn
      (setq rc-result (c3d-r7-bisect *ci-bodies* rc-part (c3d-get 'POSES *c3d-pv-last*)
                        (c3d-get 'POSES rc-next) *ci-margin* T)
            rc-status (c3d-get 'STATUS rc-result))
      (if (member rc-status '("CLIPPED" "AT_LIMIT"))
        (setq rc-dir (c3d-vnormalize (nth 3 rc-slide))
              rc-hit (list '(STATUS . "BOUND_HOLD") '(PHASE . "PREVIEW") '(MODE . "On")
                '(BOUND-SOURCE . "SWEPT_AABB") (cons 'CLEARANCE *ci-margin*)
                (cons 'PAIR (c3d-get 'PAIR rc-result)) (cons 'REGION (c3d-get 'REGION rc-result))
                (cons 'REQUEST-STATUS (c3d-get 'STATUS *ci-check*))
                (cons 'REQUEST-PAIR (c3d-get 'PAIR *ci-check*)) (cons 'BISECTION rc-result))
              rc-alert (c3d-alert-packet rc-hit)))))
  (cond
    ((equal rc-status "STOP") (list nil '("STOP" "INPUT_CHANGED")))
    ((and rc-alert (equal rc-status "CLIPPED"))
      (if (not (and (< 0.0 (c3d-get 'FRACTION rc-result) 1.0)
                    (<= 0.0 (c3d-get 'WIDTH rc-result) (c3d-get 'TOLERANCE rc-result))))
        (c3d-d6c-fail "BOUNDARY_BRACKET_INVALID"))
      (setq rc-low (c3d-r7-at *c3d-pv-last* rc-part rc-slide (c3d-get 'FRACTION rc-result))
            rc-model (c3d-get 'MODEL rc-low) rc-poses (c3d-get 'POSES rc-low))
      ;; Never promote the box search into a substitute for normal validation.
      (if (not (and (not (c3d-g6-motion-poses-equal-p rc-poses (c3d-get 'POSES *c3d-pv-last*)))
                    (equal "VALID" (c3d-get 'STATUS (c3d-g6-assembly-check rc-model
                      (c3d-get 'REV rc-model) rc-poses (c3d-get 'COORDINATES rc-low))))))
        (c3d-d6c-fail "BOUNDARY_FINAL_CONSTRAINT"))
      (setq rc-check (c3d-ci-evaluate *ci-mode* *ci-margin* *ci-bodies*
                       (c3d-get 'POSES *c3d-pv-last*) rc-poses "PREVIEW"))
      (if (equal "PASS" (c3d-get 'STATUS rc-check))
        (c3d-r7-show rc-low rc-dir rc-hit rc-check rc-alert)
        (list nil (c3d-alert-hold rc-check rc-low rc-part rc-local rc-request))))
    ((and rc-alert (equal rc-status "AT_LIMIT"))
      (list nil (c3d-alert-hold rc-hit rc-next rc-part rc-local rc-request) rc-dir))
    (T
      (if rc-result
        (setq *ci-check* (c3d-put 'BISECTION
          (if rc-hit '((STATUS . "NO_REGION")) rc-result) *ci-check*)))
      (list nil (c3d-alert-hold *ci-check* rc-next rc-part rc-local rc-request)))))

;;; Return (actual-snapshot native-receipt optional-boundary-direction).
(defun c3d-r7-preview (rp-next rp-part rp-local rp-request rp-plan / rp-poses)
  (setq rp-poses (c3d-get 'POSES rp-next)
        *ci-check* (if (not (equal *ci-mode* "Off"))
          (c3d-ci-evaluate *ci-mode* *ci-margin* *ci-bodies*
            (c3d-get 'POSES *c3d-pv-last*) rp-poses "PREVIEW")))
  (if (and *ci-check* (not (equal (c3d-get 'STATUS *ci-check*) "PASS")))
    (c3d-r7-block rp-next rp-part rp-local rp-request rp-plan)
    (list rp-next (c3d-r7-plain rp-poses))))

;;; Keep the ordinary input, display and acknowledgement gates for unclipped steps.
(defun c3d-r7-plain (rp-poses / rp-seq rp-reply)
  (setq rp-seq (1+ *c3d-pv-sequence*))
  (if (and *ci-check* (not (c3d-jm-permit))) '("STOP")
    (progn
      (setq rp-reply (c3d-jm-native 'C3D_PV_SHOW_17
        (list *c3d-jm-token* rp-seq *c3d-jm-mask* (c3d-pv-rows rp-poses))))
      (if (and *ci-check* (equal rp-reply (list "PREVIEW_SHOWN" *c3d-jm-token* rp-seq)))
        (setq *ci-accepted* (list rp-seq rp-poses) *ci-model-pair* nil))
      rp-reply)))
