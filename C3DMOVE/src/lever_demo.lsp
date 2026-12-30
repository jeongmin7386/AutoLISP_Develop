;;; Example 15 in memory. Independent closed-form reference angles for the
;;; three equal levers, in radians. Each pin is (8,10) above the previous one.
;;; Solve 24 sin(a) + 2 cos(a) = y on the rising part of the arc.
(defun c3d-lever-demo-rise (ld-y)
  (- (atan ld-y (sqrt (- 580.0 (* ld-y ld-y)))) (atan 2.0 24.0)))

;;; At contact the lower lever tip is 2 mm below the upper centreline.
;;; Given the upper angle b, solve for the lower angle a in that frame.
(defun c3d-lever-demo-below (ld-b)
  (+ ld-b (c3d-lever-demo-rise (- (* 10.0 (cos ld-b)) (* 8.0 (sin ld-b)) 2.0))))

(defun c3d-lever-demo-reverse (ld-c / ld-b)
  (setq ld-b (c3d-lever-demo-below ld-c))
  (list (c3d-lever-demo-below ld-b) ld-b ld-c))

;;; Conversely, let (x,-y) be the tip relative to the next pivot. Solve
;;; x sin(b) + y cos(b) = 2 and leave the follower at zero before contact.
(defun c3d-lever-demo-above (ld-a / ld-x ld-y)
  (setq ld-x (- (* 24.0 (cos ld-a)) (* 2.0 (sin ld-a)) 8.0)
        ld-y (- 10.0 (* 24.0 (sin ld-a)) (* 2.0 (cos ld-a))))
  (max 0.0 (- (atan 2.0 (sqrt (- (+ (* ld-x ld-x) (* ld-y ld-y)) 4.0))) (atan ld-y ld-x))))

(defun c3d-lever-demo-forward (ld-a / ld-b)
  (setq ld-b (c3d-lever-demo-above ld-a))
  (list ld-a ld-b (c3d-lever-demo-above ld-b)))

(defun c3d-lever-demo-vector (ld-v)
  (and ld-v (c3d-d6-list-p ld-v) (= 3 (length ld-v)) (vl-every 'c3d-d6-number-p ld-v)))

(defun c3d-lever-demo-stop (ld-b ld-drive ld-step / ld-hi ld-width ld-tol)
  (and ld-b (c3d-d6-list-p ld-b)
       (equal (c3d-get 'METHOD ld-b) "LEVER_SUPPORT")
       (equal (c3d-get 'UNIT ld-b) "RAD")
       (equal (c3d-get 'SAFE ld-b) ld-drive 1.0e-9)
       (c3d-d6-number-p (setq ld-hi (c3d-get 'BLOCKED ld-b)))
       (c3d-d6-number-p (setq ld-width (c3d-get 'WIDTH ld-b)))
       (c3d-d6-number-p (setq ld-tol (c3d-get 'TOLERANCE ld-b)))
       (<= ld-drive ld-hi (+ ld-step 1.0e-9))
       (<= 0.0 ld-width ld-tol 1.0e-8)
       (equal ld-width (- ld-hi ld-drive) 1.0e-9)))

;;; Check both signed angular travel and contact at A/B, B/C and C/wall.
;;; A rejected input has an expected reason instead of a new pose.
(defun c3d-lever-demo-case (ld-p ld-start ld-idx ld-step ld-status ld-want ld-touch
                            / ld-row ld-end ld-dist ld-drive ld-follow ld-stop ld-reason ld-gaps)
  (if (boundp '*c3d-r16-test-stage*) (setq *c3d-r16-test-stage* "레버 접촉 계산"))
  (setq ld-row (c3d-r16-solve ld-p ld-start ld-idx ld-step))
  (if (boundp '*c3d-r16-test-stage*) (setq *c3d-r16-test-stage* "예상 결과 비교"))
  (and ld-row (c3d-d6-list-p ld-row)
       (equal ld-status (c3d-get 'STATUS ld-row))
       (c3d-lever-demo-vector (setq ld-end (c3d-get 'VALUES ld-row)))
       (c3d-lever-demo-vector (setq ld-dist (c3d-get 'DISTANCES ld-row)))
       (c3d-d6-number-p (setq ld-drive (c3d-get 'DRIVE ld-row)))
       (c3d-d6-number-p (setq ld-follow (c3d-get 'FOLLOW ld-row)))
       (equal ld-dist (mapcar '- ld-end ld-start) 1.0e-9)
       (progn
         (setq ld-stop (c3d-get 'BISECTION ld-row) ld-reason (c3d-get 'BLOCK-REASON ld-row))
         (if (equal ld-status "BLOCKED")
           (and (equal ld-reason ld-want) (null ld-stop) (equal ld-end ld-start)
                (= ld-drive 0.0) (= ld-follow 0.0))
           (and (null ld-reason) (equal ld-end ld-want 1.0e-8)
                (c3d-r16-safe ld-p ld-end)
                (c3d-lever-demo-vector (setq ld-gaps (c3d-r16-gaps ld-p ld-end)))
                (vl-every '(lambda (ld-gap ld-contact)
                  (and (>= ld-gap -1.0e-8)
                       (if ld-contact (<= ld-gap 1.0e-7) (> ld-gap 1.0e-7)))) ld-gaps ld-touch)
                (equal ld-drive (abs (nth ld-idx ld-dist)) 1.0e-9)
                (equal (+ ld-drive ld-follow) (apply '+ (mapcar 'abs ld-dist)) 1.0e-9)
                (if (equal ld-status "STOP")
                  (c3d-lever-demo-stop ld-stop ld-drive ld-step)
                  (null ld-stop)))))))

(defun c3d-lever-demo (/ ld-p ld-home ld-r ld-10 ld-20 ld-30 ld-first ld-second ld-full ld-back
                         ld-wall ld-open ld-ab ld-bc ld-both ld-tests ld-count ld-index ld-case)
  (setq ld-p '(24.0 2.0 24.0 2.0 24.0 2.0 8.0 10.0 8.0 10.0 10.0)
        ld-home '(0.0 0.0 0.0) ld-r (/ pi 180.0)
        ld-10 (* 10.0 ld-r) ld-20 (* 20.0 ld-r) ld-30 (* 30.0 ld-r)
        ld-first (list (c3d-lever-demo-below 0.0) 0.0 0.0)
        ld-second (c3d-lever-demo-reverse 0.0)
        ld-full (c3d-lever-demo-forward (* 25.0 ld-r))
        ld-back (cons (* 15.0 ld-r) (cdr ld-full))
        ld-wall (c3d-lever-demo-reverse (c3d-lever-demo-rise 10.0))
        ld-open '(nil nil nil) ld-ab '(T nil nil) ld-bc '(nil T nil) ld-both '(T T nil)
        ld-count 0 ld-index 0 ld-tests (list
          (list "접촉 전 A 회전" ld-home 0 ld-10 "FREE" (list ld-10 0.0 0.0) ld-open)
          (list "A와 B 첫 접촉" ld-home 0 (car ld-first) "FREE" ld-first ld-ab)
          (list "A가 B만 밀기" ld-home 0 ld-20 "PUSH" (c3d-lever-demo-forward ld-20) ld-ab)
          (list "B와 C 첫 접촉" ld-home 0 (car ld-second) "PUSH" ld-second ld-both)
          (list "A에서 C까지 전달" ld-home 0 (* 25.0 ld-r) "PUSH" ld-full ld-both)
          (list "A 구동 중 벽에서 정지" ld-home 0 ld-30 "STOP" ld-wall '(T T T))
          (list "A 후퇴 시 B와 분리" ld-full 0 (- ld-10) "FREE" ld-back ld-bc)
          (list "A 재접촉 후 세 레버 회전" ld-back 0 (* 13.0 ld-r) "PUSH"
                (c3d-lever-demo-forward (* 28.0 ld-r)) ld-both)
          (list "A만 원점 복귀" ld-full 0 (- ld-30) "LIMIT" (cons 0.0 (cdr ld-full)) ld-bc)
          (list "B 단독 회전" ld-home 1 ld-10 "FREE" (list 0.0 ld-10 0.0) ld-open)
          (list "B가 C만 밀기" ld-home 1 ld-20 "PUSH" (list 0.0 ld-20 (c3d-lever-demo-above ld-20)) ld-bc)
          (list "B 구동 중 벽에서 정지" ld-home 1 ld-30 "STOP" (cons 0.0 (cdr ld-wall)) '(nil T T))
          (list "B 역회전으로 A만 밀기" ld-full 1 (- ld-10 (cadr ld-full)) "PUSH"
                (list (c3d-lever-demo-below ld-10) ld-10 (caddr ld-full)) ld-ab)
          (list "B 복귀 후 A 잔여 각도" ld-second 1 (- ld-30) "LIMIT" ld-first ld-ab)
          (list "C 단독 회전" ld-home 2 ld-10 "FREE" (list 0.0 0.0 ld-10) ld-open)
          (list "C 단독 회전 중 벽에서 정지" ld-home 2 ld-30 "STOP" (list 0.0 0.0 (caddr ld-wall)) '(nil nil T))
          (list "C에서 A까지 역방향 전달" ld-wall 2 (- ld-10 (caddr ld-wall)) "PUSH"
                (c3d-lever-demo-reverse ld-10) ld-both)
          (list "C 복귀 후 A와 B 잔여 각도" ld-wall 2 (- ld-30) "LIMIT" ld-second ld-both)
          (list "C 정회전 시 B와 분리" ld-second 2 ld-10 "FREE"
                (list (car ld-second) (cadr ld-second) ld-10) ld-ab)
          (list "벽 접촉 중 정지 입력" ld-wall 0 0.0 "FREE" ld-wall '(T T T))
          (list "A와 B의 시작 겹침 거부" (list ld-20 0.0 0.0) 0 (- ld-10) "BLOCKED" "UNSAFE_START" nil)
          (list "벽 안에서 시작 거부" (list 0.0 0.0 ld-20) 2 (- ld-10) "BLOCKED" "UNSAFE_START" nil)
          (list "구동부 번호 오류 거부" ld-home 3 ld-10 "BLOCKED" "INVALID_INPUT" nil)
          (list "구동량 누락 거부" ld-home 0 nil "BLOCKED" "INVALID_INPUT" nil)))
  (foreach ld-case ld-tests
    (setq ld-index (1+ ld-index))
    (if (boundp '*c3d-r16-test-case*)
      (setq *c3d-r16-test-case* (strcat (itoa ld-index) "/" (itoa (length ld-tests)) " " (car ld-case))))
    (if (apply 'c3d-lever-demo-case (cons ld-p (cdr ld-case)))
      (setq ld-count (1+ ld-count))
      (princ (strcat "\n검사 실패 / " (car ld-case)))))
  (strcat "\n[C3DLEVERTEST] 가상 레버 밀기 검사 " (itoa ld-count) "/" (itoa (length ld-tests)) " 통과"))

(defun c:C3DLEVERTEST (/ *dc-error* ld-result *c3d-r16-test-case* *c3d-r16-test-stage*)
  (setq *c3d-r16-test-case* "검사 준비" *c3d-r16-test-stage* "예제 구성"
        ld-result (vl-catch-all-apply 'c3d-lever-demo nil))
  (princ (if (vl-catch-all-error-p ld-result)
    (strcat "\n[C3DLEVERTEST] 가상 레버 밀기 검사 중단 / "
      (if *dc-error* *dc-error* (vl-catch-all-error-message ld-result))
      " / " *c3d-r16-test-case* " / " *c3d-r16-test-stage*)
    ld-result))
  (princ))
