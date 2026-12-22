(defun c3d-profilep-build (pc-state pc-doc / pc-kind pc-roller pc-base pc-lift pc-rise pc-high pc-fall pc-answer)
  ;; @R19_PROFILE_PROMPTS@
  ;; The command started in a checked drawing. Do not apply answers to a
  ;; different document or run the writer following an implicit default.
  (cond
    ((not (c3d-profilep-accept-refs pc-state))
      (princ "\n[C3DPROFILEBUILD] 생성 취소. 기존 객체를 유지했습니다."))
    ((not (eq pc-doc (tblobjname "BLOCK" "*Model_Space")))
      (c3d-profilep-diagnostic "BUILDER_DOCUMENT_CHANGED"))
    (T
      (setq pc-answer
        (if (equal pc-state "EMPTY")
          (C3D_CI22_BUILDER_11 pc-kind pc-base pc-lift pc-rise pc-high pc-fall pc-roller)
          (C3D_CI22_BUILDER_11 pc-kind pc-base pc-lift pc-rise pc-high pc-fall pc-roller pc-state)))
      (if (equal pc-answer "BUILT")
        (progn
          (princ (strcat "\n[C3DPROFILEBUILD] " pc-kind (if (> pc-roller 0.0) " / ROLLER" " / FLAT")
            (if (equal pc-kind "CUSTOM")
              (strcat " / 하단 정지각 " (itoa (fix (- 360.0 pc-rise pc-high pc-fall))) "°") "")
            " / 생성 완료. C3DPROFILEPREP을 실행하세요."))
          ;; Distant reference geometry should not shrink the new cam on screen.
          (if (equal pc-state "EMPTY")
            (command-s "_.ZOOM" "_Extents")
            (command-s "_.ZOOM" "_Center" "_non" (trans '(0.0 5.0 5.0) 0 1) 60.0)))
        (c3d-profilep-diagnostic pc-answer)))))

(defun c3d-profilep-diagnostic (pc-answer / pc-msg)
  (setq pc-msg (if (eq (type pc-answer) 'STR) pc-answer (vl-princ-to-string pc-answer)))
  (princ (strcat "\n[C3DPROFILEBUILD] HOLD / " pc-msg))
  (princ
    (cond
      ((vl-string-search "BUILDER_MODEL_NOT_EMPTY" pc-msg)
        "\n모형 공간에 생성을 막는 객체가 있습니다. TYPE은 종류, HANDLE은 핸들, LAYER는 도면층입니다.\n기존 객체는 유지됩니다. OPEN으로 C3DEX18_BLANK.dxf를 직접 열어 다시 실행하세요.")
      ((vl-string-search "BUILDER_BLOCK_EXISTS" pc-msg)
        "\n예제와 같은 이름의 블록 정의가 있습니다. 기존 정의는 유지됩니다. C3DEX18_BLANK.dxf를 직접 여세요.")
      ((vl-string-search "LAYER_UNAVAILABLE" pc-msg)
        "\n필요한 도면층이 꺼졌거나 동결, 잠금 또는 외부 참조 상태입니다. C3DEX18_BLANK.dxf를 직접 여세요.")
      ((vl-string-search "BUILDER_REFERENCE_BUDGET" pc-msg)
        "\n참고 객체는 253개까지 허용합니다. OPEN으로 C3DEX18_BLANK.dxf를 직접 여세요.")
      ((or (vl-string-search "BUILDER_REFERENCE_CONSENT" pc-msg)
           (vl-string-search "BUILDER_DOCUMENT_CHANGED" pc-msg))
        "\n도면이나 참고 객체 수가 바뀌었습니다. 모형 공간을 확인한 뒤 다시 실행하세요.")
      ((or (vl-string-search "INSUNITS" pc-msg) (vl-string-search "MODEL_TAB" pc-msg))
        "\n밀리미터 단위(INSUNITS=4)의 모형 탭이 필요합니다. C3DEX18_BLANK.dxf를 직접 여세요.")
      ((vl-string-search "BUILDER_CURVATURE" pc-msg)
        "\n볼록한 캠이 되도록 상승각과 하강각을 늘리거나 행정을 줄이세요.")
      ((vl-string-search "BUILDER_DIMENSIONS" pc-msg)
        "\n기초 반지름 3 mm 이상, 행정 0.01 mm 이상, 두 값의 합계 17 mm 이하로 입력하세요.")
      ((vl-string-search "BUILDER_TIMING" pc-msg)
        "\n상승각과 하강각은 양수, 상단 정지각은 0 이상이며 세 각도의 합은 360° 이하여야 합니다.")
      (T "\n위 오류 문구와 STAGE를 확인하세요. 기본 모델은 C3DEX18C_CUSTOM.dxf에서 바로 시험할 수 있습니다.")))
  nil)

(defun c3d-profilep-accept-refs (pc-state)
  (if (equal pc-state "EMPTY") T
    (progn
      (initget "Yes No")
      (equal "Yes" (getkword
        (strcat "\n참고 객체 " (substr pc-state 6 3)
          "개를 보존하고 충돌 검사에서 제외합니다. 원점에 캠을 추가할까요? [Yes/No] <No> "))))))

(defun c3d-profilep-preflight (/ pc-state pc-n pc-doc)
  (setq pc-doc (tblobjname "BLOCK" "*Model_Space")
        pc-state (C3D_CI22_PREFLIGHT_11))
  (cond
    ((null pc-doc) (c3d-profilep-diagnostic "BUILDER_MODEL_TAB_REQUIRED"))
    ((equal pc-state "EMPTY") (c3d-profilep-build pc-state pc-doc))
    ((and (eq (type pc-state) 'STR) (<= 6 (strlen pc-state) 8) (equal (substr pc-state 1 5) "REFS ")
          (setq pc-n (atoi (substr pc-state 6 3))) (<= 1 pc-n 253)
          (equal pc-state (strcat "REFS " (itoa pc-n))))
      (princ (strcat "\n[C3DPROFILEBUILD] 모형 공간에 참고 객체 " (itoa pc-n) "개가 있습니다. 생성 전에 확인합니다."))
      (c3d-profilep-build pc-state pc-doc))
    (T (c3d-profilep-diagnostic pc-state))))

(defun c:C3DPROFILEBUILD (/ pc-result)
  (cond
    ((not (c3d-ci22-ready))
      (princ "\n[C3DPROFILEBUILD] HOLD / native2022/C3D_Collision_11.dll 로드를 확인하세요."))
    ((or (/= 4 (getvar "INSUNITS")) (/= 1 (getvar "TILEMODE")))
      (c3d-profilep-diagnostic "BUILDER_INSUNITS_4_OR_MODEL_TAB_REQUIRED"))
    (T
      (setq pc-result (vl-catch-all-apply 'c3d-profilep-preflight nil))
      (if (vl-catch-all-error-p pc-result)
        (princ (strcat "\n[C3DPROFILEBUILD] HOLD / " (vl-catch-all-error-message pc-result))))))
  (princ))

;;; Only top-level reference types already accepted by native ReferenceOnly
;;; qualify. The full native scan remains authoritative, even on frozen layers.
(defun c3d-profilep-reference-p (pc-row / pc-type)
  (and (setq pc-type (c3d-dxf 0 pc-row nil))
       (null (assoc 360 pc-row))
       (or (equal pc-type "MTEXT")
           (and (= 0.0 (c3d-dxf 39 pc-row 0.0))
                (or (member pc-type '("LINE" "ARC" "CIRCLE" "LWPOLYLINE" "POINT" "TEXT"))
                    (and (equal pc-type "ATTDEF") (= 2 (logand 2 (c3d-dxf 70 pc-row 0)))))))))

(defun c3d-profilep-fixture (pc-doc / pc-owner pc-ss pc-i pc-id pc-ent pc-row pc-pos
                                      pc-ok pc-blocks pc-stop pc-refs)
  (if (and pc-doc (eq pc-doc (tblobjname "BLOCK" "*Model_Space"))
           (setq pc-owner (c3d-owner (entget pc-doc)))
           (= (getvar "INSUNITS") 4)
           (setq pc-ss (ssget "_X" (list (cons 410 (getvar "CTAB")))))
           (<= 3 (sslength pc-ss) 256))
    (progn
      (setq pc-i 0 pc-ok T)
      (while (and pc-ok (< pc-i (sslength pc-ss)))
        (setq pc-ent (ssname pc-ss pc-i) pc-i (1+ pc-i) pc-row (entget pc-ent))
        (cond
          ((not (and (eq pc-owner (c3d-owner pc-row)) (setq pc-id (c3d-dxf 5 pc-row nil))
                     (eq pc-ent (handent pc-id)))) (setq pc-ok nil))
          ((and (null pc-stop) (equal "3DSOLID" (c3d-dxf 0 pc-row nil))) (setq pc-stop pc-ent))
          ((and (equal "INSERT" (c3d-dxf 0 pc-row nil))
                (c3d-d6-vector-p (setq pc-pos (c3d-dxf 10 pc-row nil)))
                (c3d-pp-insert-p pc-row (c3d-dxf 2 pc-row nil) (c3d-dxf 8 pc-row nil) pc-pos))
            (setq pc-blocks (cons pc-ent pc-blocks)))
          ((c3d-profilep-reference-p pc-row) (setq pc-refs (cons pc-id pc-refs)))
          (T (setq pc-ok nil))))
      (if (and pc-ok pc-stop (= 2 (length pc-blocks)))
        (if pc-refs (list pc-blocks pc-stop pc-refs) (list pc-blocks pc-stop))))))
