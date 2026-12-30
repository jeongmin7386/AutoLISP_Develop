;;; Report layer added in R19M. Esc ends the drag in C3D, and AutoCAD raises its
;;; own cancel error after that. Without this layer, a drag ended by Esc in
;;; AutoCAD 2022 left no start and preview values in C3DRESULT, as if the error
;;; had come before C3D-IK-EVENTS wrote them down. The line that writes them
;;; there is unchanged. What is missing is added here, once the drawing has been
;;; checked. *r19m-drive-ms* is NIL until the first frame may be drawn.
(defun c3d-r19m-report ()
  (if (and *r19m-drive-ms* (not (assoc 'DRIVE-START-MS *c3d-if-profile*)))
    (setq *c3d-if-profile* (append *c3d-if-profile* (c3d-r19k-report *r19m-drive-ms*)))))
