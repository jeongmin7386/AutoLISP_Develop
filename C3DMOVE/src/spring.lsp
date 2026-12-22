;;; R18. Use the shared eccentric cylinder proof for both types of follower.
;;; A low stop belongs to the R17 open-contact law. A spring assembly must
;;; start in contact at q=0 and clear the entire lift, including reverse turns.
(defun c3d-r18-dimensions (sp-pivot sp-base sp-a sp-y sp-plate sp-seat / sp-x sp-e)
  (setq sp-x (car sp-pivot) sp-e (cadr *r17-profile*))
  (and (c3d-r18-profile)
       (c3d-r18-safe 0.0 (cadr sp-base))
       (c3d-r18-safe sp-a sp-y)
       ;; R17 has already proved support on [x,x+e]. A complete turn also
       ;; visits the negative offset. The upper seat must span the guide.
       (or (equal "ROLLER" (car *r17-profile*)) (<= (caar sp-plate) (- sp-x sp-e)))
       (< (caar sp-seat) sp-x (caadr sp-seat))))

(defun c3d-r18-active ()
  (and (c3d-r17-active) (c3d-get 'SPRING (c3d-get 'LAYOUT *r17-pair*))))

(defun c3d-r18-start ()
  (setq *r18-ack* (list 0 (c3d-get 'ORIGINAL *r17-pair*))
        *r8-detail* (c3d-put 'TYPE "SPRING" *r8-detail*))
  (princ (strcat "\n[C3DPUSH] SPRING READY / " (car *r17-profile*)
    (if (equal "CAM" (c3d-get 'INPUT *r17-pair*))
      " / 좌우 화살표로 연속 회전합니다. 하강 구간에서 스프링이 팔로워를 복귀시킵니다."
      " / 팔로워를 움직이면 현재 반회전 구간에서 캠이 따라갑니다.")))
  *r17-pair*)

;;; In addition to the matrix receipt, retain the exact unwrapped coordinates
;;; of the last acknowledged frame. A full extra turn has the very same pose.
(defun c3d-r18-receipt (sp-v)
  (and sp-v (boundp '*r18-ack*) (equal *r18-ack* (list *c3d-pv-sequence* sp-v))
       (c3d-r18-safe (car sp-v) (cadr sp-v))))

(defun c3d-r18-metrics (sp-v / sp-a sp-y sp-roll sp-lo sp-hi sp-len)
  (setq sp-a (car sp-v) sp-y (cadr sp-v) sp-roll (c3d-r18-spin sp-a)
        sp-lo (c3d-r17g-height *r17-profile* (* -0.5 pi))
        sp-hi (c3d-r17g-height *r17-profile* (* 0.5 pi))
        sp-len (- (nth 5 *r17-profile*) sp-y))
  (append (c3d-r17-metrics sp-a sp-y)
    (list (cons 'PHASE-DEG (* (c3d-r18-phase sp-a) (/ 180.0 pi)))
          (cons 'TURNS (/ sp-a (* 2.0 pi)))
          (cons 'STROKE (- sp-hi sp-lo))
          (cons 'SPRING-LENGTH sp-len)
          (cons 'COMPRESSION (max 0.0 (- sp-y sp-lo)))
          (cons 'SPIN-DEG (if sp-roll (* sp-roll (/ 180.0 pi)))))))

(defun c3d-r18-result (sp-d sp-f sp-state sp-step / sp-v sp-out)
  (setq sp-v (c3d-r14-values *r17-pair* sp-state)
        sp-out (c3d-r8-result sp-d sp-f sp-state
          (c3d-put 'SPIN (c3d-r18-spin (car sp-v))
            (c3d-put 'ANGLE (car sp-v) (c3d-put 'Y (cadr sp-v) sp-step)))))
  (append sp-out (list '(TYPE . "SPRING") (cons 'INPUT (c3d-get 'INPUT *r17-pair*)))
          (c3d-r18-metrics sp-v)))

;;; The two support functions are periodic on the full circle. sin(a) is
;;; monotone on each half-stroke; roller height is strictly increasing in
;;; sin(a) because R+r>e. Maximum lift is therefore at pi/2, irrespective
;;; of winding. The source proof also certifies the transverse contact spans.
(defun c3d-r18-check (sp-from sp-to sp-phase / *r17-proof* sp-u sp-v sp-keys sp-check)
  (c3d-r17-guard)
  (cond
    ((equal sp-phase "COMMIT")
      (if (not (c3d-r17-proof *r17-pair*)) (c3d-d6c-fail "CAM_SOURCE_CHANGED"))
      (setq sp-u (c3d-get 'ORIGINAL *r17-pair*) sp-v (cadr *r18-ack*))
      (if (not (c3d-r18-receipt sp-v)) (c3d-d6c-fail "CAM_COMMIT_MISMATCH")))
    ((and (equal sp-phase "PREVIEW") (boundp '*r18-frame*) *r18-frame*)
      (setq sp-u (car *r18-frame*) sp-v (cadr *r18-frame*))
      (if (not (c3d-r18-receipt sp-u)) (c3d-d6c-fail "SPRING_STALE_FRAME")))
    (T (c3d-d6c-fail "SPRING_FRAME_REQUIRED")))
  (if (not (and (c3d-r18-safe (car sp-u) (cadr sp-u))
                (c3d-r18-safe (car sp-v) (cadr sp-v))
                (c3d-r14-pose-ok *r17-pair* sp-from (car sp-u) (cadr sp-u))
                (c3d-r14-pose-ok *r17-pair* sp-to (car sp-v) (cadr sp-v))))
    (c3d-d6c-fail "SPRING_CONTACT_UNVERIFIED"))
  (setq sp-keys (mapcar '(lambda (sp-k) (c3d-r9-key (c3d-get sp-k *r17-pair*)))
                         '(LEVER SLIDER STOP))
        *r17-proof* (cons sp-phase sp-keys)
        sp-check (c3d-ci-evaluate *ci-mode* *ci-margin* *ci-bodies* sp-from sp-to sp-phase))
  (append sp-check '((METHOD . "SPRING_SUPPORT")) (c3d-r18-metrics sp-v)))

;;; One optional display packet for the existing all-parts SHOW transaction.
;;; These guide lines never enter the collision list or the DWG. The roller
;;; remains a translating slider; the spoke visualizes its rolling angle.
(defun c3d-r18-show-args (sp-args / sp-l sp-v sp-x sp-z sp-r sp-seat sp-top sp-coil sp-s)
  (if (not (and (c3d-r18-active) (boundp '*r18-frame*) *r18-frame*)) sp-args
    (progn
      (setq sp-l (c3d-get 'LAYOUT *r17-pair*) sp-v (cadr *r18-frame*)
            sp-x (car (c3d-get 'PIVOT *r17-pair*)) sp-z (c3d-get 'STOP-Z sp-l)
            sp-r (nth 3 *r17-profile*) sp-seat (caddr (c3d-get 'BOXES sp-l))
            sp-top (caddr (cadr (cadr (c3d-get 'BOXES sp-l))))
            sp-coil (* 0.4 (min (cadr *r17-profile*) (- (cadr sp-z) (car sp-z))
                            (- sp-x (caar sp-seat)) (- (caadr sp-seat) sp-x)
                            (if (> sp-r 0.0) sp-r (cadr *r17-profile*))))
            sp-s (c3d-r18-spin (car sp-v)))
      ;; Native wire requires doubles even for integer-valued custom inputs.
      (append sp-args
        (list (cons "SPRING" (mapcar 'float (list sp-x (+ (cadr sp-v) (c3d-get 'THICKNESS sp-l))
                (c3d-get 'STOP-Y sp-l) (* 0.5 (+ (car sp-z) (cadr sp-z)))
                sp-coil sp-r (if sp-s sp-s 0.0) sp-top))))))))

(defun c3d-r18-run (sp-next sp-part /
    *r18-frame* sp-driver sp-other sp-input sp-pin sp-u sp-v sp-d sp-dir sp-step
    sp-a sp-y sp-state sp-out sp-resolved sp-actual)
  (setq sp-driver (c3d-get 'DRIVER *r17-pair*) sp-other (c3d-get 'FOLLOWER *r17-pair*)
        sp-input (c3d-get 'INPUT *r17-pair*) sp-pin (equal "CAM" sp-input))
  (cond
    ((not (and (equal sp-part (c3d-r9-id sp-driver))
               (c3d-r18-receipt (setq sp-u (c3d-r14-values *r17-pair* *c3d-pv-last*)))
               (setq sp-v (c3d-r14-values *r17-pair* sp-next))
               (if sp-pin (equal (cadr sp-u) (cadr sp-v)) (equal (car sp-u) (car sp-v)))))
      (list nil '("COLLISION_HOLD" "SPRING_REQUEST_UNVERIFIED")))
    (T
      (setq sp-d (if sp-pin (- (car sp-v) (car sp-u)) (- (cadr sp-v) (cadr sp-u)))
            sp-step (c3d-r18-solve (car sp-u) (cadr sp-u) sp-input sp-d)
            sp-a (c3d-get 'ANGLE sp-step) sp-y (c3d-get 'Y sp-step)
            sp-dir (c3d-r14-direction sp-pin sp-a sp-d)
            sp-actual (if sp-pin (- sp-a (car sp-u)) (- sp-y (cadr sp-u))))
      (if (not (and (c3d-r18-safe sp-a sp-y)
                    (equal sp-actual (* (if (< sp-d 0.0) -1.0 1.0) (c3d-get 'DRIVE sp-step)) 1.0e-10)
                    (<= (abs sp-actual) (+ (abs sp-d) 1.0e-10))
                    (or (equal "BLOCKED" (c3d-get 'STATUS sp-step))
                        (if sp-pin (equal sp-a (car sp-v) 1.0e-10)
                          (and (<= (abs (- sp-a (car sp-u))) (+ pi 1.0e-10))
                               (equal sp-a (c3d-r18g-inverse *r17-profile* (car sp-u) sp-y
                                      (c3d-r17g-height *r17-profile* (* -0.5 pi))
                                      (c3d-r17g-height *r17-profile* (* 0.5 pi))) 1.0e-8))))))
        (list nil '("COLLISION_HOLD" "SPRING_STEP_UNVERIFIED") sp-dir)
        (progn
          (setq sp-state (c3d-r17-state *c3d-pv-last* sp-a sp-y)
                sp-resolved (c3d-r14-values *r17-pair* sp-state)
                *r18-frame* (list sp-u sp-resolved))
          (if (not (equal sp-resolved (list sp-a sp-y) 1.0e-10))
            (c3d-d6c-fail "SPRING_STATE_MISMATCH"))
          (setq sp-out (c3d-r8-present sp-driver sp-other sp-state sp-step sp-dir))
          (if (equal (cadr sp-out) (list "PREVIEW_SHOWN" *c3d-jm-token* (1+ *c3d-pv-sequence*)))
            (setq *r18-ack* (list (1+ *c3d-pv-sequence*) sp-resolved)))
          sp-out)))))
