;;; R7. The collision engine owns the verdict. Reuse its rows for an
;;; approximate WCS region on a rejected preview, never for a commit.
(defun c3d-alert-assess (al-mode al-margin al-rows al-phase / al-report al-region)
  (setq al-report (c3d-ci-assess al-mode al-margin al-rows al-phase))
  (if (and (equal al-phase "PREVIEW")
           (member (c3d-get 'STATUS al-report) '("BOUND_HOLD" "INTERFERENCE")))
    (progn
      (setq al-region (vl-catch-all-apply 'c3d-alert-region (list al-report al-rows)))
      (if (not (vl-catch-all-error-p al-region))
        (setq al-report (c3d-put 'REGION al-region al-report)))))
  al-report)

;;; A CI22 PATH contains one string, including all nested insert handles.
;;; Do not discard the parent path by taking just the final leaf handle.
(defun c3d-alert-id (al-path)
  (if (and (c3d-d6-list-p al-path) (= 1 (length al-path))
           (eq (type (car al-path)) 'STR) (> (strlen (car al-path)) 0))
    (car al-path)))

(defun c3d-alert-packet (al-report / al-pair al-a al-b al-box al-kind)
  (setq al-kind (c3d-get 'STATUS al-report)
        al-pair (c3d-get 'PAIR al-report)
        al-box (c3d-get 'BOX (c3d-get 'REGION al-report)))
  (if (and (equal (c3d-get 'PHASE al-report) "PREVIEW")
           (member al-kind '("BOUND_HOLD" "INTERFERENCE"))
           (c3d-d6-list-p al-pair) (= (length al-pair) 2)
           (setq al-a (c3d-alert-id (car al-pair)))
           (setq al-b (c3d-alert-id (cadr al-pair)))
           (not (equal al-a al-b))
           (c3d-d6-box-p al-box)
           (vl-every '(lambda (al-value) (<= (abs al-value) 1.0e12))
             (append (car al-box) (cadr al-box))))
    (append (list al-kind al-a al-b) (car al-box) (cadr al-box))))

;;; An alert is tied to the LAST acknowledged display serial, including
;;; zero. It may neither display the rejected pose nor issue a show receipt.
(defun c3d-alert-hold (al-report al-next al-part al-local al-request /
    al-packet al-ack al-state al-view al-marker)
  (setq al-view (vl-catch-all-apply 'c3d-alert-target
                  (list al-report al-next al-part al-local al-request)))
  (cond
    ((and (not (vl-catch-all-error-p al-view)) al-view) (setq al-marker "TARGET"))
    (T (setq al-view al-report al-marker
         (if (equal (c3d-get 'STATUS al-report) "INTERFERENCE") "STEP" "BOUND"))))
  (setq al-packet (c3d-alert-packet al-view)
        al-ack (c3d-jm-native 'C3D_PV_ALERT_17
          (append (list *c3d-jm-token* *c3d-pv-sequence* *c3d-jm-mask*)
            (if al-packet al-packet '("CLEAR" "-" "-" 0.0 0.0 0.0 0.0 0.0 0.0)))))
  (cond
    ((equal al-ack (list "ALERT_SHOWN" *c3d-jm-token* *c3d-pv-sequence*))
      (setq al-state (if al-packet "SHOWN" "NO_REGION")))
    ((equal al-ack (list "ALERT_UNAVAILABLE" *c3d-jm-token* *c3d-pv-sequence*))
      (setq al-state "UNAVAILABLE"))
    ((equal al-ack '("STOP" "INPUT_CHANGED"))
      (setq al-state "INPUT_CHANGED"))
    ((equal (car al-ack) "CANCEL")
      (c3d-d6c-fail (strcat "JOG_INPUT_CANCEL: " (vl-princ-to-string al-ack))))
    (T (c3d-d6c-fail (strcat "ALERT_RECEIPT_INVALID / " (vl-princ-to-string al-ack)))))
  (if (equal (c3d-get 'BOUND-SOURCE al-report) "BOUND_MODEL")
    (setq *ci-model-pair* (c3d-get 'PAIR al-report)))
  (setq *ci-hold* (c3d-put 'ALERT al-state
    (c3d-put 'MARKER al-marker (c3d-put 'MARKER-REGION (c3d-get 'REGION al-view) al-report))))
  (if (equal al-state "INPUT_CHANGED")
    '("STOP" "INPUT_CHANGED")
    (list "COLLISION_HOLD"
      (strcat (c3d-ci-reason al-report)
        (cond ((not (equal al-state "SHOWN")) " / 강조 표시 불가")
              ((equal al-marker "TARGET") " / 노랑 / 마우스 요청 위치에서 체적 간섭 확인, 이동 미적용")
              (T ""))))))
