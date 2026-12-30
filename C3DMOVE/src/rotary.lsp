;;; R14 PIN and SLIDER. A is always the lever and B is always the plate.
;;; Re-identify the native geometry on each CMOVE, even after either drive.
(defun c3d-r14-active ()
  (and (boundp '*r14-pair*) *r14-pair*))

(defun c3d-r14-frame (rv-j rv-kind rv-axis / rv-f)
  (and (equal rv-kind (c3d-get 'TYPE rv-j)) (equal "WORLD" (c3d-get 'A rv-j))
       (setq rv-f (c3d-get 'FRAME rv-j))
       (equal (c3d-get 'AXIS-A rv-f) rv-axis 1.0e-10)
       (equal (c3d-get 'AXIS-B rv-f) rv-axis 1.0e-10)
       (c3d-d6-vector-p (c3d-get 'POINT-A rv-f))
       (equal (c3d-get 'POINT-B rv-f) '(0.0 0.0 0.0) 1.0e-9)
       (equal (c3d-get 'BASE-S rv-f) 0.0 1.0e-10)
       (equal (c3d-get 'BASE-R rv-f) (c3d-g6-mat3-identity) 1.0e-10)))

(defun c3d-r14-rotation (rv-a / rv-c rv-s)
  (setq rv-c (cos rv-a) rv-s (sin rv-a))
  (list (list rv-c (- rv-s) 0.0) (list rv-s rv-c 0.0) '(0.0 0.0 1.0)))

(defun c3d-r14-pose-ok (rv-pair rv-poses rv-a rv-y / rv-l rv-s)
  (and (= 2 (length rv-poses))
       (setq rv-l (c3d-r8-pose (c3d-get 'LEVER rv-pair) rv-poses))
       (setq rv-s (c3d-r8-pose (c3d-get 'SLIDER rv-pair) rv-poses))
       (equal (c3d-get 'POSITION rv-l) (c3d-get 'PIVOT rv-pair) 1.0e-9)
       (equal (c3d-get 'ROTATION rv-l) (c3d-r14-rotation rv-a) 1.0e-10)
       (equal (c3d-get 'ROTATION rv-s) (c3d-g6-mat3-identity) 1.0e-10)
       (equal (c3d-get 'POSITION rv-s) (c3d-r14-slide-pos rv-pair rv-y) 1.0e-9)))

(defun c3d-r14-values (rv-pair rv-state / rv-q rv-a rv-y)
  (setq rv-q (c3d-get 'COORDINATES rv-state)
        rv-a (c3d-g6-coordinate-value (c3d-get 'PIN-REF rv-pair) rv-q)
        rv-y (c3d-g6-coordinate-value (c3d-get 'SLIDE-REF rv-pair) rv-q))
  (if (and (c3d-d6-number-p rv-a) (c3d-d6-number-p rv-y)
           (equal (c3d-get 'MODEL rv-pair) (c3d-get 'MODEL rv-state))
           (c3d-r14-pose-ok rv-pair (c3d-get 'POSES rv-state) rv-a (+ (cadr (c3d-get 'BASE rv-pair)) rv-y)))
    (list rv-a (+ (cadr (c3d-get 'BASE rv-pair)) rv-y))))

(defun c3d-r14-config (rv-state rv-picked / rv-model rv-j rv-pin rv-slide rv-l rv-s rv-w
                       rv-b rv-ids rv-pair rv-v rv-fwd rv-dims)
  (setq rv-model (c3d-get 'MODEL rv-state) rv-ids (mapcar 'car (c3d-get 'PARTS rv-model)))
  (if (and (= 2 (length rv-ids) (length (c3d-get 'JOINTS rv-model)))
           (member rv-picked rv-ids) (null (c3d-get 'FIXED rv-model))
           (null (c3d-get 'RELATIONS rv-model)) (= 3 (length *ci-bodies*)))
    (progn
      (foreach rv-j (c3d-get 'JOINTS rv-model)
        (cond
          ((c3d-r14-frame rv-j "PIN" '(0.0 0.0 1.0)) (setq rv-pin rv-j))
          ((c3d-r14-frame rv-j "SLIDER" '(0.0 1.0 0.0)) (setq rv-slide rv-j))))
      (if (and rv-pin rv-slide (not (equal (c3d-get 'B rv-pin) (c3d-get 'B rv-slide))))
        (progn
          (foreach rv-b *ci-bodies*
            (cond
              ((equal (c3d-r9-id rv-b) (c3d-get 'B rv-pin)) (setq rv-l rv-b))
              ((equal (c3d-r9-id rv-b) (c3d-get 'B rv-slide)) (setq rv-s rv-b))
              ((not (c3d-r9-id rv-b)) (setq rv-w rv-b))))
          (setq rv-fwd (equal rv-picked (c3d-r9-id rv-l)))
          (if (and rv-l rv-s rv-w (c3d-get 'MOVING rv-l) (c3d-get 'MOVING rv-s)
                   (not (c3d-get 'MOVING rv-w))
                   (not (equal (c3d-get 'OWNER rv-l) (c3d-get 'OWNER rv-s)))
                   (not (member (c3d-get 'OWNER rv-w)
                         (list (c3d-get 'OWNER rv-l) (c3d-get 'OWNER rv-s))))
                   (member rv-picked (list (c3d-r9-id rv-l) (c3d-r9-id rv-s))))
            (progn
              (setq rv-pair (list (cons 'LEVER rv-l) (cons 'SLIDER rv-s) (cons 'STOP rv-w)
                       (cons 'DRIVER (if rv-fwd rv-l rv-s)) (cons 'FOLLOWER (if rv-fwd rv-s rv-l))
                       (cons 'INPUT (if rv-fwd "LEVER" "SLIDER")) (cons 'MODEL rv-model)
                       (cons 'PIVOT (c3d-get 'POINT-A (c3d-get 'FRAME rv-pin)))
                       (cons 'BASE (c3d-get 'POINT-A (c3d-get 'FRAME rv-slide)))
                       (cons 'PIN-REF (c3d-g6-coordinate-ref rv-pin "ANGLE"))
                       (cons 'SLIDE-REF (c3d-g6-coordinate-ref rv-slide "LINEAR")))
                    rv-v (c3d-r14-values rv-pair rv-state))
              (if (and rv-v
                       (equal (c3d-get 'BASE rv-l) (c3d-r8-pose rv-l (c3d-get 'POSES rv-state)) 1.0e-9)
                       (equal (c3d-get 'BASE rv-s) (c3d-r8-pose rv-s (c3d-get 'POSES rv-state)) 1.0e-9)
                       (setq rv-pair (c3d-put 'ORIGINAL rv-v rv-pair))
                       (setq rv-dims (c3d-r14-dimensions rv-l rv-s rv-w *ci-source*
                         (c3d-get 'PIVOT rv-pair) (c3d-get 'BASE rv-pair) (car rv-v) (cadr rv-v))))
                (c3d-put 'LAYOUT rv-dims rv-pair)))))))))

(defun c3d-r14-fingerprint ()
  (list *r14-pair* *r14-profile* *ci-bodies* *ci-source*
        (if (boundp '*c3d-ci-setting*) *c3d-ci-setting*)))

(defun c3d-r14-start (/ rv-id)
  (setq *r14-pair* nil *r14-guard* nil *r14-profile* nil rv-id (c3d-get 'PART *c3d-ik-request*))
  (if (and (equal *ci-mode* "On") (= *ci-margin* 0.0) (c3d-r8-enabled-p)
           (setq *r14-pair* (c3d-r14-config (c3d-get 'LAST *sm-g6-state*) rv-id)))
    (progn
      (setq *r14-profile* (c3d-get 'PROFILE (c3d-get 'LAYOUT *r14-pair*))
            *r14-guard* (c3d-r14-fingerprint)
            *r8-detail* (list '(TYPE . "ROTARY") '(STATUS . "READY") (cons 'DRIVER rv-id)
                              (cons 'INPUT (c3d-get 'INPUT *r14-pair*))))
      (princ (if (equal (c3d-get 'INPUT *r14-pair*) "LEVER")
        "\n[C3DPUSH] ROTARY READY / 레버를 반시계 방향으로 돌리면 슬라이더가 올라갑니다."
        "\n[C3DPUSH] ROTARY READY / 슬라이더를 내리면 접촉 후 레버가 시계 방향으로 회전합니다."))
      *r14-pair*)
    (c3d-r12-start)))

(defun c3d-r14-guard ()
  (if (and (or (c3d-r14-active) (and (boundp '*r14-guard*) *r14-guard*))
           (not (and (c3d-r14-active) (equal "On" *ci-mode*) (= 0.0 *ci-margin*)
                     (c3d-r8-enabled-p) (equal *r14-guard* (c3d-r14-fingerprint)))))
    (c3d-d6c-fail "ROTARY_MODE_CHANGED"))
  T)

(defun c3d-r14-commit-guard (rv-source rv-next / rv-v)
  (c3d-r14-guard)
  (if (and (c3d-r14-active)
           (not (and (equal (c3d-r14-values *r14-pair* rv-source)
                            (c3d-get 'ORIGINAL *r14-pair*))
                     (setq rv-v (c3d-r14-values *r14-pair* rv-next))
                     (c3d-r14-safe (car rv-v) (cadr rv-v)))))
    (c3d-d6c-fail "ROTARY_COMMIT_MISMATCH")))

;;; Recover the actual displayed pose, including angle, independently of
;;; the requested step. A valid slider pose cannot hide a shifted pivot.
(defun c3d-r14-measure (rv-poses / rv-r rv-a rv-y)
  (setq rv-r (c3d-get 'ROTATION (c3d-r8-pose (c3d-get 'LEVER *r14-pair*) rv-poses))
        rv-a (atan (caadr rv-r) (caar rv-r))
        rv-y (cadr (c3d-get 'POSITION (c3d-r8-pose (c3d-get 'SLIDER *r14-pair*) rv-poses))))
  (if (and (c3d-r14-pose-ok *r14-pair* rv-poses rv-a rv-y) (c3d-r14-safe rv-a rv-y))
    (list rv-a rv-y)))

;;; Verify the continuous unilateral path, not linear interpolation of a
;;; and y. Height is strictly increasing on the full admitted angle range.
;;; Starting and final ordered poses + the single support law establish
;;; separation throughout both the free and the coupled portions.
(defun c3d-r14-segment (rv-from rv-to / rv-a rv-y rv-end rv-pos)
  (setq rv-a (car rv-from) rv-y (cadr rv-from) rv-end (car rv-to) rv-pos (cadr rv-to))
  (if (equal (c3d-get 'INPUT *r14-pair*) "LEVER")
    (equal rv-pos (max rv-y (c3d-r14-height rv-end)) 1.0e-10)
    (and (<= rv-end (+ rv-a 1.0e-12))
         (if (>= rv-pos (c3d-r14-height rv-a))
           (equal rv-end rv-a 1.0e-12)
           (equal (c3d-r14-height rv-end) rv-pos 1.0e-10)))))

(defun c3d-r14-verify-pair (rv-l rv-r rv-margin rv-phase)
  (and (boundp '*r14-proof*) *r14-proof* (= rv-margin 0.0)
       (equal rv-phase (car *r14-proof*))
       (not (equal (c3d-get 'OWNER rv-l) (c3d-get 'OWNER rv-r)))
       (member (c3d-r9-key rv-l) (cdr *r14-proof*))
       (member (c3d-r9-key rv-r) (cdr *r14-proof*))))

(defun c3d-r14-check (rv-from rv-to rv-phase / *r14-proof* rv-u rv-v rv-cert rv-check)
  (c3d-r14-guard)
  (if (not (c3d-r14-active))
    (c3d-r12-check rv-from rv-to rv-phase)
    (progn
      (if (and (equal rv-phase "COMMIT") (not (c3d-r14-proof *r14-pair*)))
        (c3d-d6c-fail "ROTARY_SOURCE_CHANGED"))
      (if (not (and (setq rv-u (c3d-r14-measure rv-from))
                    (setq rv-v (c3d-r14-measure rv-to))
                    (or (and (equal rv-phase "PREVIEW") (c3d-r14-segment rv-u rv-v))
                        (and (equal rv-phase "COMMIT")
                             (equal rv-u (c3d-get 'ORIGINAL *r14-pair*) 1.0e-10)))))
        (c3d-d6c-fail "ROTARY_CONTACT_UNVERIFIED"))
      ;; h <= y, y+thickness <= stop and h < stop prove separation for each
      ;; pair in this exact three-body scene. Never issue a global waiver.
      (setq rv-cert (mapcar '(lambda (rv-k) (c3d-r9-key (c3d-get rv-k *r14-pair*)))
                             '(LEVER SLIDER STOP))
            *r14-proof* (cons rv-phase rv-cert)
            rv-check (c3d-ci-evaluate *ci-mode* *ci-margin* *ci-bodies* rv-from rv-to rv-phase))
      (append rv-check (list '(METHOD . "ROTARY_SUPPORT")
        (cons 'ANGLE-DEG (* (car rv-v) (/ 180.0 pi))) (cons 'SLIDER-Y (cadr rv-v))
        (cons 'GAP (max 0.0 (- (cadr rv-v) (c3d-r14-height (car rv-v)))))
        (cons 'STOP-GAP (- (nth 3 *r14-profile*) (cadr rv-v))))))))

(defun c3d-r14-state (rv-state rv-a rv-y / rv-q rv-poses)
  (setq rv-q (c3d-g6-coordinate-write (c3d-get 'PIN-REF *r14-pair*) rv-a
               (c3d-get 'COORDINATES rv-state))
        rv-q (c3d-g6-coordinate-write (c3d-get 'SLIDE-REF *r14-pair*) (- rv-y (cadr (c3d-get 'BASE *r14-pair*))) rv-q)
        rv-poses (c3d-put (c3d-r9-id (c3d-get 'LEVER *r14-pair*))
          (c3d-g6-pose (c3d-get 'PIVOT *r14-pair*) (c3d-r14-rotation rv-a)) (c3d-get 'POSES rv-state))
        rv-poses (c3d-put (c3d-r9-id (c3d-get 'SLIDER *r14-pair*))
          (c3d-g6-pose (c3d-r14-slide-pos *r14-pair* rv-y) (c3d-g6-mat3-identity)) rv-poses))
  (c3d-put 'COORDINATES rv-q (c3d-put 'POSES rv-poses rv-state)))

;;; Preserve the actual last display if input changes during presentation.
(defun c3d-r14-result (rv-d rv-f rv-state rv-step / rv-v rv-a rv-y rv-x rv-out)
  (if (not (c3d-r14-active))
    (c3d-r13-result rv-d rv-f rv-state rv-step)
    (progn
      (setq rv-v (c3d-r14-values *r14-pair* rv-state) rv-a (car rv-v) rv-y (cadr rv-v)
            rv-x (+ (car (c3d-get 'PIVOT *r14-pair*)) (* (car *r14-profile*) (cos rv-a))
                    (- (* (cadr *r14-profile*) (sin rv-a))))
            rv-out (c3d-r8-result rv-d rv-f rv-state
                      (c3d-put 'ANGLE rv-a (c3d-put 'Y rv-y rv-step))))
      (append rv-out
        (list '(TYPE . "ROTARY") (cons 'INPUT (c3d-get 'INPUT *r14-pair*))
              (cons 'ANGLE-DEG (* rv-a (/ 180.0 pi)))
              (cons 'CONTACT (if (equal (c3d-r14-height rv-a) rv-y 1.0e-8)
                               (list rv-x rv-y (c3d-get 'CONTACT-Z (c3d-get 'LAYOUT *r14-pair*)))))
              (cons 'STOP-GAP (- (nth 3 *r14-profile*) rv-y)))))))

(defun c3d-r14-wall (rv-step / rv-b rv-y rv-paths rv-region rv-layout rv-x rv-z rv-stop)
  (if (setq rv-b (c3d-get 'BISECTION rv-step))
    (progn
      (setq rv-layout (c3d-get 'LAYOUT *r14-pair*)
            rv-x (c3d-get 'STOP-X rv-layout) rv-z (c3d-get 'STOP-Z rv-layout)
            rv-stop (c3d-get 'STOP-Y rv-layout)
            rv-y (min rv-stop (+ (c3d-get 'THICKNESS rv-layout) (c3d-get 'Y rv-step)))
            rv-paths (list (c3d-get 'PATH (c3d-get 'SLIDER *r14-pair*))
                           (c3d-get 'PATH (c3d-get 'STOP *r14-pair*)))
            rv-region (list (cons 'BOX (list (list (car rv-x) rv-y (car rv-z))
                          (list (cadr rv-x) rv-stop (cadr rv-z))))
                            '(KIND . "GAP")))
      (c3d-put 'BISECTION (c3d-put 'PAIR rv-paths (c3d-put 'REGION rv-region rv-b)) rv-step))
    rv-step))

;;; Latch against the tangent of the actual picked point at the limit.
;;; A slider's blocked direction is the signed direction of its guide.
(defun c3d-r14-direction (rv-lever rv-a rv-d / rv-point rv-v)
  (setq rv-v '(0.0 1.0 0.0))
  (if rv-lever
    (progn
      (setq rv-point (c3d-g6-mat3-apply (c3d-r14-rotation rv-a) (c3d-get 'LOCAL *c3d-ik-request*)))
      (if (> (+ (abs (car rv-point)) (abs (cadr rv-point))) 1.0e-9)
        (setq rv-v (c3d-vnormalize (list (- (cadr rv-point)) (car rv-point) 0.0))))))
  (if (< rv-d 0.0) (c3d-vscale rv-v -1.0) rv-v))

(defun c3d-r14-run (rv-next rv-part / rv-u rv-v rv-input rv-lever rv-driver rv-follower
                       rv-d rv-step rv-new rv-angle rv-y rv-dir)
  (setq rv-driver (c3d-get 'DRIVER *r14-pair*) rv-follower (c3d-get 'FOLLOWER *r14-pair*)
        rv-input (c3d-get 'INPUT *r14-pair*) rv-lever (equal rv-input "LEVER"))
  (cond
    ((not (and (equal rv-part (c3d-r9-id rv-driver))
               (setq rv-u (c3d-r14-values *r14-pair* *c3d-pv-last*))
               (setq rv-v (c3d-r14-values *r14-pair* rv-next))
               (c3d-r14-safe (car rv-u) (cadr rv-u))
               (if rv-lever (equal (cadr rv-u) (cadr rv-v)) (equal (car rv-u) (car rv-v)))))
      (list nil '("COLLISION_HOLD" "ROTARY_REQUEST_UNVERIFIED")))
    (T
      (setq rv-d (if rv-lever (- (car rv-v) (car rv-u)) (- (cadr rv-v) (cadr rv-u)))
            rv-step (c3d-r14-wall (c3d-r14-solve (car rv-u) (cadr rv-u) rv-input rv-d))
            rv-angle (c3d-get 'ANGLE rv-step) rv-y (c3d-get 'Y rv-step)
            rv-dir (c3d-r14-direction rv-lever rv-angle rv-d))
      (if (not (and (c3d-r14-safe rv-angle rv-y)
                    (c3d-r14-segment rv-u (list rv-angle rv-y))
                    (equal (if rv-lever (- rv-angle (car rv-u)) (- rv-y (cadr rv-u)))
                           (* (if (< rv-d 0.0) -1.0 1.0) (c3d-get 'DRIVE rv-step)) 1.0e-10)
                    (<= (c3d-get 'DRIVE rv-step) (+ (abs rv-d) 1.0e-10))))
        (list nil '("COLLISION_HOLD" "ROTARY_STEP_UNVERIFIED") rv-dir)
        (progn
          (setq rv-new (c3d-r14-state *c3d-pv-last* rv-angle rv-y))
          (c3d-r8-present rv-driver rv-follower rv-new rv-step rv-dir))))))

(defun c3d-r14-preview (rv-next rv-part rv-local rv-request rv-plan)
  (c3d-r14-guard)
  (if (c3d-r14-active) (c3d-r14-run rv-next rv-part)
    (c3d-r12-preview rv-next rv-part rv-local rv-request rv-plan)))
