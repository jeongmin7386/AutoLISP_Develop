;;; Optional L27 example command. Loading this file never creates a mate.
(defun c3d-ex-solids (ex-def ex-count / ex-child)
  (setq ex-child (cdr (assoc -2 ex-def)))
  (while (and ex-child (> ex-count 0) (equal (cdr (assoc 0 (entget ex-child))) "3DSOLID"))
    (setq ex-child (entnext ex-child) ex-count (1- ex-count)))
  (and (= ex-count 0) (or (null ex-child) (equal (cdr (assoc 0 (entget ex-child))) "ENDBLK"))))

(defun c3d-ex-fixture (/ ex-set ex-i ex-e ex-row ex-type ex-layer ex-block ex-name
                         ex-def ex-stop ex-guide ex-ok)
  (setq ex-set (ssget "_X" (list (cons 410 (getvar "CTAB")))) ex-i 0 ex-ok T)
  (while (and ex-set ex-ok (< ex-i (sslength ex-set)))
    (setq ex-e (ssname ex-set ex-i) ex-i (1+ ex-i) ex-row (entget ex-e)
          ex-type (cdr (assoc 0 ex-row)) ex-layer (cdr (assoc 8 ex-row)))
    (cond
      ((and (equal ex-type "3DSOLID") (equal ex-layer "C3D_STOP") (null ex-stop)) (setq ex-stop T))
      ((and (member ex-type '("LINE" "CIRCLE")) (equal ex-layer "C3D_GUIDE") (null ex-guide))
        (setq ex-guide ex-type))
      ((and (equal ex-type "INSERT") (equal ex-layer "C3D_MOVE") (null ex-block)
            (null (assoc 360 ex-row)) (= 0 (c3d-dxf 66 ex-row 0))
            (member (setq ex-name (cdr (assoc 2 ex-row)))
              '("C3DEX01_SLIDER" "C3DEX03_THIN" "C3DEX04_ARM" "C3DEX05_FORK" "C3DEX06_COVER"))
            (setq ex-def (tblsearch "BLOCK" ex-name))
            (equal (cdr (assoc 10 ex-def)) '(0.0 0.0 0.0))
            (equal (cdr (assoc 10 ex-row)) '(0.0 0.0 0.0))
            (equal (c3d-dxf 210 ex-row '(0.0 0.0 1.0)) '(0.0 0.0 1.0))
            (= 0.0 (c3d-dxf 50 ex-row 0.0))
            (= 1.0 (c3d-dxf 41 ex-row 1.0) (c3d-dxf 42 ex-row 1.0) (c3d-dxf 43 ex-row 1.0))
            (c3d-ex-solids ex-def (if (equal ex-name "C3DEX04_ARM") 3 1)))
        (setq ex-block ex-e))
      (T (setq ex-ok nil))))
  (if (and ex-ok ex-block ex-stop
           (equal ex-guide (cond ((equal ex-name "C3DEX01_SLIDER") "LINE")
                                 ((equal ex-name "C3DEX04_ARM") "CIRCLE"))))
    (list ex-block (if (equal ex-name "C3DEX04_ARM") "PIN" "SLIDER"))))

;;; Same staging, live validation and Undo publication as CMATE → World.
(defun c3d-ex-create (/ ex-error ex-saved ex-sync ex-stage ex-id ex-pose ex-origin ex-mate ex-result)
  (cond
    ((setq ex-error (c3d-block-reason (car *c3d-ex-target*))) (c3d-ux-fail ex-error))
    ((setq ex-error (c3d-b1-mate-ready)) (c3d-ux-fail ex-error))
    ((or (c3d-get 'PARTS (c3d-db)) (c3d-get 'MATES (c3d-db))
         (not (equal *c3d-ex-target* (c3d-ex-fixture))))
      (c3d-ux-fail "예제 상태가 변경되었습니다. 원본 DXF를 다시 열어 주세요."))
    ((null (car (setq ex-saved *c3d-session* ex-sync *c3d-sync*
                      ex-stage (c3d-mate-stage-part (c3d-db) (car *c3d-ex-target*)))))
      (c3d-ux-fail (cdr ex-stage)))
    (T
      (setq ex-id (c3d-get 'ID (car ex-stage))
            ex-pose (c3d-get-part-transform (car *c3d-ex-target*))
            ex-origin '(0.0 0.0 0.0)
            ex-mate (if (equal (cadr *c3d-ex-target*) "PIN")
              (c3d-mate-insert (cdr ex-stage) ex-id "WORLD" ex-pose nil ex-origin '(0.0 0.0 1.0))
              (c3d-mate-insert-slider (cdr ex-stage) ex-id ex-pose ex-origin '(1.0 0.0 0.0))))
      (cond
        ((null (car ex-mate)) (c3d-ux-fail (cdr ex-mate)))
        ((equal (setq ex-result (c3d-mate-publish
                  (c3d-put 'SELECTED ex-id (cdr ex-mate)) ex-saved ex-sync)) '(T))
          (append (c3d-ux-result "MATE_CREATED"
            (strcat "WORLD " (cadr *c3d-ex-target*) " 연결 1개 생성. C3DCOLLISION 설정 후 CMOVE로 이동하세요.")
            '(NOT_NEEDED))
            (list '(STAGE . "예제 메이트 확정") (list 'IDS ex-id "WORLD" (c3d-get 'ID (car ex-mate))))))
        ((and (c3d-au1-same-p ex-saved *c3d-session*) (c3d-au1-same-p ex-sync *c3d-sync*))
          (c3d-ux-fail (cdr ex-result)))
        (T (c3d-ux-result "RECOVERY_BLOCKED" (cdr ex-result) nil))))))

(defun c:C3DEXAMPLE (/ *c3d-ex-target* ex-reason)
  (cond
    ((not (and (boundp '*c3d-jb-loaded-product*) (equal *c3d-jb-loaded-product* "1.86.2-COLLISION")))
      (princ "\n먼저 APPLOAD로 C3D_Load_1_86_2_L27.lsp를 로드하세요."))
    ((or (/= 1 (getvar "TILEMODE")) (not (c3d-edit-context-p)))
      (princ "\n편집을 마치고 모형 탭에서 실행하세요."))
    ((or *c3d-session* *c3d-sync* *c3d-b2-journal* *c3d-g6b-context* *c3d-g6n-context* (c3d-g6u-present-p)
         (dictsearch (namedobjdict) "C3D_ALIGN_HISTORY_B2") (c3d-jm-pending-p))
      (princ "\n기존 세션이나 이력이 있습니다. C3DMATES로 확인하거나 원본 예제를 새로 여세요."))
    ((setq ex-reason (c3d-undo-ready-reason)) (princ (strcat "\n" ex-reason)))
    ((null (setq *c3d-ex-target* (c3d-ex-fixture)))
      (princ "\n원본 예제 01·03·04·05·06에서만 사용할 수 있습니다. 예제 02는 C3DSAFETYCHECK로 검사하세요."))
    ((c3d-g6be-edit-ready) (c3d-ux-dispatch "C3DMATE" 'c3d-ex-create)))
  (princ))

(princ "\n예제 01·03·04·05·06의 WORLD 연결 생성 명령은 C3DEXAMPLE입니다.")
(princ)
