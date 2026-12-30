;;; Synthetic WCS bounds in the same format as the 2022 reader. Decoding and
;;; binding these rows needs neither a drawing query nor the native bridge.
(defun c3d-bisect-fixture (bd-walls)
  (c3d-ci-bind
    (c3d-ci22-decode
      (append '("OK" 0 ("A/D" (0.0 0.0 0.0) (10.0 10.0 10.0))) bd-walls) '("A"))
    (list (list '(ID . "A") '(HANDLE . "A") (cons 'POSE (c3d-g6-world-pose))))))

(defun c3d-bisect-poses (bd-x)
  (list (cons "A" (c3d-g6-pose (list bd-x 0.0 0.0) (c3d-g6-mat3-identity)))))

;;; Expected distances are measured along travel, even when moving toward -X.
(defun c3d-bisect-case (bd-bodies bd-from bd-to bd-gap bd-status bd-distance
                       / bd-result bd-safe bd-blocked bd-width bd-steps)
  (setq bd-result (c3d-r7-bisect bd-bodies "A" (c3d-bisect-poses bd-from)
                     (c3d-bisect-poses bd-to) bd-gap nil)
        bd-safe (c3d-get 'SAFE bd-result)
        bd-blocked (c3d-get 'BLOCKED bd-result)
        bd-width (c3d-get 'WIDTH bd-result)
        bd-steps (c3d-get 'ITERATIONS bd-result))
  (and (equal (c3d-get 'STATUS bd-result) bd-status)
       (c3d-d6-number-p bd-safe)
       (if (equal bd-status "CLIPPED")
         (and (equal (c3d-get 'PAIR bd-result) '(("A/D") ("B")))
              (eq (type bd-steps) 'INT) (> bd-steps 0)
              (equal (c3d-get 'TOLERANCE bd-result) 0.001)
              (<= (- bd-distance 0.001) bd-safe) (< bd-safe bd-distance)
              (c3d-d6-number-p bd-blocked) (>= bd-blocked (- bd-distance 1.0e-7))
              (c3d-d6-number-p bd-width) (< 0.0 bd-width) (<= bd-width 0.001)
              (equal (- bd-blocked bd-safe) bd-width 1.0e-9))
         (equal bd-safe bd-distance 1.0e-9))))

(defun c3d-bisect-demo (/ bd-main bd-two bd-thin bd-tests bd-test bd-count)
  (setq bd-main (c3d-bisect-fixture '(("B" (20.0 0.0 0.0) (30.0 10.0 10.0))))
        bd-two (c3d-bisect-fixture '(("C" (27.0 0.0 0.0) (30.0 10.0 10.0))
                                      ("B" (20.0 0.0 0.0) (23.0 10.0 10.0))))
        bd-thin (c3d-bisect-fixture '(("B" (20.25 0.0 0.0) (20.251 10.0 10.0))))
        bd-count 0
        bd-tests (list
          (list "최소 간격 2" bd-main 0.0 32.0 2.0 "CLIPPED" 8.0)
          (list "최소 간격 0" bd-main 0.0 32.0 0.0 "CLIPPED" 10.0)
          (list "장애물을 넘어선 목표" bd-main 0.0 34.0 2.0 "CLIPPED" 8.0)
          (list "장애물에서 멀어지는 이동" bd-main 7.5 -4.0 2.0 "CLEAR" 11.5)
          (list "시작점에서 간격 부족" bd-main 8.0 0.0 2.0 "START_BLOCKED" 0.0)
          (list "여러 장애물 중 첫 경계" bd-two 3.0 34.0 2.0 "CLIPPED" 5.0)
          (list "두께 0.001인 벽" bd-thin 0.0 34.0 0.0 "CLIPPED" 10.25)
          (list "탐색 오차보다 작은 이동" bd-main 7.9998 8.0002 2.0 "AT_LIMIT" 0.0)
          (list "반대 방향에서 접근" bd-main 40.0 0.0 2.0 "CLIPPED" 8.0)))
  (foreach bd-test bd-tests
    (if (apply 'c3d-bisect-case (cdr bd-test))
      (setq bd-count (1+ bd-count))
      (princ (strcat "\n검사 실패 / " (car bd-test)))))
  (strcat "\n[C3DBISECTTEST] 가상 슬라이더 검사 " (itoa bd-count) "/"
          (itoa (length bd-tests)) " 통과 / 경계 탐색 오차 0.001 도면 단위"))

(defun c:C3DBISECTTEST (/ *dc-error* bd-result)
  (setq bd-result (vl-catch-all-apply 'c3d-bisect-demo nil))
  (princ (if (vl-catch-all-error-p bd-result)
    (strcat "\n[C3DBISECTTEST] 가상 슬라이더 검사 중단 / "
      (if *dc-error* *dc-error* (vl-catch-all-error-message bd-result)))
    bd-result))
  (princ))
