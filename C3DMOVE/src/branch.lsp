;;; R12. Keep the selected slider first, and reuse the R11 WORLD scanner
;;; with its strict one-solid, one-owner and real support-plane checks.
(defun c3d-r12-active ()
  (and (boundp '*r12-branch*) *r12-branch*))

(defun c3d-r12-start (/ br-group)
  (setq *r12-branch* nil *r12-guard* nil br-group (c3d-r11-start))
  (if *r11-relay*
    (setq *r12-branch* *r11-relay* *r11-relay* nil
          *r12-guard* (list *ci-margin* (mapcar 'c3d-r9-key (car *r12-branch*))
                            (if (boundp '*c3d-ci-setting*) *c3d-ci-setting*))))
  br-group)

(defun c3d-r12-guard ()
  (if (and (or (c3d-r12-active) (and (boundp '*r12-guard*) *r12-guard*))
           (not (and (c3d-r12-active) (boundp '*r12-guard*) *r12-guard*
                     (equal *ci-mode* "On") (c3d-r8-enabled-p)
                     (equal *ci-margin* (car *r12-guard*))
                     (equal (mapcar 'c3d-r9-key (car *r12-branch*)) (cadr *r12-guard*))
                     (equal (if (boundp '*c3d-ci-setting*) *c3d-ci-setting*) (caddr *r12-guard*)))))
    (c3d-d6c-fail "BRANCH_MODE_CHANGED"))
  T)

;;; An edge in the planner is never permission to skip a CI check.
;;; Both bodies must belong to this assembly and pass the pair-specific
;;; proof for the actual displayed poses, margin and phase.
(defun c3d-r12-verify-pair (br-a br-b br-gap br-phase / br-keys)
  (and (c3d-r11-verify-pair br-a br-b br-gap br-phase)
       (or (not (c3d-r12-active))
           (and (setq br-keys (mapcar 'c3d-r9-key (car *r12-branch*)))
                (member (c3d-r9-key br-a) br-keys)
                (member (c3d-r9-key br-b) br-keys)))))

(defun c3d-r12-check-group (br-from br-to br-phase / *r11-relay*)
  (c3d-r12-guard)
  (setq *r11-relay* *r12-branch*)
  (c3d-r11-check br-from br-to br-phase))

(defun c3d-r12-check (br-from br-to br-phase)
  (if (c3d-r12-active)
    (c3d-r12-check-group br-from br-to br-phase)
    (c3d-r11-check br-from br-to br-phase)))

;;; Count a branch frame only after the native receipt and only if two or
;;; more children of the same parent moved. Keep session peaks on retreat.
(defun c3d-r12-result (br-a br-b br-state br-step / br-out br-peak br-frames)
  (setq br-out (c3d-r9-result br-a br-b br-state br-step))
  (if (c3d-r12-active)
    (progn
      (setq br-peak (max (c3d-r9-count 'MAX-FANOUT) (c3d-get 'FANOUT br-step))
            br-frames (c3d-r9-count 'BRANCH-FRAMES))
      (if (> (c3d-r12g-fanout (c3d-get 'PARENTS br-step) (c3d-get 'DISTANCES br-step)) 1)
        (setq br-frames (1+ br-frames)))
      (setq br-out (c3d-put 'TYPE (if (> br-peak 1) "BRANCH" "RELAY") br-out))
      (append br-out (list (cons 'MAX-FANOUT br-peak) (cons 'BRANCH-FRAMES br-frames))))
    br-out))

;;; For a rounding retry, reduce siblings by the same amount in driver
;;; units. Only an already validated, acyclic proposal reaches this helper.
(defun c3d-r12-level (br-i br-order br-parents / br-depth br-parent)
  (if (not br-parents)
    (c3d-g6-index-of br-i br-order)
    (if (member br-i br-order)
      (progn
        (setq br-depth 0)
        (while (and (< br-depth (length br-order)) (setq br-parent (nth br-i br-parents)))
          (setq br-depth (1+ br-depth) br-i br-parent))
        br-depth))))

;;; Reconstruct each claimed edge with its certified axis and support
;;; geometry. The arrival, ratio and signed direction must all agree.
;;; An absent parent, a cycle or a disconnected mover rejects the frame.
(defun c3d-r12-valid-tree (br-step br-slides br-axes br-dir br-len br-limits /
    br-order br-rates br-times br-dirs br-parents br-dist br-i br-nodes br-p br-parent
    br-event br-drive br-k br-ok)
  (setq br-order (c3d-get 'ORDER br-step) br-rates (c3d-get 'RATIOS br-step)
        br-times (c3d-get 'ENTRIES br-step) br-dirs (c3d-get 'DIRECTIONS br-step)
        br-parents (c3d-get 'PARENTS br-step) br-dist (c3d-get 'DISTANCES br-step)
        br-drive (c3d-get 'DRIVE br-step) br-k 0)
  (setq br-ok (and (c3d-r11-valid-step br-step br-axes br-dir br-len br-limits)
                   (= (length br-parents) (length br-slides) (length br-axes))
                   (null (car br-parents))
                   (equal (c3d-get 'FANOUT br-step) (c3d-r12g-fanout br-parents nil))))
  (setq br-nodes (list (list 0 0.0 1.0 br-dir (car br-slides) nil nil nil)))
  (foreach br-i (cdr br-order)
    (setq br-ok
      (and br-ok (= *ci-margin* 0.0)
           (eq (type (setq br-p (nth br-i br-parents))) 'INT)
           (setq br-parent (assoc br-p br-nodes))
           (setq br-event (c3d-r11g-event br-parent br-i (nth br-i br-slides)
                             (nth br-i br-axes) (nth br-i br-limits) br-len))
           (c3d-d6-number-p (caddr br-event)) (> (caddr br-event) 0.0)
           (equal (nth br-i br-times) (cadr br-event) 1.0e-9)
           (equal (nth br-i br-rates) (caddr br-event) 1.0e-10)
           (equal (nth br-i br-dirs) (nth 3 br-event) 1.0e-10)
           (or (null (nth 7 br-event)) (<= br-drive (+ (nth 7 br-event) 1.0e-9)))
           (equal (nth br-i br-dist) (c3d-r11g-distance br-event br-drive) 1.0e-8)))
    (if br-ok (setq br-nodes (cons br-event br-nodes))))
  (foreach br-p br-parents
    (if (not (assoc br-k br-nodes))
      (setq br-ok (and br-ok (null br-p) (null (nth br-k br-times))
                       (= 0.0 (nth br-k br-rates)) (= 0.0 (nth br-k br-dist)))))
    (setq br-k (1+ br-k)))
  br-ok)

;;; Bind the group only for this invocation of the existing atomic presenter.
;;; It verifies every close pair (including siblings) on all linear pieces,
;;; validates mates and requests one native receipt for the complete pose.
(defun c3d-r12-run (br-next br-part / *r11-relay* br-bodies br-move br-from br-dir br-len
                   br-slides br-axes br-limits br-step br-status)
  (setq *r11-relay* *r12-branch* br-bodies (car *r12-branch*))
  (cond
    ((not (equal *ci-mode* "On")) (list nil '("COLLISION_HOLD" "BRANCH_MODE_CHANGED")))
    ((not (setq br-move (c3d-r9-request br-bodies br-part *c3d-pv-last* br-next)))
      (list nil '("COLLISION_HOLD" "PUSH_REQUEST_UNVERIFIED")))
    (T
      (setq br-from (c3d-get 'POSES *c3d-pv-last*) br-dir (car br-move) br-len (cadr br-move)
            br-slides (mapcar '(lambda (br-b) (c3d-r11-slide br-b br-from)) br-bodies)
            br-axes (mapcar '(lambda (br-b) (c3d-get 'AXIS br-b)) br-bodies)
            br-limits (mapcar 'c3d-r11-limits br-bodies)
            br-step (c3d-r12-solve br-slides (cadr *r12-branch*) br-axes br-dir
                                  br-len *ci-margin* br-limits T)
            br-status (c3d-get 'STATUS br-step))
      (cond
        ((equal br-status "INPUT_CHANGED") (list nil '("STOP" "INPUT_CHANGED")))
        ((or (equal br-status "BLOCKED")
             (and (equal br-status "STOP") (= 0.0 (c3d-get 'DRIVE br-step)))
             (c3d-r12-valid-tree br-step br-slides br-axes br-dir br-len br-limits))
          (c3d-r11-present br-bodies br-dir br-step))
        (T (list nil '("COLLISION_HOLD" "BRANCH_STEP_UNVERIFIED") br-dir))))))

(defun c3d-r12-preview (br-next br-part br-local br-request br-plan)
  (c3d-r12-guard)
  (if (c3d-r12-active) (c3d-r12-run br-next br-part)
    (c3d-r11-preview br-next br-part br-local br-request br-plan)))
