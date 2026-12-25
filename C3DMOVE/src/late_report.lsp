;;; Report layer added in R19M. Esc ends the drag in C3D, and AutoCAD raises its
;;; own cancel error after that. The first Esc on R19L in AutoCAD 2022 left no
;;; start and preview values in C3DRESULT: the error came before C3D-IK-EVENTS
;;; had written them down. That line stays where it is, because a break does no
;;; harm there. What is missing is written here, once the drawing has been
;;; checked. *r19m-drive-ms* is NIL until the first frame may be drawn.
(defun c3d-r19m-report ()
  (if (and *r19m-drive-ms* (not (assoc 'DRIVE-START-MS *c3d-if-profile*)))
    (setq *c3d-if-profile* (append *c3d-if-profile* (c3d-r19k-report *r19m-drive-ms*)))))
