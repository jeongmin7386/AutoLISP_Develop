;;; Match layer added in R19N. After U, UNDO, REDO or MREDO the next CMOVE matches
;;; this session with the drawing, and reads the stored record eleven times for
;;; that. Each read was compared with the one before it in all codes, values and
;;; types. That one was a new list every time, so its types were collected anew,
;;; although the comparison before had just found the same ones.
;;;
;;; The match now holds on to one record. C3D-R19H-SAME compares each read with it
;;; and hands it out when nothing differs, as in the start; here the types are
;;; part of every comparison. No read and no comparison is left out. A read that
;;; differs goes on as it is and is refused where it was refused before.

;;; The record that this session decoded last, or NIL. The first read of the match
;;; is compared with it: after REDO both may be the same. Then the match holds the
;;; record that has passed. The start compares its own first read with that one,
;;; so the check after the click finds the types already collected.
(defun c3d-r19n-held () (cadr *c3d-g6b-unpack-cache*))
