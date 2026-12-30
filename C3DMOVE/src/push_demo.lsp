;;; Synthetic 10-unit cubes. The raw bounds describe the two sliding solids.
;;; The padded bounds serve the same conservative checks as a captured scene.
(defun c3d-push-demo-cube (pd-path pd-origin / pd-box)
  (setq pd-box (list pd-origin (c3d-v+ pd-origin '(10.0 10.0 10.0))))
  (list pd-box (c3d-d6-expand pd-box (c3d-d6-roundoff pd-box)) (list pd-path)))

(defun c3d-push-demo-wall (pd-path pd-box)
  (list (list (cons 'BOX (c3d-d6-expand pd-box (c3d-d6-roundoff pd-box)))
              (cons 'PATH (list pd-path)))))

(defun c3d-push-demo-distance (pd-actual pd-expected pd-status)
  (and (c3d-d6-number-p pd-actual) (>= pd-actual 0.0)
       (if (and (equal pd-status "STOP") (> pd-expected 0.0))
         (and (<= (- pd-expected 0.001) pd-actual) (< pd-actual pd-expected))
         (equal pd-expected pd-actual 1.0e-9))))

(defun c3d-push-demo-case (pd-a pd-b pd-walls pd-dir pd-travel pd-gap pd-limit
                          pd-status pd-drive pd-follow / pd-result pd-da pd-db)
  (setq pd-result (c3d-r8-solve pd-a pd-b pd-walls pd-dir pd-travel pd-gap pd-limit nil)
        pd-da (c3d-get 'DRIVE pd-result) pd-db (c3d-get 'FOLLOW pd-result))
  (and (equal (c3d-get 'STATUS pd-result) pd-status)
       (c3d-push-demo-distance pd-da pd-drive pd-status)
       (c3d-push-demo-distance pd-db pd-follow pd-status)
       ;; After contact, both faces must advance together up to the stop.
       (or (= pd-follow 0.0) (equal (- pd-da pd-db) (- pd-drive pd-follow) 1.0e-9))))

(defun c3d-push-demo (/ pd-a pd-b pd-touch pd-side pd-wall pd-first pd-pos pd-neg
                       pd-tests pd-test pd-count)
  (setq pd-a (c3d-push-demo-cube "A/D" '(0.0 0.0 0.0))
        pd-b (c3d-push-demo-cube "B/E" '(20.0 0.0 0.0))
        pd-touch (c3d-push-demo-cube "A/D" '(10.0 0.0 0.0))
        pd-side (c3d-push-demo-cube "B/E" '(20.0 12.0 0.0))
        pd-wall (c3d-push-demo-wall "C" '((40.0 0.0 0.0) (50.0 10.0 10.0)))
        pd-first (c3d-push-demo-wall "F" '((14.0 0.0 0.0) (15.0 10.0 10.0)))
        pd-pos '(1.0 0.0 0.0) pd-neg '(-1.0 0.0 0.0) pd-count 0
        pd-tests (list
          (list "접촉 전 이동" pd-a pd-b pd-wall pd-pos 6.0 0.0 nil "FREE" 6.0 0.0)
          (list "첫 접촉" pd-a pd-b pd-wall pd-pos 10.0 0.0 nil "CONTACT" 10.0 0.0)
          (list "접촉 후 밀기" pd-a pd-b pd-wall pd-pos 15.0 0.0 nil "PUSH" 15.0 5.0)
          (list "두 부품이 벽 앞에서 정지" pd-a pd-b pd-wall pd-pos 35.0 0.0 nil "STOP" 20.0 10.0)
          (list "최소 간격 2 유지" pd-a pd-b pd-wall pd-pos 15.0 2.0 nil "STOP" 8.0 0.0)
          (list "접촉 후 후진" pd-touch pd-b pd-wall pd-neg 5.0 0.0 nil "FREE" 5.0 0.0)
          (list "맞닿은 상태에서 밀기" pd-touch pd-b pd-wall pd-pos 5.0 0.0 nil "PUSH" 5.0 5.0)
          (list "밀리는 부품의 이동 한도" pd-a pd-b pd-wall pd-pos 15.0 0.0 3.0 "LIMIT" 13.0 3.0)
          (list "반대 방향으로 밀기" pd-b pd-a pd-wall pd-neg 15.0 0.0 nil "PUSH" 15.0 5.0)
          (list "옆으로 비켜 있는 부품" pd-a pd-side pd-wall pd-pos 15.0 0.0 nil "FREE" 15.0 0.0)
          (list "두 부품 사이의 벽" pd-a pd-b pd-first pd-pos 15.0 0.0 nil "STOP" 4.0 0.0)))
  (foreach pd-test pd-tests
    (if (apply 'c3d-push-demo-case (cdr pd-test))
      (setq pd-count (1+ pd-count))
      (princ (strcat "\n검사 실패 / " (car pd-test)))))
  (strcat "\n[C3DPUSHTEST] 가상 슬라이더 밀기 검사 " (itoa pd-count) "/"
          (itoa (length pd-tests)) " 통과"))

(defun c:C3DPUSHTEST (/ *dc-error* pd-result)
  (setq pd-result (vl-catch-all-apply 'c3d-push-demo nil))
  (princ (if (vl-catch-all-error-p pd-result)
    (strcat "\n[C3DPUSHTEST] 가상 슬라이더 밀기 검사 중단 / "
      (if *dc-error* *dc-error* (vl-catch-all-error-message pd-result)))
    pd-result))
  (princ))
