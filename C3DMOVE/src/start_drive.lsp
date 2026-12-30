;;; Start layer added in R19H. From the CMOVE command to the first frame the
;;; stored record is read eleven times and the solids five times. All of these
;;; reads stay. What they are compared with is now compared the way a commit
;;; does it since R19D, and the record is decoded and encoded once at most.
;;; *r19h-scope* is a local of c3d-ik-core. It ends before the first frame, so
;;; the drive, the commit, recovery and every other command run as before.
(defun c3d-r19h-scope-p () (and (boundp '*r19h-scope*) *r19h-scope*))
(defun c3d-r19h-fast-p () (and (boundp '*r19h-fast*) *r19h-fast*))

;;; Runs one part of the start with the fast typed comparisons. Outside the
;;; start it is a plain call. *r19e-keep* is never set here: no read is left out.
(defun c3d-r19h-run (rh-key rh-fn rh-args / rh-result)
  (if (c3d-r19h-scope-p)
    (progn
      (setq rh-result (c3d-r19h-part rh-key rh-fn rh-args)
            *r19h-io* (cadr rh-result)
            *r19h-ms* (c3d-put rh-key (+ (caddr rh-result)
              (if (assoc rh-key *r19h-ms*) (c3d-get rh-key *r19h-ms*) 0.0)) *r19h-ms*))
      (car rh-result))
    (apply rh-fn rh-args)))

(defun c3d-r19h-part (rh-key rh-fn rh-args / *r19h-fast* *r19b-io* *r19c-io* *r19e-still* *r19e-stored*
    *r19g-proved* *c3d-bi-timing* *c3d-bi-profile* rh-ms rh-result)
  (setq *r19h-fast* T *r19b-io* T *r19c-io* T *r19g-proved* *r19h-record* *c3d-bi-timing* T
        *c3d-bi-profile* (if *r19h-io* *r19h-io* '((TIMING . "INCLUSIVE")))
        rh-ms (getvar "MILLISECS")
        rh-result (apply rh-fn rh-args))
  (list rh-result *c3d-bi-profile* (c3d-g6af-elapsed rh-ms)))

;;; The first read of a CMOVE. It passes only when all of its codes, values and
;;; types match the last record this session proved, or when its own encoding
;;; gives the same record again. The later reads must repeat every code and
;;; value; the user approved one type check per CMOVE.
(defun c3d-r19h-source (/ rh-raw rh-old rh-record)
  (if (c3d-r19h-fast-p) (setq *r19h-record* nil *r19g-proved* nil))
  (setq rh-old (car *c3d-g6b-record-cache*) rh-raw (c3d-g6b-raw) rh-record (c3d-g6b-record rh-raw))
  (if (c3d-r19h-fast-p)
    (progn
      ;; The decoded value is kept next to its own raw record. Unless both caches
      ;; stand on one record, that one needs its type check here as well.
      (if (and rh-old (not (eq rh-old (cadr *c3d-g6b-unpack-cache*)))) (c3d-g6b-unpack rh-raw))
      (setq *r19h-record* rh-raw)))
  (list rh-raw rh-record))

;;; Every later read of the start: compare it completely, then hand out the
;;; record that has its types proved. The commit starts from that one and takes
;;; the types of its own first read, so it also meets a change of types only.
(defun c3d-r19h-same (rh-raw)
  (if (and (c3d-r19h-fast-p) rh-raw *r19h-record* (c3d-g6n-flat-equal-p rh-raw *r19h-record*))
    *r19h-record* rh-raw))

;;; The decoded value whose encoding was last found identical to its record.
;;; Both are immutable: the same two objects need no second encoding.
(defun c3d-r19h-exact-p (rh-data rh-raw)
  (and (c3d-r19h-fast-p) rh-data (eq rh-data *r19h-exact*)
       (eq rh-raw (cadr *c3d-g6b-unpack-cache*)) (eq rh-data (caddr *c3d-g6b-unpack-cache*))))

(defun c3d-r19h-exact (rh-data) (setq *r19h-exact* rh-data) T)

;;; Typed comparison of two canonical definitions. RH-LIVE was built from the
;;; drawing, so "TEXT" in second place marks a text row, whose text EQUAL has
;;; compared; what remains is the type of its code. Other rows go the old way.
(defun c3d-r19h-rows-p (rh-live rh-saved / rh-a rh-b rh-text)
  (setq rh-text '(lambda (rh-row) (and (listp rh-row) (listp (cdr rh-row)) (equal (cadr rh-row) "TEXT"))))
  (if (and (c3d-d6-list-p rh-live) (c3d-d6-list-p rh-saved) (>= (length rh-live) 32)
           (vl-every 'listp rh-live) (vl-every 'listp rh-saved))
    (progn
      (setq rh-a (mapcar 'car rh-live) rh-b (mapcar 'car rh-saved))
      (and (or (and (c3d-r19g-ints-p rh-a) (c3d-r19g-ints-p rh-b))
               (vl-every 'c3d-au1-same-p rh-a rh-b))
           (c3d-au1-same-p (vl-remove-if rh-text rh-live) (vl-remove-if rh-text rh-saved))))
    (c3d-au1-same-p rh-live rh-saved)))

(defun c3d-r19h-child-p (rh-live rh-saved)
  (and (listp rh-live) (listp rh-saved) (= 2 (length rh-live) (length rh-saved))
       (c3d-r19h-rows-p (car rh-live) (car rh-saved))
       (c3d-r19h-definition-p (cadr rh-live) (cadr rh-saved))))

(defun c3d-r19h-definition-p (rh-live rh-saved)
  (if (and (c3d-r19h-fast-p) rh-live rh-saved (equal rh-live rh-saved)
           (c3d-d6-list-p rh-live) (c3d-d6-list-p rh-saved) (= 3 (length rh-live) (length rh-saved))
           (c3d-d6-list-p (caddr rh-live)) (c3d-d6-list-p (caddr rh-saved)))
    (and (c3d-au1-same-p (car rh-live) (car rh-saved)) (c3d-au1-same-p (cadr rh-live) (cadr rh-saved))
         (vl-every 'c3d-r19h-child-p (caddr rh-live) (caddr rh-saved)))
    (c3d-au1-same-p rh-live rh-saved)))

;;; For C3DRESULT. SOURCE and OPEN lie on both sides of the user's pick, which
;;; is not counted. VERIFY is the part of DRIVE-START-MS spent on full reads.
(defun c3d-r19h-report (rh-drive / rh-source rh-open)
  (if (and (boundp '*r19h-ms*) (setq rh-source (c3d-get 'SOURCE *r19h-ms*))
           (setq rh-open (c3d-get 'OPEN *r19h-ms*)))
    (list (cons 'START-TOTAL-MS (+ rh-source rh-open rh-drive)) (cons 'START-SOURCE-MS rh-source)
      (cons 'START-OPEN-MS rh-open) (cons 'START-VERIFY-MS (c3d-get 'VERIFY *r19h-ms*))
      (cons 'START-IO *r19h-io*))))
