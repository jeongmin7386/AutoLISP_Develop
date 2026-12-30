;;; Two static views of example 01. No mate, input token or Undo group is opened.
(defun c3d-alert-demo-idle ()
  (and (member (getvar "CMDACTIVE") '(0 32)) (not (c3d-rs-live-command-p))
       (= 1 (getvar "TILEMODE")) (/= 1 (getvar "CVPORT")) (= 0 (getvar "PERSPECTIVE"))
       (c3d-edit-context-p) (not *c3d-session*) (not *c3d-b2-journal*)
       (not *c3d-g6b-context*) (not *c3d-g6n-context*) (not *c3d-g6x-witness*)
       (not (c3d-g6u-present-p)) (not (dictsearch (namedobjdict) "C3D_ALIGN_HISTORY_B2"))))

(defun c3d-alert-demo-check (ad-doc ad-e ad-scene)
  (if (not (and (c3d-alert-demo-idle)
                (c3d-mprep-same ad-doc ad-e "C3DEX01_SLIDER" nil ad-scene)))
    (c3d-d6c-fail "도면 또는 예제 상태가 바뀌어 표시를 중단했습니다.")))

(defun c3d-alert-demo-rows (ad-handle ad-pose)
  (list (append (list ad-handle) (c3d-get 'POSITION ad-pose)
                (apply 'append (c3d-get 'ROTATION ad-pose)))))

;;; INSPECT owns the temporary graphics and the editor prompt for one view.
(defun c3d-alert-demo-inspect (ad-original ad-safe ad-packet)
  (C3D_PV_INSPECT_17 ad-original ad-safe
    (nth 0 ad-packet) (nth 1 ad-packet) (nth 2 ad-packet)
    (nth 3 ad-packet) (nth 4 ad-packet) (nth 5 ad-packet)
    (nth 6 ad-packet) (nth 7 ad-packet) (nth 8 ad-packet)))

(defun c3d-alert-demo-view (ad-doc ad-e ad-scene ad-bodies ad-mode ad-margin ad-from ad-to ad-kind
                           / ad-handle ad-safe ad-request ad-report ad-packet ad-result)
  (setq ad-handle (cdr (assoc 5 (entget ad-e)))
        ad-safe (c3d-g6-pose (list ad-from 0.0 0.0) (c3d-g6-mat3-identity))
        ad-request (c3d-g6-pose (list ad-to 0.0 0.0) (c3d-g6-mat3-identity))
        ad-report (c3d-ci-evaluate ad-mode ad-margin ad-bodies
          (list (cons "SLIDER01" ad-safe)) (list (cons "SLIDER01" ad-request)) "PREVIEW")
        ad-packet (c3d-alert-packet ad-report))
  (if (not (and (equal ad-kind (car ad-packet)) (= 9 (length ad-packet))
                (or (equal ad-kind "BOUND_HOLD") (c3d-get 'VOLUME-BOUND ad-report))))
    (c3d-d6c-fail (strcat "예상한 경고를 확인하지 못했습니다. " (c3d-ci-reason ad-report))))
  (c3d-alert-demo-check ad-doc ad-e ad-scene)
  (princ (if (equal ad-kind "BOUND_HOLD")
    "\n1/2  BOUND_HOLD  최소 간격 2 mm  /  표시 X=7  /  요청 X=8.1  /  주황색 간격 표시"
    "\n2/2  INTERFERENCE  체적 간섭  /  표시 X=9  /  요청 X=11  /  노란색 간섭 표시"))
  (setq ad-result (vl-catch-all-apply 'c3d-alert-demo-inspect
    (list (c3d-alert-demo-rows ad-handle (c3d-g6-world-pose))
          (c3d-alert-demo-rows ad-handle ad-safe) ad-packet)))
  (c3d-alert-demo-check ad-doc ad-e ad-scene)
  (cond
    ((vl-catch-all-error-p ad-result) (c3d-d6c-fail (vl-catch-all-error-message ad-result)))
    ((equal ad-result (list "INSPECTED" ad-kind)) T)
    ((equal ad-result '("CANCEL" "USER_CANCELLED")) nil)
    (T (c3d-d6c-fail (strcat "경고 표시를 확인하지 못했습니다. " (vl-princ-to-string ad-result))))))

(defun c3d-alert-demo-run (/ *ci-model-pair* ad-doc ad-e ad-scene ad-bodies ad-jog)
  (if (not (and (boundp '*c3d-jb-loaded-product*) (equal *c3d-jb-loaded-product* "1.86.2-COLLISION")
                (c3d-ci-2022-p) (c3d-ci22-ready)))
    (c3d-d6c-fail "AutoCAD 2022에서 R7 로더와 검사 DLL을 확인하세요."))
  (if (not (c3d-alert-demo-idle))
    (c3d-d6c-fail "다른 명령을 마치고 원본 예제 01의 모형 탭에서 C3DMOVEPREP 전에 실행하세요."))
  (if (not (equal "READY" (c3d-get 'STATUS (setq ad-jog (c3d-jb-check)))))
    (c3d-d6c-fail (strcat "R7에 동봉된 입력 DLL을 확인하세요. " (c3d-get 'REASON ad-jog))))
  (if (not (and (setq ad-doc (tblobjname "BLOCK" "*Model_Space"))
                (setq ad-e (car (c3d-ex-fixture)))
                (equal "C3DEX01_SLIDER" (cdr (assoc 2 (entget ad-e))))
                (setq ad-scene (c3d-mprep-scene ad-e nil))
                (eq ad-doc (tblobjname "BLOCK" "*Model_Space"))))
    (c3d-d6c-fail "OPEN으로 원본 C3DEX01_SLIDER.dxf를 직접 여세요."))
  (setq ad-bodies (c3d-ci-bind ad-scene
    (list (list '(ID . "SLIDER01") (cons 'HANDLE (cdr (assoc 5 (entget ad-e))))
                (cons 'POSE (c3d-g6-world-pose))))))
  (princ "\n[C3DALERTDEMO] 도면과 CMOVE 설정은 변경하지 않습니다. 색상 표시는 추정 영역입니다.")
  (princ "\nEnter로 다음 단계로 진행하고 Esc로 종료합니다.")
  (and (c3d-alert-demo-view ad-doc ad-e ad-scene ad-bodies "On" 2.0 7.0 8.1 "BOUND_HOLD")
       (c3d-alert-demo-view ad-doc ad-e ad-scene ad-bodies "Frame" 0.0 9.0 11.0 "INTERFERENCE")))

(defun c:C3DALERTDEMO (/ *dc-error* ad-result)
  (setq ad-result (vl-catch-all-apply 'c3d-alert-demo-run nil))
  (princ (cond
    ((vl-catch-all-error-p ad-result)
      (strcat "\n[C3DALERTDEMO] HOLD / " (if *dc-error* *dc-error* (vl-catch-all-error-message ad-result))))
    (ad-result "\n[C3DALERTDEMO] PASS 2/2 / 경고 표시를 마쳤습니다.")
    (T "\n[C3DALERTDEMO] 취소했습니다.")))
  (princ))
