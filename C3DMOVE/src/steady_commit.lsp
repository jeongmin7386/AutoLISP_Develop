;;; Commit layer added in R19E. A full guard rereads the ledger, both solids and every
;;; registration. Seven of the seventeen guards of one PROFILE commit follow
;;; another full guard with nothing but Lisp memory work in between, so the
;;; drawing cannot differ. Only those may stand on the guard before them.

;;; NIL: no usable guard. OFF: a rollback or block began, so every later guard
;;; of this commit is full. Otherwise (raw bodies outside open result).
;;; Bound by c3d-r19c-commit; no other command ever sees a value.
(defun c3d-r19e-commit-p ()
  (and (boundp '*r19c-io*) (eq *r19c-io* T)
       (not (and (boundp '*r19e-still*) (eq *r19e-still* 'OFF)))))

;;; Called before every write, UNDO command, COM or DLL call of a commit.
(defun c3d-r19e-moved ()
  (if (c3d-r19e-commit-p) (setq *r19e-still* nil))
  T)

(defun c3d-r19e-stop ()
  (if (c3d-r19e-commit-p) (setq *r19e-still* 'OFF *r19e-stored* nil))
  T)

;;; Marks one of the seven places. The mark ends with the call.
(defun c3d-r19e-keep (re-fn re-args / *r19e-keep*)
  (setq *r19e-keep* T)
  (apply re-fn re-args))

;;; The context must still hold the identical objects the full guard proved. An
;;; own write or a changed Undo state replaces them and forces a full guard.
(defun c3d-r19e-still-p ()
  (and (boundp '*r19e-keep*) *r19e-keep* (c3d-r19e-commit-p)
       (boundp '*r19e-still*) *r19e-still*
       (eq (nth 0 *r19e-still*) (c3d-get 'RAW *c3d-g6b-context*))
       (eq (nth 1 *r19e-still*) (c3d-get 'BODIES *c3d-g6b-context*))
       (eq (nth 2 *r19e-still*) (c3d-get 'OUTSIDE *c3d-g6b-context*))
       (eq (nth 3 *r19e-still*) (c3d-get 'OPEN *c3d-g6b-context*))))

(defun c3d-g6b-guard (/ gb-record gb-body gb-old gb-bodies gb-all bi-ms)
  (setq bi-ms (c3d-bi-clock))
  (if (or (not *c3d-g6b-context*) (c3d-get 'BLOCKED *c3d-g6b-context*)) (c3d-g6n-fail "BIND_NOT_OPEN_OR_BLOCKED"))
  (if (not (c3d-au1-same-p (c3d-g6b-environment) (c3d-get 'ENV *c3d-g6b-context*))) (c3d-g6n-fail "BIND_ENV_CHANGED"))
  (if (not (eq (/= 0 (logand (getvar "UNDOCTL") 8)) (c3d-get 'OPEN *c3d-g6b-context*))) (c3d-g6n-fail "BIND_UNDO_OWNERSHIP"))
  ;; Document, registry, reactor, settings and Undo state were just checked for
  ;; every guard. Only the second full read of an untouched drawing is left out.
  (if (c3d-r19e-still-p)
    (progn (c3d-bi-time 'GUARD-SAME bi-ms) (nth 4 *r19e-still*))
    (progn
      ;; A guard that fails below leaves nothing to stand on.
      (c3d-r19e-moved)
      (if (not (c3d-g6n-flat-equal-p (c3d-g6b-raw) (c3d-get 'RAW *c3d-g6b-context*))) (c3d-g6n-fail "BIND_LEDGER_CHANGED"))
      (setq gb-record (c3d-g6b-record (c3d-get 'RAW *c3d-g6b-context*)))
      (setq gb-all (c3d-g6b-all-bodies))
      (foreach gb-body gb-all
        (setq gb-old (c3d-g6-data-find (c3d-get 'ID gb-body) (c3d-get 'BODIES *c3d-g6b-context*)))
        (if (not gb-old) (setq gb-old (c3d-g6-data-find (c3d-get 'ID gb-body) (c3d-get 'OUTSIDE *c3d-g6b-context*))))
        (if (not (and gb-old (eq (c3d-get 'ENTITY gb-body) (c3d-get 'ENTITY gb-old))
          (c3d-dxf-write-equal-p (c3d-get 'RAW gb-body) (c3d-get 'RAW gb-old))
          (c3d-au1-same-p (c3d-get 'DEFINITION gb-body) (c3d-get 'DEFINITION gb-old)))) (c3d-g6n-fail "BIND_OBJECT_CHANGED"))
        (if (assoc (c3d-get 'ID gb-body) (c3d-get 'HANDLES gb-record)) (setq gb-bodies (cons gb-body gb-bodies))))
      (c3d-bi-time 'GUARD bi-ms)
      (setq gb-all (list (cons 'RECORD gb-record) (cons 'BODIES (reverse gb-bodies)) (cons 'ALL-BODIES gb-all)))
      (if (c3d-r19e-commit-p)
        (setq *r19e-still* (list (c3d-get 'RAW *c3d-g6b-context*) (c3d-get 'BODIES *c3d-g6b-context*)
          (c3d-get 'OUTSIDE *c3d-g6b-context*) (c3d-get 'OPEN *c3d-g6b-context*) gb-all)))
      gb-all)))

;;; The encoder's own result in this transaction. Its token types follow from
;;; the encoder itself, so they need no second proof.
(defun c3d-r19e-own-p (re-payload)
  (and re-payload (c3d-r19e-commit-p) (boundp '*c3d-rp-pack-active*) *c3d-rp-pack-active*
       *c3d-rp-pack-cache* (eq re-payload (cadr *c3d-rp-pack-cache*))))

;;; Called only after the live payload was read back and matched RE-PAYLOAD with
;;; types. Keeps that live record beside the value the payload was encoded from.
(defun c3d-r19e-stored (re-raw re-payload)
  (if (c3d-r19e-commit-p)
    (setq *r19e-stored* (if (c3d-r19e-own-p re-payload) (list re-raw (car *c3d-rp-pack-cache*)))))
  T)

(defun c3d-r19e-stored-p (re-raw)
  (and re-raw (c3d-r19e-commit-p) (boundp '*r19e-stored*) *r19e-stored* (eq re-raw (car *r19e-stored*))))

;;; The envelope must be exactly what its payload encodes. For the record just
;;; written, payload = encode(value) is known. The fresh decode equal to that
;;; value therefore proves the same thing without encoding it again. Anything
;;; else, including a decode that differs, takes the original comparison.
(defun c3d-r19e-exact-p (re-data re-raw)
  (or (and (c3d-r19e-stored-p re-raw) (equal re-data (cadr *r19e-stored*)))
      (c3d-g6n-flat-equal-p (c3d-g6n-pack re-data) (c3d-g6n-payload re-raw))))

(defun c3d-g6b-unpack (gb-raw / gb-doc gb-value *r19e-typed*)
  (setq gb-doc (tblobjname "BLOCK" "*Model_Space"))
  (if (and gb-raw (eq (type gb-doc) 'ENAME) *c3d-g6b-unpack-cache*
      (eq gb-doc (car *c3d-g6b-unpack-cache*))
      (c3d-g6n-flat-equal-p gb-raw (cadr *c3d-g6b-unpack-cache*)))
    (progn
      (setq gb-value (caddr *c3d-g6b-unpack-cache*)
            *c3d-g6b-unpack-cache* (list gb-doc gb-raw gb-value))
      gb-value)
    (progn
      ;; A failed decode must leave neither an old hit nor a cached failure.
      (setq *c3d-g6b-unpack-cache* nil *r19e-typed* (c3d-r19e-stored-p gb-raw))
      (setq gb-value (c3d-g6n-unpack (c3d-g6n-payload gb-raw)))
      (if (and gb-raw (eq (type gb-doc) 'ENAME))
        (setq *c3d-g6b-unpack-cache* (list gb-doc gb-raw gb-value)))
      gb-value)))
