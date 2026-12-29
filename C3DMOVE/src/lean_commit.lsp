;;; Commit layer added in R19P. From the confirming click to the end of a commit
;;; the drawing was read in full eleven times. After four of these reads it was
;;; read in full again before the commit wrote anything: the reads after the
;;; click, after the interference check, behind UNDO BEGIN and behind the stored
;;; record. What such a read refuses, the next one refuses as well. The user
;;; approved leaving out these four, and two reads of the stored record alone
;;; that came before the one directly in front of its write. Full reads that
;;; stay: the source, one in front of UNDO BEGIN, one in front of each block that
;;; is written, one behind the last of them, one behind the stored record and one
;;; behind UNDO END. Rollback, recovery and every other command read as before.

;;; Marks a guard that a full one follows before the next write. ALL: since the
;;; last full guard this commit wrote nothing. SOLIDS: it has stored its record,
;;; so only what that guard read of the solids is handed out. The mark ends with
;;; the call.
(defun c3d-r19p-ahead (rp-what rp-fn rp-args / *r19p-ahead*)
  (setq *r19p-ahead* rp-what)
  (apply rp-fn rp-args))

;;; What a guard answers without a full read, or NIL when it has to read. The
;;; context must still hold the identical objects that the last full guard
;;; compared with the drawing. The Undo state may differ: BEGIN came in between.
(defun c3d-r19p-kept ()
  (cond
    ((c3d-r19e-still-p) (nth 4 *r19e-still*))
    ((not (and (boundp '*r19p-ahead*) *r19p-ahead* (c3d-r19e-commit-p)
               (boundp '*r19e-still*) *r19e-still*
               (eq (nth 1 *r19e-still*) (c3d-get 'BODIES *c3d-g6b-context*))
               (eq (nth 2 *r19e-still*) (c3d-get 'OUTSIDE *c3d-g6b-context*)))) nil)
    ((eq *r19p-ahead* 'SOLIDS) (list (assoc 'ALL-BODIES (nth 4 *r19e-still*))))
    ((eq (nth 0 *r19e-still*) (c3d-get 'RAW *c3d-g6b-context*)) (nth 4 *r19e-still*))))

(defun c3d-r19p-none ()
  (if (c3d-r19e-commit-p) (setq *r19e-still* nil))
  T)

;;; T while a commit publishes, until a rollback or a block begins.
(defun c3d-r19p-publish-p ()
  (and (boundp '*r19c-single*) *r19c-single* (c3d-r19e-commit-p)))

;;; A commit encodes its record from a value in memory. When the stored rows had
;;; come back equal to the encoded ones, the types of all rows were collected
;;; from them, and all rows were decoded to arrive at that value again. Most rows
;;; belong to solid definitions, whose encoded rows the session keeps. It now
;;; keeps their types as well, and the proof that they decode to the definition.
;;; The other rows are proved in each commit, before the record is written. Each
;;; stored row is still compared with its encoded one, in code, value and type.

;;; The encoder has put a known definition on the stream: the stream now, the one
;;; before, the definition and its rows, newest first. Local to C3D-G6N-PACK.
(defun c3d-r19p-mark (rp-def rp-own rp-older)
  (setq *r19p-marks* (cons (list *g6n-stream* rp-older rp-def rp-own) *r19p-marks*)))

(defun c3d-r19p-unpack (rp-rows / *r19e-typed*)
  (setq *r19e-typed* T)
  (c3d-g6n-unpack (cons '(1 . "C3D_G6_TYPED_V1") rp-rows)))

;;; The types of the rows of one definition, in the order of the record. NIL when
;;; they do not decode to it. The fourth entry of its row in *r19g-defs*.
(defun c3d-r19p-types (rp-def rp-own / rp-row rp-item rp-rows rp-types)
  (foreach rp-item *r19g-defs* (if (eq rp-own (caddr rp-item)) (setq rp-row rp-item)))
  (cond
    ((not rp-row) nil)
    ((cadddr rp-row))
    ((equal rp-def (c3d-r19p-unpack (setq rp-rows (reverse rp-own))))
      (setq rp-types (mapcar 'type (mapcar 'cdr rp-rows))
            *r19g-defs* (mapcar '(lambda (rp-item)
              (if (eq rp-item rp-row) (list (car rp-row) rp-def rp-own rp-types) rp-item)) *r19g-defs*))
      rp-types)))

;;; The value with NIL in place of each definition. NIL when another object than
;;; the encoded definition stands there.
(defun c3d-r19p-short (rp-value rp-defs / rp-same rp-bodies)
  (setq rp-same T
        rp-bodies (mapcar '(lambda (rp-row rp-def)
          (if (not (eq (nth 3 rp-row) rp-def)) (setq rp-same nil))
          (list (car rp-row) (cadr rp-row) (caddr rp-row) nil (nth 4 rp-row))) (nth 3 rp-value) rp-defs))
  (if rp-same
    (append (list (car rp-value) (cadr rp-value) (caddr rp-value) rp-bodies) (cddddr rp-value))))

;;; Directly after the record of a commit was encoded. Without a result when a
;;; definition was encoded as usual, as beyond the eight that the session keeps.
;;; Types and value then come from the stored rows, as before.
(defun c3d-r19p-own (rp-value rp-payload / rp-ok rp-rest rp-mark rp-part rp-rows rp-types rp-own rp-defs)
  (setq *r19p-own* nil rp-rest *g6n-stream*
        rp-ok (and *r19p-marks* (c3d-d6-list-p rp-value) (c3d-d6-list-p (nth 3 rp-value))
                   (= (length *r19p-marks*) (length (nth 3 rp-value)))))
  (foreach rp-mark *r19p-marks*
    (if rp-ok
      (progn
        ;; The newest rows come first. Take them down to the next definition.
        (setq rp-part nil)
        (while (and rp-rest (not (eq rp-rest (car rp-mark))))
          (setq rp-part (cons (car rp-rest) rp-part) rp-rest (cdr rp-rest)))
        (if (and rp-rest (setq rp-own (c3d-r19p-types (caddr rp-mark) (cadddr rp-mark))))
          (setq rp-rows (cons '(90 . 0) (append rp-part rp-rows))
                rp-types (append rp-own (mapcar 'type (mapcar 'cdr rp-part)) rp-types)
                rp-defs (cons (caddr rp-mark) rp-defs) rp-rest (cadr rp-mark))
          (setq rp-ok nil)))))
  (if rp-ok
    (progn
      (setq rp-part (reverse rp-rest) rp-rows (append rp-part rp-rows)
            rp-types (cons 'STR (append (mapcar 'type (mapcar 'cdr rp-part)) rp-types)))
      (if (and (= (length rp-types) (length rp-payload))
               (equal (c3d-r19p-unpack rp-rows) (c3d-r19p-short rp-value rp-defs)))
        ;; T stands for integer codes: the encoder writes no other.
        (setq *r19p-own* rp-value
              *r19c-io-cache* (cons (list rp-payload (list T rp-types nil))
                (if (< (length *r19c-io-cache*) 8) *r19c-io-cache*
                  (reverse (cdr (reverse *r19c-io-cache*)))))))))
  T)

;;; These rows were stored by this commit and came back equal to the encoded
;;; ones, which decode to the value they were encoded from.
(defun c3d-r19p-own-p (rp-raw)
  (and (c3d-r19e-stored-p rp-raw) (boundp '*r19p-own*) *r19p-own* (eq *r19p-own* (cadr *r19e-stored*))))
