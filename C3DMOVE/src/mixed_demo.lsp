;;; Example 14 in memory. A and C are angles in radians, B and D are
;;; absolute WCS heights in mm. Keep each signed increment in its own unit.
(defun c3d-mixed-demo-vector (mx-v)
  (and mx-v (c3d-d6-list-p mx-v) (= 4 (length mx-v))
       (vl-every 'c3d-d6-number-p mx-v)))

(defun c3d-mixed-demo-stop (mx-b mx-idx mx-drive mx-step / mx-hi mx-width mx-tol)
  (and mx-b (c3d-d6-list-p mx-b)
       (equal (c3d-get 'METHOD mx-b) "MIXED_SUPPORT")
       (equal (c3d-get 'UNIT mx-b) (if (or (= mx-idx 0) (= mx-idx 2)) "RAD" "MM"))
       (equal (c3d-get 'SAFE mx-b) mx-drive 1.0e-9)
       (c3d-d6-number-p (setq mx-hi (c3d-get 'BLOCKED mx-b)))
       (c3d-d6-number-p (setq mx-width (c3d-get 'WIDTH mx-b)))
       (c3d-d6-number-p (setq mx-tol (c3d-get 'TOLERANCE mx-b)))
       (<= mx-drive mx-hi (+ mx-step 1.0e-9))
       (<= 0.0 mx-width mx-tol 1.0e-8)
       (equal mx-width (- mx-hi mx-drive) 1.0e-9)))

;;; For rejected input the expected result is a reason, with no motion.
(defun c3d-mixed-demo-case (mx-profile mx-start mx-idx mx-step mx-status mx-want
                            / mx-row mx-end mx-dist mx-drive mx-follow mx-stop mx-reason)
  (if (boundp '*c3d-r15-test-stage*) (setq *c3d-r15-test-stage* "혼합 접촉 계산"))
  (setq mx-row (c3d-r15-solve mx-profile mx-start mx-idx mx-step))
  (if (boundp '*c3d-r15-test-stage*) (setq *c3d-r15-test-stage* "예상 결과 비교"))
  (and mx-row (c3d-d6-list-p mx-row)
       (equal mx-status (c3d-get 'STATUS mx-row))
       (c3d-mixed-demo-vector (setq mx-end (c3d-get 'VALUES mx-row)))
       (c3d-mixed-demo-vector (setq mx-dist (c3d-get 'DISTANCES mx-row)))
       (c3d-d6-number-p (setq mx-drive (c3d-get 'DRIVE mx-row)))
       (c3d-d6-number-p (setq mx-follow (c3d-get 'FOLLOW mx-row)))
       (equal mx-dist (mapcar '- mx-end mx-start) 1.0e-9)
       (progn
         (setq mx-stop (c3d-get 'BISECTION mx-row) mx-reason (c3d-get 'BLOCK-REASON mx-row))
         (if (equal mx-status "BLOCKED")
           (and (equal mx-reason mx-want) (null mx-stop) (equal mx-end mx-start)
                (= mx-drive 0.0) (= mx-follow 0.0))
           (and (null mx-reason) (equal mx-end mx-want 1.0e-8)
                (c3d-r15-safe mx-profile mx-end)
                (equal mx-drive (abs (nth mx-idx mx-dist)) 1.0e-9)
                (equal (+ mx-drive mx-follow) (apply '+ (mapcar 'abs mx-dist)) 1.0e-9)
                (if (equal mx-status "STOP")
                  (c3d-mixed-demo-stop mx-stop mx-idx mx-drive mx-step)
                  (null mx-stop)))))))

(defun c3d-mixed-demo (/ mx-p mx-home mx-full mx-back mx-wall mx-lower mx-10 mx-20 mx-30
                         mx-tests mx-index mx-count mx-case)
  ;; Independent checkpoints from hA(a)=b, hC(c)=d and
  ;; c=atan2(b-9,6)+asin(2/sqrt(36+(b-9)^2)) at B/C contact.
  (setq mx-p '(22.0 2.0 0.0 14.0 6.0 2.0 26.0 5.0 29.0)
        mx-home '(0.0 5.0 0.0 21.0)
        mx-10 (/ pi 18.0) mx-20 (/ pi 9.0) mx-30 (/ pi 6.0)
        mx-full (list mx-20 9.403828394736529 0.406242326078200 26.111391679758409)
        mx-back (list mx-10 9.403828394736529 0.406242326078200 26.111391679758409)
        mx-wall '(0.391253551665765 10.238509317722080 0.536105754562101 29.0)
        mx-lower '(0.231773106552534 7.0 0.0 16.0)
        mx-index 0 mx-count 0 mx-tests (list
          ;; Input pose, driver index, signed request, status and expected pose or reason.
          (list "접촉 전 A 회전" mx-home 0 (/ pi 30.0) "FREE" (list (/ pi 30.0) 5.0 0.0 21.0))
          (list "A가 B만 밀기" mx-home 0 mx-10 "PUSH" (list mx-10 5.789875414696883 0.0 21.0))
          (list "B에서 C로 전달" mx-home 0 (/ pi 12.0) "PUSH"
                (list (/ pi 12.0) 7.625870644833593 0.105789324239626 21.0))
          (list "A에서 D까지 전달" mx-home 0 mx-20 "PUSH" mx-full)
          (list "A 구동 중 상단 벽에서 정지" mx-home 0 mx-30 "STOP" mx-wall)
          (list "A 후퇴 시 분리" mx-full 0 (- mx-10) "FREE" mx-back)
          (list "후퇴 후 다시 네 부품 구동" mx-back 0 (* 11.0 (/ pi 180.0)) "PUSH"
                '(0.366519142918809 9.751255742991010 0.461660064171791 27.371938541159010))
          (list "A 하한에서 정지" mx-full 0 (- mx-30) "LIMIT" (cons 0.0 (cdr mx-full)))
          (list "B가 C만 밀기" mx-home 1 3.0 "PUSH" '(0.0 8.0 0.169881822982759 21.0))
          (list "B가 C와 D 밀기" mx-home 1 4.0 "PUSH" '(0.0 9.0 0.339836909454122 24.552284749830790))
          (list "B 구동 중 상단 벽에서 정지" mx-home 1 6.0 "STOP" (cons 0.0 (cdr mx-wall)))
          (list "B 하강으로 A 원점 복귀" mx-lower 1 -6.0 "LIMIT" '(0.0 2.0 0.0 16.0))
          (list "D 접촉 전 C 회전" mx-home 2 mx-10 "FREE" (list 0.0 5.0 mx-10 21.0))
          (list "C가 D만 밀기" mx-home 2 mx-20 "PUSH" (list 0.0 5.0 mx-20 24.771908968039206))
          (list "C 구동 중 상단 벽에서 정지" mx-home 2 (* 2.0 mx-20) "STOP"
                (append '(0.0 5.0) (cddr mx-wall)))
          (list "C 역회전으로 B와 A 밀기" mx-full 2 (- mx-30) "LIMIT"
                '(0.231773106552534 7.0 0.0 26.111391679758409))
          (list "D 단독 하강" mx-home 3 -3.0 "FREE" '(0.0 5.0 0.0 18.0))
          (list "D 단독 상승 중 벽에서 정지" mx-home 3 10.0 "STOP" '(0.0 5.0 0.0 29.0))
          (list "D에서 A까지 역방향 전달" mx-full 3 -5.111391679758409 "PUSH"
                '(0.287026520794484 8.146416054638582 0.194998994887988 21.0))
          (list "D 하한에서 C 원점 복귀" mx-wall 3 -14.0 "LIMIT" mx-lower)
          (list "D 상승 시 분리" mx-lower 3 5.0 "FREE" '(0.231773106552534 7.0 0.0 21.0))
          (list "B와 C의 시작 겹침 거부" '(0.0 8.0 0.0 21.0) 1 -1.0 "BLOCKED" "UNSAFE_START")
          (list "구동부 번호 오류 거부" mx-home 4 1.0 "BLOCKED" "INVALID_INPUT")
          (list "구동량 누락 거부" mx-home 0 nil "BLOCKED" "INVALID_INPUT")))
  (foreach mx-case mx-tests
    (setq mx-index (1+ mx-index))
    (if (boundp '*c3d-r15-test-case*)
      (setq *c3d-r15-test-case* (strcat (itoa mx-index) "/" (itoa (length mx-tests)) " " (car mx-case))))
    (if (apply 'c3d-mixed-demo-case (cons mx-p (cdr mx-case)))
      (setq mx-count (1+ mx-count))
      (princ (strcat "\n검사 실패 / " (car mx-case)))))
  (strcat "\n[C3DMIXEDTEST] 가상 혼합 밀기 검사 " (itoa mx-count) "/" (itoa (length mx-tests)) " 통과"))

(defun c:C3DMIXEDTEST (/ *dc-error* mx-result *c3d-r15-test-case* *c3d-r15-test-stage*)
  (setq *c3d-r15-test-case* "검사 준비" *c3d-r15-test-stage* "예제 구성"
        mx-result (vl-catch-all-apply 'c3d-mixed-demo nil))
  (princ (if (vl-catch-all-error-p mx-result)
    (strcat "\n[C3DMIXEDTEST] 가상 혼합 밀기 검사 중단 / "
      (if *dc-error* *dc-error* (vl-catch-all-error-message mx-result))
      " / " *c3d-r15-test-case* " / " *c3d-r15-test-stage*)
    mx-result))
  (princ))
