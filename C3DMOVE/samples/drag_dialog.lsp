;;; Appended to C3D_MotionTest_L27 by samples/package.py. Modal, read-only.
;;; A slider tick is 0.1 drawing units. Each lane remembers its own last
;;; accepted tick. Never use a rejected request as a new sweep origin.
(defun c3d-dt-step (dt-bodies dt-mode dt-prev dt-target / dt-check dt-status)
  (if (= dt-prev dt-target)
    (list dt-prev "유지")
    (progn
      (setq dt-check (c3d-ci-evaluate dt-mode (if (equal dt-mode "On") 2.0 0.0) dt-bodies
                       (c3d-mtest-poses (/ dt-prev 10.0))
                       (c3d-mtest-poses (/ dt-target 10.0)) "PREVIEW")
            dt-status (c3d-get 'STATUS dt-check))
      (if (not (and (= (c3d-get 'PAIRS dt-check) 1)
                    (member dt-status '("PASS" "INTERFERENCE" "BOUND_HOLD" "SOLID_UNRESOLVED"))))
        (c3d-d6c-fail "COLLISION_RESULT_INVALID"))
      (list (if (equal dt-status "PASS") dt-target dt-prev) dt-status))))

(defun c3d-dt-text (dt-tick)
  (strcat (itoa (fix (/ dt-tick 10))) "." (itoa (fix (rem dt-tick 10)))))

(defun c3d-dt-report (dt-lane)
  (strcat "허용 위치  " (c3d-dt-text (car dt-lane)) "     /     " (cadr dt-lane)))

(defun c3d-dt-draw (dt-key dt-lane dt-target dt-buffer /
                    dt-xmax dt-ymax dt-u dt-width dt-left dt-right dt-x dt-wall)
  (setq dt-xmax (dimx_tile dt-key) dt-ymax (dimy_tile dt-key)
        dt-u (/ dt-xmax 440.0) dt-width (fix (* 100 dt-u))
        dt-left (fix (* (+ 10 dt-target) dt-u)) dt-right (+ dt-left dt-width)
        dt-x (fix (* (+ 10 (car dt-lane)) dt-u)) dt-wall (fix (* 210 dt-u)))
  (start_image dt-key)
  (fill_image 0 0 dt-xmax dt-ymax 250)
  (if dt-buffer (fill_image (fix (* 190 dt-u)) 4 (fix (* 20 dt-u)) (- dt-ymax 8) 252))
  (fill_image dt-wall 4 dt-width (- dt-ymax 8) 30)
  (fill_image dt-x 4 dt-width (- dt-ymax 8) 4)
  (if (/= dt-target (car dt-lane))
    (progn
      (vector_image dt-left 1 dt-right 1 1)
      (vector_image dt-right 1 dt-right (- dt-ymax 2) 1)
      (vector_image dt-right (- dt-ymax 2) dt-left (- dt-ymax 2) 1)
      (vector_image dt-left (- dt-ymax 2) dt-left 1 1)))
  (end_image))

(defun c3d-dt-show (dt-target dt-preset / dt-on dt-frame)
  (if (or (< dt-target 0) (> dt-target 320)) (c3d-d6c-fail "OUT_OF_RANGE"))
  (if dt-preset (set_tile "travel" (itoa dt-target)))
  ;; Slider release can repeat the last drag event.
  (if (not (equal dt-target *dt-target*))
    (progn
      (setq dt-on (c3d-dt-step *dt-bodies* "On" (car *dt-on*) dt-target)
            dt-frame (c3d-dt-step *dt-bodies* "Frame" (car *dt-frame*) dt-target))
      (set_tile "request" (strcat "요청 이동량  " (c3d-dt-text dt-target)
        "     /     시작 간격 10     /     오른쪽이 +X 방향"))
      (set_tile "ontxt" (c3d-dt-report dt-on))
      (set_tile "frametxt" (c3d-dt-report dt-frame))
      (c3d-dt-draw "onimg" dt-on dt-target T)
      (c3d-dt-draw "frameimg" dt-frame dt-target nil)
      (setq *dt-target* dt-target *dt-on* dt-on *dt-frame* dt-frame)))
  (princ))

(defun c3d-dt-action (dt-value dt-preset / dt-result)
  (setq dt-result (vl-catch-all-apply 'c3d-dt-show (list dt-value dt-preset)))
  (if (vl-catch-all-error-p dt-result)
    (progn
      (if (null *dc-error*) (setq *dc-error* (vl-catch-all-error-message dt-result)))
      (done_dialog 0))))

(defun c3d-dt-lines ()
  '("c3d_dt : dialog { label = \"C3DMOVE L27   |   가상 이동 비교\";"
    "  : text { label = \"하늘색 = 허용 위치     주황색 = 벽     빨간 테두리 = 막힌 요청\"; }"
    "  : boxed_column { label = \"On   |   이동 경계 검사 · 회색은 최소 간격 2\";"
    "    : image { key = \"onimg\"; width = 68; height = 3; }"
    "    : text { key = \"ontxt\"; width = 68; } }"
    "  : boxed_column { label = \"Frame   |   도착 위치의 간섭만 검사\";"
    "    : image { key = \"frameimg\"; width = 68; height = 3; }"
    "    : text { key = \"frametxt\"; width = 68; } }"
    "  : text { key = \"request\"; width = 68; }"
    "  : slider { key = \"travel\"; layout = horizontal; min_value = 0; max_value = 320;"
    "    small_increment = 1; big_increment = 10; value = \"0\"; width = 68; }"
    "  : row {"
    "    : button { key = \"zero\"; label = \"시작 0\"; }"
    "    : button { key = \"near\"; label = \"접근 7.9\"; }"
    "    : button { key = \"edge\"; label = \"경계 8\"; }"
    "    : button { key = \"back\"; label = \"후퇴 6\"; }"
    "    : button { key = \"hit\"; label = \"겹침 11\"; }"
    "    : button { key = \"jump\"; label = \"벽 너머 32\"; } }"
    "  : text { label = \"슬라이더를 끌거나 버튼을 누르세요. 도면과 CMOVE 설정은 유지됩니다.\"; }"
    "  : button { key = \"cancel\"; label = \"닫기\"; is_cancel = true; is_default = true;"
    "    fixed_width = true; width = 14; alignment = centered; }"
    "}"))

(defun c3d-dt-run (/ dt-data dt-temp dt-line dt-button dt-exit
                      *dt-target* *dt-bodies* *dt-on* *dt-frame*)
  (setq dt-data (c3d-mtest-fixture) *dt-bodies* (cadr dt-data)
        *dt-on* '(0) *dt-frame* '(0)
        dt-temp (vl-filename-mktemp "C3D_DRAG_" nil ".dcl"))
  (if (or (not dt-temp) (findfile dt-temp) (not (setq *dt-stream* (open dt-temp "w"))))
    (c3d-d6c-fail "DCL_WRITE"))
  (setq *dt-file* dt-temp)
  (foreach dt-line (c3d-dt-lines) (write-line dt-line *dt-stream*))
  (close *dt-stream*)
  (setq *dt-stream* nil *dt-id* (load_dialog *dt-file*))
  (if (not (and (numberp *dt-id*) (> *dt-id* 0) (new_dialog "c3d_dt" *dt-id*)))
    (c3d-d6c-fail "DCL_LOAD"))
  (c3d-dt-show 0 T)
  (action_tile "travel" "(c3d-dt-action (atoi $value) nil)")
  (foreach dt-button '(("zero" 0) ("near" 79) ("edge" 80) ("back" 60) ("hit" 110) ("jump" 320))
    (action_tile (car dt-button) (strcat "(c3d-dt-action " (itoa (cadr dt-button)) " T)")))
  (action_tile "cancel" "(done_dialog 0)")
  (mode_tile "travel" 2)
  (setq dt-exit (start_dialog))
  (if *dc-error* (c3d-d6c-fail *dc-error*))
  (if (/= dt-exit 0) (c3d-d6c-fail "DCL_EXIT"))
  (if (not (equal (car dt-data) (c3d-ci22-capture nil)))
    (c3d-d6c-fail "COLLISION_SOURCE_CHANGED"))
  (princ (strcat "\n[C3DDRAGTEST] 가상 이동량 " (c3d-dt-text *dt-target*)
          "\n  On       " (c3d-dt-report *dt-on*)
          "\n  Frame    " (c3d-dt-report *dt-frame*)
          "\n  실제 CMOVE와 도면 반영은 별도 시험입니다.")))

(defun c:C3DDRAGTEST (/ *dc-error* *dt-stream* *dt-file* *dt-id* dt-error dt-result)
  (if (setq dt-error (c3d-mtest-blocker))
    (princ (strcat "\n[C3DDRAGTEST] " dt-error))
    (progn
      (setq dt-result (vl-catch-all-apply 'c3d-dt-run nil))
      (if *dt-stream* (vl-catch-all-apply 'close (list *dt-stream*)))
      (if (and (numberp *dt-id*) (> *dt-id* 0))
        (vl-catch-all-apply 'unload_dialog (list *dt-id*)))
      (if *dt-file*
        (progn
          (vl-catch-all-apply 'vl-file-delete (list *dt-file*))
          (if (findfile *dt-file*) (princ (strcat "\n임시 DCL 파일 확인 필요 / " *dt-file*)))))
      (if (vl-catch-all-error-p dt-result)
        (princ (strcat "\n[C3DDRAGTEST] HOLD / "
          (if *dc-error* *dc-error* (vl-catch-all-error-message dt-result)))))))
  (princ))

(princ "\n[C3DDRAGTEST] 같은 두 상자를 유지하고 C3DDRAGTEST로 가상 이동을 비교하세요.")
(princ)
