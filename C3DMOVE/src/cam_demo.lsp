;;; Examples 16 and 16B, entirely in memory. The eccentric centre at angle a
;;; is (4 cos(a), 4 sin(a)). At roller contact the squared centre distance is
;;; y^2 - 8 y sin(a) + 16 = 13^2. Solve directly instead of using the solver.
(defun c3d-cam-demo-angle (cd-flat cd-y / cd-s)
  (setq cd-s (if cd-flat (/ (- cd-y 10.0) 4.0)
               (/ (- (* cd-y cd-y) 153.0) (* 8.0 cd-y))))
  (atan cd-s (sqrt (- 1.0 (* cd-s cd-s)))))

(defun c3d-cam-demo-gap (cd-flat cd-a cd-y / cd-rise)
  (setq cd-rise (* 4.0 (sin cd-a)))
  (if cd-flat (- cd-y cd-rise 10.0)
    (- (sqrt (- (+ (* cd-y cd-y) 16.0) (* 2.0 cd-y cd-rise))) 13.0)))

;;; The driver interval is in radians or millimetres. The wall bracket is
;;; always in millimetres and must start at the accepted follower position.
(defun c3d-cam-demo-stop (cd-b cd-cam cd-drive cd-step cd-end-y cd-top
                          / cd-hi cd-width cd-tol cd-lo-y cd-hi-y cd-mm)
  (and cd-b (c3d-d6-list-p cd-b)
       (equal (c3d-get 'METHOD cd-b) "CAM_SUPPORT")
       (equal (c3d-get 'UNIT cd-b) (if cd-cam "RAD" "MM"))
       (equal (c3d-get 'SAFE cd-b) cd-drive 1.0e-10)
       (c3d-d6-number-p (setq cd-hi (c3d-get 'BLOCKED cd-b)))
       (c3d-d6-number-p (setq cd-width (c3d-get 'WIDTH cd-b)))
       (c3d-d6-number-p (setq cd-tol (c3d-get 'TOLERANCE cd-b)))
       (c3d-d6-number-p (setq cd-lo-y (c3d-get 'SAFE-Y cd-b)))
       (c3d-d6-number-p (setq cd-hi-y (c3d-get 'BLOCKED-Y cd-b)))
       (c3d-d6-number-p (setq cd-mm (c3d-get 'WIDTH-MM cd-b)))
       (<= cd-drive cd-hi (+ cd-step 1.0e-10))
       (<= 0.0 cd-width cd-tol 1.0e-10)
       (equal cd-width (- cd-hi cd-drive) 1.0e-12)
       (equal cd-lo-y cd-end-y 1.0e-10) (<= cd-lo-y cd-top cd-hi-y)
       (<= 0.0 cd-mm 1.0e-8) (equal cd-mm (- cd-hi-y cd-lo-y) 1.0e-12)))

(defun c3d-cam-demo-case (cd-p cd-a cd-y cd-input cd-step cd-status cd-want-a cd-want-y
                          / *r17-profile* cd-row cd-cam cd-end-a cd-end-y cd-drive cd-follow
                            cd-stop cd-reason cd-flat cd-gap cd-top)
  (setq *r17-profile* cd-p cd-cam (equal cd-input "CAM")
        cd-flat (equal (car cd-p) "FLAT") cd-top (if cd-flat 13.0 16.0))
  (if (boundp '*c3d-r17-test-stage*) (setq *c3d-r17-test-stage* "캠 접촉 계산"))
  (setq cd-row (c3d-r17-solve cd-a cd-y cd-input cd-step))
  (if (boundp '*c3d-r17-test-stage*) (setq *c3d-r17-test-stage* "예상 결과 비교"))
  (and cd-row (c3d-d6-list-p cd-row) (equal cd-status (c3d-get 'STATUS cd-row))
       (c3d-d6-number-p (setq cd-drive (c3d-get 'DRIVE cd-row)))
       (c3d-d6-number-p (setq cd-follow (c3d-get 'FOLLOW cd-row)))
       (c3d-d6-number-p (setq cd-end-a (c3d-get 'ANGLE cd-row)))
       (c3d-d6-number-p (setq cd-end-y (c3d-get 'Y cd-row)))
       (progn
         (setq cd-stop (c3d-get 'BISECTION cd-row) cd-reason (c3d-get 'BLOCK-REASON cd-row))
         (if (equal cd-status "BLOCKED")
           (and (equal cd-reason cd-want-a) (null cd-stop) (= cd-drive 0.0) (= cd-follow 0.0)
                (= cd-end-a cd-a) (= cd-end-y cd-y))
           (and (null cd-reason) (equal cd-end-a cd-want-a 1.0e-8) (equal cd-end-y cd-want-y 1.0e-8)
                (<= 0.0 cd-end-a (/ pi 2.0)) (<= cd-end-y cd-top)
                (c3d-r17-safe cd-end-a cd-end-y)
                (>= (setq cd-gap (c3d-cam-demo-gap cd-flat cd-end-a cd-end-y)) -1.0e-9)
                (equal cd-gap (c3d-r17-gap cd-end-a cd-end-y) 1.0e-9)
                (equal (if cd-cam cd-drive cd-follow) (abs (- cd-end-a cd-a)) 1.0e-9)
                (equal (if cd-cam cd-follow cd-drive) (abs (- cd-end-y cd-y)) 1.0e-9)
                (<= 0.0 cd-drive (+ (abs cd-step) 1.0e-9))
                (if (equal cd-status "STOP")
                  (c3d-cam-demo-stop cd-stop cd-cam cd-drive cd-step cd-end-y cd-top)
                  (null cd-stop)))))))

(defun c3d-cam-demo-tests (cd-flat / cd-home cd-top cd-bottom cd-touch cd-wall
                            cd-10 cd-30 cd-45 cd-h30 cd-h45)
  (setq cd-home (if cd-flat 11.0 14.0) cd-top (if cd-flat 13.0 16.0)
        cd-bottom (if cd-flat 10.0 (sqrt 153.0))
        cd-touch (c3d-cam-demo-angle cd-flat cd-home)
        cd-wall (c3d-cam-demo-angle cd-flat cd-top)
        cd-10 (/ pi 18.0) cd-30 (/ pi 6.0) cd-45 (/ pi 4.0)
        cd-h30 (if cd-flat 12.0 (+ 2.0 (sqrt 157.0)))
        cd-h45 (+ (sqrt 8.0) (if cd-flat 10.0 (sqrt 161.0))))
  ;; Initial pose, driver, signed travel, status, expected angle and Y.
  ;; Rejected cases give the reason in place of the expected angle.
  (list
    (list "접촉 전 회전" 0.0 cd-home "CAM" cd-10 "FREE" cd-10 cd-home)
    (list "첫 접촉" 0.0 cd-home "CAM" cd-touch "FREE" cd-touch cd-home)
    (list "30도까지 밀기" 0.0 cd-home "CAM" cd-30 "PUSH" cd-30 cd-h30)
    (list "역회전 시 분리" cd-30 cd-h30 "CAM" (- cd-10 cd-30) "FREE" cd-10 cd-h30)
    (list "재접촉 후 45도까지 밀기" cd-10 cd-h30 "CAM" (- cd-45 cd-10) "PUSH" cd-45 cd-h45)
    (list "캠 구동 중 벽에서 정지" cd-30 cd-h30 "CAM" (/ pi 2.0) "STOP" cd-wall cd-top)
    (list "역회전 하한" cd-30 cd-h30 "CAM" (- cd-45) "LIMIT" 0.0 cd-h30)
    (list "팔로워 상승 시 분리" cd-30 cd-h30 "FOLLOWER" 0.5 "FREE" cd-30 (+ cd-h30 0.5))
    (list "팔로워 상승 중 벽에서 정지" 0.0 cd-home "FOLLOWER" 5.0 "STOP" 0.0 cd-top)
    (list "접촉 전 하강" cd-30 cd-top "FOLLOWER" -0.5 "FREE" cd-30 (- cd-top 0.5))
    (list "하강 후 캠 역구동" cd-30 cd-top "FOLLOWER" (- cd-home cd-top) "PUSH" cd-touch cd-home)
    (list "45도에서 30도로 복귀" cd-45 cd-h45 "FOLLOWER" (- cd-h30 cd-h45) "PUSH" cd-30 cd-h30)
    (list "팔로워 하한" cd-45 cd-h45 "FOLLOWER" -8.0 "LIMIT" 0.0 cd-bottom)
    (list "접촉 중 정지 입력" cd-45 cd-h45 "CAM" 0.0 "FREE" cd-45 cd-h45)
    (list "시작 겹침 거부" cd-30 cd-home "CAM" cd-10 "BLOCKED" "UNSAFE_START" nil)
    (if cd-flat
      (list "구동부 오류 거부" 0.0 cd-home "UNKNOWN" 1.0 "BLOCKED" "INVALID_INPUT" nil)
      (list "구동량 누락 거부" 0.0 cd-home "FOLLOWER" nil "BLOCKED" "INVALID_INPUT" nil))))

(defun c3d-cam-demo (/ cd-p cd-flat cd-profiles cd-cases cd-index cd-count cd-total cd-case cd-label)
  (setq cd-profiles '(("FLAT" 4.0 10.0 0.0 0.0 13.0) ("ROLLER" 4.0 10.0 3.0 0.0 16.0))
        cd-index 0 cd-count 0)
  (foreach cd-p cd-profiles
    (setq cd-flat (equal (car cd-p) "FLAT") cd-cases (c3d-cam-demo-tests cd-flat)
          cd-total (* (length cd-profiles) (length cd-cases)))
    (foreach cd-case cd-cases
      (setq cd-index (1+ cd-index) cd-label (strcat (if cd-flat "평면형 " "롤러형 ") (car cd-case)))
      (if (boundp '*c3d-r17-test-case*)
        (setq *c3d-r17-test-case* (strcat (itoa cd-index) "/" (itoa cd-total) " " cd-label)))
      (if (apply 'c3d-cam-demo-case (cons cd-p (cdr cd-case)))
        (setq cd-count (1+ cd-count))
        (princ (strcat "\n검사 실패 / " cd-label)))))
  (strcat "\n[C3DCAMTEST] 가상 캠 밀기 검사 " (itoa cd-count) "/" (itoa cd-index) " 통과"))

(defun c:C3DCAMTEST (/ *dc-error* cd-result *c3d-r17-test-case* *c3d-r17-test-stage*)
  (setq *c3d-r17-test-case* "검사 준비" *c3d-r17-test-stage* "예제 구성"
        cd-result (vl-catch-all-apply 'c3d-cam-demo nil))
  (princ (if (vl-catch-all-error-p cd-result)
    (strcat "\n[C3DCAMTEST] 가상 캠 밀기 검사 중단 / "
      (if *dc-error* *dc-error* (vl-catch-all-error-message cd-result))
      " / " *c3d-r17-test-case* " / " *c3d-r17-test-stage*)
    cd-result))
  (princ))
