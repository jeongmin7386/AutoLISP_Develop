;;; Example 14 and custom mixed layouts. Each INSERT must own one solid,
;;; start upright and use a zero local base. Resolve leaves at OPEN time.
(defun c3d-mxp-fixture (mxp-doc / mxp-owner mxp-set mxp-i mxp-e mxp-row mxp-pos mxp-blocks mxp-stop)
  (if (and mxp-doc (eq mxp-doc (tblobjname "BLOCK" "*Model_Space"))
           (setq mxp-owner (c3d-owner (entget mxp-doc)))
           (= (getvar "INSUNITS") 4)
           (setq mxp-set (ssget "_X" (list (cons 410 (getvar "CTAB")))))
           (= 5 (sslength mxp-set)))
    (progn
      (setq mxp-i 0)
      (repeat 5
        (setq mxp-e (ssname mxp-set mxp-i) mxp-i (1+ mxp-i) mxp-row (entget mxp-e))
        (if (and (eq mxp-owner (c3d-owner mxp-row)) (c3d-dxf 5 mxp-row nil)
                 (eq mxp-e (handent (c3d-dxf 5 mxp-row nil))))
          (cond
            ((equal "3DSOLID" (c3d-dxf 0 mxp-row nil)) (setq mxp-stop mxp-e))
            ((and (equal "INSERT" (c3d-dxf 0 mxp-row nil))
                  (c3d-d6-vector-p (setq mxp-pos (c3d-dxf 10 mxp-row nil)))
                  (c3d-pp-insert-p mxp-row (c3d-dxf 2 mxp-row nil) (c3d-dxf 8 mxp-row nil) mxp-pos))
              (setq mxp-blocks (cons mxp-e mxp-blocks))))))
      (if (and mxp-stop (= 4 (length mxp-blocks))) (list mxp-blocks mxp-stop)))))

(defun c3d-mxp-select (mxp-doc mxp-bits / mxp-fixture mxp-blocks mxp-e mxp-reason
                       mxp-items mxp-before mxp-context mxp-role mxp-picks)
  (if (not (setq mxp-fixture (c3d-mxp-fixture mxp-doc)))
    (c3d-d6c-fail "mm 모형 공간에 단일 솔리드 블록 4개와 고정 3DSOLID 1개만 두세요. 블록은 회전 0, 축척 1, 정의 기준점은 원점이어야 합니다."))
  (setq mxp-blocks (car mxp-fixture) mxp-items (cons (cadr mxp-fixture) mxp-blocks)
        mxp-before (mapcar 'entget mxp-items) mxp-context (c3d-mprep-context mxp-doc mxp-bits))
  (foreach mxp-e mxp-blocks
    (if (or (setq mxp-reason (c3d-block-reason mxp-e))
            (setq mxp-reason (c3d-motion-block-reason mxp-e)))
      (c3d-d6c-fail mxp-reason)))
  (foreach mxp-role '("첫 레버 A" "가운데 슬라이더 B" "둘째 레버 C" "마지막 슬라이더 D")
    (if (not (setq mxp-e (car (entsel (strcat "\n" mxp-role " 블록을 선택하세요. ")))))
      (c3d-d6c-fail "블록 선택을 취소했습니다."))
    (if (not (and (eq mxp-doc (tblobjname "BLOCK" "*Model_Space"))
                  (member mxp-e mxp-blocks) (not (member mxp-e mxp-picks))))
      (c3d-d6c-fail "현재 모형의 서로 다른 블록 4개를 A, B, C, D 순서로 선택하세요."))
    (setq mxp-picks (cons mxp-e mxp-picks)))
  (if (not (and (null (c3d-mprep-ready)) (eq mxp-doc (tblobjname "BLOCK" "*Model_Space"))
                (equal mxp-before (mapcar 'entget mxp-items))
                (c3d-g6r-exact-p mxp-context (c3d-mprep-context mxp-doc mxp-bits))))
    (c3d-d6c-fail "블록을 선택하는 중 도면 또는 준비 조건이 바뀌었습니다."))
  (reverse (cons (cadr mxp-fixture) mxp-picks)))

;;; The example is strict about names, layers, origins and bounds. Custom
;;; drawings derive roles from picks and dimensions from the native layout.
(defun c3d-mxp-example (mxp-fixture / mxp-e mxp-row mxp-a mxp-b mxp-c mxp-d mxp-stop)
  (foreach mxp-e (car mxp-fixture)
    (setq mxp-row (entget mxp-e))
    (cond
      ((c3d-pp-insert-p mxp-row "C3DEX14_A" "C3D_MOVE" '(0.0 0.0 0.0)) (setq mxp-a mxp-e))
      ((c3d-pp-insert-p mxp-row "C3DEX14_B" "C3D_FOLLOW" '(16.0 5.0 0.0)) (setq mxp-b mxp-e))
      ((c3d-pp-insert-p mxp-row "C3DEX14_C" "C3D_RELAY" '(10.0 14.0 0.0)) (setq mxp-c mxp-e))
      ((c3d-pp-insert-p mxp-row "C3DEX14_D" "C3D_LIFT" '(28.0 21.0 0.0)) (setq mxp-d mxp-e))))
  (if (and mxp-a mxp-b mxp-c mxp-d (setq mxp-stop (cadr mxp-fixture))
           (equal (c3d-dxf 8 (entget mxp-stop) nil) "C3D_STOP"))
    (list mxp-a mxp-b mxp-c mxp-d mxp-stop)))

(defun c3d-mxp-bounds (mxp-rows mxp-scan)
  (equal (mapcar '(lambda (mxp-row)
           (c3d-r14-raw (c3d-r14-leaf (c3d-dxf 5 mxp-row nil) mxp-scan) mxp-scan)) mxp-rows)
    '(((-2.0 -2.0 0.0) (22.0 2.0 10.0))
      ((16.0 5.0 0.0) (24.0 10.0 10.0))
      ((8.0 12.0 0.0) (36.0 16.0 10.0))
      ((28.0 21.0 0.0) (39.0 26.0 10.0))
      ((28.0 34.0 0.0) (39.0 38.0 10.0))) 1.0e-8))

(defun c3d-mxp-current (mxp-doc / mxp-fixture mxp-items mxp-rows mxp-y mxp-handles mxp-scan mxp-layout)
  (if (and (setq mxp-fixture (c3d-mxp-fixture mxp-doc))
           (setq mxp-items (if *c3d-mxp-picks* *c3d-mxp-picks* (c3d-mxp-example mxp-fixture)))
           (eq (nth 4 mxp-items) (cadr mxp-fixture))
           (vl-every '(lambda (mxp-e) (member mxp-e (car mxp-fixture))) (c3d-take 4 mxp-items))
           (setq mxp-rows (mapcar 'entget mxp-items)
                 mxp-y (mapcar '(lambda (mxp-row) (cadr (c3d-dxf 10 mxp-row nil))) (c3d-take 4 mxp-rows)))
           ;; CMOVE recovers the two roles of each kind from the home Y order.
           (< (car mxp-y) (caddr mxp-y)) (< (cadr mxp-y) (nth 3 mxp-y))
           (setq mxp-handles (mapcar '(lambda (mxp-row) (cdr (assoc 5 mxp-row))) (c3d-take 4 mxp-rows))
                 mxp-scan (c3d-ci22-capture mxp-handles))
           (= 0 (c3d-get 'REFERENCE-COUNT mxp-scan))
           (= 5 (length (c3d-get 'BODIES mxp-scan)))
           (vl-every '(lambda (mxp-row) (c3d-rts-path-p mxp-row mxp-scan)) mxp-rows)
           (or *c3d-mxp-picks* (c3d-mxp-bounds mxp-rows mxp-scan))
           (setq mxp-layout (c3d-r15-layout mxp-rows mxp-scan))
           (eq mxp-doc (tblobjname "BLOCK" "*Model_Space")))
    (list mxp-items mxp-rows mxp-scan mxp-layout)))

;;; Do not close an idle group by default. No writes before the second scene
;;; read, the explicit End answer and the core's exact context comparison.
(defun c3d-mxp-undo (mxp-doc mxp-scene mxp-bits / mxp-context)
  (setq mxp-context (c3d-mprep-context mxp-doc mxp-bits))
  (initget "End Cancel")
  (if (not (equal "End" (getkword (if *c3d-mxp-picks*
      "\n열린 Undo 묶음 하나를 끝내고 레버와 슬라이더를 등록할까요? [End/Cancel] <Cancel> "
      "\n열린 Undo 묶음 하나를 끝내고 예제 14를 준비할까요? [End/Cancel] <Cancel> "))))
    (c3d-d6c-fail "준비를 취소했습니다. Undo 묶음은 그대로입니다."))
  (if (not (and (null (c3d-mprep-ready)) (equal mxp-scene (c3d-mxp-current mxp-doc))
                (c3d-g6r-exact-p mxp-context (c3d-mprep-context mxp-doc mxp-bits))))
    (c3d-d6c-fail "도면이나 준비 조건이 바뀌어 Undo 묶음을 종료하지 않았습니다."))
  (if (not (and (c3d-ue-entry (if *c3d-mxp-picks* "C3DMIXEDSET" "C3DMIXEDPREP"))
                (equal "IDLE_GROUP_ENDED" (c3d-get 'RESULT *c3d-ue-last*))
                (null (c3d-undo-ready-reason)) (null (c3d-mprep-ready))
                (equal mxp-scene (c3d-mxp-current mxp-doc))
                (c3d-g6r-exact-p mxp-context (c3d-mprep-context mxp-doc (- mxp-bits 8)))))
    (c3d-d6c-fail "Undo 종료 결과와 도면 상태를 확인하지 못했습니다. C3DRESULT를 확인하세요.")))

(defun c3d-mxp-check ()
  (if (not (and (equal *c3d-mxp-scene* (c3d-mxp-current *c3d-mxp-doc*))
                (null (c3d-undo-ready-reason)) (not (c3d-rs-live-command-p))
                (c3d-sync-reactor-live-p)))
    (c3d-d6c-fail "도면, 입력 또는 Undo 상태가 바뀌었습니다.")))

;;; All four independent joints are staged in memory and published together.
;;; Use each insert's WCS origin for its WORLD frame so all q values start at 0.
(defun c3d-mxp-build (/ mxp-items mxp-db mxp-session mxp-sync mxp-e mxp-stage mxp-id mxp-snap mxp-origin
                       mxp-seeds mxp-snaps mxp-plan mxp-write mxp-capture mxp-record mxp-install)
  (setq mxp-items (car *c3d-mxp-scene*) mxp-db (c3d-db)
        mxp-session *c3d-session* mxp-sync *c3d-sync*)
  (if (or (c3d-get 'PARTS mxp-db) (c3d-get 'MATES mxp-db) (c3d-get 'CONSTRAINTS mxp-db)
          (c3d-g6u-present-p) (not (eq *c3d-mxp-doc* (c3d-get 'DOC-TOKEN mxp-db))))
    (c3d-d6c-fail (if *c3d-mxp-picks* "기존 부품이나 메이트가 없는 도면에서 실행하세요."
                    "빈 세션의 원본 예제 14에서만 실행할 수 있습니다.")))
  (foreach mxp-e (c3d-take 4 mxp-items)
    (setq mxp-stage (c3d-mate-stage-part mxp-db mxp-e))
    (if (null (car mxp-stage)) (c3d-d6c-fail (cdr mxp-stage)))
    (setq mxp-id (c3d-get 'ID (car mxp-stage)) mxp-snap (c3d-get 'INITIAL (car mxp-stage))
          mxp-origin (cdr (assoc 10 (entget mxp-e)))
          mxp-seeds (append mxp-seeds (list mxp-id))
          mxp-snaps (append mxp-snaps (list (cons mxp-id mxp-snap)))
          mxp-stage (if (or (eq mxp-e (car mxp-items)) (eq mxp-e (caddr mxp-items)))
                     (c3d-mate-insert (cdr mxp-stage) mxp-id "WORLD" mxp-snap nil
                                      mxp-origin '(0.0 0.0 1.0))
                     (c3d-mate-insert-slider (cdr mxp-stage) mxp-id mxp-snap
                                             mxp-origin '(0.0 1.0 0.0))))
    (if (null (car mxp-stage)) (c3d-d6c-fail (cdr mxp-stage)))
    (setq mxp-db (cdr mxp-stage)))
  (setq mxp-db (c3d-put 'SELECTED (car mxp-seeds) mxp-db)
        mxp-plan (c3d-g6l-prepare mxp-db mxp-snaps mxp-seeds 1 "NEW_CURRENT_EPOCH"))
  (if (not (and (equal "PREPARED" (c3d-get 'STATUS mxp-plan))
                (equal "G4_FOREST" (c3d-get 'ROUTE mxp-plan))
                (equal mxp-seeds (c3d-get 'PART-IDS mxp-plan))
                (= 4 (length (c3d-get 'MATE-IDS mxp-plan)))
                (equal (mapcar '(lambda (mxp-j) (c3d-get 'TYPE mxp-j))
                               (c3d-get 'JOINTS (c3d-get 'MODEL mxp-plan))) '("PIN" "SLIDER" "PIN" "SLIDER"))
                (null (c3d-get 'FIXED (c3d-get 'MODEL mxp-plan)))
                (null (c3d-get 'OUTSIDE-PARTS mxp-plan))
                (null (c3d-get 'RELATIONS (c3d-get 'MODEL mxp-plan)))))
    (c3d-d6c-fail (strcat "레버와 슬라이더의 구동 범위를 확인하지 못했습니다. "
                           (vl-princ-to-string (c3d-get 'REASON mxp-plan)))))
  (c3d-mxp-check)
  (setq mxp-write (c3d-mate-publish mxp-db mxp-session mxp-sync))
  (if (not (equal mxp-write '(T)))
    (progn
      (if (or (not (c3d-au1-same-p mxp-session *c3d-session*))
              (not (c3d-au1-same-p mxp-sync *c3d-sync*)) (c3d-undo-ready-reason))
        (setq *c3d-mxp-blocked* T))
      (c3d-d6c-fail (cdr mxp-write))))
  (setq *c3d-mxp-published* T)
  (c3d-mxp-check)
  (if (not (equal mxp-db (c3d-db))) (c3d-d6c-fail "레버와 슬라이더 등록 결과가 다릅니다."))
  (setq mxp-capture (c3d-g6l-capture mxp-seeds 1 "NEW_CURRENT_EPOCH"))
  (if (not (and (equal "CAPTURED" (c3d-get 'STATUS mxp-capture))
                (c3d-au1-same-p mxp-plan (c3d-get 'PACKET mxp-capture))))
    (c3d-d6c-fail (strcat "구동 범위가 달라졌습니다. "
                           (vl-princ-to-string (c3d-get 'REASON mxp-capture)))))
  (c3d-mxp-check)
  (setq mxp-install (c3d-g6b-install mxp-capture) mxp-record (c3d-get 'RECORD mxp-install))
  (if (or (equal "RECOVERY_BLOCKED" (c3d-get 'STATUS mxp-install)) (c3d-undo-ready-reason))
    (setq *c3d-mxp-blocked* T))
  (if (not (and (not *c3d-mxp-blocked*) (equal "INSTALLED" (c3d-get 'STATUS mxp-install))
                (equal (c3d-get 'MODEL mxp-plan) (c3d-get 'MODEL mxp-record))
                (equal (c3d-get 'HANDLES mxp-record)
                  (mapcar '(lambda (mxp-id mxp-row) (cons mxp-id (c3d-dxf 5 mxp-row nil)))
                    mxp-seeds (c3d-take 4 (cadr *c3d-mxp-scene*))))
                (equal (c3d-get 'COORDINATES mxp-plan) (c3d-get 'COORDINATES mxp-record))
                (c3d-g6u-present-p)))
    (c3d-d6c-fail (strcat "레버와 슬라이더의 구동 등록을 확인하지 못했습니다. "
                           (vl-princ-to-string (c3d-get 'REASON mxp-install)))))
  (c3d-mxp-check)
  (setq *c3d-mxp-installed* T)
  (append (c3d-ux-result "MATE_CREATED"
                         "A와 C는 WORLD PIN +Z로, B와 D는 WORLD SLIDER +Y로 등록했습니다."
                         '(NOT_NEEDED))
          (list (cons 'STAGE (if *c3d-mxp-picks* "혼합 구동 등록" "예제 14 구동 등록"))
                (cons 'IDS mxp-seeds))))

(defun c3d-mxp-create (/ mxp-reason mxp-r)
  (if (setq mxp-reason (c3d-b1-mate-ready)) (c3d-ux-fail mxp-reason)
    (progn
      (setq mxp-r (vl-catch-all-apply 'c3d-mxp-build nil))
      (if (vl-catch-all-error-p mxp-r)
        (progn
          (setq mxp-reason (if *dc-error* *dc-error* (vl-catch-all-error-message mxp-r)))
          (if *c3d-mxp-blocked* (c3d-ux-result "RECOVERY_BLOCKED" mxp-reason nil)
            (c3d-ux-fail mxp-reason)))
        mxp-r))))

(defun c3d-mxp-run (mxp-custom / mxp-bits mxp-before mxp-reason *c3d-mxp-doc*
                     *c3d-mxp-picks* *c3d-mxp-scene* *c3d-mxp-installed*)
  (if (setq mxp-reason (c3d-mprep-ready)) (c3d-d6c-fail mxp-reason))
  (setq *c3d-mxp-doc* (tblobjname "BLOCK" "*Model_Space") mxp-bits (getvar "UNDOCTL"))
  (if mxp-custom (setq *c3d-mxp-picks* (c3d-mxp-select *c3d-mxp-doc* mxp-bits)))
  (setq *c3d-mxp-scene* (c3d-mxp-current *c3d-mxp-doc*))
  (if (null *c3d-mxp-scene*)
    (c3d-d6c-fail (if mxp-custom
      "회전축 A가 C보다, 슬라이더 B가 D보다 아래에 있어야 합니다. 선택 순서와 직육면체 형상, 고정 스토퍼 위치를 확인하세요."
      "OPEN으로 원본 C3DEX14_MIXED.dxf를 직접 여세요.")))
  (if (/= 0 (logand mxp-bits 8)) (c3d-mxp-undo *c3d-mxp-doc* *c3d-mxp-scene* mxp-bits))
  (c3d-mxp-check)
  (setq mxp-before (if (boundp '*c3d-ux-last*) *c3d-ux-last*))
  (if (and (null (c3d-mprep-ready)) (c3d-g6be-edit-ready))
    (c3d-ux-dispatch "C3DMATE" 'c3d-mxp-create))
  (if (not (and *c3d-mxp-installed* (boundp '*c3d-ux-last*) (not (eq mxp-before *c3d-ux-last*))
                (eq *c3d-mxp-doc* (c3d-get 'DOC *c3d-ux-last*))
                (equal "C3DMATE" (c3d-get 'COMMAND *c3d-ux-last*))
                (equal "MATE_CREATED" (c3d-get 'STATUS *c3d-ux-last*))))
    (c3d-d6c-fail (if *dc-error* *dc-error* "등록 결과를 확인하지 못했습니다. C3DRESULT를 확인하세요.")))
  (c3d-mxp-check)
  (setq *c3d-mxp-settings* (list *c3d-ci-setting* (if (boundp '*c3d-r8-doc*) *c3d-r8-doc*))
        *c3d-ci-setting* (list *c3d-mxp-doc* "On" 0.0))
  (if (not (equal (c3d-ci-setting) '("On" 0.0)))
    (c3d-d6c-fail "최소 간격 설정을 확인하지 못했습니다."))
  (if (not (c3d-r8-enable T)) (c3d-d6c-fail "밀기 설정을 확인하지 못했습니다.")))

(defun c3d-mxp-command (mxp-command / *dc-error* *c3d-mxp-published* *c3d-mxp-blocked*
                         *c3d-mxp-settings* mxp-result mxp-custom)
  (setq mxp-custom (equal mxp-command "C3DMIXEDSET")
        mxp-result (vl-catch-all-apply 'c3d-mxp-run (list mxp-custom)))
  (if (vl-catch-all-error-p mxp-result)
    (progn
      (if *c3d-mxp-settings*
        (setq *c3d-ci-setting* (car *c3d-mxp-settings*) *c3d-r8-doc* (cadr *c3d-mxp-settings*)))
      (princ (strcat "\n[" mxp-command "] " (if *c3d-mxp-blocked* "RECOVERY_BLOCKED" "HOLD") " / "
                     (if *dc-error* *dc-error* (vl-catch-all-error-message mxp-result))))
      (if (or *c3d-mxp-published* *c3d-mxp-blocked*)
        (princ (if mxp-custom
          "\n등록이 끝나지 않았습니다. 이동을 중단하고 C3DRESULT로 도면과 메이트 상태를 확인하세요."
          "\n준비가 끝나지 않았습니다. 이동을 중단하고 C3DRESULT를 확인한 뒤 원본 예제 14를 다시 여세요."))))
    (progn
      (princ (strcat "\n[" mxp-command "] READY / A·C WORLD PIN +Z, B·D WORLD SLIDER +Y / On / 최소 간격 0 mm / PUSH ON"))
      (princ (if mxp-custom
        "\nVS에서 실제(R)를 선택한 뒤 CMOVE로 첫 레버 A의 오른쪽 끝을 잡아 반시계 방향으로 돌리세요."
        "\nVS에서 실제(R)를 선택한 뒤 CMOVE로 하늘색 레버 A의 오른쪽 끝을 잡아 반시계 방향으로 돌리세요."))))
  (princ))

(defun c:C3DMIXEDPREP () (c3d-mxp-command "C3DMIXEDPREP"))
(defun c:C3DMIXEDSET () (c3d-mxp-command "C3DMIXEDSET"))
