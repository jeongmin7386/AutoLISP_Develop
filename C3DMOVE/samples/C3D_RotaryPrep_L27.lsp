;;; Example 13. A lever rotates about its insert origin and lifts a vertical slider.
(defun c3d-rtp-fixture (rtp-doc / rtp-owner rtp-set rtp-i rtp-e rtp-row rtp-a rtp-b rtp-wall)
  (if (and rtp-doc (eq rtp-doc (tblobjname "BLOCK" "*Model_Space"))
           (setq rtp-owner (c3d-owner (entget rtp-doc)))
           (= (getvar "INSUNITS") 4)
           (setq rtp-set (ssget "_X" (list (cons 410 (getvar "CTAB")))))
           (= 3 (sslength rtp-set)))
    (progn
      (setq rtp-i 0)
      (repeat 3
        (setq rtp-e (ssname rtp-set rtp-i) rtp-i (1+ rtp-i) rtp-row (entget rtp-e))
        (if (and (eq rtp-owner (c3d-owner rtp-row)) (c3d-dxf 5 rtp-row nil))
          (cond
            ((c3d-pp-insert-p rtp-row "C3DEX13_LEVER" "C3D_MOVE" '(0.0 0.0 0.0))
              (setq rtp-a rtp-e))
            ((c3d-pp-insert-p rtp-row "C3DEX13_SLIDER" "C3D_FOLLOW" '(6.0 8.0 0.0))
              (setq rtp-b rtp-e))
            ((and (equal "3DSOLID" (c3d-dxf 0 rtp-row nil))
                  (equal "C3D_STOP" (c3d-dxf 8 rtp-row nil)))
              (setq rtp-wall rtp-e)))))
      (if (and rtp-a rtp-b rtp-wall) (list rtp-a rtp-b rtp-wall)))))

;;; The native rotary proof also checks the local bounds and pivot transform.
;;; Derive its path from the opened drawing, not from the original DXF handles.
(defun c3d-rtp-lever-p (rtp-row / rtp-def rtp-leaf rtp-path rtp-answer)
  (setq rtp-def (tblsearch "BLOCK" (c3d-dxf 2 rtp-row nil))
        rtp-leaf (c3d-dxf -2 rtp-def nil)
        rtp-path (strcat (c3d-dxf 5 rtp-row nil) "/" (c3d-dxf 5 (entget rtp-leaf) nil))
        rtp-answer (C3D_CI22_LEVER_8 rtp-path 0.0))
  (if (equal rtp-answer "LEVER") T
    (c3d-d6c-fail (strcat "레버 형상 또는 회전축 확인 실패 / " rtp-path " / "
                           (vl-princ-to-string rtp-answer)))))

(defun c3d-rtp-scene (rtp-doc / rtp-items rtp-rows rtp-handles rtp-scan rtp-solids)
  (if (and (setq rtp-items (c3d-rtp-fixture rtp-doc))
           (setq rtp-rows (mapcar 'entget rtp-items)
                 rtp-handles (mapcar '(lambda (rtp-row) (cdr (assoc 5 rtp-row))) (c3d-take 2 rtp-rows)))
           (equal (mapcar 'handent rtp-handles) (c3d-take 2 rtp-items))
           (setq rtp-scan (c3d-ci22-capture rtp-handles) rtp-solids (c3d-get 'BODIES rtp-scan))
           (= 0 (c3d-get 'REFERENCE-COUNT rtp-scan))
           (= 3 (length rtp-solids))
           (c3d-rp-body-p rtp-solids (car rtp-rows) '((-2.0 -2.0 0.0) (20.0 2.0 10.0)) nil nil)
           (c3d-rp-body-p rtp-solids (cadr rtp-rows) '((6.0 8.0 0.0) (24.0 14.0 10.0)) nil nil)
           (c3d-rp-body-p rtp-solids (caddr rtp-rows) '((6.0 22.0 0.0) (24.0 26.0 10.0)) nil nil)
           (c3d-rtp-lever-p (car rtp-rows))
           (eq rtp-doc (tblobjname "BLOCK" "*Model_Space")))
    (list rtp-items rtp-rows rtp-scan)))

;;; For a custom drawing, roles come solely from the two picks. The BLOCK
;;; checks still require one leaf solid, an identity basis and a zero base.
(defun c3d-rts-fixture (rts-doc / rts-owner rts-set rts-i rts-e rts-row rts-pos rts-blocks rts-stop)
  (if (and rts-doc (eq rts-doc (tblobjname "BLOCK" "*Model_Space"))
           (setq rts-owner (c3d-owner (entget rts-doc)))
           (= (getvar "INSUNITS") 4)
           (setq rts-set (ssget "_X" (list (cons 410 (getvar "CTAB")))))
           (= 3 (sslength rts-set)))
    (progn
      (setq rts-i 0)
      (repeat 3
        (setq rts-e (ssname rts-set rts-i) rts-i (1+ rts-i) rts-row (entget rts-e))
        (if (and (eq rts-owner (c3d-owner rts-row)) (c3d-dxf 5 rts-row nil)
                 (eq rts-e (handent (c3d-dxf 5 rts-row nil))))
          (cond
            ((equal "3DSOLID" (c3d-dxf 0 rts-row nil)) (setq rts-stop rts-e))
            ((and (equal "INSERT" (c3d-dxf 0 rts-row nil))
                  (c3d-d6-vector-p (setq rts-pos (c3d-dxf 10 rts-row nil)))
                  (c3d-pp-insert-p rts-row (c3d-dxf 2 rts-row nil) (c3d-dxf 8 rts-row nil) rts-pos))
              (setq rts-blocks (cons rts-e rts-blocks))))))
      (if (and rts-stop (= 2 (length rts-blocks))) (list rts-blocks rts-stop)))))

(defun c3d-rts-select (rts-doc rts-bits / rts-fixture rts-blocks rts-e rts-reason
                       rts-items rts-before rts-context rts-lever rts-slider)
  (if (not (setq rts-fixture (c3d-rts-fixture rts-doc)))
    (c3d-d6c-fail "mm 모형 공간에 단일 솔리드 블록 2개와 고정 3DSOLID 1개만 두세요. 블록은 회전 0, 축척 1, 정의 기준점은 원점이어야 합니다."))
  (setq rts-blocks (car rts-fixture) rts-items (cons (cadr rts-fixture) rts-blocks)
        rts-before (mapcar 'entget rts-items) rts-context (c3d-mprep-context rts-doc rts-bits))
  (foreach rts-e rts-blocks
    (if (or (setq rts-reason (c3d-block-reason rts-e))
            (setq rts-reason (c3d-motion-block-reason rts-e)))
      (c3d-d6c-fail rts-reason)))
  (if (not (setq rts-lever (car (entsel "\n회전축에 삽입점이 있는 레버 블록을 선택하세요. "))))
    (c3d-d6c-fail "레버 선택을 취소했습니다."))
  (if (not (and (member rts-lever rts-blocks) (eq rts-doc (tblobjname "BLOCK" "*Model_Space"))))
    (c3d-d6c-fail "현재 모형의 레버 블록을 선택하세요."))
  (if (not (setq rts-slider (car (entsel "\n밑면의 왼쪽 아래 꼭짓점에 삽입점이 있는 슬라이더 블록을 선택하세요. "))))
    (c3d-d6c-fail "슬라이더 선택을 취소했습니다."))
  (if (or (eq rts-slider rts-lever) (not (member rts-slider rts-blocks)))
    (c3d-d6c-fail "레버와 다른 슬라이더 블록을 선택하세요."))
  (if (not (and (null (c3d-mprep-ready)) (eq rts-doc (tblobjname "BLOCK" "*Model_Space"))
                (equal rts-before (mapcar 'entget rts-items))
                (c3d-g6r-exact-p rts-context (c3d-mprep-context rts-doc rts-bits))))
    (c3d-d6c-fail "블록을 선택하는 중 도면 또는 준비 조건이 바뀌었습니다."))
  (list rts-lever rts-slider (cadr rts-fixture)))

(defun c3d-rts-path-p (rts-row rts-scan / rts-path rts-def rts-leaf)
  (setq rts-path (c3d-dxf 5 rts-row nil))
  (if (equal "INSERT" (c3d-dxf 0 rts-row nil))
    (setq rts-def (tblsearch "BLOCK" (c3d-dxf 2 rts-row nil))
          rts-leaf (c3d-dxf -2 rts-def nil)
          rts-path (strcat rts-path "/" (c3d-dxf 5 (entget rts-leaf) ""))))
  (assoc rts-path (cddr (c3d-get 'RAW rts-scan))))

;;; Revalidate the original entity identities, raw scan and certified profile
;;; on each side of the Undo prompt, publication and typed ledger install.
(defun c3d-rts-scene (rts-doc rts-items / rts-fixture rts-rows rts-handles rts-scan rts-profile)
  (if (and (setq rts-fixture (c3d-rts-fixture rts-doc))
           (member (car rts-items) (car rts-fixture)) (member (cadr rts-items) (car rts-fixture))
           (eq (caddr rts-items) (cadr rts-fixture))
           (setq rts-rows (mapcar 'entget rts-items)
                 rts-handles (mapcar '(lambda (rts-row) (cdr (assoc 5 rts-row))) (c3d-take 2 rts-rows)))
           (equal (caddr (cdr (assoc 10 (car rts-rows)))) (caddr (cdr (assoc 10 (cadr rts-rows)))) 1.0e-9)
           (setq rts-scan (c3d-ci22-capture rts-handles))
           (= 0 (c3d-get 'REFERENCE-COUNT rts-scan))
           (= 3 (length (c3d-get 'BODIES rts-scan)))
           (vl-every '(lambda (rts-row) (c3d-rts-path-p rts-row rts-scan)) rts-rows)
           (setq rts-profile (c3d-r14-layout (car rts-rows) (cadr rts-rows) (caddr rts-rows) rts-scan))
           (eq rts-doc (tblobjname "BLOCK" "*Model_Space")))
    (list rts-items rts-rows rts-scan rts-profile)))

(defun c3d-rtp-current (rtp-doc)
  (if *c3d-rtp-picks* (c3d-rts-scene rtp-doc *c3d-rtp-picks*) (c3d-rtp-scene rtp-doc)))

;;; Do not close an idle group by default. No writes before the second scene
;;; read, the explicit End answer and the core's exact context comparison.
(defun c3d-rtp-undo (rtp-doc rtp-scene rtp-bits / rtp-context)
  (setq rtp-context (c3d-mprep-context rtp-doc rtp-bits))
  (initget "End Cancel")
  (if (not (equal "End" (getkword (if *c3d-rtp-picks*
      "\n열린 Undo 묶음 하나를 끝내고 레버와 슬라이더를 등록할까요? [End/Cancel] <Cancel> "
      "\n열린 Undo 묶음 하나를 끝내고 예제 13을 준비할까요? [End/Cancel] <Cancel> "))))
    (c3d-d6c-fail "준비를 취소했습니다. Undo 묶음은 그대로입니다."))
  (if (not (and (null (c3d-mprep-ready)) (equal rtp-scene (c3d-rtp-current rtp-doc))
                (c3d-g6r-exact-p rtp-context (c3d-mprep-context rtp-doc rtp-bits))))
    (c3d-d6c-fail "도면이나 준비 조건이 바뀌어 Undo 묶음을 종료하지 않았습니다."))
  (if (not (and (c3d-ue-entry (if *c3d-rtp-picks* "C3DROTARYSET" "C3DROTARYPREP"))
                (equal "IDLE_GROUP_ENDED" (c3d-get 'RESULT *c3d-ue-last*))
                (null (c3d-undo-ready-reason)) (null (c3d-mprep-ready))
                (equal rtp-scene (c3d-rtp-current rtp-doc))
                (c3d-g6r-exact-p rtp-context (c3d-mprep-context rtp-doc (- rtp-bits 8)))))
    (c3d-d6c-fail "Undo 종료 결과와 도면 상태를 확인하지 못했습니다. C3DRESULT를 확인하세요.")))

(defun c3d-rtp-check ()
  (if (not (and (equal *c3d-rtp-scene* (c3d-rtp-current *c3d-rtp-doc*))
                (null (c3d-undo-ready-reason)) (not (c3d-rs-live-command-p))
                (c3d-sync-reactor-live-p)))
    (c3d-d6c-fail "도면, 입력 또는 Undo 상태가 바뀌었습니다.")))

;;; Both independent joints are staged in memory and published together.
;;; Use each insert's WCS origin for its WORLD frame so all q values start at 0.
(defun c3d-rtp-build (/ rtp-items rtp-db rtp-session rtp-sync rtp-e rtp-stage rtp-id rtp-snap rtp-origin
                       rtp-seeds rtp-snaps rtp-plan rtp-write rtp-capture rtp-record rtp-install)
  (setq rtp-items (car *c3d-rtp-scene*) rtp-db (c3d-db)
        rtp-session *c3d-session* rtp-sync *c3d-sync*)
  (if (or (c3d-get 'PARTS rtp-db) (c3d-get 'MATES rtp-db) (c3d-get 'CONSTRAINTS rtp-db)
          (c3d-g6u-present-p) (not (eq *c3d-rtp-doc* (c3d-get 'DOC-TOKEN rtp-db))))
    (c3d-d6c-fail (if *c3d-rtp-picks* "기존 부품이나 메이트가 없는 도면에서 실행하세요."
                    "빈 세션의 원본 예제 13에서만 실행할 수 있습니다.")))
  (foreach rtp-e (c3d-take 2 rtp-items)
    (setq rtp-stage (c3d-mate-stage-part rtp-db rtp-e))
    (if (null (car rtp-stage)) (c3d-d6c-fail (cdr rtp-stage)))
    (setq rtp-id (c3d-get 'ID (car rtp-stage)) rtp-snap (c3d-get 'INITIAL (car rtp-stage))
          rtp-origin (cdr (assoc 10 (entget rtp-e)))
          rtp-seeds (append rtp-seeds (list rtp-id))
          rtp-snaps (append rtp-snaps (list (cons rtp-id rtp-snap)))
          rtp-stage (if (eq rtp-e (car rtp-items))
                     (c3d-mate-insert (cdr rtp-stage) rtp-id "WORLD" rtp-snap nil
                                      rtp-origin '(0.0 0.0 1.0))
                     (c3d-mate-insert-slider (cdr rtp-stage) rtp-id rtp-snap
                                             rtp-origin '(0.0 1.0 0.0))))
    (if (null (car rtp-stage)) (c3d-d6c-fail (cdr rtp-stage)))
    (setq rtp-db (cdr rtp-stage)))
  (setq rtp-db (c3d-put 'SELECTED (car rtp-seeds) rtp-db)
        rtp-plan (c3d-g6l-prepare rtp-db rtp-snaps rtp-seeds 1 "NEW_CURRENT_EPOCH"))
  (if (not (and (equal "PREPARED" (c3d-get 'STATUS rtp-plan))
                (equal "G4_FOREST" (c3d-get 'ROUTE rtp-plan))
                (equal rtp-seeds (c3d-get 'PART-IDS rtp-plan))
                (= 2 (length (c3d-get 'MATE-IDS rtp-plan)))
                (equal (mapcar '(lambda (rtp-j) (c3d-get 'TYPE rtp-j))
                               (c3d-get 'JOINTS (c3d-get 'MODEL rtp-plan))) '("PIN" "SLIDER"))
                (null (c3d-get 'FIXED (c3d-get 'MODEL rtp-plan)))
                (null (c3d-get 'OUTSIDE-PARTS rtp-plan))
                (null (c3d-get 'RELATIONS (c3d-get 'MODEL rtp-plan)))))
    (c3d-d6c-fail (strcat "레버와 슬라이더의 구동 범위를 확인하지 못했습니다. "
                           (vl-princ-to-string (c3d-get 'REASON rtp-plan)))))
  (c3d-rtp-check)
  (setq rtp-write (c3d-mate-publish rtp-db rtp-session rtp-sync))
  (if (not (equal rtp-write '(T)))
    (progn
      (if (or (not (c3d-au1-same-p rtp-session *c3d-session*))
              (not (c3d-au1-same-p rtp-sync *c3d-sync*)) (c3d-undo-ready-reason))
        (setq *c3d-rtp-blocked* T))
      (c3d-d6c-fail (cdr rtp-write))))
  (setq *c3d-rtp-published* T)
  (c3d-rtp-check)
  (if (not (equal rtp-db (c3d-db))) (c3d-d6c-fail "레버와 슬라이더 등록 결과가 다릅니다."))
  (setq rtp-capture (c3d-g6l-capture rtp-seeds 1 "NEW_CURRENT_EPOCH"))
  (if (not (and (equal "CAPTURED" (c3d-get 'STATUS rtp-capture))
                (c3d-au1-same-p rtp-plan (c3d-get 'PACKET rtp-capture))))
    (c3d-d6c-fail (strcat "구동 범위가 달라졌습니다. "
                           (vl-princ-to-string (c3d-get 'REASON rtp-capture)))))
  (c3d-rtp-check)
  (setq rtp-install (c3d-g6b-install rtp-capture) rtp-record (c3d-get 'RECORD rtp-install))
  (if (or (equal "RECOVERY_BLOCKED" (c3d-get 'STATUS rtp-install)) (c3d-undo-ready-reason))
    (setq *c3d-rtp-blocked* T))
  (if (not (and (not *c3d-rtp-blocked*) (equal "INSTALLED" (c3d-get 'STATUS rtp-install))
                (equal (c3d-get 'MODEL rtp-plan) (c3d-get 'MODEL rtp-record))
                (equal (c3d-get 'HANDLES rtp-record)
                  (mapcar '(lambda (rtp-id rtp-row) (cons rtp-id (c3d-dxf 5 rtp-row nil)))
                    rtp-seeds (c3d-take 2 (cadr *c3d-rtp-scene*))))
                (equal (c3d-get 'COORDINATES rtp-plan) (c3d-get 'COORDINATES rtp-record))
                (c3d-g6u-present-p)))
    (c3d-d6c-fail (strcat "레버와 슬라이더의 구동 등록을 확인하지 못했습니다. "
                           (vl-princ-to-string (c3d-get 'REASON rtp-install)))))
  (c3d-rtp-check)
  (setq *c3d-rtp-installed* T)
  (append (c3d-ux-result "MATE_CREATED"
                         (if *c3d-rtp-picks* "선택한 레버를 WORLD PIN +Z로, 슬라이더를 WORLD SLIDER +Y로 등록했습니다."
                           "레버를 WORLD PIN +Z로, 초록색 블록을 WORLD SLIDER +Y로 등록했습니다.")
                         '(NOT_NEEDED))
          (list (cons 'STAGE (if *c3d-rtp-picks* "레버와 슬라이더 구동 등록" "예제 13 구동 등록"))
                (cons 'IDS rtp-seeds))))

(defun c3d-rtp-create (/ rtp-reason rtp-r)
  (if (setq rtp-reason (c3d-b1-mate-ready)) (c3d-ux-fail rtp-reason)
    (progn
      (setq rtp-r (vl-catch-all-apply 'c3d-rtp-build nil))
      (if (vl-catch-all-error-p rtp-r)
        (progn
          (setq rtp-reason (if *dc-error* *dc-error* (vl-catch-all-error-message rtp-r)))
          (if *c3d-rtp-blocked* (c3d-ux-result "RECOVERY_BLOCKED" rtp-reason nil)
            (c3d-ux-fail rtp-reason)))
        rtp-r))))

(defun c3d-rtp-run (rtp-custom / rtp-bits rtp-before rtp-reason *c3d-rtp-doc*
                     *c3d-rtp-picks* *c3d-rtp-scene* *c3d-rtp-installed*)
  (if (setq rtp-reason (c3d-mprep-ready)) (c3d-d6c-fail rtp-reason))
  (setq *c3d-rtp-doc* (tblobjname "BLOCK" "*Model_Space") rtp-bits (getvar "UNDOCTL"))
  (if rtp-custom (setq *c3d-rtp-picks* (c3d-rts-select *c3d-rtp-doc* rtp-bits)))
  (setq *c3d-rtp-scene* (c3d-rtp-current *c3d-rtp-doc*))
  (if (null *c3d-rtp-scene*)
    (c3d-d6c-fail (if rtp-custom
      "레버와 슬라이더의 선택 순서, 삽입점 높이, 직육면체 형상과 고정 스토퍼 위치를 확인하세요."
      "OPEN으로 원본 C3DEX13_ROTARY.dxf를 직접 여세요.")))
  (if (/= 0 (logand rtp-bits 8)) (c3d-rtp-undo *c3d-rtp-doc* *c3d-rtp-scene* rtp-bits))
  (c3d-rtp-check)
  (setq rtp-before (if (boundp '*c3d-ux-last*) *c3d-ux-last*))
  (if (and (null (c3d-mprep-ready)) (c3d-g6be-edit-ready))
    (c3d-ux-dispatch "C3DMATE" 'c3d-rtp-create))
  (if (not (and *c3d-rtp-installed* (boundp '*c3d-ux-last*) (not (eq rtp-before *c3d-ux-last*))
                (eq *c3d-rtp-doc* (c3d-get 'DOC *c3d-ux-last*))
                (equal "C3DMATE" (c3d-get 'COMMAND *c3d-ux-last*))
                (equal "MATE_CREATED" (c3d-get 'STATUS *c3d-ux-last*))))
    (c3d-d6c-fail (if *dc-error* *dc-error* "등록 결과를 확인하지 못했습니다. C3DRESULT를 확인하세요.")))
  (c3d-rtp-check)
  (setq *c3d-rtp-settings* (list *c3d-ci-setting* (if (boundp '*c3d-r8-doc*) *c3d-r8-doc*))
        *c3d-ci-setting* (list *c3d-rtp-doc* "On" 0.0))
  (if (not (equal (c3d-ci-setting) '("On" 0.0)))
    (c3d-d6c-fail "최소 간격 설정을 확인하지 못했습니다."))
  (if (not (c3d-r8-enable T)) (c3d-d6c-fail "밀기 설정을 확인하지 못했습니다.")))

(defun c3d-rtp-command (rtp-command / *dc-error* *c3d-rtp-published* *c3d-rtp-blocked*
                         *c3d-rtp-settings* rtp-result rtp-custom)
  (setq rtp-custom (equal rtp-command "C3DROTARYSET")
        rtp-result (vl-catch-all-apply 'c3d-rtp-run (list rtp-custom)))
  (if (vl-catch-all-error-p rtp-result)
    (progn
      (if *c3d-rtp-settings*
        (setq *c3d-ci-setting* (car *c3d-rtp-settings*) *c3d-r8-doc* (cadr *c3d-rtp-settings*)))
      (princ (strcat "\n[" rtp-command "] " (if *c3d-rtp-blocked* "RECOVERY_BLOCKED" "HOLD") " / "
                     (if *dc-error* *dc-error* (vl-catch-all-error-message rtp-result))))
      (if (or *c3d-rtp-published* *c3d-rtp-blocked*)
        (princ (if rtp-custom
          "\n등록이 끝나지 않았습니다. 이동을 중단하고 C3DRESULT로 도면과 메이트 상태를 확인하세요."
          "\n준비가 끝나지 않았습니다. 이동을 중단하고 C3DRESULT를 확인한 뒤 원본 예제 13을 다시 여세요."))))
    (progn
      (princ (strcat "\n[" rtp-command "] READY / WORLD PIN +Z, SLIDER +Y / On / 최소 간격 0 mm / PUSH ON"))
      (princ (if rtp-custom
        "\nVS에서 실제(R)를 선택한 뒤 CMOVE로 레버의 오른쪽 끝을 잡아 반시계 방향으로 돌리세요."
        "\nVS에서 실제(R)를 선택한 뒤 CMOVE로 하늘색 레버의 오른쪽 끝을 잡아 반시계 방향으로 돌리세요."))))
  (princ))

(defun c:C3DROTARYPREP () (c3d-rtp-command "C3DROTARYPREP"))
(defun c:C3DROTARYSET () (c3d-rtp-command "C3DROTARYSET"))
