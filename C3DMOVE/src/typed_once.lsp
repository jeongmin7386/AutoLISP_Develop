;;; Types layer added in R19O. The match after U, UNDO, REDO or MREDO reads the
;;; stored record eleven times. Its first read is checked with all types: it
;;; equals the record that this session decoded last, or it is decoded and is
;;; exactly what the encoder writes for its value. AutoCAD fixes the type of a
;;; value by its group code. So each of the ten reads behind it must repeat every
;;; code and value, but not every type; the user approved that for this match as
;;; before for the commit and the start. Then the first read of the start takes
;;; every type again. Stored types that changed in between are refused there,
;;; before the first frame. No read is left out. Solids keep their types.

;;; The first read of the match has passed. Until here OFF kept each comparison
;;; from relying on a proved record. C3DRESULT counts this as RECORD-TYPES, as in
;;; the commit. Outside of CMOVE it does nothing.
(defun c3d-r19o-typed (ro-raw)
  (if (c3d-r19h-fast-p)
    (progn (setq *r19h-record* ro-raw *r19e-still* nil)
      (c3d-r19g-prove ro-raw))))
