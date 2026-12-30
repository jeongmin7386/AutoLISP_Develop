;;; The full-cycle samples start at zero pin angle with both bodies tangent.
(defun c3d-springp-command-p ()
  (and (boundp '*rtp-command*) (member *rtp-command* '("C3DSPRINGPREP" "C3DSPRINGSET"))))

(defun c3d-springp-layout (sp-rows sp-scan / sp-layout)
  (if (and (setq sp-layout (c3d-r17-layout sp-rows sp-scan))
           (if (c3d-springp-command-p) (c3d-get 'SPRING sp-layout)
             (not (c3d-get 'SPRING sp-layout))))
    sp-layout))

(defun c3d-springp-scene (sp-doc / sp-set sp-e sp-row sp-a sp-b sp-roller sp-w sp-scene sp-l)
  (if (setq sp-set (c3d-rts-fixture sp-doc))
    (progn
      (foreach sp-e (car sp-set)
        (setq sp-row (entget sp-e))
        (cond
          ((c3d-pp-insert-p sp-row "C3DEX17_CAM" "C3D_MOVE" '(0.0 0.0 0.0))
            (setq sp-a sp-e))
          ((c3d-pp-insert-p sp-row "C3DEX17_FLAT" "C3D_FOLLOW" '(0.0 10.0 0.0))
            (setq sp-b sp-e))
          ((c3d-pp-insert-p sp-row "C3DEX17_ROLLER" "C3D_FOLLOW" '(0.0 12.0 0.0))
            (setq sp-b sp-e sp-roller T))))
      (if (and sp-a sp-b (setq sp-w (cadr sp-set))
               (equal "C3D_STOP" (c3d-dxf 8 (entget sp-w) nil))
               (setq sp-scene (c3d-rts-scene sp-doc (list sp-a sp-b sp-w)))
               (setq sp-l (nth 3 sp-scene))
               (c3d-get 'SPRING sp-l)
               (equal (c3d-get 'STOP-Y sp-l) 23.0 1.0e-7)
               (equal (c3d-get 'PROFILE sp-l)
                      (if sp-roller '("ROLLER" 5.0 10.0 3.0 0.0 20.0)
                                    '("FLAT" 5.0 10.0 0.0 0.0 19.0)) 1.0e-7))
        sp-scene))))

(defun c:C3DSPRINGPREP () (c3d-rtp-command "C3DSPRINGPREP"))
(defun c:C3DSPRINGSET () (c3d-rtp-command "C3DSPRINGSET"))

(defun c:C3DSPRINGBUILD (/ sp-kind sp-reply)
  (cond
    ((not (c3d-ci22-ready))
      (princ "\n[C3DSPRINGBUILD] HOLD / native2022/C3D_Collision_10.dll 로드를 확인하세요."))
    ((or (/= 4 (getvar "INSUNITS")) (/= 1 (getvar "TILEMODE")))
      (princ "\n[C3DSPRINGBUILD] HOLD / 밀리미터 단위의 빈 모형 탭에서 실행하세요."))
    (T
      (initget "Flat Roller")
      (setq sp-kind (getkword "\n스프링 복귀 예제 [Flat/Roller] <Flat> ")
            sp-reply (C3D_CI22_SAMPLE_10 (if (equal sp-kind "Roller") "SPRING_ROLLER" "SPRING_FLAT")))
      (if (equal sp-reply "BUILT")
        (progn
          (princ "\n[C3DSPRINGBUILD] 예제 생성 완료. C3DSPRINGPREP을 실행하세요.")
          (command-s "_.ZOOM" "_Extents"))
        (princ (strcat "\n[C3DSPRINGBUILD] HOLD / " (vl-princ-to-string sp-reply))))))
  (princ))
