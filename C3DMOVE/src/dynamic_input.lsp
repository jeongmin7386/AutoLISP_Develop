;;; DYNMODE is a user setting. Negating the active mode keeps its bit flags.
;;; A different current value belongs to the user or another application.
(defun c3d-dyn-restore (dm-old / dm-now)
  (setq dm-now (vl-catch-all-apply 'getvar '("DYNMODE")))
  (if (and (not (vl-catch-all-error-p dm-now)) (equal dm-now (- dm-old)))
    (progn
      (vl-catch-all-apply 'setvar (list "DYNMODE" dm-old))
      (setq dm-now (vl-catch-all-apply 'getvar '("DYNMODE")))))
  (if (or (vl-catch-all-error-p dm-now) (not (equal dm-now dm-old)))
    (princ (strcat "\n[C3DMOVE] DYNMODE 복원을 확인하지 못했습니다. 기존 값은 "
                   (itoa dm-old) "입니다.")))
  (princ))

(defun c3d-dyn-run (dm-old / *error* dm-now dm-answer)
  (setq *error* (function (lambda (dm-msg) (c3d-dyn-restore dm-old) (c3d-error dm-msg))))
  ;; A failed write may still have changed the setting. Always check it on exit.
  (vl-catch-all-apply 'setvar (list "DYNMODE" (- dm-old)))
  (setq dm-now (vl-catch-all-apply 'getvar '("DYNMODE")))
  (if (or (vl-catch-all-error-p dm-now) (not (equal dm-now (- dm-old))))
    (princ "\n[C3DMOVE] 동적 입력 끄기를 확인하지 못했습니다. 이동을 계속합니다."))
  (setq dm-answer (vl-catch-all-apply 'c3d-ik-public '("C3DMOVE")))
  (c3d-dyn-restore dm-old)
  (if (vl-catch-all-error-p dm-answer)
    (c3d-error (vl-catch-all-error-message dm-answer))
    dm-answer))

(defun c3d-dyn-command (/ dm-old)
  (if (and (equal (c3d-jb-protocol (getvar "ACADVER")) "ACAD2022")
           (setq dm-old (vl-catch-all-apply 'getvar '("DYNMODE")))
           (not (vl-catch-all-error-p dm-old)) (eq (type dm-old) 'INT) (> dm-old 0))
    (c3d-dyn-run dm-old)
    (c3d-ik-public "C3DMOVE")))
