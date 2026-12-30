;;; Synthetic example 10. Two inclines transfer X to Y, then Y to X.
;;; All dimensions and expected distances are in drawing units.
(defun c3d-relay-demo-case (rd-parts rd-walls rd-axes rd-dir rd-len rd-gap rd-limits rd-status rd-want
                           / rd-r rd-dist)
  (if (null rd-limits) (setq rd-limits (mapcar '(lambda (rd-s) '(nil nil)) rd-parts)))
  (setq rd-r (c3d-r11-solve rd-parts rd-walls rd-axes rd-dir rd-len rd-gap rd-limits nil)
        rd-dist (c3d-get 'DISTANCES rd-r))
  (and (equal rd-status (c3d-get 'STATUS rd-r)) (= (length rd-dist) (length rd-want))
       (equal (car rd-dist) (c3d-get 'DRIVE rd-r))
       (vl-every '(lambda (rd-d rd-w) (c3d-push-demo-distance rd-d rd-w rd-status))
         rd-dist rd-want)))

(defun c3d-relay-demo (/ rd-x rd-y rd-back rd-down rd-o rd-n rd-m rd-a rd-b rd-c rd-abc
    rd-rev rd-mid rd-raised rd-four rd-axes rd-wall rd-split rd-test rd-tests rd-count)
  (setq rd-x '(1.0 0.0 0.0) rd-y '(0.0 1.0 0.0) rd-o '(0.0 0.0 0.0)
        rd-back '(-1.0 0.0 0.0) rd-down '(0.0 -1.0 0.0)
        rd-n (c3d-vscale '(1.0 2.0 0.0) (/ 1.0 (sqrt 5.0)))
        rd-m (c3d-vscale '(-1.0 -1.0 0.0) (/ 1.0 (sqrt 2.0)))
        rd-a (c3d-wedge-demo-slide "A/1" '((0.0 0.0 0.0) (32.0 20.0 10.0)) rd-n '(0.0 20.0 0.0) rd-o)
        rd-b (c3d-wedge-demo-slide "B/2" '((26.0 12.0 0.0) (34.0 32.0 10.0)) nil nil rd-o)
        rd-c (c3d-wedge-demo-slide "C/3" '((24.0 24.0 0.0) (45.0 48.0 10.0)) rd-m '(24.0 45.0 0.0) rd-o)
        rd-abc (list rd-a rd-b rd-c) rd-axes (list rd-x rd-y rd-x)
        rd-wall (c3d-push-demo-wall "D" '((48.0 26.0 0.0) (53.0 48.0 10.0)))
        rd-rev (list rd-c rd-a rd-b) rd-mid (list rd-b rd-a rd-c)
        rd-raised (list
          (c3d-wedge-demo-slide "A/1" (car rd-a) rd-n '(0.0 20.0 0.0) '(20.0 0.0 0.0))
          (c3d-wedge-demo-slide "B/2" (car rd-b) nil nil '(0.0 5.0 0.0))
          (c3d-wedge-demo-slide "C/3" (car rd-c) rd-m '(24.0 45.0 0.0) '(2.0 0.0 0.0)))
        rd-four (append rd-abc (list
          (c3d-wedge-demo-slide "D/4" '((46.0 26.0 0.0) (51.0 48.0 10.0)) nil nil rd-o)))
        rd-split (list rd-a
          (c3d-wedge-demo-slide "B/2" '((26.0 12.0 0.0) (34.0 32.0 5.0)) nil nil rd-o)
          (c3d-wedge-demo-slide "C/3" '((26.0 12.0 5.0) (34.0 32.0 10.0)) nil nil rd-o))
        rd-count 0 rd-tests (list
          (list "접촉 전 이동" rd-abc rd-wall rd-axes rd-x 6.0 0.0 nil "FREE" '(6.0 0.0 0.0))
          (list "첫 경사면 접촉" rd-abc rd-wall rd-axes rd-x 10.0 0.0 nil "CONTACT" '(10.0 0.0 0.0))
          (list "중간 부품 상승" rd-abc rd-wall rd-axes rd-x 14.0 0.0 nil "PUSH" '(14.0 2.0 0.0))
          (list "둘째 경사면 접촉" rd-abc rd-wall rd-axes rd-x 16.0 0.0 nil "PUSH" '(16.0 3.0 0.0))
          (list "두 경사면 연쇄 이동" rd-abc rd-wall rd-axes rd-x 20.0 0.0 nil "PUSH" '(20.0 5.0 2.0))
          (list "정지판 앞에서 정지" rd-abc rd-wall rd-axes rd-x 30.0 0.0 nil "STOP" '(22.0 6.0 3.0))
          (list "반대편에서 밀기" rd-rev rd-wall (list rd-x rd-x rd-y) rd-back 9.0 0.0 nil "PUSH" '(9.0 2.0 6.0))
          (list "가운데에서 위로 밀기" rd-mid rd-wall (list rd-y rd-x rd-x) rd-y 5.0 0.0 nil "PUSH" '(5.0 0.0 2.0))
          (list "가운데에서 아래로 밀기" rd-mid rd-wall (list rd-y rd-x rd-x) rd-down 6.0 0.0 nil "PUSH" '(6.0 2.0 0.0))
          (list "후진 시 분리" rd-raised rd-wall rd-axes rd-back 5.0 0.0 nil "FREE" '(5.0 0.0 0.0))
          (list "경사면 간격 2 유지" rd-abc rd-wall rd-axes rd-x 15.0 2.0 nil
                "STOP" (list (- 10.0 (* 2.0 (sqrt 5.0))) 0.0 0.0))
          (list "중간 부품의 한도" rd-abc rd-wall rd-axes rd-x 20.0 0.0
                '((nil nil) (2.0 nil) (nil nil)) "LIMIT" '(14.0 2.0 0.0))
          (list "끝 부품의 한도" rd-abc rd-wall rd-axes rd-x 20.0 0.0
                '((nil nil) (nil nil) (1.0 nil)) "LIMIT" '(18.0 4.0 1.0))
          (list "역방향 이동 한도" rd-rev rd-wall (list rd-x rd-x rd-y) rd-back 9.0 0.0
                '((nil nil) (nil 1.0) (nil nil)) "LIMIT" '(8.5 1.0 5.5))
          (list "넷째 부품으로 전달" rd-four nil (list rd-x rd-y rd-x rd-x) rd-x 24.0 0.0 nil
                "PUSH" '(24.0 7.0 4.0 3.0))
          (list "동시 분기 보류" rd-split nil (list rd-x rd-y rd-y) rd-x 15.0 0.0 nil
                "BLOCKED" '(0.0 0.0 0.0))))
  (foreach rd-test rd-tests
    (if (apply 'c3d-relay-demo-case (cdr rd-test))
      (setq rd-count (1+ rd-count))
      (princ (strcat "\n검사 실패 / " (car rd-test)))))
  (strcat "\n[C3DRELAYTEST] 가상 연쇄 전달 검사 " (itoa rd-count) "/"
          (itoa (length rd-tests)) " 통과"))

(defun c:C3DRELAYTEST (/ *dc-error* rd-result)
  (setq rd-result (vl-catch-all-apply 'c3d-relay-demo nil))
  (princ (if (vl-catch-all-error-p rd-result)
    (strcat "\n[C3DRELAYTEST] 가상 연쇄 전달 검사 중단 / "
      (if *dc-error* *dc-error* (vl-catch-all-error-message rd-result)))
    rd-result))
  (princ))
