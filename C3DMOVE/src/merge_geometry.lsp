;;; R13. A shared target has ONE displacement law in driver distance.
;;; Extend the R11 node (index entry ratio axis slide limit parent face-end)
;;; by a sorted list of all direct sources. Keep the first as legacy parent.
(defun c3d-r13g-test-stage (mg-label)
  (if (boundp '*c3d-r13-test-stage*) (setq *c3d-r13-test-stage* mg-label)))

(defun c3d-r13g-fanin (mg-sources mg-travel / mg-peak mg-src)
  (setq mg-peak 0)
  (foreach mg-src mg-sources
    (if (and mg-src (or (not mg-travel) (> (car mg-travel) 0.0)))
      (setq mg-peak (max mg-peak (length mg-src))))
    (if mg-travel (setq mg-travel (cdr mg-travel))))
  mg-peak)

(defun c3d-r13g-fanout (mg-sources mg-travel / mg-src mg-links)
  (foreach mg-src mg-sources
    (if (and mg-src (or (not mg-travel) (> (car mg-travel) 0.0)))
      (setq mg-links (append mg-src mg-links)))
    (if mg-travel (setq mg-travel (cdr mg-travel))))
  (c3d-r12g-fanout mg-links nil))

;;; Joining a newly found source never adds its rate to the target rate.
;;; Verify the complete velocity law, including possible accumulated drift,
;;; and take the shortest certified face span of ANY incoming edge.
(defun c3d-r13g-join (mg-node mg-edge mg-high / mg-p mg-src mg-front mg-end)
  (setq mg-p (nth 6 mg-edge))
  (cond
    ((or (not (c3d-d6-number-p (caddr mg-edge))) (<= (caddr mg-edge) 0.0)
         (not (nth 3 mg-edge))) nil)
    ((not mg-node) (append mg-edge (list (list mg-p))))
    ((and (equal (cadr mg-node) (cadr mg-edge) 1.0e-9)
          (equal (caddr mg-node) (caddr mg-edge) 1.0e-10)
          (equal (nth 3 mg-node) (nth 3 mg-edge) 1.0e-10)
          (<= (* (abs (- (cadr mg-node) (cadr mg-edge)))
                 (max (caddr mg-node) (caddr mg-edge))) 1.0e-8)
          (<= (c3d-vlength (c3d-v-
                 (c3d-vscale (nth 3 mg-node) (c3d-r11g-distance mg-node mg-high))
                 (c3d-vscale (nth 3 mg-edge) (c3d-r11g-distance mg-edge mg-high)))) 1.0e-8)
          (not (member mg-p (setq mg-src (nth 8 mg-node)))))
      (while (and mg-src (< (car mg-src) mg-p))
        (setq mg-front (cons (car mg-src) mg-front) mg-src (cdr mg-src)))
      (setq mg-src (append (reverse mg-front) (cons mg-p mg-src))
            mg-end (nth 7 mg-node))
      (if (and (nth 7 mg-edge) (or (not mg-end) (< (nth 7 mg-edge) mg-end)))
        (setq mg-end (nth 7 mg-edge)))
      (list (car mg-node) (cadr mg-node) (caddr mg-node) (nth 3 mg-node)
            (nth 4 mg-node) (nth 5 mg-node) (car mg-src) mg-end mg-src))))

;;; Select one earliest target. Discard later predictions for this target
;;; only: they assumed it was stationary. Actual cross contact is checked
;;; separately on both sides of each motion breakpoint.
(defun c3d-r13g-next (mg-pending mg-high / mg-e mg-best mg-at mg-node mg-rest mg-reason)
  (foreach mg-e mg-pending
    (if (and (<= (cadr mg-e) mg-high)
             (or (not mg-best) (< (cadr mg-e) mg-at)
                 (and (= (cadr mg-e) mg-at) (< (car mg-e) (car mg-best)))))
      (setq mg-best mg-e mg-at (cadr mg-e))))
  (if mg-best
    (progn
      (setq mg-node (c3d-r13g-join nil mg-best mg-high))
      (if (not mg-node) (setq mg-reason "UNSUPPORTED_CONTACT"))
      (foreach mg-e mg-pending
        (cond
          ((/= (car mg-e) (car mg-best)) (setq mg-rest (cons mg-e mg-rest)))
          ((and mg-node (/= (nth 6 mg-e) (nth 6 mg-best))
                (<= (cadr mg-e) mg-high) (equal (cadr mg-e) mg-at 1.0e-9)
                (not (setq mg-node (c3d-r13g-join mg-node mg-e mg-high))))
            (setq mg-reason "CONFLICTING_CONTACT"))))
      (list mg-at mg-node mg-rest mg-reason))))

;;; Equal-time zero-travel edges may point to an already discovered target.
;;; Emit every parent before its child, even when model order is reversed.
;;; A cycle cannot provide an independently verifiable transfer path.
(defun c3d-r13g-ordered (mg-active mg-drive / mg-count mg-node mg-done mg-best mg-ok)
  (setq mg-count 0 mg-ok T)
  (foreach mg-node mg-active
    (if (<= (cadr mg-node) mg-drive) (setq mg-count (1+ mg-count))))
  (while (and mg-ok (> mg-count 0))
    (setq mg-best nil)
    (foreach mg-node mg-active
      (if (and (<= (cadr mg-node) mg-drive) (not (assoc (car mg-node) mg-done))
               (or (not mg-best) (< (cadr mg-node) (cadr mg-best))
                   (and (= (cadr mg-node) (cadr mg-best)) (< (car mg-node) (car mg-best))))
               (or (not (nth 8 mg-node))
                   (vl-every '(lambda (mg-p) (assoc mg-p mg-done)) (nth 8 mg-node))))
        (setq mg-best mg-node)))
    (if mg-best (setq mg-done (cons mg-best mg-done) mg-count (1- mg-count))
      (setq mg-ok nil)))
  (if mg-ok (reverse mg-done)))

;;; Expand each producer once. Keep earlier producers' unclaimed events.
;;; Driver time is shared by every branch, individual limit and wall.
(defun c3d-r13g-plan (mg-slides mg-axes mg-dir mg-len mg-gap mg-limits mg-start /
    mg-room mg-high mg-state mg-face mg-active mg-parent mg-pending mg-target mg-i mg-prior
    mg-edge mg-joined mg-next mg-cap mg-reason)
  (setq mg-room (if (> (c3d-vdot mg-dir (car mg-axes)) 0.0) (caar mg-limits) (cadar mg-limits))
        mg-high (if mg-room (min mg-room mg-len) mg-len)
        mg-state (if (and mg-room (<= mg-room mg-len)) "LIMIT" "FREE")
        mg-active (list (list 0 0.0 1.0 mg-dir (car mg-slides) mg-room nil nil nil))
        mg-parent (if (= mg-gap 0.0) (car mg-active)))
  (while mg-parent
    (setq mg-i 0)
    (foreach mg-target mg-slides
      (if (and (not mg-reason) (/= mg-i 0) (/= mg-i (car mg-parent))
               (or (not (setq mg-prior (assoc mg-i mg-active)))
                   (= (cadr mg-prior) (cadr mg-parent)))
               (setq mg-edge (c3d-r11g-event mg-parent mg-i mg-target
                              (nth mg-i mg-axes) (nth mg-i mg-limits) mg-high)))
        (cond
          ((not mg-prior) (setq mg-pending (cons mg-edge mg-pending)))
          ((equal (cadr mg-edge) (cadr mg-prior) 1.0e-9)
            (if (setq mg-joined (c3d-r13g-join mg-prior mg-edge mg-high))
              (progn
                (setq mg-active (subst mg-joined mg-prior mg-active))
                (if (and (nth 7 mg-joined) (<= (nth 7 mg-joined) mg-high))
                  (setq mg-state "LIMIT" mg-high (nth 7 mg-joined) mg-face T)))
              (setq mg-state "BLOCKED" mg-high (cadr mg-prior) mg-reason "CONFLICTING_CONTACT")))))
      (setq mg-i (1+ mg-i)))
    (setq mg-parent nil)
    (cond
      (mg-reason nil)
      ((and mg-start (= 0 (rem (length mg-active) 4)) (> (c3d-g6af-elapsed mg-start) 150.0))
        (setq mg-state "BLOCKED" mg-high 0.0 mg-reason "TIME_BUDGET"))
      ((setq mg-next (c3d-r13g-next mg-pending mg-high))
        (setq mg-parent (cadr mg-next) mg-pending (caddr mg-next))
        (if (not mg-parent)
          ;; A wall strictly before this conflict can still clip the motion.
          (setq mg-state "BLOCKED" mg-high (car mg-next) mg-reason (nth 3 mg-next))
          (progn
            (setq mg-active (append mg-active (list mg-parent)))
            (if (not (equal mg-state "LIMIT"))
              (setq mg-state (if (or (< (cadr mg-parent) mg-high) (equal mg-state "PUSH"))
                                  "PUSH" "CONTACT")))
            (if (and (nth 5 mg-parent)
                     (<= (setq mg-cap (+ (cadr mg-parent) (/ (nth 5 mg-parent) (caddr mg-parent))))
                         mg-high))
              (setq mg-high mg-cap mg-state "LIMIT" mg-face nil))
            (if (and (nth 7 mg-parent) (<= (nth 7 mg-parent) mg-high))
              (setq mg-high (nth 7 mg-parent) mg-state "LIMIT" mg-face T))
            (if (> (c3d-r11g-distance mg-parent mg-high) 1.0e6)
              (setq mg-state "BLOCKED" mg-high 0.0 mg-reason "TRAVEL_BUDGET" mg-parent nil)))))))
  (list mg-state mg-high mg-active mg-face mg-reason))

;;; Check all independent pairs at their start, motion kink and end.
;;; Only actual incoming edges have a certified contact law. These are
;;; re-derived by graph validation, then checked with every pair at the
;;; rounded pose in the presenter, where a trim can correct a one-ulp error.
(defun c3d-r13g-cross-safe (mg-slides mg-active mg-drive /
    mg-i mg-slide mg-node mg-delta mg-sweep mg-row mg-rows mg-ok mg-other)
  (setq mg-i 0 mg-ok T)
  (foreach mg-slide mg-slides
    (setq mg-node (assoc mg-i mg-active)
          mg-delta (if mg-node (c3d-vscale (nth 3 mg-node) (c3d-r11g-distance mg-node mg-drive))
                     '(0.0 0.0 0.0))
          mg-sweep (c3d-r7-envelope (car mg-slide) mg-delta)
          mg-row (list mg-i mg-slide (c3d-r11-shift mg-slide mg-delta) mg-sweep mg-delta
                       (if (and mg-node (< (cadr mg-node) mg-drive)) (cadr mg-node))
                       (if mg-node (nth 8 mg-node))))
    (foreach mg-other mg-rows
      (if (and mg-ok (or (nth 5 mg-other) (nth 5 mg-row))
               (not (member mg-i (nth 6 mg-other)))
               (not (member (car mg-other) (nth 6 mg-row)))
               (<= (c3d-d6-gap mg-sweep (nth 3 mg-other)) 1.0e-7)
               (not (c3d-r11-pair mg-row mg-other mg-drive 0.0)))
        (setq mg-ok nil)))
    (setq mg-rows (cons mg-row mg-rows) mg-i (1+ mg-i)))
  mg-ok)

(defun c3d-r13-solve (mg-slides mg-walls mg-axes mg-dir mg-len mg-gap mg-limits mg-live /
    mg-start mg-state mg-drive mg-plan mg-active mg-jobs mg-stop mg-bracket mg-face mg-used
    mg-i mg-node mg-axis mg-dist mg-dirs mg-times mg-rates mg-parents mg-sources mg-reason)
  (setq mg-start (if mg-live (getvar "MILLISECS"))
        mg-state "BLOCKED" mg-drive 0.0 mg-reason "INVALID_GEOMETRY")
  (if (not mg-live) (c3d-r13g-test-stage "입력 형상 검사"))
  (if (c3d-r11g-valid mg-slides mg-walls mg-axes mg-dir mg-len mg-gap mg-limits)
    (progn
      (if (not mg-live) (c3d-r13g-test-stage "분기와 합류 접촉 계산"))
      (setq mg-plan (c3d-r13g-plan mg-slides mg-axes mg-dir mg-len mg-gap mg-limits mg-start)
            mg-state (car mg-plan) mg-drive (cadr mg-plan) mg-active (caddr mg-plan)
            mg-face (nth 3 mg-plan) mg-reason (nth 4 mg-plan))
      (if (not mg-live) (c3d-r13g-test-stage "정지 경계 계산"))
      (if (and (> mg-drive 0.0)
               (> (car (setq mg-jobs (c3d-r11g-jobs mg-plan mg-slides mg-walls mg-dir mg-gap))) 0))
        (setq mg-stop (c3d-r11g-stop mg-jobs mg-drive mg-start)
              mg-state (car mg-stop) mg-drive (cadr mg-stop)
              mg-bracket (caddr mg-stop) mg-face nil
              mg-reason (if (equal mg-state "BLOCKED") "BOUND_UNPROVEN")))
      (if (not mg-live) (c3d-r13g-test-stage "합류 순서와 부품 사이 간섭 검사"))
      (if (not (member mg-state '("BLOCKED" "INPUT_CHANGED")))
        (cond
          ((not (setq mg-used (c3d-r13g-ordered mg-active mg-drive)))
            (setq mg-state "BLOCKED" mg-reason "CYCLIC_CONTACT"))
          ((and (> mg-drive 0.0) (= mg-gap 0.0)
                (not (c3d-r13g-cross-safe mg-slides mg-used mg-drive)))
            (setq mg-state "BLOCKED" mg-reason "CROSS_CONTACT_UNPROVEN"))))))
  (if (not mg-live) (c3d-r13g-test-stage "부품별 이동량 정리"))
  (if (and mg-start (not (equal mg-state "INPUT_CHANGED")) (> (c3d-g6af-elapsed mg-start) 150.0))
    (setq mg-state "BLOCKED" mg-reason "TIME_BUDGET"))
  (if (member mg-state '("BLOCKED" "INPUT_CHANGED"))
    (setq mg-drive 0.0 mg-used (if mg-active (list (car mg-active))) mg-face nil mg-bracket nil))
  (setq mg-i 0)
  (if (and (c3d-d6-list-p mg-axes) (<= (length mg-axes) 16))
    (foreach mg-axis mg-axes
      (setq mg-node (assoc mg-i mg-used)
            mg-dist (cons (if mg-node (c3d-r11g-distance mg-node mg-drive) 0.0) mg-dist)
            mg-dirs (cons (if mg-node (nth 3 mg-node) mg-axis) mg-dirs)
            mg-times (cons (if mg-node (cadr mg-node)) mg-times)
            mg-rates (cons (if mg-node (caddr mg-node) 0.0) mg-rates)
            mg-parents (cons (if mg-node (nth 6 mg-node)) mg-parents)
            mg-sources (cons (if mg-node (nth 8 mg-node)) mg-sources)
            mg-i (1+ mg-i))))
  (list (cons 'STATUS mg-state) (cons 'DRIVE mg-drive)
        (cons 'DISTANCES (reverse mg-dist)) (cons 'DIRECTIONS (reverse mg-dirs))
        (cons 'ENTRIES (reverse mg-times)) (cons 'RATIOS (reverse mg-rates))
        (cons 'ORDER (mapcar 'car mg-used)) (cons 'PARENTS (reverse mg-parents))
        (cons 'SOURCES (reverse mg-sources))
        (cons 'FANIN (c3d-r13g-fanin mg-sources nil)) (cons 'FANOUT (c3d-r13g-fanout mg-sources nil))
        (cons 'FACE-LIMIT mg-face) (cons 'BISECTION mg-bracket) (cons 'BLOCK-REASON mg-reason)))
