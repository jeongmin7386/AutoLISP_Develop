;;; Every mechanism. Before this layer only the profile cam wrote a confirmed
;;; pose once. Sliders, pushers, levers and round cams wrote it as STEP and then
;;; once more as FINISH, with the older row by row comparison. Both ways ran the
;;; same checks on the same fresh data and ended in the same drawing, so every
;;; CMOVE now confirms through c3d-r19c-commit. The operation keeps the name
;;; PROFILE_COMMIT: rollback, recovery and the reason codes go by it.

;;; COMMIT-PATH of C3DRESULT. The profile cam keeps its earlier names.
(defun c3d-r19k-path (rk-name)
  (if (c3d-r19-active) (strcat "PROFILE_" rk-name) rk-name))

;;; What was moved, for comparing C3DRESULT of different drawings. The cost of a
;;; commit follows the rows of the stored record and the number of blocks.
(defun c3d-r19k-model ()
  (append
    (if (c3d-r19-active) (c3d-r19c-model) (list (cons 'DRAWING (getvar "DWGNAME"))))
    (list (cons 'BLOCKS (length (c3d-get 'BODIES *c3d-g6b-context*)))
      (cons 'LEDGER-ROWS (length (c3d-get 'RAW *c3d-g6b-context*))))))

;;; Start and preview values of one drag. They were measured for the profile cam
;;; only. PRIME, SAMPLEAT, TRACK and REUSE exist for no other mechanism.
(defun c3d-r19k-report (rk-drive)
  (append
    (if *r19b-prime-ms*
      (list (cons 'PROFILE-PRIME-MS *r19b-prime-ms*) (cons 'PREVIEW-SAMPLEAT *r19b-fast*)
        (cons 'PREVIEW-TRACK *r19b-full*) (cons 'PREVIEW-REUSE *r19b-hits*)))
    (list (cons 'DRIVE-START-MS rk-drive))
    (c3d-r19h-report rk-drive) (c3d-r19c-means) (c3d-r19k-model)))
