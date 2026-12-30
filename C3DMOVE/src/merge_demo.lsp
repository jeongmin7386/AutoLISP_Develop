;;; Example 12 in memory. Offsets are the signed X travels of A..D and Y of E.
(defun c3d-merge-demo-parts (md-a md-b md-c md-d md-e)
  (list
    (c3d-wedge-demo-slide "A/1" '((0.0 0.0 0.0) (10.0 30.0 10.0)) nil nil (list md-a 0.0 0.0))
    (c3d-wedge-demo-slide "B/2" '((14.0 20.0 0.0) (24.0 30.0 10.0)) nil nil (list md-b 0.0 0.0))
    (c3d-wedge-demo-slide "C/3" '((14.0 0.0 0.0) (24.0 10.0 10.0)) nil nil (list md-c 0.0 0.0))
    (c3d-wedge-demo-slide "D/4" '((30.0 0.0 0.0) (40.0 30.0 10.0)) nil nil (list md-d 0.0 0.0))
    (c3d-wedge-demo-slide "E/5" '((42.0 26.0 0.0) (52.0 39.0 10.0))
      (c3d-vscale '(-1.0 -2.0 0.0) (/ 1.0 (sqrt 5.0))) '(42.0 31.0 0.0) (list 0.0 md-e 0.0))))

;;; Distances are signed along each supplied axis. Check all sources, including
;;; the second parent that would be lost by retaining only the primary chain.
(defun c3d-merge-demo-case (md-parts md-axes md-dir md-len md-gap md-limits md-walls
                           md-status md-want md-out md-in md-sources / md-answer md-d md-v)
  (if (null md-limits) (setq md-limits (mapcar '(lambda (md-s) '(nil nil)) md-parts)))
  (setq md-answer (c3d-r13-solve md-parts md-walls md-axes md-dir md-len md-gap md-limits nil))
  (c3d-r13g-test-stage "예상 결과 비교")
  (and md-answer (c3d-d6-list-p md-answer)
       (equal md-status (c3d-get 'STATUS md-answer))
       (equal md-out (c3d-get 'FANOUT md-answer))
       (equal md-in (c3d-get 'FANIN md-answer))
       (equal md-sources (c3d-get 'SOURCES md-answer))
       (setq md-d (c3d-get 'DISTANCES md-answer) md-v (c3d-get 'DIRECTIONS md-answer))
       (c3d-d6-list-p md-d) (c3d-d6-list-p md-v)
       (= (length md-want) (length md-d) (length md-v) (length md-axes))
       (equal (car md-d) (c3d-get 'DRIVE md-answer))
       (vl-every '(lambda (md-value md-vector md-axis md-goal)
         (and (c3d-push-demo-distance md-value (abs md-goal) md-status)
              (or (= md-goal 0.0)
                  (equal md-vector (if (< md-goal 0.0) (c3d-vscale md-axis -1.0) md-axis) 1.0e-9))))
         md-d md-v md-axes md-want)))

(defun c3d-merge-demo (/ md-x md-y md-left md-o md-axes md-p md-wall md-none md-split md-join md-all
                         md-mirror md-reverse md-shared md-conflict md-tests md-case md-count md-index)
  (setq md-x '(1.0 0.0 0.0) md-y '(0.0 1.0 0.0) md-left '(-1.0 0.0 0.0) md-o '(0.0 0.0 0.0)
        md-axes (list md-x md-x md-x md-x md-y)
        md-p (c3d-merge-demo-parts 0.0 0.0 0.0 0.0 0.0)
        md-wall (c3d-push-demo-wall "F" '((42.0 42.0 0.0) (56.0 46.0 10.0)))
        md-none '(nil nil nil nil nil) md-split '(nil (0) (0) nil nil)
        md-join '(nil (0) (0) (1 2) nil) md-all '(nil (0) (0) (1 2) (3))
        md-mirror (list
          (c3d-wedge-demo-slide "A/1" '((-10.0 0.0 0.0) (0.0 30.0 10.0)) nil nil md-o)
          (c3d-wedge-demo-slide "B/2" '((-24.0 20.0 0.0) (-14.0 30.0 10.0)) nil nil md-o)
          (c3d-wedge-demo-slide "C/3" '((-24.0 0.0 0.0) (-14.0 10.0 10.0)) nil nil md-o)
          (c3d-wedge-demo-slide "D/4" '((-40.0 0.0 0.0) (-30.0 30.0 10.0)) nil nil md-o)
          (c3d-wedge-demo-slide "E/5" '((-52.0 26.0 0.0) (-42.0 39.0 10.0))
            (c3d-vscale '(1.0 -2.0 0.0) (/ 1.0 (sqrt 5.0))) '(-42.0 31.0 0.0) md-o))
        md-reverse (list (nth 3 md-p) (cadr md-p) (caddr md-p) (car md-p))
        ;; R12's nested split meets the same F at driver travel 14.
        md-shared (append (c3d-branch-demo-parts 0.0 0.0 0.0) (list
          (c3d-wedge-demo-slide "D/4" '((16.0 20.0 0.0) (23.0 21.0 10.0)) nil nil md-o)
          (c3d-wedge-demo-slide "E/5" '((23.0 20.0 0.0) (30.0 21.0 10.0)) nil nil md-o)
          (c3d-wedge-demo-slide "F/6" '((16.0 22.0 0.0) (30.0 25.0 10.0)) nil nil md-o)))
        ;; Separate Z layers prevent B and C from touching each other. They
        ;; reach D at X=12 but request Y travel at incompatible rates 1/2 and 1.
        md-conflict (list
          (c3d-wedge-demo-slide "A/1" '((0.0 0.0 0.0) (12.0 10.0 10.0)) nil nil md-o)
          (c3d-wedge-demo-slide "B/2" '((16.0 6.0 0.0) (30.0 19.0 4.0))
            (c3d-vscale '(-1.0 -2.0 0.0) (/ 1.0 (sqrt 5.0))) '(16.0 13.0 0.0) md-o)
          (c3d-wedge-demo-slide "C/3" '((16.0 2.0 6.0) (30.0 18.0 10.0))
            (c3d-vscale '(-1.0 -1.0 0.0) (/ 1.0 (sqrt 2.0))) '(16.0 16.0 6.0) md-o)
          (c3d-wedge-demo-slide "D/4" '((16.0 20.0 0.0) (30.0 24.0 10.0)) nil nil md-o))
        md-count 0 md-index 0 md-tests (list
          (list "접촉 전 이동" md-p md-axes md-x 2.0 0.0 nil md-wall
                "FREE" '(2.0 0.0 0.0 0.0 0.0) 0 0 md-none)
          (list "두 경로에 동시 접촉" md-p md-axes md-x 4.0 0.0 nil md-wall
                "CONTACT" '(4.0 0.0 0.0 0.0 0.0) 2 1 md-split)
          (list "분기 후 나란히 이동" md-p md-axes md-x 8.0 0.0 nil md-wall
                "PUSH" '(8.0 4.0 4.0 0.0 0.0) 2 1 md-split)
          (list "합류 부품에 동시 접촉" md-p md-axes md-x 10.0 0.0 nil md-wall
                "PUSH" '(10.0 6.0 6.0 0.0 0.0) 2 2 md-join)
          (list "합류 후 한 번만 전달" md-p md-axes md-x 12.0 0.0 nil md-wall
                "PUSH" '(12.0 8.0 8.0 2.0 0.0) 2 2 md-join)
          (list "합류 후 경사면 상승" md-p md-axes md-x 18.0 0.0 nil md-wall
                "PUSH" '(18.0 14.0 14.0 8.0 2.0) 2 2 md-all)
          (list "상단 벽 앞에서 모두 정지" md-p md-axes md-x 22.0 0.0 nil md-wall
                "STOP" '(20.0 16.0 16.0 10.0 3.0) 2 2 md-all)
          (list "후진 시 분리" (c3d-merge-demo-parts 18.0 14.0 14.0 8.0 2.0)
                md-axes md-left 5.0 0.0 nil md-wall "FREE" '(-5.0 0.0 0.0 0.0 0.0) 0 0 md-none)
          (list "후진 후 재접촉" (c3d-merge-demo-parts 13.0 14.0 14.0 8.0 2.0)
                md-axes md-x 6.0 0.0 nil md-wall "PUSH" '(6.0 1.0 1.0 1.0 0.5) 2 2 md-all)
          (list "합류 부품 먼저 등록" (list (car md-p) (nth 3 md-p) (caddr md-p) (cadr md-p) (nth 4 md-p))
                md-axes md-x 18.0 0.0 nil md-wall "PUSH" '(18.0 8.0 14.0 14.0 2.0)
                2 2 '(nil (2 3) (0) (0) (1)))
          (list "좌우 반전 후 상승" md-mirror md-axes md-left 18.0 0.0 nil nil
                "PUSH" '(-18.0 -14.0 -14.0 -8.0 2.0) 2 2 md-all)
          (list "구동 한도" md-p md-axes md-x 18.0 0.0 '((3.0 nil) (nil nil) (nil nil) (nil nil) (nil nil))
                md-wall "LIMIT" '(3.0 0.0 0.0 0.0 0.0) 0 0 md-none)
          (list "위쪽 분기 한도" md-p md-axes md-x 18.0 0.0 '((nil nil) (7.0 nil) (nil nil) (nil nil) (nil nil))
                md-wall "LIMIT" '(11.0 7.0 7.0 1.0 0.0) 2 2 md-join)
          (list "아래쪽 분기 반대축 한도" md-p (list md-x md-x md-left md-x md-y) md-x 18.0 0.0
                '((nil nil) (nil nil) (nil 8.0) (nil nil) (nil nil))
                md-wall "LIMIT" '(12.0 8.0 -8.0 2.0 0.0) 2 2 md-join)
          (list "합류 부품 한도" md-p md-axes md-x 18.0 0.0 '((nil nil) (nil nil) (nil nil) (3.0 nil) (nil nil))
                md-wall "LIMIT" '(13.0 9.0 9.0 3.0 0.0) 2 2 md-join)
          (list "상승 부품 한도" md-p md-axes md-x 18.0 0.0 '((nil nil) (nil nil) (nil nil) (nil nil) (1.0 nil))
                md-wall "LIMIT" '(16.0 12.0 12.0 6.0 1.0) 2 2 md-all)
          (list "최소 간격 2 유지" md-p md-axes md-x 18.0 2.0 nil md-wall
                "STOP" '(2.0 0.0 0.0 0.0 0.0) 0 0 md-none)
          (list "합류 직후 얇은 벽" md-p md-axes md-x 18.0 0.0 nil
                (c3d-push-demo-wall "F" '((42.5 14.0 0.0) (42.51 16.0 10.0)))
                "STOP" '(12.5 8.5 8.5 2.5 0.0) 2 2 md-join)
          (list "중첩 분기의 공동 대상" md-shared (list md-x md-y md-y md-y md-y md-y) md-x 15.0 0.0 nil nil
                "PUSH" '(15.0 2.5 -2.5 1.5 1.5 0.5) 2 2 '(nil (0) (0) (1) (1) (3 4)))
          (list "다른 시점에 출발한 두 경로" (c3d-merge-demo-parts 0.0 1.0 0.0 0.0 0.0)
                md-axes md-x 12.0 0.0 nil md-wall "PUSH" '(12.0 7.0 8.0 2.0 0.0) 2 2 md-join)
          (list "합류 부품에서 역방향 구동" md-reverse (list md-x md-x md-x md-x) md-left 12.0 0.0 nil nil
                "PUSH" '(-12.0 -6.0 -6.0 -2.0) 2 2 '(nil (0) (0) (1 2)))
          (list "서로 다른 전달 비율 거부" md-conflict (list md-x md-y md-y md-y) md-x 14.0 0.0 nil nil
                "BLOCKED" '(0.0 0.0 0.0 0.0) 0 0 '(nil nil nil nil))
          (list "합류 부품의 잘못된 축 거부" md-p (list md-x md-x md-x md-y md-y) md-x 18.0 0.0 nil nil
                "BLOCKED" '(0.0 0.0 0.0 0.0 0.0) 0 0 md-none)
          (list "시작 자세의 겹침 거부" (c3d-merge-demo-parts 5.0 0.0 0.0 0.0 0.0)
                md-axes md-x 8.0 0.0 nil nil "BLOCKED" '(0.0 0.0 0.0 0.0 0.0) 0 0 md-none)))
  (foreach md-case md-tests
    (setq md-index (1+ md-index))
    (if (boundp '*c3d-r13-test-case*)
      (setq *c3d-r13-test-case* (strcat (itoa md-index) "/" (itoa (length md-tests)) " " (car md-case))))
    (c3d-r13g-test-stage "시험 조건 설정")
    (if (apply 'c3d-merge-demo-case (cdr md-case))
      (setq md-count (1+ md-count))
      (princ (strcat "\n검사 실패 / " (car md-case)))))
  (strcat "\n[C3DMERGETEST] 가상 합류 밀기 검사 " (itoa md-count) "/" (itoa (length md-tests)) " 통과"))

(defun c:C3DMERGETEST (/ *dc-error* md-result *c3d-r13-test-case* *c3d-r13-test-stage*)
  (setq *c3d-r13-test-case* "검사 준비" *c3d-r13-test-stage* "예제 구성"
        md-result (vl-catch-all-apply 'c3d-merge-demo nil))
  (princ (if (vl-catch-all-error-p md-result)
    (strcat "\n[C3DMERGETEST] 가상 합류 밀기 검사 중단 / "
      (if *dc-error* *dc-error* (vl-catch-all-error-message md-result))
      " / " *c3d-r13-test-case* " / " *c3d-r13-test-stage*)
    md-result))
  (princ))
