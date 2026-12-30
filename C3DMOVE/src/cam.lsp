;;; R17 eccentric round cam and translating follower. The shared pin/slide
;;; binding calls its PIN body LEVER and the driven carriage SLIDER.
(defun c3d-r17-active ()
  (and (boundp '*r17-pair*) *r17-pair*))

(defun c3d-r17-config (cm-state cm-id / cm-pair)
  (if (setq cm-pair (c3d-pin-slide-config cm-state cm-id 'c3d-r17-dimensions))
    (c3d-put 'INPUT (if (equal cm-id (c3d-r9-id (c3d-get 'LEVER cm-pair))) "CAM" "FOLLOWER")
             cm-pair)))

(defun c3d-r17-fingerprint ()
  (list *r17-pair* *r17-profile* *ci-source* *ci-bodies*
        (if (boundp '*c3d-ci-setting*) *c3d-ci-setting*)))

(defun c3d-r17-start (/ cm-id)
  (setq *r17-pair* nil *r17-guard* nil *r17-profile* nil cm-id (c3d-get 'PART *c3d-ik-request*))
  (if (and (equal "On" *ci-mode*) (= 0.0 *ci-margin*) (c3d-r8-enabled-p)
           (setq *r17-pair* (c3d-r17-config (c3d-get 'LAST *sm-g6-state*) cm-id)))
    (progn
      (setq *r17-profile* (c3d-get 'PROFILE (c3d-get 'LAYOUT *r17-pair*))
            *r17-guard* (c3d-r17-fingerprint)
            *r8-detail* (list '(TYPE . "CAM") '(STATUS . "READY") (cons 'DRIVER cm-id)
                              (cons 'KIND (car *r17-profile*))
                              (cons 'INPUT (c3d-get 'INPUT *r17-pair*))))
      (princ (strcat "\n[C3DPUSH] CAM READY / " (car *r17-profile*) " / "
         (if (equal (c3d-get 'INPUT *r17-pair*) "CAM")
           "캠을 반시계 방향으로 돌리면 접촉한 팔로워가 올라갑니다."
           "팔로워를 내리면 접촉 후 캠이 시계 방향으로 회전합니다.")))
      *r17-pair*)
    (c3d-r16-start)))

(defun c3d-r17-guard ()
  (if (and (or (c3d-r17-active) (and (boundp '*r17-guard*) *r17-guard*))
           (not (and (c3d-r17-active) (equal "On" *ci-mode*) (= 0.0 *ci-margin*)
                     (c3d-r8-enabled-p) (equal *r17-guard* (c3d-r17-fingerprint)))))
    (c3d-d6c-fail "CAM_MODE_CHANGED"))
  T)

(defun c3d-r17-commit-guard (cm-src cm-next / cm-pose)
  (c3d-r17-guard)
  (if (and (c3d-r17-active)
           (not (and (equal (c3d-r14-values *r17-pair* cm-src) (c3d-get 'ORIGINAL *r17-pair*))
                     (setq cm-pose (c3d-r14-values *r17-pair* cm-next))
                     (c3d-r17-safe (car cm-pose) (cadr cm-pose)))))
    (c3d-d6c-fail "CAM_COMMIT_MISMATCH")))

(defun c3d-r17-measure (cm-poses / cm-r cm-a cm-y)
  (setq cm-r (c3d-get 'ROTATION (c3d-r8-pose (c3d-get 'LEVER *r17-pair*) cm-poses))
        cm-a (atan (caadr cm-r) (caar cm-r))
        cm-y (cadr (c3d-get 'POSITION (c3d-r8-pose (c3d-get 'SLIDER *r17-pair*) cm-poses))))
  (if (and (c3d-r14-pose-ok *r17-pair* cm-poses cm-a cm-y) (c3d-r17-safe cm-a cm-y))
    (list cm-a cm-y)))

;;; On this arc h increases: the cam centre rises and its lateral offset
;;; decreases. Check the whole unilateral segment using its ordered endpoints.
(defun c3d-r17-segment (cm-from cm-to / cm-a cm-y cm-end cm-pos)
  (setq cm-a (car cm-from) cm-y (cadr cm-from) cm-end (car cm-to) cm-pos (cadr cm-to))
  (if (equal (c3d-get 'INPUT *r17-pair*) "CAM")
    (equal cm-pos (max cm-y (c3d-r17-height cm-end)) 1.0e-10)
    (and (<= cm-end (+ cm-a 1.0e-12))
         (if (>= cm-pos (c3d-r17-height cm-a))
           (equal cm-end cm-a 1.0e-12)
           (equal (c3d-r17-height cm-end) cm-pos 1.0e-10)))))

(defun c3d-r17-verify-pair (cm-l cm-r cm-margin cm-phase)
  (and (boundp '*r17-proof*) *r17-proof* (= cm-margin 0.0)
       (equal cm-phase (car *r17-proof*))
       (not (equal (c3d-get 'OWNER cm-l) (c3d-get 'OWNER cm-r)))
       (member (c3d-r9-key cm-l) (cdr *r17-proof*))
       (member (c3d-r9-key cm-r) (cdr *r17-proof*))))

;;; Contact is the midpoint of the common generator. For a roller the normal
;;; lies on the line of centres, not the follower guide. No contact on release.
(defun c3d-r17-metrics (cm-a cm-y / cm-p cm-x cm-dx cm-c cm-n cm-gap cm-contact)
  (setq cm-p *r17-profile* cm-x (car (c3d-get 'PIVOT *r17-pair*))
        cm-dx (* (cadr cm-p) (cos cm-a))
        cm-c (list (+ cm-x cm-dx) (+ (nth 4 cm-p) (* (cadr cm-p) (sin cm-a)))
                   (c3d-get 'CONTACT-Z (c3d-get 'LAYOUT *r17-pair*)))
        cm-gap (c3d-r17g-gap cm-p cm-a cm-y))
  (if (equal cm-gap 0.0 1.0e-8)
    (setq cm-n (if (equal (car cm-p) "FLAT") '(0.0 1.0 0.0)
                 (c3d-vnormalize (list (- cm-dx) (- cm-y (cadr cm-c)) 0.0)))
          cm-contact (c3d-v+ cm-c (c3d-vscale cm-n (caddr cm-p)))))
  (list (cons 'KIND (car cm-p)) (cons 'ANGLE-DEG (* cm-a (/ 180.0 pi)))
        (cons 'FOLLOWER-Y cm-y) (cons 'LIFT (- cm-y (cadr (c3d-get 'BASE *r17-pair*))))
        (cons 'CAM-CENTER cm-c) (cons 'CONTACT cm-contact) (cons 'NORMAL cm-n)
        (cons 'GAP cm-gap) (cons 'STOP-GAP (- (nth 5 cm-p) cm-y))))

(defun c3d-r17-check (cm-from cm-to cm-phase / *r17-proof* cm-u cm-v cm-cert cm-check)
  (c3d-r17-guard)
  (if (not (c3d-r17-active))
    (c3d-r16-check cm-from cm-to cm-phase)
    (progn
      (if (and (equal cm-phase "COMMIT") (not (c3d-r17-proof *r17-pair*)))
        (c3d-d6c-fail "CAM_SOURCE_CHANGED"))
      (if (not (and (setq cm-u (c3d-r17-measure cm-from))
                    (setq cm-v (c3d-r17-measure cm-to))
                    (or (and (equal cm-phase "PREVIEW") (c3d-r17-segment cm-u cm-v))
                        (and (equal cm-phase "COMMIT")
                             (equal cm-u (c3d-get 'ORIGINAL *r17-pair*) 1.0e-10)))))
        (c3d-d6c-fail "CAM_CONTACT_UNVERIFIED"))
      (setq cm-cert (mapcar '(lambda (cm-k) (c3d-r9-key (c3d-get cm-k *r17-pair*)))
                             '(LEVER SLIDER STOP))
            *r17-proof* (cons cm-phase cm-cert)
            cm-check (c3d-ci-evaluate *ci-mode* *ci-margin* *ci-bodies* cm-from cm-to cm-phase))
      (append cm-check '((METHOD . "CAM_SUPPORT")) (c3d-r17-metrics (car cm-v) (cadr cm-v))))))

(defun c3d-r17-state (cm-state cm-a cm-y)
  (c3d-pin-slide-state *r17-pair* cm-state cm-a cm-y))

(defun c3d-r17-result (cm-d cm-f cm-state cm-step / cm-v cm-out)
  (if (not (c3d-r17-active))
    (c3d-r16-result cm-d cm-f cm-state cm-step)
    (progn
      (setq cm-v (c3d-r14-values *r17-pair* cm-state)
            cm-out (c3d-r8-result cm-d cm-f cm-state
               (c3d-put 'ANGLE (car cm-v) (c3d-put 'Y (cadr cm-v) cm-step))))
      (append cm-out
        (list '(TYPE . "CAM") (cons 'INPUT (c3d-get 'INPUT *r17-pair*)))
        (c3d-r17-metrics (car cm-v) (cadr cm-v))))))

(defun c3d-r17-run (cm-next cm-part / cm-u cm-v cm-input cm-pin cm-driver cm-other
                    cm-d cm-step cm-new cm-a cm-y cm-dir)
  (setq cm-driver (c3d-get 'DRIVER *r17-pair*) cm-other (c3d-get 'FOLLOWER *r17-pair*)
        cm-input (c3d-get 'INPUT *r17-pair*) cm-pin (equal cm-input "CAM"))
  (cond
    ((not (and (equal cm-part (c3d-r9-id cm-driver))
               (setq cm-u (c3d-r14-values *r17-pair* *c3d-pv-last*))
               (setq cm-v (c3d-r14-values *r17-pair* cm-next))
               (c3d-r17-safe (car cm-u) (cadr cm-u))
               (if cm-pin (equal (cadr cm-u) (cadr cm-v)) (equal (car cm-u) (car cm-v)))))
      (list nil '("COLLISION_HOLD" "CAM_REQUEST_UNVERIFIED")))
    (T
      (setq cm-d (if cm-pin (- (car cm-v) (car cm-u)) (- (cadr cm-v) (cadr cm-u)))
            cm-step (c3d-pin-slide-wall *r17-pair* (c3d-r17-solve (car cm-u) (cadr cm-u) cm-input cm-d))
            cm-a (c3d-get 'ANGLE cm-step) cm-y (c3d-get 'Y cm-step)
            cm-dir (c3d-r14-direction cm-pin cm-a cm-d))
      (if (not (and (c3d-r17-safe cm-a cm-y)
                    (c3d-r17-segment cm-u (list cm-a cm-y))
                    (equal (if cm-pin (- cm-a (car cm-u)) (- cm-y (cadr cm-u)))
                           (* (if (< cm-d 0.0) -1.0 1.0) (c3d-get 'DRIVE cm-step)) 1.0e-10)
                    (<= (c3d-get 'DRIVE cm-step) (+ (abs cm-d) 1.0e-10))))
        (list nil '("COLLISION_HOLD" "CAM_STEP_UNVERIFIED") cm-dir)
        (progn
          (setq cm-new (c3d-r17-state *c3d-pv-last* cm-a cm-y))
          (c3d-r8-present cm-driver cm-other cm-new cm-step cm-dir))))))

(defun c3d-r17-preview (cm-next cm-part cm-local cm-request cm-plan)
  (c3d-r17-guard)
  (if (c3d-r17-active) (c3d-r17-run cm-next cm-part)
    (c3d-r16-preview cm-next cm-part cm-local cm-request cm-plan)))
