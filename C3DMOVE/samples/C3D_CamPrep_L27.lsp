;;; Both examples use the same capture, identity and publication checks as
;;; C3DCAMSET. Match the named roles as well as the dimensions for PREP.
(defun c3d-camp-scene (cp-doc / cp-scene cp-set cp-e cp-row cp-a cp-b cp-roll cp-w cp-profile)
  (if (setq cp-set (c3d-rts-fixture cp-doc))
    (progn
      (foreach cp-e (car cp-set)
        (setq cp-row (entget cp-e))
        (cond
          ((c3d-pp-insert-p cp-row "C3DEX16_CAM" "C3D_MOVE" '(0.0 0.0 0.0))
            (setq cp-a cp-e))
          ((c3d-pp-insert-p cp-row "C3DEX16_FLAT" "C3D_FOLLOW" '(0.0 11.0 0.0))
            (setq cp-b cp-e))
          ((c3d-pp-insert-p cp-row "C3DEX16_ROLLER" "C3D_FOLLOW" '(0.0 14.0 0.0))
            (setq cp-b cp-e cp-roll T))))
      (setq cp-w (cadr cp-set))
      (if (and cp-a cp-b cp-w (equal "C3D_STOP" (c3d-dxf 8 (entget cp-w) nil))
               (setq cp-scene (c3d-rts-scene cp-doc (list cp-a cp-b cp-w)))
               (setq cp-profile (c3d-get 'PROFILE (nth 3 cp-scene)))
               (equal cp-profile (if cp-roll '("ROLLER" 4.0 10.0 3.0 0.0 16.0)
                                            '("FLAT" 4.0 10.0 0.0 0.0 13.0)) 1.0e-7))
        cp-scene))))

(defun c:C3DCAMPREP () (c3d-rtp-command "C3DCAMPREP"))
(defun c:C3DCAMSET () (c3d-rtp-command "C3DCAMSET"))

;;; If the CAD importer cannot decode the SAB, build the same bodies locally.
;;; The managed operation checks for an empty metric model and commits once.
(defun c:C3DCAMBUILD (/ cp-kind cp-answer)
  (cond
    ((not (c3d-ci22-ready))
      (princ "\n[C3DCAMBUILD] HOLD / native2022/C3D_Collision_9.dll 로드를 확인하세요."))
    ((or (/= 4 (getvar "INSUNITS")) (/= 1 (getvar "TILEMODE")))
      (princ "\n[C3DCAMBUILD] HOLD / 밀리미터 단위의 빈 모형 탭에서 실행하세요."))
    (T
      (initget "Flat Roller")
      (setq cp-kind (getkword "\n빈 도면에 만들 예제 [Flat/Roller] <Flat> ")
            cp-answer (C3D_CI22_SAMPLE_9 (if (equal cp-kind "Roller") "ROLLER" "FLAT")))
      (if (equal cp-answer "BUILT")
        (progn
          (princ "\n[C3DCAMBUILD] 예제 생성 완료. C3DCAMPREP을 실행하세요.")
          (command-s "_.ZOOM" "_Extents"))
        (princ (strcat "\n[C3DCAMBUILD] HOLD / " (vl-princ-to-string cp-answer))))))
  (princ))
