;;; Virtual example 09. The slopes lie on x + 2y = 40 and x + 2y = 50.
(defun c3d-wedge-demo-slide (wd-id wd-box wd-n wd-p wd-delta / wd-raw)
  (setq wd-raw (c3d-d6-shift wd-box wd-delta))
  (list wd-raw (c3d-d6-expand wd-raw (c3d-d6-roundoff wd-raw)) (list wd-id)
        (if wd-n (list "RAMP" wd-n (c3d-v+ wd-p wd-delta)))))

(defun c3d-wedge-demo-case (wd-a wd-b wd-walls wd-dir wd-axis wd-gap wd-len wd-maxa wd-maxb
                           wd-status wd-da wd-db / wd-answer wd-bound)
  (setq wd-answer (c3d-r10-solve wd-a wd-b wd-walls wd-dir wd-axis wd-gap wd-len wd-maxa wd-maxb nil)
        wd-bound (if (c3d-get 'FACE-LIMIT wd-answer) "STOP" wd-status))
  (and (equal wd-status (c3d-get 'STATUS wd-answer))
       (c3d-push-demo-distance (c3d-get 'DRIVE wd-answer) wd-da wd-bound)
       (c3d-push-demo-distance (c3d-get 'FOLLOW wd-answer) wd-db wd-bound)))

(defun c3d-wedge-demo (/ wd-x wd-y wd-left wd-down wd-zero wd-n wd-neg wd-rawa wd-rawb wd-a wd-b
                      wd-in wd-up wd-out wd-box wd-wall wd-tests wd-test wd-count)
  (setq wd-x '(1.0 0.0 0.0) wd-y '(0.0 1.0 0.0) wd-zero '(0.0 0.0 0.0)
        wd-left '(-1.0 0.0 0.0) wd-down '(0.0 -1.0 0.0)
        wd-n (c3d-vscale '(1.0 2.0 0.0) (/ 1.0 (sqrt 5.0))) wd-neg (c3d-vscale wd-n -1.0)
        wd-rawa '((0.0 0.0 0.0) (32.0 20.0 10.0)) wd-rawb '((22.0 10.0 0.0) (30.0 20.0 10.0))
        wd-a (c3d-wedge-demo-slide "A/1" wd-rawa wd-n '(0.0 20.0 0.0) wd-zero)
        wd-b (c3d-wedge-demo-slide "B/2" wd-rawb wd-neg '(22.0 14.0 0.0) wd-zero)
        wd-in (c3d-wedge-demo-slide "A/1" wd-rawa wd-n '(0.0 20.0 0.0) '(16.0 0.0 0.0))
        wd-up (c3d-wedge-demo-slide "B/2" wd-rawb wd-neg '(22.0 14.0 0.0) '(0.0 3.0 0.0))
        wd-out (c3d-wedge-demo-slide "B/2" wd-rawb wd-neg '(22.0 14.0 0.0) '(0.0 0.0 10.0))
        wd-box (c3d-wedge-demo-slide "B/2" '((22.0 14.0 0.0) (30.0 20.0 10.0)) nil nil wd-zero)
        wd-wall (c3d-push-demo-wall "C" '((22.0 25.0 0.0) (30.0 30.0 10.0)))
        wd-count 0 wd-tests (list
          (list "접촉 전 이동" wd-a wd-b wd-wall wd-x wd-y 0.0 6.0 nil nil "FREE" 6.0 0.0)
          (list "첫 접촉" wd-a wd-b wd-wall wd-x wd-y 0.0 10.0 nil nil "CONTACT" 10.0 0.0)
          (list "경사면을 따라 1 상승" wd-a wd-b wd-wall wd-x wd-y 0.0 12.0 nil nil "PUSH" 12.0 1.0)
          (list "경사면을 따라 3 상승" wd-a wd-b wd-wall wd-x wd-y 0.0 16.0 nil nil "PUSH" 16.0 3.0)
          (list "상단 벽 앞에서 정지" wd-a wd-b wd-wall wd-x wd-y 0.0 25.0 nil nil "STOP" 20.0 5.0)
          (list "경사면 사이의 간격 2 유지" wd-a wd-b wd-wall wd-x wd-y 2.0 15.0 nil nil
                "STOP" (- 10.0 (* 2.0 (sqrt 5.0))) 0.0)
          (list "후진 시 분리" wd-in wd-up wd-wall wd-left wd-y 0.0 6.0 nil nil "FREE" 6.0 0.0)
          (list "위에서 아래로 밀기" wd-b wd-a wd-wall wd-down wd-left 0.0 6.0 nil nil "PUSH" 6.0 2.0)
          (list "맞닿은 뒤 역방향 밀기" wd-up wd-in wd-wall wd-down wd-left 0.0 2.0 nil nil "PUSH" 2.0 4.0)
          (list "수평 이동 한도" wd-a wd-b wd-wall wd-x wd-y 0.0 18.0 12.0 nil "LIMIT" 12.0 1.0)
          (list "수직 이동 한도" wd-a wd-b wd-wall wd-x wd-y 0.0 18.0 nil 2.0 "LIMIT" 14.0 2.0)
          (list "경사면 끝에서 정지" wd-a wd-b nil wd-x wd-y 0.0 40.0 nil nil "LIMIT" 30.0 10.0)
          (list "상자 모서리 밀기" wd-a wd-box nil wd-x wd-y 0.0 14.0 nil nil "PUSH" 14.0 2.0)
          (list "폭이 겹치지 않으면 보류" wd-a wd-out nil wd-x wd-y 0.0 14.0 nil nil "BLOCKED" 0.0 0.0)))
  (foreach wd-test wd-tests
    (if (apply 'c3d-wedge-demo-case (cdr wd-test))
      (setq wd-count (1+ wd-count))
      (princ (strcat "\n검사 실패 / " (car wd-test)))))
  (strcat "\n[C3DWEDGETEST] 가상 경사면 밀기 검사 " (itoa wd-count) "/"
          (itoa (length wd-tests)) " 통과"))

(defun c:C3DWEDGETEST (/ *dc-error* wd-result)
  (setq wd-result (vl-catch-all-apply 'c3d-wedge-demo nil))
  (princ (if (vl-catch-all-error-p wd-result)
    (strcat "\n[C3DWEDGETEST] 가상 경사면 밀기 검사 중단 / "
      (if *dc-error* *dc-error* (vl-catch-all-error-message wd-result)))
    wd-result))
  (princ))
