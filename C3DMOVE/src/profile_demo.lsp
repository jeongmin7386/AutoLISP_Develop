;;; Three 360-vertex cams, independent of the active drawing. On the custom
;;; cam, flat contact in the rotated frame is (dh/da, h). Undo that rotation
;;; and reverse the sample order so the boundary runs counterclockwise.
(defun c3d-r19-demo-points (pd-kind / pd-k pd-a pd-c pd-s pd-r pd-u pd-h pd-x pd-pt pd-ring)
  (setq pd-k 0)
  (repeat 360
    (setq pd-a (/ (* pi pd-k) 180.0) pd-c (cos pd-a) pd-s (sin pd-a))
    (cond
      ((equal pd-kind "ELLIPSE")
        (setq pd-pt (list (* 14.0 pd-c) (* 9.0 pd-s) 0.0)))
      ((equal pd-kind "TRILOBE")
        (setq pd-r (- 12.0 (* 1.1 (cos (* 3.0 (- pd-a (* 0.5 pi))))))
              pd-pt (list (* pd-r pd-c) (* pd-r pd-s) 0.0)))
      (T
        ;; Base 10, lift 4. Rise 140 degrees, high dwell 40, return 140,
        ;; low dwell 40. The slope is per radian, including on the return.
        (setq pd-u (/ (* pi (min 140 (max 0 (min pd-k (- 320 pd-k))))) 140.0)
              pd-h (- 12.0 (* 2.0 (cos pd-u)))
              pd-x (* (if (> pd-k 140) -1.0 1.0) (/ 360.0 140.0) (sin pd-u))
              pd-pt (list (+ (* pd-x pd-c) (* pd-h pd-s))
                          (- (* pd-h pd-c) (* pd-x pd-s)) 0.0))))
    (setq pd-ring (cons pd-pt pd-ring) pd-k (1+ pd-k)))
  (if (equal pd-kind "CUSTOM") pd-ring (reverse pd-ring)))

;;; Fixtures give the roller radius, minimum and maximum follower Y, then
;;; (degrees Y contact-X spin). Values refer to the actual chords. For the
;;; ellipse the 30, 45 and -60 degree supports are vertices 48, 33 and 160.
;;; The trilobe perimeter is 76.8056007833623. One turn rolls through -P/3.
;;; The 30 and 450 degree cases include the changing normal direction.
(defun c3d-r19-demo-fixtures ()
  '(("ELLIPSE" "타원 평면형" 0.0 8.999858372365 14.0
       ((0 9.0 0.0 0.0)
        (30 10.4761549225014 4.7686257351421 0.0)
        (45 11.7684766354832 4.8363534462387 0.0)
        (90 14.0 0.0 0.0)
        (180 9.0 0.0 0.0)
        (360 9.0 0.0 0.0)
        (-60 12.9322581838567 -3.9120651509671 0.0)
        (-90 14.0 0.0 0.0)))
    ("TRILOBE" "세 봉우리 롤러형" 3.0 13.8999964828559 16.1
       ((0 13.9 0.0 0.0)
        (30 15.0869802770526 0.6370373369643 -2.017416576643)
        (60 16.1 0.0 -4.2669778212979)
        (120 13.9 0.0 -8.5339556425958)
        (-60 16.1 0.0 4.2669778212979)
        (360 13.9 0.0 -25.6018669277874)
        (-720 13.9 0.0 51.2037338555749)
        (450 15.0869802770526 -0.6370373369643 -32.1184059937402)))
    ("CUSTOM" "사용자 윤곽 평면형" 0.0 9.9996192306417 14.0
       ((0 10.0 0.0 0.0)
        (70 12.0 2.5714285714286 0.0)
        (140 14.0 0.0 0.0)
        (160 14.0 0.0 0.0)
        (180 14.0 0.0 0.0)
        (250 12.0 -2.5714285714286 0.0)
        (320 10.0 0.0 0.0)
        (340 10.0 0.0 0.0)))))

(defun c3d-r19-demo-case (pd-ring pd-f pd-test / pd-row pd-a)
  (setq pd-a (/ (* pi (car pd-test)) 180.0))
  (if (boundp '*c3d-r19-test-stage*) (setq *c3d-r19-test-stage* "접촉 계산"))
  (setq pd-row (c3d-r19-track pd-ring (caddr pd-f) pd-a))
  (if (boundp '*c3d-r19-test-stage*) (setq *c3d-r19-test-stage* "예상 결과 비교"))
  (and pd-row
       (equal (cadr pd-row) (cadr pd-test) 1.0e-8)
       (equal (caddr pd-row) (caddr pd-test) 1.0e-8)
       (equal (nth 6 pd-row) (nth 3 pd-test) 1.0e-8)
       (equal (nth 7 pd-row) (nth 3 pd-f) 1.0e-8)
       (equal (nth 8 pd-row) (nth 4 pd-f) 1.0e-8)))

(defun c3d-r19-demo (/ pd-f pd-ring pd-test pd-index pd-pass pd-label)
  (setq pd-index 0 pd-pass 0)
  (foreach pd-f (c3d-r19-demo-fixtures)
    (if (boundp '*c3d-r19-test-stage*) (setq *c3d-r19-test-stage* "윤곽 생성"))
    (if (boundp '*c3d-r19-test-case*) (setq *c3d-r19-test-case* (cadr pd-f)))
    (setq pd-ring (c3d-r19-demo-points (car pd-f)))
    (foreach pd-test (nth 5 pd-f)
      (setq pd-index (1+ pd-index)
            pd-label (strcat (cadr pd-f) " " (itoa (car pd-test)) "도"))
      (if (boundp '*c3d-r19-test-case*)
        (setq *c3d-r19-test-case* (strcat (itoa pd-index) "/24 " pd-label)))
      (if (c3d-r19-demo-case pd-ring pd-f pd-test)
        (setq pd-pass (1+ pd-pass))
        (princ (strcat "\n검사 실패 / " pd-label)))))
  (strcat "\n[C3DPROFILETEST] 가상 윤곽 캠 검사 " (itoa pd-pass) "/" (itoa pd-index) " 통과"))

(defun c:C3DPROFILETEST (/ *dc-error* pd-result *c3d-r19-test-case* *c3d-r19-test-stage*)
  (if (not (eq (vl-catch-all-apply 'c3d-jb-symbol-type '(C3D_CI22_TRACK_11)) 'EXRXSUBR))
    (princ "\n[C3DPROFILETEST] 검사 보류 / NETLOAD로 C3D_Collision_11.dll을 로드하세요.")
    (progn
      (setq *c3d-r19-test-case* "검사 준비" *c3d-r19-test-stage* "예제 구성"
            pd-result (vl-catch-all-apply 'c3d-r19-demo nil))
      (princ (if (vl-catch-all-error-p pd-result)
        (strcat "\n[C3DPROFILETEST] 가상 윤곽 캠 검사 중단 / "
          (if *dc-error* *dc-error* (vl-catch-all-error-message pd-result))
          " / " *c3d-r19-test-case* " / " *c3d-r19-test-stage*)
        pd-result))))
  (princ))
