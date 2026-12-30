;;; Example 15 and custom lever trains. Each INSERT must own one solid,
;;; start upright and use a zero local base. Resolve leaves at OPEN time.
(defun c3d-lvp-fixture (lvp-doc / lvp-owner lvp-set lvp-i lvp-e lvp-row lvp-pos lvp-blocks lvp-stop)
  (if (and lvp-doc (eq lvp-doc (tblobjname "BLOCK" "*Model_Space"))
           (setq lvp-owner (c3d-owner (entget lvp-doc)))
           (= (getvar "INSUNITS") 4)
           (setq lvp-set (ssget "_X" (list (cons 410 (getvar "CTAB")))))
           (= 4 (sslength lvp-set)))
    (progn
      (setq lvp-i 0)
      (repeat 4
        (setq lvp-e (ssname lvp-set lvp-i) lvp-i (1+ lvp-i) lvp-row (entget lvp-e))
        (if (and (eq lvp-owner (c3d-owner lvp-row)) (c3d-dxf 5 lvp-row nil)
                 (eq lvp-e (handent (c3d-dxf 5 lvp-row nil))))
          (cond
            ((equal "3DSOLID" (c3d-dxf 0 lvp-row nil)) (setq lvp-stop lvp-e))
            ((and (equal "INSERT" (c3d-dxf 0 lvp-row nil))
                  (c3d-d6-vector-p (setq lvp-pos (c3d-dxf 10 lvp-row nil)))
                  (c3d-pp-insert-p lvp-row (c3d-dxf 2 lvp-row nil) (c3d-dxf 8 lvp-row nil) lvp-pos))
              (setq lvp-blocks (cons lvp-e lvp-blocks))))))
      (if (and lvp-stop (= 3 (length lvp-blocks))) (list lvp-blocks lvp-stop)))))

(defun c3d-lvp-select (lvp-doc lvp-bits / lvp-fixture lvp-blocks lvp-e lvp-reason
                       lvp-items lvp-before lvp-context lvp-role lvp-picks)
  (if (not (setq lvp-fixture (c3d-lvp-fixture lvp-doc)))
    (c3d-d6c-fail "mm 모형 공간에 단일 솔리드 블록 3개와 고정 3DSOLID 1개만 두세요. 블록은 회전 0, 축척 1, 정의 기준점은 원점이어야 합니다."))
  (setq lvp-blocks (car lvp-fixture) lvp-items (cons (cadr lvp-fixture) lvp-blocks)
        lvp-before (mapcar 'entget lvp-items) lvp-context (c3d-mprep-context lvp-doc lvp-bits))
  (foreach lvp-e lvp-blocks
    (if (or (setq lvp-reason (c3d-block-reason lvp-e))
            (setq lvp-reason (c3d-motion-block-reason lvp-e)))
      (c3d-d6c-fail lvp-reason)))
  (foreach lvp-role '("아래 레버 A" "가운데 레버 B" "위 레버 C")
    (if (not (setq lvp-e (car (entsel (strcat "\n" lvp-role " 블록을 선택하세요. ")))))
      (c3d-d6c-fail "블록 선택을 취소했습니다."))
    (if (not (and (eq lvp-doc (tblobjname "BLOCK" "*Model_Space"))
                  (member lvp-e lvp-blocks) (not (member lvp-e lvp-picks))))
      (c3d-d6c-fail "현재 모형의 서로 다른 블록 3개를 A, B, C 순서로 선택하세요."))
    (setq lvp-picks (cons lvp-e lvp-picks)))
  (if (not (and (null (c3d-mprep-ready)) (eq lvp-doc (tblobjname "BLOCK" "*Model_Space"))
                (equal lvp-before (mapcar 'entget lvp-items))
                (c3d-g6r-exact-p lvp-context (c3d-mprep-context lvp-doc lvp-bits))))
    (c3d-d6c-fail "블록을 선택하는 중 도면 또는 준비 조건이 바뀌었습니다."))
  (reverse (cons (cadr lvp-fixture) lvp-picks)))

;;; The example is strict about names, layers, origins and bounds. Custom
;;; drawings derive roles from picks and dimensions from the native layout.
(defun c3d-lvp-example (lvp-fixture / lvp-e lvp-row lvp-a lvp-b lvp-c lvp-stop)
  (foreach lvp-e (car lvp-fixture)
    (setq lvp-row (entget lvp-e))
    (cond
      ((c3d-pp-insert-p lvp-row "C3DEX15_A" "C3D_MOVE" '(0.0 0.0 0.0)) (setq lvp-a lvp-e))
      ((c3d-pp-insert-p lvp-row "C3DEX15_B" "C3D_FOLLOW" '(8.0 10.0 0.0)) (setq lvp-b lvp-e))
      ((c3d-pp-insert-p lvp-row "C3DEX15_C" "C3D_RELAY" '(16.0 20.0 0.0)) (setq lvp-c lvp-e))))
  (if (and lvp-a lvp-b lvp-c (setq lvp-stop (cadr lvp-fixture))
           (equal (c3d-dxf 8 (entget lvp-stop) nil) "C3D_STOP"))
    (list lvp-a lvp-b lvp-c lvp-stop)))

(defun c3d-lvp-bounds (lvp-rows lvp-scan)
  (equal (mapcar '(lambda (lvp-row)
           (c3d-r14-raw (c3d-r14-leaf (c3d-dxf 5 lvp-row nil) lvp-scan) lvp-scan)) lvp-rows)
    '(((-2.0 -2.0 0.0) (24.0 2.0 10.0))
      ((6.0 8.0 0.0) (32.0 12.0 10.0))
      ((14.0 18.0 0.0) (40.0 22.0 10.0))
      ((35.0 30.0 0.0) (43.0 34.0 10.0))) 1.0e-8))

(defun c3d-lvp-current (lvp-doc / lvp-fixture lvp-items lvp-rows lvp-y lvp-handles lvp-scan lvp-layout)
  (if (and (setq lvp-fixture (c3d-lvp-fixture lvp-doc))
           (setq lvp-items (if *c3d-lvp-picks* *c3d-lvp-picks* (c3d-lvp-example lvp-fixture)))
           (eq (nth 3 lvp-items) (cadr lvp-fixture))
           (vl-every '(lambda (lvp-e) (member lvp-e (car lvp-fixture))) (c3d-take 3 lvp-items))
           (setq lvp-rows (mapcar 'entget lvp-items)
                 lvp-y (mapcar '(lambda (lvp-row) (cadr (c3d-dxf 10 lvp-row nil))) (c3d-take 3 lvp-rows)))
           ;; CMOVE recovers the three levers from the home Y order.
           (< (car lvp-y) (cadr lvp-y) (caddr lvp-y))
           (setq lvp-handles (mapcar '(lambda (lvp-row) (cdr (assoc 5 lvp-row))) (c3d-take 3 lvp-rows))
                 lvp-scan (c3d-ci22-capture lvp-handles))
           (= 0 (c3d-get 'REFERENCE-COUNT lvp-scan))
           (= 4 (length (c3d-get 'BODIES lvp-scan)))
           (vl-every '(lambda (lvp-row) (c3d-rts-path-p lvp-row lvp-scan)) lvp-rows)
           (or *c3d-lvp-picks* (c3d-lvp-bounds lvp-rows lvp-scan))
           (setq lvp-layout (c3d-r16-layout lvp-rows lvp-scan))
           (eq lvp-doc (tblobjname "BLOCK" "*Model_Space")))
    (list lvp-items lvp-rows lvp-scan lvp-layout)))

;;; Do not close an idle group by default. No writes before the second scene
;;; read, the explicit End answer and the core's exact context comparison.
(defun c3d-lvp-undo (lvp-doc lvp-scene lvp-bits / lvp-context)
  (setq lvp-context (c3d-mprep-context lvp-doc lvp-bits))
  (initget "End Cancel")
  (if (not (equal "End" (getkword (if *c3d-lvp-picks*
      "\n열린 Undo 묶음 하나를 끝내고 레버 세 개를 등록할까요? [End/Cancel] <Cancel> "
      "\n열린 Undo 묶음 하나를 끝내고 예제 15를 준비할까요? [End/Cancel] <Cancel> "))))
    (c3d-d6c-fail "준비를 취소했습니다. Undo 묶음은 그대로입니다."))
  (if (not (and (null (c3d-mprep-ready)) (equal lvp-scene (c3d-lvp-current lvp-doc))
                (c3d-g6r-exact-p lvp-context (c3d-mprep-context lvp-doc lvp-bits))))
    (c3d-d6c-fail "도면이나 준비 조건이 바뀌어 Undo 묶음을 종료하지 않았습니다."))
  (if (not (and (c3d-ue-entry (if *c3d-lvp-picks* "C3DLEVERSET" "C3DLEVERPREP"))
                (equal "IDLE_GROUP_ENDED" (c3d-get 'RESULT *c3d-ue-last*))
                (null (c3d-undo-ready-reason)) (null (c3d-mprep-ready))
                (equal lvp-scene (c3d-lvp-current lvp-doc))
                (c3d-g6r-exact-p lvp-context (c3d-mprep-context lvp-doc (- lvp-bits 8)))))
    (c3d-d6c-fail "Undo 종료 결과와 도면 상태를 확인하지 못했습니다. C3DRESULT를 확인하세요.")))

(defun c3d-lvp-check ()
  (if (not (and (equal *c3d-lvp-scene* (c3d-lvp-current *c3d-lvp-doc*))
                (null (c3d-undo-ready-reason)) (not (c3d-rs-live-command-p))
                (c3d-sync-reactor-live-p)))
    (c3d-d6c-fail "도면, 입력 또는 Undo 상태가 바뀌었습니다.")))

;;; All three independent joints are staged in memory and published together.
;;; Use each insert's WCS origin for its WORLD frame so all q values start at 0.
(defun c3d-lvp-build (/ lvp-items lvp-db lvp-session lvp-sync lvp-e lvp-stage lvp-id lvp-snap lvp-origin
                       lvp-seeds lvp-snaps lvp-plan lvp-write lvp-capture lvp-record lvp-install)
  (setq lvp-items (car *c3d-lvp-scene*) lvp-db (c3d-db)
        lvp-session *c3d-session* lvp-sync *c3d-sync*)
  (if (or (c3d-get 'PARTS lvp-db) (c3d-get 'MATES lvp-db) (c3d-get 'CONSTRAINTS lvp-db)
          (c3d-g6u-present-p) (not (eq *c3d-lvp-doc* (c3d-get 'DOC-TOKEN lvp-db))))
    (c3d-d6c-fail (if *c3d-lvp-picks* "기존 부품이나 메이트가 없는 도면에서 실행하세요."
                    "빈 세션의 원본 예제 15에서만 실행할 수 있습니다.")))
  (foreach lvp-e (c3d-take 3 lvp-items)
    (setq lvp-stage (c3d-mate-stage-part lvp-db lvp-e))
    (if (null (car lvp-stage)) (c3d-d6c-fail (cdr lvp-stage)))
    (setq lvp-id (c3d-get 'ID (car lvp-stage)) lvp-snap (c3d-get 'INITIAL (car lvp-stage))
          lvp-origin (cdr (assoc 10 (entget lvp-e)))
          lvp-seeds (append lvp-seeds (list lvp-id))
          lvp-snaps (append lvp-snaps (list (cons lvp-id lvp-snap)))
          lvp-stage (c3d-mate-insert (cdr lvp-stage) lvp-id "WORLD" lvp-snap nil
                                      lvp-origin '(0.0 0.0 1.0)))
    (if (null (car lvp-stage)) (c3d-d6c-fail (cdr lvp-stage)))
    (setq lvp-db (cdr lvp-stage)))
  (setq lvp-db (c3d-put 'SELECTED (car lvp-seeds) lvp-db)
        lvp-plan (c3d-g6l-prepare lvp-db lvp-snaps lvp-seeds 1 "NEW_CURRENT_EPOCH"))
  (if (not (and (equal "PREPARED" (c3d-get 'STATUS lvp-plan))
                (equal "G4_FOREST" (c3d-get 'ROUTE lvp-plan))
                (equal lvp-seeds (c3d-get 'PART-IDS lvp-plan))
                (= 3 (length (c3d-get 'MATE-IDS lvp-plan)))
                (equal (mapcar '(lambda (lvp-j) (c3d-get 'TYPE lvp-j))
                               (c3d-get 'JOINTS (c3d-get 'MODEL lvp-plan))) '("PIN" "PIN" "PIN"))
                (null (c3d-get 'FIXED (c3d-get 'MODEL lvp-plan)))
                (null (c3d-get 'OUTSIDE-PARTS lvp-plan))
                (null (c3d-get 'RELATIONS (c3d-get 'MODEL lvp-plan)))))
    (c3d-d6c-fail (strcat "세 레버의 구동 범위를 확인하지 못했습니다. "
                           (vl-princ-to-string (c3d-get 'REASON lvp-plan)))))
  (c3d-lvp-check)
  (setq lvp-write (c3d-mate-publish lvp-db lvp-session lvp-sync))
  (if (not (equal lvp-write '(T)))
    (progn
      (if (or (not (c3d-au1-same-p lvp-session *c3d-session*))
              (not (c3d-au1-same-p lvp-sync *c3d-sync*)) (c3d-undo-ready-reason))
        (setq *c3d-lvp-blocked* T))
      (c3d-d6c-fail (cdr lvp-write))))
  (setq *c3d-lvp-published* T)
  (c3d-lvp-check)
  (if (not (equal lvp-db (c3d-db))) (c3d-d6c-fail "세 레버의 등록 결과가 다릅니다."))
  (setq lvp-capture (c3d-g6l-capture lvp-seeds 1 "NEW_CURRENT_EPOCH"))
  (if (not (and (equal "CAPTURED" (c3d-get 'STATUS lvp-capture))
                (c3d-au1-same-p lvp-plan (c3d-get 'PACKET lvp-capture))))
    (c3d-d6c-fail (strcat "구동 범위가 달라졌습니다. "
                           (vl-princ-to-string (c3d-get 'REASON lvp-capture)))))
  (c3d-lvp-check)
  (setq lvp-install (c3d-g6b-install lvp-capture) lvp-record (c3d-get 'RECORD lvp-install))
  (if (or (equal "RECOVERY_BLOCKED" (c3d-get 'STATUS lvp-install)) (c3d-undo-ready-reason))
    (setq *c3d-lvp-blocked* T))
  (if (not (and (not *c3d-lvp-blocked*) (equal "INSTALLED" (c3d-get 'STATUS lvp-install))
                (equal (c3d-get 'MODEL lvp-plan) (c3d-get 'MODEL lvp-record))
                (equal (c3d-get 'HANDLES lvp-record)
                  (mapcar '(lambda (lvp-id lvp-row) (cons lvp-id (c3d-dxf 5 lvp-row nil)))
                    lvp-seeds (c3d-take 3 (cadr *c3d-lvp-scene*))))
                (equal (c3d-get 'COORDINATES lvp-plan) (c3d-get 'COORDINATES lvp-record))
                (c3d-g6u-present-p)))
    (c3d-d6c-fail (strcat "세 레버의 구동 등록을 확인하지 못했습니다. "
                           (vl-princ-to-string (c3d-get 'REASON lvp-install)))))
  (c3d-lvp-check)
  (setq *c3d-lvp-installed* T)
  (append (c3d-ux-result "MATE_CREATED"
                         "레버 A, B, C를 각각 WORLD PIN +Z로 등록했습니다."
                         '(NOT_NEEDED))
          (list (cons 'STAGE (if *c3d-lvp-picks* "레버 구동 등록" "예제 15 구동 등록"))
                (cons 'IDS lvp-seeds))))

(defun c3d-lvp-create (/ lvp-reason lvp-r)
  (if (setq lvp-reason (c3d-b1-mate-ready)) (c3d-ux-fail lvp-reason)
    (progn
      (setq lvp-r (vl-catch-all-apply 'c3d-lvp-build nil))
      (if (vl-catch-all-error-p lvp-r)
        (progn
          (setq lvp-reason (if *dc-error* *dc-error* (vl-catch-all-error-message lvp-r)))
          (if *c3d-lvp-blocked* (c3d-ux-result "RECOVERY_BLOCKED" lvp-reason nil)
            (c3d-ux-fail lvp-reason)))
        lvp-r))))

(defun c3d-lvp-run (lvp-custom / lvp-bits lvp-before lvp-reason *c3d-lvp-doc*
                     *c3d-lvp-picks* *c3d-lvp-scene* *c3d-lvp-installed*)
  (if (setq lvp-reason (c3d-mprep-ready)) (c3d-d6c-fail lvp-reason))
  (setq *c3d-lvp-doc* (tblobjname "BLOCK" "*Model_Space") lvp-bits (getvar "UNDOCTL"))
  (if lvp-custom (setq *c3d-lvp-picks* (c3d-lvp-select *c3d-lvp-doc* lvp-bits)))
  (setq *c3d-lvp-scene* (c3d-lvp-current *c3d-lvp-doc*))
  (if (null *c3d-lvp-scene*)
    (c3d-d6c-fail (if lvp-custom
      "회전축의 Y 좌표는 A, B, C 순으로 커져야 합니다. 선택 순서와 직육면체 형상, 고정 스토퍼 위치를 확인하세요."
      "OPEN으로 원본 C3DEX15_LEVER.dxf를 직접 여세요.")))
  (if (/= 0 (logand lvp-bits 8)) (c3d-lvp-undo *c3d-lvp-doc* *c3d-lvp-scene* lvp-bits))
  (c3d-lvp-check)
  (setq lvp-before (if (boundp '*c3d-ux-last*) *c3d-ux-last*))
  (if (and (null (c3d-mprep-ready)) (c3d-g6be-edit-ready))
    (c3d-ux-dispatch "C3DMATE" 'c3d-lvp-create))
  (if (not (and *c3d-lvp-installed* (boundp '*c3d-ux-last*) (not (eq lvp-before *c3d-ux-last*))
                (eq *c3d-lvp-doc* (c3d-get 'DOC *c3d-ux-last*))
                (equal "C3DMATE" (c3d-get 'COMMAND *c3d-ux-last*))
                (equal "MATE_CREATED" (c3d-get 'STATUS *c3d-ux-last*))))
    (c3d-d6c-fail (if *dc-error* *dc-error* "등록 결과를 확인하지 못했습니다. C3DRESULT를 확인하세요.")))
  (c3d-lvp-check)
  (setq *c3d-lvp-settings* (list *c3d-ci-setting* (if (boundp '*c3d-r8-doc*) *c3d-r8-doc*))
        *c3d-ci-setting* (list *c3d-lvp-doc* "On" 0.0))
  (if (not (equal (c3d-ci-setting) '("On" 0.0)))
    (c3d-d6c-fail "최소 간격 설정을 확인하지 못했습니다."))
  (if (not (c3d-r8-enable T)) (c3d-d6c-fail "밀기 설정을 확인하지 못했습니다.")))

(defun c3d-lvp-command (lvp-command / *dc-error* *c3d-lvp-published* *c3d-lvp-blocked*
                         *c3d-lvp-settings* lvp-result lvp-custom)
  (setq lvp-custom (equal lvp-command "C3DLEVERSET")
        lvp-result (vl-catch-all-apply 'c3d-lvp-run (list lvp-custom)))
  (if (vl-catch-all-error-p lvp-result)
    (progn
      (if *c3d-lvp-settings*
        (setq *c3d-ci-setting* (car *c3d-lvp-settings*) *c3d-r8-doc* (cadr *c3d-lvp-settings*)))
      (princ (strcat "\n[" lvp-command "] " (if *c3d-lvp-blocked* "RECOVERY_BLOCKED" "HOLD") " / "
                     (if *dc-error* *dc-error* (vl-catch-all-error-message lvp-result))))
      (if (or *c3d-lvp-published* *c3d-lvp-blocked*)
        (princ (if lvp-custom
          "\n등록이 끝나지 않았습니다. 이동을 중단하고 C3DRESULT로 도면과 메이트 상태를 확인하세요."
          "\n준비가 끝나지 않았습니다. 이동을 중단하고 C3DRESULT를 확인한 뒤 원본 예제 15를 다시 여세요."))))
    (progn
      (princ (strcat "\n[" lvp-command "] READY / A·B·C WORLD PIN +Z / On / 최소 간격 0 mm / PUSH ON"))
      (princ (if lvp-custom
        "\nVS에서 실제(R)를 선택한 뒤 CMOVE로 아래 레버 A의 오른쪽 끝을 잡아 반시계 방향으로 돌리세요."
        "\nVS에서 실제(R)를 선택한 뒤 CMOVE로 하늘색 레버 A의 오른쪽 끝을 잡아 반시계 방향으로 돌리세요."))))
  (princ))

(defun c:C3DLEVERPREP () (c3d-lvp-command "C3DLEVERPREP"))
(defun c:C3DLEVERSET () (c3d-lvp-command "C3DLEVERSET"))
