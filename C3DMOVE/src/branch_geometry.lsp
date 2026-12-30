;;; R12. A contact tree is rooted at the selected WORLD slider. Nodes use
;;; the R11 format (index entry ratio signed-axis slide limit parent face-end).
;;; Entries stay in driver distance, even after several changes of direction.

;;; Only C3DBRANCHTEST binds this trace. A live move keeps no test state.
(defun c3d-r12g-test-stage (bg-label)
  (if (boundp '*c3d-r12-test-stage*) (setq *c3d-r12-test-stage* bg-label)))

;;; Keep all earlier producers' pending contacts. Collect an entire wave of
;;; equal-time arrivals before expanding any new child, so the order of the
;;; model cannot turn a genuine split into an artificial serial transfer.
(defun c3d-r12g-wave (bg-pending bg-active bg-high bg-n /
    bg-event bg-at bg-set bg-other bg-i bg-group bg-bad)
  (foreach bg-event bg-pending
    (if (and (not (assoc (car bg-event) bg-active)) (<= (cadr bg-event) bg-high)
             (or (null bg-at) (< (cadr bg-event) bg-at)))
      (setq bg-at (cadr bg-event))))
  (if bg-at
    (progn
      (foreach bg-event bg-pending
        (if (and (= (cadr bg-event) bg-at) (not (assoc (car bg-event) bg-active)))
          (if (or (assoc (car bg-event) bg-set)
                  (not (c3d-d6-number-p (caddr bg-event))) (<= (caddr bg-event) 0.0))
            (setq bg-bad T)
            (setq bg-set (cons bg-event bg-set)))))
      ;; Distinct targets may move together. A common target claimed by
      ;; two parents at the same instant has no unambiguous transfer law.
      (foreach bg-event bg-pending
        (if (and (<= (cadr bg-event) bg-high)
                 (equal (cadr bg-event) bg-at 1.0e-9)
                 (setq bg-other (assoc (car bg-event) bg-set))
                 (/= (nth 6 bg-other) (nth 6 bg-event)))
          (setq bg-bad T)))
      (setq bg-i bg-n)
      (repeat bg-n
        (setq bg-i (1- bg-i))
        (if (setq bg-event (assoc bg-i bg-set)) (setq bg-group (cons bg-event bg-group))))
      (list bg-at (if (not bg-bad) bg-group)))))

(defun c3d-r12g-plan (bg-slides bg-axes bg-dir bg-len bg-gap bg-limits /
    bg-room bg-state bg-high bg-face bg-active bg-new bg-parent bg-i bg-target
    bg-event bg-pending bg-wave bg-cap bg-node)
  (setq bg-room (if (> (c3d-vdot bg-dir (car bg-axes)) 0.0) (caar bg-limits) (cadar bg-limits))
        bg-state (if (and bg-room (<= bg-room bg-len)) "LIMIT" "FREE")
        bg-high (if bg-room (min bg-room bg-len) bg-len)
        bg-active (list (list 0 0.0 1.0 bg-dir (car bg-slides) bg-room nil nil))
        bg-new (if (= bg-gap 0.0) bg-active))
  (while bg-new
    (foreach bg-parent bg-new
      (setq bg-i 0)
      (foreach bg-target bg-slides
        (if (and (not (assoc bg-i bg-active))
                 (setq bg-event (c3d-r11g-event bg-parent bg-i bg-target
                     (nth bg-i bg-axes) (nth bg-i bg-limits) bg-high)))
          (setq bg-pending (cons bg-event bg-pending)))
        (setq bg-i (1+ bg-i))))
    (setq bg-wave (c3d-r12g-wave bg-pending bg-active bg-high (length bg-slides))
          bg-new (if bg-wave (cadr bg-wave)))
    (cond
      ((null bg-wave) nil)
      ((null bg-new)
        ;; A wall already ahead of any mover may precede the ambiguity.
        (setq bg-state "BLOCKED" bg-high (car bg-wave)))
      (T
        (setq bg-active (append bg-active bg-new))
        (if (not (equal bg-state "LIMIT"))
          (setq bg-state (if (or (< (car bg-wave) bg-high) (equal bg-state "PUSH"))
                             "PUSH" "CONTACT")))
        ;; A single driver time controls all siblings. The first local
        ;; travel limit or end of a ramp stops the whole tree.
        (foreach bg-node bg-new
          (if (and (nth 5 bg-node)
                   (<= (setq bg-cap (+ (cadr bg-node) (/ (nth 5 bg-node) (caddr bg-node)))) bg-high))
            (setq bg-high bg-cap bg-state "LIMIT" bg-face nil))
          (if (and (nth 7 bg-node) (<= (nth 7 bg-node) bg-high))
            (setq bg-high (nth 7 bg-node) bg-state "LIMIT" bg-face T)))
        (if (vl-some '(lambda (bg-n) (> (c3d-r11g-distance bg-n bg-high) 1.0e6)) bg-new)
          (setq bg-state "BLOCKED" bg-high 0.0 bg-new nil)))))
  (list bg-state bg-high bg-active bg-face))

;;; Check independent branches against one another as well as the still
;;; sliders. No displacement on a parent edge confers a collision exemption
;;; to another pair. Split each check where the second body begins moving.
(defun c3d-r12g-cross-safe (bg-slides bg-active bg-drive /
    bg-i bg-slide bg-node bg-delta bg-sweep bg-row bg-rows bg-ok bg-other)
  (setq bg-i 0 bg-ok T)
  (foreach bg-slide bg-slides
    ;; Inactive slides have no parent node. Keep their stationary geometry
    ;; in the pair checks without indexing an absent contact record.
    (setq bg-node (assoc bg-i bg-active)
          bg-delta (if bg-node (c3d-vscale (nth 3 bg-node) (c3d-r11g-distance bg-node bg-drive))
                     '(0.0 0.0 0.0))
          bg-sweep (c3d-r7-envelope (car bg-slide) bg-delta)
          bg-row (list bg-i bg-slide (c3d-r11-shift bg-slide bg-delta) bg-sweep bg-delta
                       (if (and bg-node (< (cadr bg-node) bg-drive)) (cadr bg-node))
                       (if bg-node (nth 6 bg-node))))
    (foreach bg-other bg-rows
      (if (and bg-ok (or (nth 5 bg-other) (nth 5 bg-row))
               (not (equal (nth 6 bg-other) bg-i))
               (not (equal (nth 6 bg-row) (car bg-other)))
               (<= (c3d-d6-gap bg-sweep (nth 3 bg-other)) 1.0e-7)
               (not (c3d-r11-pair bg-row bg-other bg-drive 0.0)))
        (setq bg-ok nil)))
    (setq bg-rows (cons bg-row bg-rows) bg-i (1+ bg-i)))
  bg-ok)

;;; Count either all reached children or just children that actually moved.
(defun c3d-r12g-fanout (bg-parents bg-travel / bg-peak bg-parent bg-v bg-counts bg-count)
  (setq bg-peak 0)
  (foreach bg-parent bg-parents
    (if (and bg-parent (or (not bg-travel) (> (car bg-travel) 0.0)))
      (progn
        (setq bg-v (assoc bg-parent bg-counts)
              bg-count (if bg-v (1+ (cdr bg-v)) 1)
              bg-counts (cons (cons bg-parent bg-count) bg-counts)
              bg-peak (max bg-peak bg-count))))
    (if bg-travel (setq bg-travel (cdr bg-travel))))
  bg-peak)

(defun c3d-r12-solve (bg-slides bg-walls bg-axes bg-dir bg-len bg-gap bg-limits bg-live /
    bg-start bg-state bg-drive bg-plan bg-active bg-jobs bg-stop bg-bracket bg-face bg-used
    bg-order bg-i bg-node bg-axis bg-dist bg-dirs bg-times bg-rates bg-parents bg-reason)
  (setq bg-start (if bg-live (getvar "MILLISECS"))
        bg-state "BLOCKED" bg-drive 0.0 bg-reason "INVALID_GEOMETRY")
  (if (not bg-live) (c3d-r12g-test-stage "입력 형상 검사"))
  (if (c3d-r11g-valid bg-slides bg-walls bg-axes bg-dir bg-len bg-gap bg-limits)
    (progn
      (if (not bg-live) (c3d-r12g-test-stage "분기 접촉 계산"))
      (setq bg-plan (c3d-r12g-plan bg-slides bg-axes bg-dir bg-len bg-gap bg-limits)
            bg-state (car bg-plan) bg-drive (cadr bg-plan) bg-active (caddr bg-plan)
            bg-face (nth 3 bg-plan)
            bg-reason (if (equal bg-state "BLOCKED") "AMBIGUOUS_OR_UNSUPPORTED_CONTACT"))
      (if (not bg-live) (c3d-r12g-test-stage "정지 경계 계산"))
      (if (and (> bg-drive 0.0)
               (> (car (setq bg-jobs (c3d-r11g-jobs bg-plan bg-slides bg-walls bg-dir bg-gap))) 0))
        (setq bg-stop (c3d-r11g-stop bg-jobs bg-drive bg-start)
              bg-state (car bg-stop) bg-drive (cadr bg-stop)
              bg-bracket (caddr bg-stop) bg-face nil
              bg-reason (if (equal bg-state "BLOCKED") "BOUND_UNPROVEN")))
      (if (not bg-live) (c3d-r12g-test-stage "분기 사이 간섭 검사"))
      (if (and (> bg-drive 0.0) (= bg-gap 0.0) (not (equal bg-state "BLOCKED"))
               (not (c3d-r12g-cross-safe bg-slides bg-active bg-drive)))
        (setq bg-state "BLOCKED" bg-reason "CROSS_CONTACT_UNPROVEN"))))
  (if (not bg-live) (c3d-r12g-test-stage "부품별 이동량 정리"))
  (if (and bg-start (not (equal bg-state "INPUT_CHANGED")) (> (c3d-g6af-elapsed bg-start) 150.0))
    (setq bg-state "BLOCKED" bg-reason "TIME_BUDGET"))
  (if (member bg-state '("BLOCKED" "INPUT_CHANGED"))
    (setq bg-drive 0.0 bg-active (if bg-active (list (car bg-active))) bg-face nil bg-bracket nil))
  (foreach bg-node bg-active
    (if (<= (cadr bg-node) bg-drive)
      (setq bg-used (cons bg-node bg-used) bg-order (cons (car bg-node) bg-order))))
  (setq bg-i 0)
  (if (and (c3d-d6-list-p bg-axes) (<= (length bg-axes) 16))
    (foreach bg-axis bg-axes
      (setq bg-node (assoc bg-i bg-used)
            bg-dist (cons (if bg-node (c3d-r11g-distance bg-node bg-drive) 0.0) bg-dist)
            bg-dirs (cons (if bg-node (nth 3 bg-node) bg-axis) bg-dirs)
            bg-times (cons (if bg-node (cadr bg-node)) bg-times)
            bg-rates (cons (if bg-node (caddr bg-node) 0.0) bg-rates)
            bg-parents (cons (if bg-node (nth 6 bg-node)) bg-parents) bg-i (1+ bg-i))))
  (list (cons 'STATUS bg-state) (cons 'DRIVE bg-drive)
        (cons 'DISTANCES (reverse bg-dist)) (cons 'DIRECTIONS (reverse bg-dirs))
        (cons 'ENTRIES (reverse bg-times)) (cons 'RATIOS (reverse bg-rates))
        (cons 'ORDER (reverse bg-order)) (cons 'PARENTS (reverse bg-parents))
        (cons 'FANOUT (c3d-r12g-fanout bg-parents nil))
        (cons 'FACE-LIMIT bg-face) (cons 'BISECTION bg-bracket) (cons 'BLOCK-REASON bg-reason)))
