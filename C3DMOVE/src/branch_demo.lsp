;;; Example 11 in memory. Positive upper and lower offsets open the jaws.
(defun c3d-branch-demo-parts (bd-x bd-upper bd-lower / bd-k)
  (setq bd-k (/ 1.0 (sqrt 5.0)))
  (list
    (c3d-wedge-demo-slide "A/1" '((0.0 0.0 0.0) (12.0 10.0 10.0)) nil nil (list bd-x 0.0 0.0))
    (c3d-wedge-demo-slide "B/2" '((16.0 6.0 0.0) (30.0 19.0 10.0))
      (c3d-vscale '(-1.0 -2.0 0.0) bd-k) '(16.0 13.0 0.0) (list 0.0 bd-upper 0.0))
    (c3d-wedge-demo-slide "C/3" '((16.0 -9.0 0.0) (30.0 4.0 10.0))
      (c3d-vscale '(-1.0 2.0 0.0) bd-k) '(16.0 -3.0 0.0) (list 0.0 (- bd-lower) 0.0))))

;;; Expected distances carry their signs along the listed model axes.
(defun c3d-branch-demo-case (bd-parts bd-axes bd-dir bd-len bd-gap bd-limits bd-walls
                            bd-status bd-want bd-fan / bd-answer bd-d bd-v)
  (if (null bd-limits) (setq bd-limits (mapcar '(lambda (bd-s) '(nil nil)) bd-parts)))
  (setq bd-answer (c3d-r12-solve bd-parts bd-walls bd-axes bd-dir bd-len bd-gap bd-limits nil))
  (c3d-r12g-test-stage "예상 결과 비교")
  (setq bd-d (c3d-get 'DISTANCES bd-answer) bd-v (c3d-get 'DIRECTIONS bd-answer))
  (and (equal bd-status (c3d-get 'STATUS bd-answer))
       (or (null bd-fan) (equal bd-fan (c3d-get 'FANOUT bd-answer)))
       (= (length bd-want) (length bd-d) (length bd-v) (length bd-axes))
       (equal (car bd-d) (c3d-get 'DRIVE bd-answer))
       (vl-every '(lambda (bd-value bd-vector bd-axis bd-goal)
         (and (c3d-push-demo-distance bd-value (abs bd-goal) bd-status)
              (or (= bd-goal 0.0)
                  (equal bd-vector (if (< bd-goal 0.0) (c3d-vscale bd-axis -1.0) bd-axis) 1.0e-9))))
         bd-d bd-v bd-axes bd-want)))

(defun c3d-branch-demo (/ bd-x bd-y bd-o bd-axes bd-p bd-wall bd-two bd-shared bd-serial
                         bd-tests bd-case bd-count bd-index)
  (setq bd-x '(1.0 0.0 0.0) bd-y '(0.0 1.0 0.0) bd-o '(0.0 0.0 0.0)
        bd-axes (list bd-x bd-y bd-y) bd-p (c3d-branch-demo-parts 0.0 0.0 0.0)
        bd-wall (c3d-push-demo-wall "D" '((16.0 22.0 0.0) (30.0 26.0 10.0)))
        bd-two (append bd-p (list
          (c3d-wedge-demo-slide "D/4" '((16.0 20.0 0.0) (30.0 24.0 10.0)) nil nil bd-o)
          (c3d-wedge-demo-slide "E/5" '((16.0 -14.0 0.0) (30.0 -10.0 10.0)) nil nil bd-o)))
        ;; Two adjacent upper sliders request the same sixth target at X=14.
        bd-shared (append bd-p (list
          (c3d-wedge-demo-slide "D/4" '((16.0 20.0 0.0) (23.0 21.0 10.0)) nil nil bd-o)
          (c3d-wedge-demo-slide "E/5" '((23.0 20.0 0.0) (30.0 21.0 10.0)) nil nil bd-o)
          (c3d-wedge-demo-slide "F/6" '((16.0 22.0 0.0) (30.0 25.0 10.0)) nil nil bd-o)))
        bd-serial (list
          (c3d-wedge-demo-slide "A/1" '((0.0 0.0 0.0) (32.0 20.0 10.0))
            (c3d-vscale '(1.0 2.0 0.0) (/ 1.0 (sqrt 5.0))) '(0.0 20.0 0.0) bd-o)
          (c3d-wedge-demo-slide "B/2" '((26.0 12.0 0.0) (34.0 32.0 10.0)) nil nil bd-o)
          (c3d-wedge-demo-slide "C/3" '((24.0 24.0 0.0) (45.0 48.0 10.0))
            (c3d-vscale '(-1.0 -1.0 0.0) (/ 1.0 (sqrt 2.0))) '(24.0 45.0 0.0) bd-o))
        bd-count 0 bd-index 0 bd-tests (list
          (list "접촉 전 이동" bd-p bd-axes bd-x 6.0 0.0 nil bd-wall "FREE" '(6.0 0.0 0.0) 0)
          (list "두 경사면 동시 접촉" bd-p bd-axes bd-x 10.0 0.0 nil bd-wall "CONTACT" '(10.0 0.0 0.0) nil)
          (list "위아래로 동시에 밀기" bd-p bd-axes bd-x 14.0 0.0 nil bd-wall "PUSH" '(14.0 2.0 -2.0) 2)
          (list "상단 벽 앞에서 모두 정지" bd-p bd-axes bd-x 20.0 0.0 nil bd-wall "STOP" '(16.0 3.0 -3.0) 2)
          (list "후진 시 분리" (c3d-branch-demo-parts 14.0 2.0 2.0) bd-axes '(-1.0 0.0 0.0)
                5.0 0.0 nil bd-wall "FREE" '(-5.0 0.0 0.0) 0)
          (list "후진 후 다시 밀기" (c3d-branch-demo-parts 9.0 2.0 2.0) bd-axes bd-x
                6.0 0.0 nil bd-wall "PUSH" '(6.0 0.5 -0.5) 2)
          (list "위쪽 먼저 접촉" (c3d-branch-demo-parts 0.0 0.0 1.0) bd-axes bd-x
                14.0 0.0 nil bd-wall "PUSH" '(14.0 2.0 -1.0) 2)
          (list "아래쪽 먼저 접촉" (c3d-branch-demo-parts 0.0 1.0 0.0) bd-axes bd-x
                14.0 0.0 nil bd-wall "PUSH" '(14.0 1.0 -2.0) 2)
          (list "등록 순서 변경" (list (car bd-p) (caddr bd-p) (cadr bd-p)) bd-axes bd-x
                14.0 0.0 nil bd-wall "PUSH" '(14.0 -2.0 2.0) 2)
          (list "아래쪽 이동 한도" bd-p bd-axes bd-x 20.0 0.0 '((nil nil) (nil nil) (nil 1.5))
                bd-wall "LIMIT" '(13.0 1.5 -1.5) 2)
          (list "위쪽 이동 한도" bd-p bd-axes bd-x 20.0 0.0 '((nil nil) (1.0 nil) (nil nil))
                bd-wall "LIMIT" '(12.0 1.0 -1.0) 2)
          (list "구동 부품의 이동 한도" bd-p bd-axes bd-x 20.0 0.0 '((8.0 nil) (nil nil) (nil nil))
                bd-wall "LIMIT" '(8.0 0.0 0.0) 0)
          (list "최소 간격 2 유지" bd-p bd-axes bd-x 14.0 2.0 nil bd-wall
                "STOP" (list (- 10.0 (* 2.0 (sqrt 5.0))) 0.0 0.0) 0)
          (list "두 경로에서 한 단계 더 밀기" bd-two (append bd-axes (list bd-y bd-y)) bd-x
                14.0 0.0 nil nil "PUSH" '(14.0 2.0 -2.0 1.0 -1.0) 2)
          (list "한 부품에 두 경로가 동시에 닿으면 보류" bd-shared (append bd-axes (list bd-y bd-y bd-y))
                bd-x 15.0 0.0 nil nil "BLOCKED" '(0.0 0.0 0.0 0.0 0.0 0.0) nil)
          (list "예제 10 직렬 전달" bd-serial (list bd-x bd-y bd-x) bd-x
                20.0 0.0 nil nil "PUSH" '(20.0 5.0 2.0) 1)))
  (foreach bd-case bd-tests
    (setq bd-index (1+ bd-index))
    (if (boundp '*c3d-r12-test-case*)
      (setq *c3d-r12-test-case*
        (strcat (itoa bd-index) "/" (itoa (length bd-tests)) " " (car bd-case))))
    (c3d-r12g-test-stage "시험 조건 설정")
    (if (apply 'c3d-branch-demo-case (cdr bd-case))
      (setq bd-count (1+ bd-count))
      (princ (strcat "\n검사 실패 / " (car bd-case)))))
  (strcat "\n[C3DBRANCHTEST] 가상 분기 밀기 검사 " (itoa bd-count) "/"
          (itoa (length bd-tests)) " 통과"))

(defun c:C3DBRANCHTEST (/ *dc-error* bd-result *c3d-r12-test-case* *c3d-r12-test-stage*)
  (setq *c3d-r12-test-case* "검사 준비" *c3d-r12-test-stage* "예제 구성"
        bd-result (vl-catch-all-apply 'c3d-branch-demo nil))
  (princ (if (vl-catch-all-error-p bd-result)
    (strcat "\n[C3DBRANCHTEST] 가상 분기 밀기 검사 중단 / "
      (if *dc-error* *dc-error* (vl-catch-all-error-message bd-result))
      " / " *c3d-r12-test-case* " / " *c3d-r12-test-stage*)
    bd-result))
  (princ))
