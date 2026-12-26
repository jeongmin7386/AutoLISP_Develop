;;; R8 push is an explicit, document-local option. Loading a file is inert.
(defun c3d-r8-enable (pe-on / pe-doc)
  (setq pe-doc (tblobjname "BLOCK" "*Model_Space")
        *c3d-r8-doc* (if pe-on pe-doc))
  (if pe-doc T))

(defun c3d-r8-enabled-p ()
  (and (boundp '*c3d-r8-doc*) *c3d-r8-doc*
       (eq *c3d-r8-doc* (tblobjname "BLOCK" "*Model_Space"))))

(defun c:C3DPUSH (/ pe-opt)
  (if (c3d-jm-entry "C3DPUSH")
    (progn
      (initget "ON OFF")
      (setq pe-opt (getkword "\n두 슬라이더 접촉 시 밀기 [ON/OFF] <유지> "))
      (if pe-opt (c3d-r8-enable (equal pe-opt "ON")))
      (princ (if (c3d-r8-enabled-p)
        "\n[C3DPUSH] ON / 독립 WORLD 슬라이더 2개가 필요합니다. C3DCOLLISION On, 최소 간격 0에서만 밀립니다."
        "\n[C3DPUSH] OFF / 상대 부품을 밀지 않습니다."))))
  (princ))

;;; A positive coordinate may point opposite the joint axis if WORLD is B.
(defun c3d-r8-axis-body (pa-part pa-model pa-poses / pa-j pa-item pa-axis pa-root pa-id pa-row)
  (foreach pa-item (c3d-get 'JOINTS pa-model)
    (if (and (equal (c3d-get 'TYPE pa-item) "SLIDER")
             (member "WORLD" (list (c3d-get 'A pa-item) (c3d-get 'B pa-item)))
             (equal pa-part (c3d-if-other pa-item "WORLD")))
      (setq pa-j pa-item)))
  (foreach pa-item *ci-bodies*
    (if (equal pa-part (c3d-get 'PART pa-item)) (setq pa-root (cons pa-item pa-root))))
  (if (and pa-j (= (length pa-root) 1)
           (setq pa-root (car pa-root) pa-id (c3d-get 'ID pa-root))
           (c3d-get 'MOVING pa-root)
           (setq pa-row (assoc pa-id (cddr (c3d-get 'RAW *ci-source*))))
           (c3d-d6-box-p (cdr pa-row))
           (equal (c3d-get 'PATH pa-root) (list pa-id))
           (equal "BOX" (C3D_CI22_BOX_6 pa-id)))
    (progn
      (setq pa-axis (c3d-if-axis pa-j pa-poses))
      (if (equal (c3d-vlength pa-axis) 1.0 1.0e-10)
        (append (list (cons 'RAW-BOX (cdr pa-row))
                      (cons 'REF (c3d-g6-coordinate-ref pa-j "LINEAR"))
                      (cons 'AXIS (if (equal (c3d-get 'A pa-j) "WORLD")
                                    pa-axis (c3d-vscale pa-axis -1.0)))) pa-root)))))

(defun c3d-r8-config (pc-source pc-part / pc-m pc-ids pc-next pc-p pc-a pc-b pc-w pc-item)
  (setq pc-m (c3d-get 'MODEL pc-source) pc-ids (mapcar 'car (c3d-get 'PARTS pc-m))
        pc-p (c3d-get 'POSES pc-source))
  (if (and (= 2 (length pc-ids)) (member pc-part pc-ids)
           (= 2 (length (c3d-get 'JOINTS pc-m))) (not (c3d-get 'FIXED pc-m))
           (vl-every '(lambda (pc-rel) (equal "LIMIT" (c3d-get 'TYPE pc-rel))) (c3d-get 'RELATIONS pc-m))
           (setq pc-next (if (equal pc-part (car pc-ids)) (cadr pc-ids) (car pc-ids))
                 pc-a (c3d-r8-axis-body pc-part pc-m pc-p))
           (setq pc-b (c3d-r8-axis-body pc-next pc-m pc-p))
           (not (equal (c3d-get 'OWNER pc-a) (c3d-get 'OWNER pc-b)))
           (<= (c3d-vlength (c3d-vcross (c3d-get 'AXIS pc-a) (c3d-get 'AXIS pc-b))) 1.0e-12))
    (progn
      (foreach pc-item *ci-bodies*
        (if (not (c3d-get 'PART pc-item)) (setq pc-w (cons pc-item pc-w))))
      (if (= (+ 2 (length pc-w)) (length *ci-bodies*)) (list pc-a pc-b pc-w)))))

(defun c3d-r8-start (/ ps-a ps-b)
  (setq *r8-pair* nil *r8-detail* nil)
  (if (and (equal *ci-mode* "On") (c3d-r8-enabled-p))
    (if (setq *r8-pair* (c3d-r8-config (c3d-get 'LAST *sm-g6-state*) (c3d-get 'PART *c3d-ik-request*)))
      (progn
        (setq ps-a (c3d-get 'PART (car *r8-pair*)) ps-b (c3d-get 'PART (cadr *r8-pair*))
              *r8-detail* (list '(STATUS . "READY") (cons 'DRIVER ps-a) (cons 'FOLLOWER ps-b)))
        (princ (if (> *ci-margin* 0.0)
          "\n[C3DPUSH] 최소 간격이 양수여서 상대 부품을 밀지 않습니다."
          (strcat "\n[C3DPUSH] READY / " ps-a " → " ps-b " / 면 접촉 후 함께 이동, 후퇴 시 분리"))))
      (progn
        (setq *r8-detail* '((STATUS . "UNSUPPORTED")))
        (princ "\n[C3DPUSH] 대상 조건이 맞지 않아 밀기를 끕니다. 기존 간섭 검사를 유지합니다."))))
  *r8-pair*)

(defun c3d-r8-pose (pp-body pp-poses)
  (cdr (assoc (c3d-get 'PART pp-body) pp-poses)))

(defun c3d-r8-raw (pr-body pr-poses / pr-pose pr-base)
  (setq pr-pose (c3d-r8-pose pr-body pr-poses) pr-base (c3d-get 'BASE pr-body))
  (if (not (and pr-pose pr-base (equal (c3d-get 'ROTATION pr-pose) (c3d-get 'ROTATION pr-base))))
    (c3d-d6c-fail "PUSH_ROTATION_CHANGED"))
  (c3d-d6-shift (c3d-get 'RAW-BOX pr-body)
    (c3d-v- (c3d-get 'POSITION pr-pose) (c3d-get 'POSITION pr-base))))

(defun c3d-r8-slide (ps-body ps-from ps-to / ps-box)
  (setq ps-box (c3d-r7-box ps-body (c3d-r8-pose ps-body ps-from) (c3d-r8-pose ps-body ps-to)))
  (if (null ps-box) (c3d-d6c-fail "PUSH_SWEEP_INVALID"))
  (list (c3d-r8-raw ps-body ps-from) ps-box (c3d-get 'PATH ps-body)))

(defun c3d-r8-sign (ps-body ps-dir)
  (if (< (c3d-vdot (c3d-get 'AXIS ps-body) ps-dir) 0.0) -1.0 1.0))

;;; Intersect all accumulated coordinate limits, including reversed WORLD mates.
(defun c3d-r8-limit (pl-body pl-dir pl-last / pl-ref pl-q pl-pos pl-r pl-v pl-max)
  (setq pl-ref (c3d-get 'REF pl-body)
        pl-q (c3d-g6-coordinate-value pl-ref (c3d-get 'COORDINATES pl-last))
        pl-pos (> (c3d-r8-sign pl-body pl-dir) 0.0))
  (foreach pl-r (c3d-get 'RELATIONS (c3d-get 'MODEL pl-last))
    (if (and (equal "LIMIT" (c3d-get 'TYPE pl-r))
             (equal (c3d-get 'JOINT pl-ref) (c3d-get 'JOINT (c3d-get 'A pl-r)))
             (setq pl-v (c3d-get (if pl-pos 'UPPER 'LOWER) pl-r)))
      (progn
        (setq pl-v (max 0.0 (if pl-pos (- pl-v pl-q) (- pl-q pl-v))))
        (if (or (null pl-max) (< pl-v pl-max)) (setq pl-max pl-v)))))
  pl-max)

(defun c3d-r8-advance (pa-state pa-body pa-dir pa-len / pa-q pa-ref pa-p pa-table pa-pos)
  (if (= pa-len 0.0) pa-state
    (progn
      (setq pa-q (c3d-get 'COORDINATES pa-state) pa-ref (c3d-get 'REF pa-body)
            pa-table (c3d-get 'POSES pa-state) pa-p (c3d-r8-pose pa-body pa-table)
            pa-pos (c3d-v+ (c3d-get 'POSITION pa-p) (c3d-vscale pa-dir pa-len))
            pa-q (c3d-g6-coordinate-write pa-ref
              (+ (c3d-g6-coordinate-value pa-ref pa-q) (* (c3d-r8-sign pa-body pa-dir) pa-len)) pa-q))
      (c3d-put 'COORDINATES pa-q (c3d-put 'POSES
        (c3d-put (c3d-get 'PART pa-body) (c3d-g6-pose pa-pos (c3d-get 'ROTATION pa-p)) pa-table)
        pa-state)))))

(defun c3d-r8-safe (ps-a ps-b ps-from ps-to)
  (c3d-r8-separated (c3d-r8-raw ps-a ps-from) (c3d-r8-raw ps-b ps-from)
                    (c3d-r8-raw ps-a ps-to) (c3d-r8-raw ps-b ps-to)))

(defun c3d-r8-match (pm-ids pm-a pm-b / pm-paths)
  (setq pm-paths (list (c3d-get 'PATH pm-a) (c3d-get 'PATH pm-b)))
  (or (equal pm-ids pm-paths) (equal pm-ids (reverse pm-paths))))

;;; Re-establish the mutual face order on the verified scene. In the two
;;; phases the relative displacement grows monotonically, then stays fixed.
;;; Other bodies, including obstacles crossed between frames, stay in CI.
(defun c3d-r8-check (pk-from pk-to pk-phase / *r8-verified* pk-a pk-b pk-result)
  (if (and (boundp '*r8-pair*) *r8-pair* (equal *ci-mode* "On") (= *ci-margin* 0.0))
    (progn
      (setq pk-a (car *r8-pair*) pk-b (cadr *r8-pair*))
      (if (and (equal pk-phase "COMMIT")
               (not (and (equal "BOX" (C3D_CI22_BOX_6 (c3d-get 'ID pk-a)))
                         (equal "BOX" (C3D_CI22_BOX_6 (c3d-get 'ID pk-b))))))
        (c3d-d6c-fail "PUSH_SOURCE_CHANGED"))
      (if (not (c3d-r8-safe pk-a pk-b pk-from pk-to))
        (c3d-d6c-fail "PUSH_FACE_ORDER_INVALID"))
      (setq *r8-verified* (list (c3d-get 'PATH pk-a) (c3d-get 'PATH pk-b)))))
  (setq pk-result (c3d-ci-evaluate *ci-mode* *ci-margin* *ci-bodies* pk-from pk-to pk-phase))
  (if *r8-verified* (c3d-put 'SEPARATING-AXIS *r8-verified* pk-result) pk-result))

;;; Use a verified translation of the picked component. A different planner
;;; may be used when the model also contains a single-coordinate LIMIT.
(defun c3d-r8-request (pq-a pq-b pq-part pq-last pq-next /
    pq-p pq-q pq-v pq-u pq-ref pq-dist pq-step pq-len pq-dir)
  (setq pq-p (c3d-get 'POSES pq-last) pq-q (c3d-get 'POSES pq-next)
        pq-v (c3d-get 'COORDINATES pq-last) pq-u (c3d-get 'COORDINATES pq-next)
        pq-ref (c3d-get 'REF pq-a)
        pq-dist (- (c3d-g6-coordinate-value pq-ref pq-u) (c3d-g6-coordinate-value pq-ref pq-v))
        pq-step (c3d-v- (c3d-get 'POSITION (c3d-r8-pose pq-a pq-q))
                        (c3d-get 'POSITION (c3d-r8-pose pq-a pq-p)))
        pq-len (abs pq-dist)
        pq-dir (c3d-vscale (c3d-get 'AXIS pq-a) (if (< pq-dist 0.0) -1.0 1.0)))
  (if (and (equal pq-part (c3d-get 'PART pq-a)) (> pq-len 1.0e-9)
           (equal pq-step (c3d-vscale pq-dir pq-len) 1.0e-8)
           (equal (c3d-get 'ROTATION (c3d-r8-pose pq-a pq-p))
                  (c3d-get 'ROTATION (c3d-r8-pose pq-a pq-q)))
           (equal (c3d-r8-pose pq-b pq-p) (c3d-r8-pose pq-b pq-q))
           (equal (c3d-g6-coordinate-value (c3d-get 'REF pq-b) pq-v)
                  (c3d-g6-coordinate-value (c3d-get 'REF pq-b) pq-u)))
    (list pq-dir pq-len)))

(defun c3d-r8-result (pr-a pr-b pr-state pr-step / pr-pos pr-n)
  (setq pr-pos (c3d-get 'POSES pr-state) pr-n (c3d-get 'PUSH-FRAMES *r8-detail*))
  (append pr-step
    (list (cons 'DRIVER (c3d-get 'PART pr-a)) (cons 'FOLLOWER (c3d-get 'PART pr-b))
          (cons 'DRIVER-POS (c3d-get 'POSITION (c3d-r8-pose pr-a pr-pos)))
          (cons 'FOLLOWER-POS (c3d-get 'POSITION (c3d-r8-pose pr-b pr-pos)))
          (cons 'PUSH-FRAMES (+ (if pr-n pr-n 0) (if (> (c3d-get 'FOLLOW pr-step) 0.0) 1 0))))))

(defun c3d-r8-stop-report (pr-step / pr-hit)
  (if (setq pr-hit (c3d-get 'BISECTION pr-step))
    (list '(STATUS . "BOUND_HOLD") '(PHASE . "PREVIEW") '(MODE . "On")
          '(BOUND-SOURCE . "SWEPT_AABB") (cons 'CLEARANCE *ci-margin*)
          (cons 'PAIR (c3d-get 'PAIR pr-hit)) (cons 'REGION (c3d-get 'REGION pr-hit))
          (cons 'BISECTION pr-hit))))

;;; A partial step uses one atomic boundary presentation. Only a complete
;;; hold annotates the previous sequence without first issuing SHOW.
(defun c3d-r8-present (pp-a pp-b pp-next pp-step pp-dir /
    pp-poses pp-check pp-status pp-wall pp-reply pp-seq pp-output pp-marker)
  (setq pp-poses (c3d-get 'POSES pp-next)
        pp-status (c3d-get 'STATUS pp-step) pp-wall (c3d-r8-stop-report pp-step)
        pp-seq (1+ *c3d-pv-sequence*))
  (cond
    ((or (equal pp-status "BLOCKED") (<= (c3d-get 'DRIVE pp-step) 1.0e-9))
      (setq pp-reply (if pp-wall (c3d-alert-hold pp-wall nil nil nil nil)
                       (list "COLLISION_HOLD" (strcat "PUSH_" pp-status))))
      (if (not (equal (car pp-reply) "STOP"))
        (setq *r8-detail* (c3d-r8-result pp-a pp-b *c3d-pv-last*
          (c3d-put 'DRIVE 0.0 (c3d-put 'FOLLOW 0.0 pp-step)))))
      (list nil pp-reply pp-dir))
    ((not (equal "VALID" (c3d-get 'STATUS (c3d-g6-assembly-check
        (c3d-get 'MODEL pp-next) (c3d-get 'REV (c3d-get 'MODEL pp-next))
        pp-poses (c3d-get 'COORDINATES pp-next)))))
      (list nil '("COLLISION_HOLD" "PUSH_CONSTRAINT") pp-dir))
    (T
      (setq pp-check (c3d-r8-check (c3d-get 'POSES *c3d-pv-last*) pp-poses "PREVIEW")
            *ci-check* pp-check)
      (if (not (equal (c3d-get 'STATUS pp-check) "PASS"))
        (list nil (c3d-alert-hold pp-check pp-next nil nil nil) pp-dir)
        (progn
          (cond
            ((and pp-wall (setq pp-marker (c3d-alert-packet pp-wall)))
              (setq pp-output (c3d-r7-show pp-next pp-dir pp-wall pp-check pp-marker)))
            (pp-wall
              (setq pp-output (list nil (c3d-alert-hold pp-wall nil nil nil nil) pp-dir)))
            (T
              (c3d-pv-environment)
              (setq pp-output (list pp-next (c3d-r7-plain pp-poses)
                                    (if (equal pp-status "LIMIT") pp-dir)))))
          (if (equal (cadr pp-output) (list "PREVIEW_SHOWN" *c3d-jm-token* pp-seq))
            (setq *r8-detail* (c3d-r8-result pp-a pp-b pp-next pp-step)))
          pp-output)))))

(defun c3d-r8-preview (pw-next pw-part pw-local pw-request pw-plan /
    pw-a pw-b pw-from pw-to pw-move pw-dir pw-len pw-step pw-out pw-follow pw-drive pw-max)
  (cond
    ((not (and (boundp '*r8-pair*) *r8-pair* (equal *ci-mode* "On")))
      (c3d-r7-preview pw-next pw-part pw-local pw-request pw-plan))
    ((not (setq pw-a (car *r8-pair*) pw-b (cadr *r8-pair*)
                pw-move (c3d-r8-request pw-a pw-b pw-part *c3d-pv-last* pw-next)))
      (list nil '("COLLISION_HOLD" "PUSH_REQUEST_UNVERIFIED")))
    (T
      (setq pw-from (c3d-get 'POSES *c3d-pv-last*) pw-to (c3d-get 'POSES pw-next)
            pw-dir (car pw-move) pw-len (cadr pw-move)
            pw-max (c3d-r8-limit pw-a pw-dir *c3d-pv-last*)
            pw-step (c3d-r8-solve
              (c3d-r8-slide pw-a pw-from pw-to) (c3d-r8-slide pw-b pw-from pw-to)
              (caddr *r8-pair*) pw-dir (if pw-max (min pw-len pw-max) pw-len)
              *ci-margin* (c3d-r8-limit pw-b pw-dir *c3d-pv-last*) T)
            pw-drive (c3d-get 'DRIVE pw-step) pw-follow (c3d-get 'FOLLOW pw-step))
      (cond
        ((equal (c3d-get 'STATUS pw-step) "INPUT_CHANGED") (list nil '("STOP" "INPUT_CHANGED")))
        (T
          (if (and pw-max (>= pw-len pw-max) (= pw-drive pw-max)
                   (member (c3d-get 'STATUS pw-step) '("FREE" "PUSH" "CONTACT")))
            (setq pw-step (c3d-put 'STATUS "LIMIT" pw-step)))
          (setq pw-out (c3d-r8-advance (c3d-r8-advance *c3d-pv-last* pw-b pw-dir pw-follow)
                                       pw-a pw-dir pw-drive))
          ;; A last-bit subtraction at the contact face can round inward.
          ;; Back up the driver only, and prove the corrected order again.
          (if (and (> pw-drive 1.0e-8) (c3d-get 'ENTRY pw-step)
                   (not (c3d-r8-safe pw-a pw-b pw-from (c3d-get 'POSES pw-out))))
            (setq pw-drive (- pw-drive 1.0e-8)
                  pw-step (c3d-put 'DRIVE pw-drive (c3d-put 'ROUNDOFF-BACKOFF 1.0e-8 pw-step))
                  pw-out (c3d-r8-advance (c3d-r8-advance *c3d-pv-last* pw-b pw-dir pw-follow)
                                          pw-a pw-dir pw-drive)))
          (if (or (equal (c3d-get 'STATUS pw-step) "BLOCKED")
                  (c3d-r8-safe pw-a pw-b pw-from (c3d-get 'POSES pw-out)))
            (c3d-r8-present pw-a pw-b pw-out pw-step pw-dir)
            (list nil '("COLLISION_HOLD" "PUSH_FACE_ORDER_UNPROVEN") pw-dir)))))))
