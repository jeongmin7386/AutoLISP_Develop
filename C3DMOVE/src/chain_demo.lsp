;;; Run the same solver on virtual 10-unit cubes. No scans or input session.
(defun c3d-chain-demo-case (cd-slides cd-walls cd-dir cd-len cd-gap cd-limits cd-status cd-want
                           / cd-result cd-dist cd-entries)
  (setq cd-result (c3d-r9-solve cd-slides cd-walls cd-dir cd-len cd-gap cd-limits nil)
        cd-dist (c3d-get 'DISTANCES cd-result) cd-entries (c3d-get 'ENTRIES cd-result))
  (and (equal (c3d-get 'STATUS cd-result) cd-status)
       (= (length cd-want) (length cd-dist) (length cd-entries))
       (equal (c3d-get 'DRIVE cd-result) (car cd-dist))
       (equal (car cd-entries) 0.0)
       (vl-every '(lambda (cd-d cd-n cd-e)
         (and (c3d-push-demo-distance cd-d cd-n cd-status)
              (or (= cd-n 0.0) (and cd-e (equal (+ cd-d cd-e) (car cd-dist) 1.0e-8)))))
         cd-dist cd-want cd-entries)))

(defun c3d-chain-demo (/ cd-a cd-b cd-c cd-row cd-touch cd-branch cd-side cd-wall cd-middle
                        cd-pos cd-neg cd-open cd-tests cd-test cd-count)
  (setq cd-a (c3d-push-demo-cube "A/1" '(0.0 0.0 0.0))
        cd-b (c3d-push-demo-cube "B/2" '(20.0 0.0 0.0))
        cd-c (c3d-push-demo-cube "C/3" '(40.0 0.0 0.0))
        cd-row (list cd-a cd-b cd-c)
        cd-touch (list (c3d-push-demo-cube "A/1" '(10.0 0.0 0.0)) cd-b
                       (c3d-push-demo-cube "C/3" '(30.0 0.0 0.0)))
        cd-branch (list cd-a (c3d-push-demo-cube "B/2" '(20.0 5.0 0.0))
                             (c3d-push-demo-cube "C/3" '(20.0 -5.0 0.0)))
        cd-side (list cd-a (c3d-push-demo-cube "B/2" '(20.0 10.0 0.0)) cd-c)
        cd-wall (c3d-push-demo-wall "D" '((60.0 0.0 0.0) (70.0 10.0 10.0)))
        cd-middle (c3d-push-demo-wall "E" '((34.0 0.0 0.0) (35.0 10.0 10.0)))
        cd-pos '(1.0 0.0 0.0) cd-neg '(-1.0 0.0 0.0) cd-open '(nil nil nil) cd-count 0
        cd-tests (list
          (list "접촉 전 이동" cd-row cd-wall cd-pos 6.0 0.0 cd-open "FREE" '(6.0 0.0 0.0))
          (list "첫 접촉" cd-row cd-wall cd-pos 10.0 0.0 cd-open "CONTACT" '(10.0 0.0 0.0))
          (list "한 부품 밀기" cd-row cd-wall cd-pos 15.0 0.0 cd-open "PUSH" '(15.0 5.0 0.0))
          (list "두 부품 밀기" cd-row cd-wall cd-pos 25.0 0.0 cd-open "PUSH" '(25.0 15.0 5.0))
          (list "끝 부품 앞의 벽" cd-row cd-wall cd-pos 55.0 0.0 cd-open "STOP" '(30.0 20.0 10.0))
          (list "최소 간격 2 유지" cd-row cd-wall cd-pos 25.0 2.0 cd-open "STOP" '(8.0 0.0 0.0))
          (list "구동 부품의 한도" cd-row cd-wall cd-pos 25.0 0.0 '(6.0 nil nil) "LIMIT" '(6.0 0.0 0.0))
          (list "중간 부품의 한도" cd-row cd-wall cd-pos 25.0 0.0 '(nil 3.0 nil) "LIMIT" '(13.0 3.0 0.0))
          (list "끝 부품의 한도" cd-row cd-wall cd-pos 25.0 0.0 '(nil nil 2.0) "LIMIT" '(22.0 12.0 2.0))
          (list "등록 순서 변경" (list cd-a cd-c cd-b) cd-wall cd-pos 25.0 0.0 cd-open "PUSH" '(25.0 5.0 15.0))
          (list "반대 방향으로 밀기" (reverse cd-row) cd-wall cd-neg 25.0 0.0 cd-open "PUSH" '(25.0 15.0 5.0))
          (list "모두 맞닿은 상태" cd-touch cd-wall cd-pos 5.0 0.0 cd-open "PUSH" '(5.0 5.0 5.0))
          (list "후진 시 분리" cd-touch cd-wall cd-neg 5.0 0.0 cd-open "FREE" '(5.0 0.0 0.0))
          (list "나란한 두 부품 밀기" cd-branch cd-wall cd-pos 15.0 0.0 cd-open "PUSH" '(15.0 5.0 5.0))
          (list "옆면을 스치는 이동" cd-side cd-wall cd-pos 35.0 0.0 cd-open "PUSH" '(35.0 0.0 5.0))
          (list "중간 부품 앞의 벽" cd-row cd-middle cd-pos 35.0 0.0 cd-open "STOP" '(14.0 4.0 0.0))))
  (foreach cd-test cd-tests
    (if (apply 'c3d-chain-demo-case (cdr cd-test))
      (setq cd-count (1+ cd-count))
      (princ (strcat "\n검사 실패 / " (car cd-test)))))
  (strcat "\n[C3DCHAINTEST] 가상 슬라이더 연쇄 밀기 검사 " (itoa cd-count) "/"
          (itoa (length cd-tests)) " 통과"))

(defun c:C3DCHAINTEST (/ *dc-error* cd-result)
  (setq cd-result (vl-catch-all-apply 'c3d-chain-demo nil))
  (princ (if (vl-catch-all-error-p cd-result)
    (strcat "\n[C3DCHAINTEST] 가상 슬라이더 연쇄 밀기 검사 중단 / "
      (if *dc-error* *dc-error* (vl-catch-all-error-message cd-result)))
    cd-result))
  (princ))
