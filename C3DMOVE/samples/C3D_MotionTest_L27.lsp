;;; L27 / AutoCAD 2022. Read-only test for the two existing C3DBOXDEMO solids.
;;; No input loop, drawing writes, visibility changes or CMOVE settings.
(defun c3d-mtest-poses (mt-travel)
  ;; Left BOX currently spans X=[0,10], right BOX X=[8,18]. A virtual
  ;; translation of -12 gives a gap of 10 at the start of each approach.
  (list (cons "SLIDE" (c3d-g6-pose (list (- mt-travel 12.0) 0.0 0.0)
                                  (c3d-g6-mat3-identity)))))

(defun c3d-mtest-fixture (/ mt-scene mt-parts mt-a mt-b mt-link mt-bodies)
  (setq mt-scene (c3d-ci22-capture nil)
        mt-parts (c3d-get 'BODIES mt-scene)
        mt-a (car mt-parts) mt-b (cadr mt-parts))
  (if (and (= (length mt-parts) 2)
           (> (caar (c3d-get 'BOX mt-a)) (caar (c3d-get 'BOX mt-b))))
    (setq mt-a (cadr mt-parts) mt-b (car mt-parts)))
  (if (not (and (= (length mt-parts) 2)
                (= 0 (c3d-get 'REFERENCE-COUNT mt-scene))
                (equal (c3d-get 'ID mt-a) (c3d-get 'OWNER mt-a))
                (equal (c3d-get 'ID mt-b) (c3d-get 'OWNER mt-b))
                (equal (c3d-get 'BOX mt-a) '((0.0 0.0 0.0) (10.0 10.0 10.0)) 1.0e-5)
                (equal (c3d-get 'BOX mt-b) '((8.0 0.0 0.0) (18.0 10.0 10.0)) 1.0e-5)))
    (c3d-d6c-fail "C3DBOXDEMO로 만든 두 상자가 원래 위치에 있는 도면에서 실행하세요."))
  (setq mt-link (list (list '(ID . "SLIDE") (cons 'HANDLE (c3d-get 'OWNER mt-a))
                             (cons 'POSE (c3d-g6-world-pose))))
        mt-bodies (c3d-ci-bind
          (c3d-ci22-decode (c3d-get 'RAW mt-scene) (list (c3d-get 'OWNER mt-a))) mt-link))
  (list mt-scene mt-bodies))

(defun c3d-mtest-run (/ mt-data mt-scene mt-bodies mt-tests mt-test mt-out
                        mt-status mt-reason mt-lines mt-ok mt-line)
  (setq mt-data (c3d-mtest-fixture)
        mt-scene (car mt-data) mt-bodies (cadr mt-data)
        mt-lines nil mt-ok 0
        mt-tests
         '(("접근 7.9 / 최소 간격 2"       "On"    2.0 0.0 7.9  "PREVIEW" "PASS")
           ("확정 전 재검사 7.9"          "On"    2.0 0.0 7.9  "COMMIT"  "PASS")
           ("최소 간격에 도달 7.9 → 8"    "On"    2.0 7.9 8.0  "PREVIEW" "BOUND_HOLD")
           ("마지막 허용 위치에서 후퇴"    "On"    2.0 7.9 6.0  "PREVIEW" "PASS")
           ("겹침 1 / On"                "On"    0.0 0.0 11.0 "PREVIEW" "INTERFERENCE")
           ("겹침 1 / Frame"             "Frame" 0.0 0.0 11.0 "PREVIEW" "INTERFERENCE")
           ("한 번에 벽 건너뛰기 / On"    "On"    0.0 0.0 32.0 "PREVIEW" "BOUND_HOLD")
           ("한 번에 벽 건너뛰기 / Frame" "Frame" 0.0 0.0 32.0 "PREVIEW" "PASS")))
  (foreach mt-test mt-tests
    (setq mt-out (c3d-ci-evaluate (nth 1 mt-test) (nth 2 mt-test) mt-bodies
                   (c3d-mtest-poses (nth 3 mt-test)) (c3d-mtest-poses (nth 4 mt-test))
                   (nth 5 mt-test))
          mt-status (c3d-get 'STATUS mt-out))
    (if (not (= 1 (c3d-get 'PAIRS mt-out))) (c3d-d6c-fail "PAIR_COUNT"))
    (if (equal mt-status (nth 6 mt-test))
      (setq mt-ok (1+ mt-ok) mt-reason "  OK")
      (setq mt-reason (strcat "  FAIL / 예상 " (nth 6 mt-test))))
    (setq mt-lines (cons (strcat "\n  " (car mt-test) "    " mt-status mt-reason) mt-lines)))
  (if (not (equal mt-scene (c3d-ci22-capture nil)))
    (c3d-d6c-fail "COLLISION_SOURCE_CHANGED"))
  (foreach mt-line (reverse mt-lines) (princ mt-line))
  (princ (strcat "\n[C3DMOTIONTEST] " (if (= mt-ok (length mt-tests)) "PASS " "FAIL ")
    (itoa mt-ok) "/" (itoa (length mt-tests)) " / 이동 판정만 검사, 도면 변경 없음"))
  (princ "\nFrame은 도착 위치만 검사하므로 중간 장애물을 건너뛸 수 있습니다."))

(defun c3d-mtest-blocker ()
  (cond
    ((not (and (boundp '*c3d-jb-loaded-product*) (equal *c3d-jb-loaded-product* "1.86.2-COLLISION")))
      "먼저 C3D_Load_1_86_2_L27.lsp를 로드하세요.")
    ((not (c3d-ci-2022-p)) "AutoCAD 2022 전용입니다.")
    ((or (/= (getvar "TILEMODE") 1) (not (c3d-edit-context-p)))
      "편집을 끝내고 모형 탭에서 실행하세요.")
    ((or (c3d-jm-pending-p) (not (car (c3d-jm-input-ready))))
      "기존 이동 입력을 종료한 후 실행하세요.")))

(defun c:C3DMOTIONTEST (/ *dc-error* mt-result mt-error)
  (cond
    ((setq mt-error (c3d-mtest-blocker)) (princ (strcat "\n[C3DMOTIONTEST] " mt-error)))
    (T
      (princ "\n[C3DMOTIONTEST] 가상 시작 간격 10 / 왼쪽 상자 +X 이동 검사")
      (setq mt-result (vl-catch-all-apply 'c3d-mtest-run nil))
      (if (vl-catch-all-error-p mt-result)
        (princ (strcat "\n[C3DMOTIONTEST] HOLD / "
          (if *dc-error* *dc-error* (vl-catch-all-error-message mt-result)))))))
  (princ))

(princ "\nC3DBOXDEMO의 두 상자를 그대로 두고 C3DMOTIONTEST를 실행하세요.")
(princ)
