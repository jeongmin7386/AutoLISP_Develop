;;; WCS display hints only. A box is neither a contact patch nor a new verdict.
(defun c3d-alert-fields-p (ag-data / ag-field ag-keys ag-ok)
  (if (and ag-data (c3d-d6-list-p ag-data))
    (progn
      (setq ag-ok T)
      (foreach ag-field ag-data
        (if (or (atom ag-field) (not (eq (type (car ag-field)) 'SYM))
                (member (car ag-field) ag-keys))
          (setq ag-ok nil)
          (setq ag-keys (cons (car ag-field) ag-keys))))
      ag-ok)))

(defun c3d-alert-path-p (ag-path)
  (and ag-path (c3d-d6-list-p ag-path)
       (vl-every '(lambda (ag-id) (and (eq (type ag-id) 'STR) (> (strlen ag-id) 0))) ag-path)))

;;; Match the entire instance path, including every nested insert. The 2022
;;; bridge uses a single slash-delimited string inside each path list.
(defun c3d-alert-match (ag-pair ag-rows / ag-row ag-path ag-a ag-b ag-ok)
  (setq ag-ok (and (c3d-d6-list-p ag-pair) (= (length ag-pair) 2)
                   (not (equal (car ag-pair) (cadr ag-pair)))
                   (vl-every 'c3d-alert-path-p ag-pair) (c3d-d6-list-p ag-rows)))
  (while (and ag-ok ag-rows)
    (setq ag-row (car ag-rows) ag-rows (cdr ag-rows))
    (cond
      ((not (and (c3d-d6-list-p ag-row) (= (length ag-row) 3)
                 (c3d-alert-fields-p (car ag-row))
                 (c3d-alert-path-p (setq ag-path (c3d-get 'PATH (car ag-row))))))
        (setq ag-ok nil))
      ((equal ag-path (car ag-pair)) (if ag-a (setq ag-ok nil) (setq ag-a ag-row)))
      ((equal ag-path (cadr ag-pair)) (if ag-b (setq ag-ok nil) (setq ag-b ag-row)))))
  (if (and ag-ok ag-a ag-b) (list ag-a ag-b)))

(defun c3d-alert-row-p (ag-row / ag-end ag-sweep)
  (setq ag-end (c3d-get 'BOX (car ag-row)) ag-sweep (caddr ag-row))
  (and (member (cadr ag-row) '(nil T)) (c3d-d6-box-p ag-end) (c3d-d6-box-p ag-sweep)
       (equal ag-sweep (if (cadr ag-row) (c3d-d6-enclose (append ag-end ag-sweep)) ag-end))))

;;; A single translated axis can identify the entry face of a stationary
;;; obstacle crossed completely in one step. Do not infer it from arc padding.
(defun c3d-alert-entry (ag-lo ag-hi ag-slo ag-shi ag-left ag-right / ag-width)
  (setq ag-width (- (+ 0.0 ag-hi) ag-lo))
  (cond
    ((and (> ag-lo ag-right) (<= (+ ag-slo ag-width) ag-left)) ag-left)
    ((and (< ag-hi ag-left) (>= (- (+ 0.0 ag-shi) ag-width) ag-right)) ag-right)))

(defun c3d-alert-focus (ag-end ag-sweep ag-stop / ag-eq ag-count ag-pad)
  ;; The two endpoints may have slightly different transform roundoff pads.
  (setq ag-count 0 ag-pad (* 2.0 (c3d-d6-roundoff ag-sweep)))
  (foreach ag-eq (mapcar '(lambda (u v) (equal u v ag-pad))
                          (apply 'append ag-end) (apply 'append ag-sweep))
    (if (not ag-eq) (setq ag-count (1+ ag-count))))
  (if (= ag-count 1)
    (mapcar 'c3d-alert-entry (car ag-end) (cadr ag-end) (car ag-sweep)
                             (cadr ag-sweep) (car ag-stop) (cadr ag-stop))))

(defun c3d-alert-region (ag-report ag-rows / ag-status ag-match ag-margin ag-a ag-b
    ag-left ag-right ag-x ag-y ag-gap ag-kind ag-focus ag-low ag-high)
  (if (and (c3d-alert-fields-p ag-report)
           (member (setq ag-status (c3d-get 'STATUS ag-report)) '("INTERFERENCE" "BOUND_HOLD"))
           (setq ag-match (c3d-alert-match (c3d-get 'PAIR ag-report) ag-rows))
           (vl-every 'c3d-alert-row-p ag-match))
    (progn
      (setq ag-a (car ag-match) ag-b (cadr ag-match)
            ag-left (c3d-get 'BOX (car ag-a)) ag-right (c3d-get 'BOX (car ag-b))
            ag-x (caddr ag-a) ag-y (caddr ag-b) ag-gap (c3d-d6-gap ag-left ag-right)
            ag-margin (c3d-get 'CLEARANCE ag-report))
      (cond
        ((equal ag-status "INTERFERENCE") (if (= ag-gap 0.0) (setq ag-kind "OVERLAP")))
        ((and (c3d-d6-number-p ag-margin) (>= ag-margin 0.0))
          (cond
            ((<= ag-gap ag-margin) (setq ag-kind "GAP"))
            ((<= (c3d-d6-gap ag-x ag-y) ag-margin)
              (setq ag-kind "SWEEP" ag-focus
                (cond ((not (cadr ag-b)) (c3d-alert-focus ag-left ag-x ag-right))
                      ((not (cadr ag-a)) (c3d-alert-focus ag-right ag-y ag-left)))
                ag-left ag-x ag-right ag-y)))))
      (if ag-kind
        (progn
          ;; Sorting the two facing limits per axis gives the gap on separated
          ;; axes and the common interval on overlapping or touching axes.
          (setq ag-low (mapcar 'max (car ag-left) (car ag-right))
                ag-high (mapcar 'min (cadr ag-left) (cadr ag-right)))
          (if ag-focus
            (setq ag-low (mapcar '(lambda (p v) (if p p v)) ag-focus ag-low)
                  ag-high (mapcar '(lambda (p v) (if p p v)) ag-focus ag-high)))
          (list (cons 'BOX (c3d-d6-enclose (list ag-low ag-high))) (cons 'KIND ag-kind)))))))
