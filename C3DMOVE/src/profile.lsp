;;; R19 reuses the R18 display receipt and independent PIN/SLIDER coordinates.
;;; No inverse branch is chosen: the same height can describe several lobes
;;; and a whole dwell interval. Only the cam drives a polygonal mechanism.
(defun c3d-r19-active ()
  (and (c3d-r17-active) (c3d-get 'POLYGON (c3d-get 'LAYOUT *r17-pair*))))

(defun c3d-r19-start ()
  (setq *r18-ack* (list 0 (c3d-get 'ORIGINAL *r17-pair*))
        *r8-detail* (c3d-put 'TYPE "PROFILE" *r8-detail*))
  (princ (strcat "\n[C3DPUSH] PROFILE READY / " (car *r17-profile*) " / "
    (itoa (length (nth 6 *r17-profile*))) "면 / "
    (if (equal "CAM" (c3d-get 'INPUT *r17-pair*))
      "마우스 또는 좌우 화살표로 캠을 회전하세요."
      "비원형 캠은 캠에서 구동합니다. Esc 후 하늘색 캠을 선택하세요.")))
  *r17-pair*)

;;; Cache only within one proposed CMOVE frame. A fresh COMMIT remeasures
;;; the prism and has its own call-local cache, even at equal phase.
(defun c3d-r19-sample (pk-angle / pk-s pk-item)
  (if (c3d-r18g-angle-p pk-angle)
    (progn
      (if (and (boundp '*r19-cache*) *r19-cache*)
        (foreach pk-item (cdr *r19-cache*)
          (if (equal (car pk-item) pk-angle) (setq pk-s (cdr pk-item)))))
      (if (not pk-s)
        (progn
          (setq pk-s (c3d-r19-track (nth 6 *r17-profile*) (nth 3 *r17-profile*) pk-angle))
          (if (and pk-s (boundp '*r19-cache*) *r19-cache*)
            (setq *r19-cache* (cons T (cons (cons pk-angle pk-s) (cdr *r19-cache*)))))))
      (if (and pk-s (equal (nth 7 pk-s) (caddr *r17-profile*) 1.0e-8)
                    (equal (nth 8 pk-s) (nth 7 *r17-profile*) 1.0e-8)
                    (equal (nth 9 pk-s) (cadr *r17-profile*) 1.0e-8))
        pk-s))))

(defun c3d-r19-safe (pk-v / pk-s)
  (and pk-v (c3d-d6-number-p (cadr pk-v)) (< (cadr pk-v) (nth 5 *r17-profile*))
       (setq pk-s (c3d-r19-sample (car pk-v)))
       (equal (cadr pk-v) (+ (nth 4 *r17-profile*) (cadr pk-s)) 1.0e-8)))

(defun c3d-r19-receipt (pk-v)
  (and pk-v (boundp '*r18-ack*) (equal *r18-ack* (list *c3d-pv-sequence* pk-v))
       (c3d-r19-safe pk-v)))

(defun c3d-r19-spin (pk-a / pk-s)
  (if (> (nth 3 *r17-profile*) 0.0)
    (if (setq pk-s (c3d-r19-sample pk-a)) (nth 6 pk-s)
      (c3d-d6c-fail "PROFILE_ROLL_UNVERIFIED"))))

(defun c3d-r19-metrics (pk-v / pk-a pk-y pk-s pk-p pk-pin pk-lo pk-len pk-spin)
  (setq pk-a (car pk-v) pk-y (cadr pk-v) pk-p *r17-profile*
        pk-pin (c3d-get 'PIVOT *r17-pair*) pk-lo (+ (nth 4 pk-p) (caddr pk-p))
        pk-len (- (nth 5 pk-p) pk-y) pk-spin (c3d-r19-spin pk-a))
  (if (not (setq pk-s (c3d-r19-sample pk-a))) (c3d-d6c-fail "PROFILE_METRICS_UNVERIFIED"))
  (list (cons 'KIND (car pk-p)) (cons 'FACETS (length (nth 6 pk-p)))
        (cons 'ANGLE-DEG (* pk-a (/ 180.0 pi))) (cons 'FOLLOWER-Y pk-y)
        (cons 'LIFT (- pk-y (cadr (c3d-get 'BASE *r17-pair*))))
        (cons 'PIVOT pk-pin)
        (cons 'CONTACT (list (+ (car pk-pin) (caddr pk-s)) (+ (cadr pk-pin) (nth 3 pk-s))
                             (c3d-get 'CONTACT-Z (c3d-get 'LAYOUT *r17-pair*))))
        (cons 'NORMAL (list (nth 4 pk-s) (nth 5 pk-s) 0.0))
        (cons 'GAP (- pk-y (+ (nth 4 pk-p) (cadr pk-s))))
        (cons 'STOP-GAP pk-len)
        (cons 'PHASE-DEG (* (c3d-r18-phase pk-a) (/ 180.0 pi)))
        (cons 'TURNS (/ pk-a (* 2.0 pi)))
        (cons 'STROKE (- (nth 7 pk-p) (caddr pk-p)))
        (cons 'SPRING-LENGTH pk-len)
        (cons 'COMPRESSION (max 0.0 (- pk-y pk-lo)))
        (cons 'SPIN-DEG (if pk-spin (* pk-spin (/ 180.0 pi))))))

(defun c3d-r19-result (pk-d pk-f pk-state pk-step / pk-v pk-out)
  (setq pk-v (c3d-r14-values *r17-pair* pk-state)
        pk-out (c3d-r8-result pk-d pk-f pk-state
          (c3d-put 'SPIN (c3d-r19-spin (car pk-v))
            (c3d-put 'ANGLE (car pk-v) (c3d-put 'Y (cadr pk-v) pk-step)))))
  (append pk-out (list '(TYPE . "PROFILE") (cons 'INPUT (c3d-get 'INPUT *r17-pair*)))
          (c3d-r19-metrics pk-v)))

;;; Every pose on this path is defined by the measured profile. The
;;; circumradius bounds both the moving body and the highest support over
;;; arbitrary many turns. Never extend this certificate to another solid.
(defun c3d-r19-check (pk-from pk-to pk-phase / *r17-proof* pk-u pk-v pk-check)
  (c3d-r17-guard)
  (cond
    ((equal pk-phase "COMMIT")
      (if (not (c3d-r17-proof *r17-pair*)) (c3d-d6c-fail "CAM_SOURCE_CHANGED"))
      (setq pk-u (c3d-get 'ORIGINAL *r17-pair*) pk-v (cadr *r18-ack*))
      (if (not (c3d-r19-receipt pk-v)) (c3d-d6c-fail "CAM_COMMIT_MISMATCH")))
    ((and (equal pk-phase "PREVIEW") (boundp '*r18-frame*) *r18-frame*)
      (setq pk-u (car *r18-frame*) pk-v (cadr *r18-frame*))
      (if (not (c3d-r19-receipt pk-u)) (c3d-d6c-fail "PROFILE_STALE_FRAME")))
    (T (c3d-d6c-fail "PROFILE_FRAME_REQUIRED")))
  (if (not (and (equal "CAM" (c3d-get 'INPUT *r17-pair*))
                (c3d-r19-safe pk-u) (c3d-r19-safe pk-v)
                (c3d-r14-pose-ok *r17-pair* pk-from (car pk-u) (cadr pk-u))
                (c3d-r14-pose-ok *r17-pair* pk-to (car pk-v) (cadr pk-v))))
    (c3d-d6c-fail "PROFILE_CONTACT_UNVERIFIED"))
  (setq *r17-proof* (cons pk-phase (mapcar
              '(lambda (pk-k) (c3d-r9-key (c3d-get pk-k *r17-pair*))) '(LEVER SLIDER STOP)))
        pk-check (c3d-ci-evaluate *ci-mode* *ci-margin* *ci-bodies* pk-from pk-to pk-phase))
  (append pk-check '((METHOD . "PROFILE_SUPPORT")) (c3d-r19-metrics pk-v)))

(defun c3d-r19-run (pk-next pk-part /
    *r18-frame* *r19-cache* pk-driver pk-u pk-v pk-s pk-a pk-y pk-d pk-dy pk-status
    pk-step pk-state pk-resolved pk-out)
  (setq pk-driver (c3d-get 'DRIVER *r17-pair*) *r19-cache* (list T))
  (cond
    ((not (equal "CAM" (c3d-get 'INPUT *r17-pair*)))
      (list nil '("COLLISION_HOLD" "PROFILE_DRIVE_CAM_ONLY")))
    ((not (and (equal pk-part (c3d-r9-id pk-driver))
               (c3d-r19-receipt (setq pk-u (c3d-r14-values *r17-pair* *c3d-pv-last*)))
               (setq pk-v (c3d-r14-values *r17-pair* pk-next))
               (equal (cadr pk-u) (cadr pk-v))
               (setq pk-s (c3d-r19-sample (setq pk-a (car pk-v))))))
      (list nil '("COLLISION_HOLD" "PROFILE_REQUEST_UNVERIFIED")))
    (T
      (setq pk-y (+ (nth 4 *r17-profile*) (cadr pk-s))
            pk-d (- pk-a (car pk-u)) pk-dy (- pk-y (cadr pk-u))
            pk-status (cond ((> pk-dy 1.0e-9) "PUSH") ((< pk-dy -1.0e-9) "RETURN") (T "TRACK"))
            pk-step (list (cons 'STATUS pk-status) (cons 'DRIVE (abs pk-d)) (cons 'FOLLOW (abs pk-dy))
                          '(BISECTION) '(BLOCK-REASON))
            pk-state (c3d-r17-state *c3d-pv-last* pk-a pk-y)
            pk-resolved (c3d-r14-values *r17-pair* pk-state)
            *r18-frame* (list pk-u pk-resolved))
      (if (not (equal pk-resolved (list pk-a pk-y) 1.0e-10))
        (c3d-d6c-fail "PROFILE_STATE_MISMATCH"))
      (setq pk-out (c3d-r8-present pk-driver (c3d-get 'FOLLOWER *r17-pair*) pk-state pk-step
                      (c3d-r14-direction T pk-a pk-d)))
      (if (equal (cadr pk-out) (list "PREVIEW_SHOWN" *c3d-jm-token* (1+ *c3d-pv-sequence*)))
        (setq *r18-ack* (list (1+ *c3d-pv-sequence*) pk-resolved)))
      pk-out)))
