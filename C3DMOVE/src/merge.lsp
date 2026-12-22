;;; R13. A single driver distance is shared by every simultaneous contact.
;;; Retain R8/R9 for pairs and small serial groups. For 4+ parallel boxes
;;; the same certified WORLD group can contain a split and a shared child.
(defun c3d-r13-parallel-p ()
  (and (boundp '*r9-chain*) *r9-chain* (= *ci-margin* 0.0)
       (<= 4 (length (car *r9-chain*)) 16)
       (vl-every '(lambda (mg-b)
          (member (mapcar 'abs (c3d-get 'AXIS mg-b))
                  '((1.0 0.0 0.0) (0.0 1.0 0.0) (0.0 0.0 1.0))))
         (car *r9-chain*))))

;;; A validated topological order bounds this non-recursive traversal.
;;; Longest path ensures that all incoming edges open on a trim retry.
(defun c3d-r13-level (mg-i mg-order mg-step / mg-src mg-idx mg-d mg-p mg-table)
  (if (not (setq mg-src (c3d-get 'SOURCES mg-step)))
    (c3d-r12-level mg-i mg-order (c3d-get 'PARENTS mg-step))
    (progn
      (while (and mg-order (not (assoc mg-i mg-table)))
        (setq mg-idx (car mg-order) mg-d 0 mg-order (cdr mg-order))
        (foreach mg-p (nth mg-idx mg-src)
          (setq mg-d (max mg-d (1+ (cdr (assoc mg-p mg-table))))))
        (setq mg-table (cons (cons mg-idx mg-d) mg-table)))
      (cdr (assoc mg-i mg-table)))))

;;; Require every claimed edge to be reproducible from the actual slider
;;; geometry. An omitted coincident parent is also a failed certificate.
(defun c3d-r13-replay (mg-nodes mg-src mg-i mg-slide mg-axis mg-limit mg-len
                       mg-drive mg-at mg-rate mg-dir mg-dist /
                       mg-ok mg-node mg-p mg-event mg-prev mg-seen)
  (setq mg-ok (and mg-src (c3d-d6-list-p mg-src) (<= (length mg-src) (length mg-nodes))
                   (c3d-d6-number-p mg-at) (c3d-d6-number-p mg-rate) (> mg-rate 0.0)))
  (if mg-ok
    (foreach mg-p mg-src
      (setq mg-ok (and mg-ok (eq (type mg-p) 'INT)
                       (or (null mg-prev) (> mg-p mg-prev)) (assoc mg-p mg-nodes))
            mg-prev mg-p)))
  (foreach mg-node mg-nodes
    (if mg-ok
      (progn
        (setq mg-p (car mg-node)
              mg-event (c3d-r11g-event mg-node mg-i mg-slide mg-axis mg-limit mg-len))
        (cond
          ((member mg-p mg-src)
            (setq mg-ok
              (and mg-event (equal (cadr mg-event) mg-at 1.0e-9)
                   (c3d-d6-number-p (caddr mg-event)) (> (caddr mg-event) 0.0)
                   (equal (caddr mg-event) mg-rate 1.0e-10)
                   (equal (nth 3 mg-event) mg-dir 1.0e-10)
                   (or (null (nth 7 mg-event)) (<= mg-drive (+ (nth 7 mg-event) 1.0e-9)))
                   (equal (c3d-r11g-distance mg-event mg-drive) mg-dist 1.0e-8)))
            (if (= mg-p (car mg-src)) (setq mg-seen mg-event)))
          ((and mg-event (c3d-d6-number-p (caddr mg-event))
                (equal (cadr mg-event) mg-at 1.0e-9))
            (setq mg-ok nil))))))
  (if mg-ok mg-seen))

;;; The parent indices in SOURCES correspond to PARTS, not the order in
;;; which AutoCAD returned objects. No edge is itself a collision waiver.
(defun c3d-r13-valid-graph (mg-step mg-slides mg-axes mg-dir mg-len mg-limits /
    mg-n mg-src mg-order mg-parents mg-rates mg-times mg-dirs mg-dist mg-drive mg-ok
    mg-nodes mg-i mg-row mg-event mg-j)
  (setq mg-n (length mg-slides) mg-src (c3d-get 'SOURCES mg-step)
        mg-order (c3d-get 'ORDER mg-step) mg-parents (c3d-get 'PARENTS mg-step)
        mg-rates (c3d-get 'RATIOS mg-step) mg-times (c3d-get 'ENTRIES mg-step)
        mg-dirs (c3d-get 'DIRECTIONS mg-step) mg-dist (c3d-get 'DISTANCES mg-step)
        mg-drive (c3d-get 'DRIVE mg-step) mg-j 0
        mg-ok (and (<= 3 mg-n 16) (= mg-n (length mg-axes))
          (vl-every 'c3d-d6-list-p
                    (list mg-src mg-order mg-parents mg-rates mg-times mg-dirs mg-dist))
          (= mg-n (length mg-src) (length mg-parents)) (null (car mg-src))
          (null (car mg-parents)) (c3d-r11-valid-step mg-step mg-axes mg-dir mg-len mg-limits)))
  (if mg-ok
    (progn
      (setq mg-nodes (list (list 0 0.0 1.0 mg-dir (car mg-slides) nil nil nil)))
      (foreach mg-i (cdr mg-order)
        (setq mg-ok (and mg-ok (= *ci-margin* 0.0) (setq mg-row (nth mg-i mg-src))
               (c3d-d6-list-p mg-row) (equal (car mg-row) (nth mg-i mg-parents))
               (setq mg-event (c3d-r13-replay mg-nodes mg-row mg-i (nth mg-i mg-slides)
                   (nth mg-i mg-axes) (nth mg-i mg-limits) mg-len mg-drive
                   (nth mg-i mg-times) (nth mg-i mg-rates) (nth mg-i mg-dirs) (nth mg-i mg-dist)))))
        (if mg-ok (setq mg-nodes (cons mg-event mg-nodes))))
      (foreach mg-row mg-src
        (if (not (assoc mg-j mg-nodes))
          (setq mg-ok (and mg-ok (null mg-row) (null (nth mg-j mg-parents))
                           (null (nth mg-j mg-times)) (= 0.0 (nth mg-j mg-rates))
                           (= 0.0 (nth mg-j mg-dist)))))
        (setq mg-j (1+ mg-j)))))
  (and mg-ok (equal (c3d-get 'FANIN mg-step) (c3d-r13g-fanin mg-src nil))
             (equal (c3d-get 'FANOUT mg-step) (c3d-r13g-fanout mg-src nil))))

;;; Only the presentation receipt or an idle hold may publish statistics.
;;; A contact reached at exactly zero residual travel is not a merge frame.
(defun c3d-r13-result (mg-a mg-b mg-state mg-step /
    mg-out mg-src mg-travel mg-maxin mg-maxout mg-branches mg-merges mg-mode)
  (if (not (c3d-r12-active))
    (c3d-r9-result mg-a mg-b mg-state mg-step)
    (progn
      (setq mg-out (c3d-r9-result mg-a mg-b mg-state mg-step)
            mg-src (c3d-get 'SOURCES mg-step) mg-travel (c3d-get 'DISTANCES mg-step)
            mg-maxin (max (c3d-r9-count 'MAX-FANIN) (c3d-get 'FANIN mg-step))
            mg-maxout (max (c3d-r9-count 'MAX-FANOUT) (c3d-get 'FANOUT mg-step))
            mg-branches (c3d-r9-count 'BRANCH-FRAMES) mg-merges (c3d-r9-count 'MERGE-FRAMES))
      (if (> (c3d-r13g-fanin mg-src mg-travel) 1) (setq mg-merges (1+ mg-merges)))
      (if (> (c3d-r13g-fanout mg-src mg-travel) 1) (setq mg-branches (1+ mg-branches)))
      (setq mg-mode (cond ((> mg-maxin 1) "MERGE") ((> mg-maxout 1) "BRANCH") (T "RELAY")))
      (append (c3d-put 'TYPE mg-mode mg-out)
        (list (cons 'MAX-FANIN mg-maxin) (cons 'MAX-FANOUT mg-maxout)
              (cons 'BRANCH-FRAMES mg-branches) (cons 'MERGE-FRAMES mg-merges))))))

;;; Every pose in the group is built from the same validated step. Keep the
;;; group dynamically scoped throughout swept checks, display and receipt.
(defun c3d-r13-run (mg-next mg-part / *r11-relay* mg-bodies mg-move mg-dir mg-len mg-from
                    mg-slides mg-axes mg-limits mg-step mg-status)
  (setq *r11-relay* *r12-branch* mg-bodies (car *r12-branch*))
  (cond
    ((not (equal *ci-mode* "On")) (list nil '("COLLISION_HOLD" "BRANCH_MODE_CHANGED")))
    ((not (setq mg-move (c3d-r9-request mg-bodies mg-part *c3d-pv-last* mg-next)))
      (list nil '("COLLISION_HOLD" "PUSH_REQUEST_UNVERIFIED")))
    (T
      (setq mg-dir (car mg-move) mg-len (cadr mg-move) mg-from (c3d-get 'POSES *c3d-pv-last*)
            mg-slides (mapcar '(lambda (mg-b) (c3d-r11-slide mg-b mg-from)) mg-bodies)
            mg-axes (mapcar '(lambda (mg-b) (c3d-get 'AXIS mg-b)) mg-bodies)
            mg-limits (mapcar 'c3d-r11-limits mg-bodies)
            mg-step (c3d-r13-solve mg-slides (cadr *r12-branch*) mg-axes mg-dir
                                    mg-len *ci-margin* mg-limits T)
            mg-status (c3d-get 'STATUS mg-step))
      (cond
        ((equal mg-status "INPUT_CHANGED") (list nil '("STOP" "INPUT_CHANGED")))
        ((or (and (equal mg-status "BLOCKED") (equal 0.0 (c3d-get 'DRIVE mg-step)))
             (c3d-r13-valid-graph mg-step mg-slides mg-axes mg-dir mg-len mg-limits))
          (c3d-r11-present mg-bodies mg-dir mg-step))
        (T (list nil '("COLLISION_HOLD" "MERGE_STEP_UNVERIFIED") mg-dir))))))

(defun c3d-r13-hold-text (mg-status mg-why)
  (cond
    ((equal mg-why "CONFLICTING_CONTACT")
      "PUSH_BLOCKED / CONFLICTING_CONTACT / 합류 부품에 요구되는 이동 방향이나 비율이 서로 다릅니다.")
    ((equal mg-why "CYCLIC_CONTACT")
      "PUSH_BLOCKED / CYCLIC_CONTACT / 접촉 경로가 순환합니다.")
    ((equal mg-why "UNSUPPORTED_CONTACT")
      "PUSH_BLOCKED / UNSUPPORTED_CONTACT / 접촉면과 이동축을 확인하세요.")
    (mg-why (strcat "PUSH_" mg-status " / " mg-why))
    (T (strcat "PUSH_" mg-status))))
