;;; Examples 17 and 17B in memory. The eccentric centre is (5 cos a,5 sin a).
;;; Measure the contact direction directly from the two centres. With no
;;; slip, 10 times the cam angle plus 3 times the roller angle equals
;;; 13 times the change of that direction. Keep the full cam winding.
(defun c3d-r18-demo-contact (sd-flat sd-a sd-y sd-spin / sd-x sd-dy sd-turn)
  (setq sd-x (* 5.0 (cos sd-a)) sd-dy (- sd-y (* 5.0 (sin sd-a))))
  (if sd-flat
    (and (equal sd-dy 10.0 1.0e-8) (null sd-spin))
    (and (> sd-dy 0.0) (equal (sqrt (+ (* sd-x sd-x) (* sd-dy sd-dy))) 13.0 1.0e-8)
         (c3d-d6-number-p sd-spin)
         (equal sd-spin (c3d-r18-spin sd-a) 1.0e-8)
         (progn
           (setq sd-turn (- (atan sd-x sd-dy) (atan 5.0 12.0)))
           (equal (+ (* 10.0 sd-a) (* 3.0 sd-spin)) (* 13.0 sd-turn) 1.0e-8)))))

(defun c3d-r18-demo-case (sd-p sd-a sd-y sd-input sd-step sd-status sd-want-a sd-want-y sd-want-phase
                          / *r17-profile* sd-row sd-cam sd-a1 sd-y1 sd-drive sd-follow sd-reason sd-phase)
  (setq *r17-profile* sd-p sd-cam (equal sd-input "CAM"))
  (if (boundp '*c3d-r18-test-stage*) (setq *c3d-r18-test-stage* "스프링 복귀 계산"))
  (setq sd-row (c3d-r18-solve sd-a sd-y sd-input sd-step))
  (if (boundp '*c3d-r18-test-stage*) (setq *c3d-r18-test-stage* "예상 결과 비교"))
  (and sd-row (c3d-d6-list-p sd-row) (equal sd-status (c3d-get 'STATUS sd-row))
       (c3d-d6-number-p (setq sd-a1 (c3d-get 'ANGLE sd-row)))
       (c3d-d6-number-p (setq sd-y1 (c3d-get 'Y sd-row)))
       (c3d-d6-number-p (setq sd-drive (c3d-get 'DRIVE sd-row)))
       (c3d-d6-number-p (setq sd-follow (c3d-get 'FOLLOW sd-row)))
       (null (c3d-get 'BISECTION sd-row))
       (progn
         (setq sd-reason (c3d-get 'BLOCK-REASON sd-row))
         (if (equal sd-status "BLOCKED")
           (and (equal sd-reason sd-want-a) (= sd-drive 0.0) (= sd-follow 0.0)
                (= sd-a1 sd-a) (= sd-y1 sd-y))
           (and (null sd-reason) (equal sd-a1 sd-want-a 1.0e-8) (equal sd-y1 sd-want-y 1.0e-8)
                (c3d-r18-safe sd-a1 sd-y1)
                (c3d-d6-number-p (setq sd-phase (c3d-r18-phase sd-a1)))
                (<= 0.0 sd-phase) (< sd-phase (* 2.0 pi))
                (or (equal sd-phase sd-want-phase 1.0e-8)
                    (and (= sd-want-phase 0.0) (equal sd-phase (* 2.0 pi) 1.0e-8)))
                (equal (if sd-cam sd-drive sd-follow) (abs (- sd-a1 sd-a)) 1.0e-9)
                (equal (if sd-cam sd-follow sd-drive) (abs (- sd-y1 sd-y)) 1.0e-9)
                (<= 0.0 sd-drive (+ (abs sd-step) 1.0e-9))
                (c3d-r18-demo-contact (equal (car sd-p) "FLAT") sd-a1 sd-y1 (c3d-get 'SPIN sd-row)))))))

(defun c3d-r18-demo-tests (sd-flat / sd-home sd-high sd-low sd-plus sd-minus sd-30 sd-q sd-270 sd-turn)
  ;; At +/-30 degrees the horizontal offset squared is 75/4. The roller
  ;; centre is sqrt(169-75/4) above the cam centre at both of those angles.
  (setq sd-home (if sd-flat 10.0 12.0) sd-high (if sd-flat 15.0 18.0)
        sd-low (if sd-flat 5.0 8.0) sd-plus (+ 2.5 (if sd-flat 10.0 (sqrt 150.25)))
        sd-minus (- sd-plus 5.0) sd-30 (/ pi 6.0) sd-q (/ pi 2.0)
        sd-270 (* 1.5 pi) sd-turn (* 2.0 pi))
  ;; Start angle and Y, driver, signed travel, expected status, unwrapped
  ;; angle, Y and phase. A blocked stroke supplies its reason instead.
  (list
    (list "최고점까지 상승" 0.0 sd-home "CAM" sd-q "PUSH" sd-q sd-high sd-q)
    (list "최고점에서 복귀" sd-q sd-high "CAM" sd-q "RETURN" pi sd-home pi)
    (list "최저점까지 복귀" pi sd-home "CAM" sd-q "RETURN" sd-270 sd-low sd-270)
    (list "최저점에서 원점으로 상승" sd-270 sd-low "CAM" sd-q "PUSH" sd-turn sd-home 0.0)
    (list "정방향 한 바퀴" 0.0 sd-home "CAM" sd-turn "TRACK" sd-turn sd-home 0.0)
    (list "역방향 두 바퀴" 0.0 sd-home "CAM" (* -2.0 sd-turn) "TRACK" (* -2.0 sd-turn) sd-home 0.0)
    (list "두 바퀴 후 30도" 0.0 sd-home "CAM" (+ (* 2.0 sd-turn) sd-30)
          "PUSH" (+ (* 2.0 sd-turn) sd-30) sd-plus sd-30)
    (list "원점을 지나 역회전" sd-30 sd-plus "CAM" (* -2.0 sd-30)
          "RETURN" (- sd-30) sd-minus (- sd-turn sd-30))
    (list "상승 구간에서 역구동" 0.0 sd-home "FOLLOWER" (- sd-plus sd-home) "PUSH" sd-30 sd-plus sd-30)
    (list "하강 구간에서 역구동" pi sd-home "FOLLOWER" (- sd-plus sd-home)
          "PUSH" (- pi sd-30) sd-plus (- pi sd-30))
    (list "최고점에서 반시계 방향 출발" sd-q sd-high "FOLLOWER" (- sd-home sd-high)
          "RETURN" pi sd-home pi)
    (list "최저점에서 반시계 방향 출발" sd-270 sd-low "FOLLOWER" (- sd-home sd-low)
          "PUSH" sd-turn sd-home 0.0)
    (list "한 바퀴 후 상승 한계" (+ sd-turn sd-30) sd-plus "FOLLOWER" 20.0
          "LIMIT" (+ sd-turn sd-q) sd-high sd-q)
    (list "음의 각도에서 하강 한계" (- pi) sd-home "FOLLOWER" -20.0
          "LIMIT" (- sd-q) sd-low sd-270)
    (list "시작 접촉 이탈 거부" 0.0 (+ sd-home 0.5) "CAM" sd-q "BLOCKED" "UNSAFE_START" nil nil)
    (if sd-flat
      (list "구동부 오류 거부" 0.0 sd-home "UNKNOWN" 1.0 "BLOCKED" "INVALID_INPUT" nil nil)
      (list "구동량 누락 거부" 0.0 sd-home "FOLLOWER" nil "BLOCKED" "INVALID_INPUT" nil nil))))

(defun c3d-r18-demo (/ sd-p sd-flat sd-profiles sd-tests sd-case sd-index sd-count sd-label sd-total)
  (setq sd-profiles '(("FLAT" 5.0 10.0 0.0 0.0 19.0) ("ROLLER" 5.0 10.0 3.0 0.0 20.0))
        sd-index 0 sd-count 0)
  (foreach sd-p sd-profiles
    (setq sd-flat (equal (car sd-p) "FLAT") sd-tests (c3d-r18-demo-tests sd-flat)
          sd-total (* (length sd-profiles) (length sd-tests)))
    (foreach sd-case sd-tests
      (setq sd-index (1+ sd-index) sd-label (strcat (if sd-flat "평면형 " "롤러형 ") (car sd-case)))
      (if (boundp '*c3d-r18-test-case*)
        (setq *c3d-r18-test-case* (strcat (itoa sd-index) "/" (itoa sd-total) " " sd-label)))
      (if (apply 'c3d-r18-demo-case (cons sd-p (cdr sd-case)))
        (setq sd-count (1+ sd-count))
        (princ (strcat "\n검사 실패 / " sd-label)))))
  (strcat "\n[C3DSPRINGTEST] 가상 스프링 복귀 검사 " (itoa sd-count) "/" (itoa sd-index) " 통과"))

(defun c:C3DSPRINGTEST (/ *dc-error* sd-result *c3d-r18-test-case* *c3d-r18-test-stage*)
  (setq *c3d-r18-test-case* "검사 준비" *c3d-r18-test-stage* "예제 구성"
        sd-result (vl-catch-all-apply 'c3d-r18-demo nil))
  (princ (if (vl-catch-all-error-p sd-result)
    (strcat "\n[C3DSPRINGTEST] 가상 스프링 복귀 검사 중단 / "
      (if *dc-error* *dc-error* (vl-catch-all-error-message sd-result))
      " / " *c3d-r18-test-case* " / " *c3d-r18-test-stage*)
    sd-result))
  (princ))
