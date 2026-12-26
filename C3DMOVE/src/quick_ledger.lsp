;;; R19D ledger layer. Every guard still reads the complete live Xrecord and the
;;; complete live block data and compares it with types. Only the way to get
;;; there changes: one full read instead of two, one comparison per read, and
;;; short routes for the text rows that make up nearly all of a solid.

;;; The dictionary's own rows name the record; DICTSEARCH would first copy all
;;; of its data. Anything unexpected takes the original search.
(defun c3d-r19d-ledger-link (/ rd-link)
  (setq rd-link (cadr (member '(3 . "C3D_G6_LEGACY_V1") (entget (namedobjdict)))))
  (if (and rd-link (listp rd-link) (member (car rd-link) '(350 360)) (eq (type (cdr rd-link)) 'ENAME))
    (cdr rd-link)))

(defun c3d-g6b-raw (/ gn-row gn-raw gn-tail bi-ms)
  (setq bi-ms (c3d-bi-clock))
  (if (setq gn-row (c3d-r19d-ledger-link)) (setq gn-raw (entget gn-row)))
  (if (or gn-raw (setq gn-row (dictsearch (namedobjdict) "C3D_G6_LEGACY_V1"))) (progn
    (if (null gn-raw) (setq gn-raw (entget (cdr (assoc -1 gn-row)))))
    (setq gn-tail (member '(100 . "AcDbXrecord") gn-raw))
    (if (not (and gn-raw (equal (cdr (assoc 0 gn-raw)) "XRECORD")
      (member (cons 330 (namedobjdict)) gn-raw) gn-tail)) (c3d-g6n-fail "STORE_OBJECT"))))
  (c3d-bi-time 'LEDGER-READ bi-ms)
  gn-raw)

(defun c3d-g6b-record (gb-raw / gb-record)
  ;; One decoded-record cache only. Every guard still reads the actual Xrecord,
  ;; document, registry and entities. Reuse requires the entire raw record,
  ;; including identity/header/payload, to be identical; it is not a safety cache.
  (if (and gb-raw *c3d-g6b-record-cache*
    (c3d-g6n-flat-equal-p gb-raw (car *c3d-g6b-record-cache*)))
    (progn
      ;; Keep the object just proved equal, so the same one is not compared again.
      (setq gb-record (cadr *c3d-g6b-record-cache*)
            *c3d-g6b-record-cache* (list gb-raw gb-record))
      gb-record)
    (progn (setq gb-record (nth 1 (c3d-g6b-envelope gb-raw))
      *c3d-g6b-record-cache* (list gb-raw gb-record)) gb-record)))

(defun c3d-g6b-unpack (gb-raw / gb-doc gb-value)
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
      (setq *c3d-g6b-unpack-cache* nil)
      (setq gb-value (c3d-g6n-unpack (c3d-g6n-payload gb-raw)))
      (if (and gb-raw (eq (type gb-doc) 'ENAME))
        (setq *c3d-g6b-unpack-cache* (list gb-doc gb-raw gb-value)))
      gb-value)))

(defun c3d-r19c-row-types (rc-rows / rc-codes rc-tails rc-types rc-rest rc-kind)
  (if (and (vl-every 'listp rc-rows)
           (vl-every 'numberp (setq rc-codes (mapcar 'car rc-rows))))
    (progn
      (setq rc-types (mapcar 'type (setq rc-tails (mapcar 'cdr rc-rows))) rc-rest rc-types)
      (foreach rc-kind '(STR INT REAL ENAME LIST) (setq rc-rest (vl-remove rc-kind rc-rest)))
      (if (null rc-rest)
        (list (mapcar 'type rc-codes) rc-types
          (if (member 'LIST rc-types) (vl-remove-if 'atom rc-tails)))))))

(defun c3d-r19c-rows-p (rc-a rc-b / rc-cache rc-item rc-types rc-live)
  (if (and (= (length rc-a) (length rc-b)) (equal rc-a rc-b))
    (progn
      (if (boundp '*r19c-io-cache*) (setq rc-cache *r19c-io-cache*))
      (while (and rc-cache (not rc-types))
        (setq rc-item (car rc-cache) rc-cache (cdr rc-cache))
        (cond ((eq rc-b (car rc-item)) (setq rc-types (cadr rc-item) rc-live rc-a))
              ((eq rc-a (car rc-item)) (setq rc-types (cadr rc-item) rc-live rc-b))))
      (cond
        (rc-types (c3d-r19c-row-match rc-live rc-types))
        ((setq rc-types (c3d-r19c-row-types rc-b))
          ;; Newest first; the oldest of eight references makes room.
          (setq *r19c-io-cache* (cons (list rc-b rc-types)
            (if (< (length *r19c-io-cache*) 8) *r19c-io-cache*
              (reverse (cdr (reverse *r19c-io-cache*))))))
          (c3d-r19c-row-match rc-a rc-types))
        (T (vl-every 'c3d-r19b-io-row-p rc-a rc-b))))))

(defun c3d-r19d-compare (rd-a rd-b / bi-ms rd-result)
  (setq bi-ms (c3d-bi-clock) rd-result (c3d-r19c-rows-p rd-a rd-b))
  (c3d-bi-time 'COMPARE bi-ms)
  rd-result)

;;; Portable rows of one block object. During one commit the live rows stay
;;; with the portable rows built from them. A later read must match the whole
;;; live list, with types, and every pointer is resolved to its handle again.
(defun c3d-r19b-io-raw (ri-data / ri-row ri-new ri-rows ri-name ri-old ri-links ri-handles)
  (if (and (boundp '*r19c-io*) (eq *r19c-io* T) (setq ri-name (cdr (assoc -1 ri-data))))
    (setq ri-old (assoc ri-name *r19d-live*)))
  (if (and ri-old (c3d-g6n-flat-equal-p ri-data (cadr ri-old))
           (c3d-au1-same-p (mapcar 'c3d-pd-portable (nth 3 ri-old)) (nth 4 ri-old)))
    (caddr ri-old)
    (progn
      (foreach ri-row ri-data
        (cond ((= (car ri-row) -1))
          ((member (type (cdr ri-row)) '(STR INT REAL)) (setq ri-rows (cons ri-row ri-rows)))
          (T (setq ri-new (c3d-pd-portable ri-row) ri-rows (cons ri-new ri-rows))
            (if (not (equal ri-new ri-row))
              (setq ri-links (cons ri-row ri-links) ri-handles (cons ri-new ri-handles))))))
      (setq ri-rows (reverse ri-rows))
      (if ri-name
        (progn
          (if ri-old (setq *r19d-live* (vl-remove ri-old *r19d-live*)))
          (if (< (length *r19d-live*) 32)
            (setq *r19d-live* (cons (list ri-name ri-data ri-rows (reverse ri-links) (reverse ri-handles))
              *r19d-live*)))))
      ri-rows)))

;;; Both lists were just compared completely. Hand out the reference object from
;;; now on, so its comparison with itself needs no second pass.
(defun c3d-r19d-adopt (rd-rows rd-ref)
  (if (and (not (eq rd-rows rd-ref)) (boundp '*r19c-io*) (eq *r19c-io* T))
    (setq *r19d-live* (mapcar '(lambda (rd-item)
      (if (eq rd-rows (caddr rd-item))
        (list (car rd-item) (cadr rd-item) rd-ref (nth 3 rd-item) (nth 4 rd-item)) rd-item)) *r19d-live*)))
  T)

(defun c3d-r19c-child-p (rc-a rc-b)
  (and (c3d-d6-list-p rc-a) (c3d-d6-list-p rc-b)
       (= 2 (length rc-a) (length rc-b))
       (c3d-g6n-flat-equal-p (car rc-a) (car rc-b))
       (c3d-r19d-adopt (car rc-a) (car rc-b))
       (or (and (not (cadr rc-a)) (not (cadr rc-b)))
           (c3d-r19c-tree-p (cadr rc-a) (cadr rc-b)))))

;;; Canonical text row: (group . "text") becomes (group "TEXT" (chunk ...)).
(defun c3d-r19d-chunks (gb-text / gb-out)
  (while (> (strlen gb-text) 0)
    (setq gb-out (cons (substr gb-text 1 120) gb-out) gb-text (substr gb-text 121)))
  (reverse gb-out))

(defun c3d-g6b-canon-node (gb-value gb-depth / gb-out gb-item gb-data gb-text)
  (setq *g6b-count* (1+ *g6b-count*))
  (if (or (> *g6b-count* 100000) (> gb-depth 24)) (c3d-g6n-fail "BIND_SOURCE_BUDGET"))
  (cond ((null gb-value) nil) ((eq gb-value T) T)
    ((eq (type gb-value) 'ENAME)
      (setq gb-data (entget gb-value))
      (if (and gb-data (not (c3d-pd-handle-p (cdr (assoc 5 gb-data))))) (c3d-g6n-fail "BIND_SOURCE_HANDLE"))
      (list "ENTITY" (cdr (assoc 5 gb-data))))
    ((eq (type gb-value) 'SYM) (list "SYMBOL" (vl-symbol-name gb-value)))
    ;; SAT/DXF strings may be 255 chars. Preserve all text in bounded chunks.
    ((eq (type gb-value) 'STR) (list "TEXT" (c3d-r19d-chunks gb-value)))
    ((numberp gb-value) (if (not (c3d-m6f2-finite-number-p gb-value)) (c3d-g6n-fail "BIND_SOURCE_NUMBER")) gb-value)
    ((listp gb-value)
      (if (c3d-d6-list-p gb-value)
        (progn
          (foreach gb-item gb-value
            (setq gb-out (cons
              ;; A text row counts as its own three nodes: pair, group and text.
              (if (and (listp gb-item) (eq (type (setq gb-text (cdr gb-item))) 'STR)
                       (eq (type (car gb-item)) 'INT) (< gb-depth 23))
                (progn (setq *g6b-count* (+ *g6b-count* 3))
                  (list (car gb-item) "TEXT"
                    (if (<= 1 (strlen gb-text) 120) (list gb-text) (c3d-r19d-chunks gb-text))))
                (c3d-g6b-canon-node gb-item (1+ gb-depth))) gb-out)))
          (if (> *g6b-count* 100000) (c3d-g6n-fail "BIND_SOURCE_BUDGET"))
          (reverse gb-out))
        (cons (c3d-g6b-canon-node (car gb-value) (1+ gb-depth)) (c3d-g6b-canon-node (cdr gb-value) (1+ gb-depth)))))
    (T (c3d-g6n-fail "BIND_SOURCE_TYPE"))))

;;; The token stream of one canonical text row, exactly as the general encoder
;;; writes it. NIL sends any other value to that encoder.
(defun c3d-r19d-text-emit (gn-x / gn-tail gn-texts gn-count gn-text)
  (if (and (listp gn-x) (listp (setq gn-tail (cdr gn-x))) (equal (car gn-tail) "TEXT")
           (eq (type (car gn-x)) 'INT) (listp (setq gn-tail (cdr gn-tail))) gn-tail (null (cdr gn-tail))
           (listp (setq gn-texts (car gn-tail))) gn-texts
           (setq gn-count (vl-list-length gn-texts))
           (vl-every '(lambda (gn-text) (and (eq (type gn-text) 'STR) (<= (strlen gn-text) 128))) gn-texts))
    (progn
      ;; CONS shares the long stream; APPEND might copy it for every row.
      (setq *g6n-stream* (cons (cons 92 gn-count) (cons '(90 . 6) (cons '(1 . "TEXT") (cons '(90 . 4)
        (cons (cons 91 (car gn-x)) (cons '(90 . 2) (cons '(92 . 3) (cons '(90 . 6) *g6n-stream*)))))))))
      (foreach gn-text gn-texts
        (setq *g6n-stream* (cons (cons 1 gn-text) (cons '(90 . 4) *g6n-stream*))))
      T)))

(defun c3d-g6n-encode-node (gn-x gn-depth / gn-item gn-type gn-length)
  (if (> gn-depth 32) (c3d-g6n-fail "STORE_DEPTH"))
  (setq gn-type (type gn-x))
  (cond ((null gn-x) (setq *g6n-stream* (cons '(90 . 0) *g6n-stream*)))
    ((eq gn-type 'REAL)
      (if (not (and (= gn-x gn-x) (= (- gn-x gn-x) 0.0))) (c3d-g6n-fail "STORE_TYPE"))
      (setq *g6n-stream* (cons (cons 40 gn-x) (cons '(90 . 3) *g6n-stream*))))
    ((eq gn-type 'STR)
      (if (> (strlen gn-x) 128) (c3d-g6n-fail "STORE_TYPE"))
      (setq *g6n-stream* (cons (cons 1 gn-x) (cons '(90 . 4) *g6n-stream*))))
    ((eq gn-type 'INT) (setq *g6n-stream* (cons (cons 91 gn-x) (cons '(90 . 2) *g6n-stream*))))
    ((eq gn-x T) (setq *g6n-stream* (cons '(90 . 1) *g6n-stream*)))
    ;; Only symbols can belong to the fixed symbol whitelist.
    ((and (eq gn-type 'SYM) (member gn-x (c3d-g6n-symbols)))
      (setq *g6n-stream* (cons (cons 1 (vl-symbol-name gn-x)) (cons '(90 . 5) *g6n-stream*))))
    ((listp gn-x)
      ;; Numeric length proves a proper list and is its exact encoded count.
      ;; Nil retains the original dotted-pair branch and recursive ordering.
      (if (numberp (setq gn-length (vl-list-length gn-x)))
        (progn
          (setq *g6n-stream* (cons (cons 92 gn-length) (cons '(90 . 6) *g6n-stream*)))
          (foreach gn-item gn-x
            (if (not (and (< gn-depth 30) (c3d-r19d-text-emit gn-item)))
              (c3d-g6n-encode-node gn-item (1+ gn-depth)))))
        (progn (setq *g6n-stream* (cons '(90 . 7) *g6n-stream*))
          (c3d-g6n-encode-node (car gn-x) (1+ gn-depth)) (c3d-g6n-encode-node (cdr gn-x) (1+ gn-depth)))))
    (T (c3d-g6n-fail "STORE_TYPE"))))

(defun c3d-g6n-pack (gn-value / *g6n-stream* gn-scoped gn-payload)
  ;; Only pure serialization of the identical object is memoized, within one
  ;; transact dynamic scope. Any other value is encoded again.
  (setq gn-scoped (and (boundp '*c3d-rp-pack-active*) *c3d-rp-pack-active*))
  (if (and gn-scoped *c3d-rp-pack-cache* gn-value (eq gn-value (car *c3d-rp-pack-cache*)))
    (cadr *c3d-rp-pack-cache*)
    (progn
      (if gn-scoped (setq *c3d-rp-pack-cache* nil))
      (c3d-g6n-encode-node gn-value 0)
      (if (> (length *g6n-stream*) 100000) (c3d-g6n-fail "STORE_SIZE"))
      (setq gn-payload (cons '(1 . "C3D_G6_TYPED_V1") (reverse *g6n-stream*)))
      (if gn-scoped (setq *c3d-rp-pack-cache* (list gn-value gn-payload)))
      gn-payload)))

;;; True only when every token has an integer code and the type of that code.
(defun c3d-r19d-typed-p (rd-rows / rd-codes rd-rest rd-pair)
  (if (and (vl-every 'listp rd-rows)
           (null (vl-remove 'INT (mapcar 'type (setq rd-codes (mapcar 'car rd-rows))))))
    (progn
      (setq rd-rest (mapcar 'cons rd-codes (mapcar 'type (mapcar 'cdr rd-rows))))
      (foreach rd-pair '((90 . INT) (1 . STR) (91 . INT) (92 . INT) (40 . REAL))
        (setq rd-rest (vl-remove rd-pair rd-rest)))
      (null rd-rest))))

;;; Decode one canonical text row, or return NIL without consuming a token.
(defun c3d-r19d-text-node (/ gn-s gn-code gn-n gn-text gn-out)
  (setq gn-s *g6n-stream*)
  (if (equal (mapcar 'equal '((90 . 6) (92 . 3) (90 . 2) nil (90 . 4) (1 . "TEXT") (90 . 6)) gn-s)
             '(T T T nil T T T))
    (progn
      (setq gn-code (cadddr gn-s) gn-s (cdddr (cddddr gn-s)) gn-n (car gn-s) gn-s (cdr gn-s))
      (if (and (equal (car gn-code) 91) (equal (car gn-n) 92) (< 0 (setq gn-n (cdr gn-n)) 100001))
        (progn
          (while (and (> gn-n 0) (equal (car gn-s) '(90 . 4)) (equal (car (setq gn-text (cadr gn-s))) 1)
                      (<= (strlen (cdr gn-text)) 128))
            (setq gn-out (cons (cdr gn-text) gn-out) gn-s (cddr gn-s) gn-n (1- gn-n)))
          (if (= gn-n 0)
            (progn (setq *g6n-stream* gn-s) (list (cdr gn-code) "TEXT" (reverse gn-out)))))))))

;;; The original decoder for a stream whose token types are all proved. The code
;;; of every token, the text length, the list count and the depth stay checked.
(defun c3d-r19d-decode (gn-depth / gn-tag gn-x gn-row gn-out)
  (if (> gn-depth 32) (c3d-g6n-fail "STORE_DEPTH"))
  (setq gn-tag (car *g6n-stream*) gn-x (cadr *g6n-stream*))
  (if (not (equal (car gn-tag) 90)) (c3d-g6n-fail "STORE_TOKEN"))
  (setq gn-tag (cdr gn-tag))
  (cond
    ((= gn-tag 3)
      (if (not (equal (car gn-x) 40)) (c3d-g6n-fail "STORE_TOKEN"))
      (setq *g6n-stream* (cddr *g6n-stream*) gn-x (cdr gn-x))
      (if (not (and (= gn-x gn-x) (= (- gn-x gn-x) 0.0))) (c3d-g6n-fail "STORE_REAL"))
      gn-x)
    ((member gn-tag '(4 5))
      (if (not (equal (car gn-x) 1)) (c3d-g6n-fail "STORE_TOKEN"))
      (setq *g6n-stream* (cddr *g6n-stream*) gn-x (cdr gn-x))
      (if (> (strlen gn-x) 128) (c3d-g6n-fail "STORE_STRING"))
      (if (= gn-tag 4) gn-x
        (if (setq gn-out (cdr (assoc gn-x *gn-symbol-table*))) gn-out (c3d-g6n-fail "STORE_SYMBOL"))))
    ((= gn-tag 6)
      (if (not (equal (car gn-x) 92)) (c3d-g6n-fail "STORE_TOKEN"))
      (setq *g6n-stream* (cddr *g6n-stream*) gn-x (cdr gn-x))
      (if (or (< gn-x 1) (> gn-x 100000)) (c3d-g6n-fail "STORE_LIST_COUNT"))
      (repeat gn-x
        (setq gn-out (cons
          (if (and (< gn-depth 30) (setq gn-row (c3d-r19d-text-node))) gn-row
            (c3d-r19d-decode (1+ gn-depth))) gn-out)))
      (reverse gn-out))
    ((= gn-tag 2)
      (if (not (equal (car gn-x) 91)) (c3d-g6n-fail "STORE_TOKEN"))
      (setq *g6n-stream* (cddr *g6n-stream*)) (cdr gn-x))
    ((= gn-tag 0) (setq *g6n-stream* (cdr *g6n-stream*)) nil)
    ((= gn-tag 1) (setq *g6n-stream* (cdr *g6n-stream*)) T)
    ((= gn-tag 7) (setq *g6n-stream* (cdr *g6n-stream*) gn-x (c3d-r19d-decode (1+ gn-depth)))
      (cons gn-x (c3d-r19d-decode (1+ gn-depth))))
    (T (c3d-g6n-fail "STORE_TAG"))))

(defun c3d-g6n-unpack (gn-payload / *g6n-stream* *gn-symbol-table* gn-value gn-symbol)
  (if (not (and (c3d-d6-list-p gn-payload) (<= (length gn-payload) 100001)
    (equal (car gn-payload) '(1 . "C3D_G6_TYPED_V1")))) (c3d-g6n-fail "STORE_HEADER"))
  (foreach gn-symbol (c3d-g6n-symbols)
    (setq *gn-symbol-table* (cons (cons (vl-symbol-name gn-symbol) gn-symbol) *gn-symbol-table*)))
  (setq *g6n-stream* (cdr gn-payload)
        gn-value (if (c3d-r19d-typed-p *g6n-stream*) (c3d-r19d-decode 0) (c3d-g6n-decode-node 0)))
  (if *g6n-stream* (c3d-g6n-fail "STORE_TRAILING_DATA")) gn-value)

;;; Integers, reals and strings already become the variant types of the ledger.
;;; That default is checked before use; otherwise each type is named as before.
(defun c3d-r19d-defaults-p ()
  (equal (mapcar 'vlax-variant-type (mapcar 'vlax-make-variant '(1 1.0 "1")))
         (list vlax-vbLong vlax-vbDouble vlax-vbString)))

(defun c3d-r19d-variants (rd-payload)
  (if (and (c3d-r19d-typed-p rd-payload)
           (eq T (vl-catch-all-apply 'c3d-r19d-defaults-p nil)))
    (mapcar 'vlax-make-variant (mapcar 'cdr rd-payload))
    (mapcar '(lambda (gn-pair)
      (vlax-make-variant (cdr gn-pair) (cond ((= (car gn-pair) 1) vlax-vbString) ((= (car gn-pair) 40) vlax-vbDouble) (T vlax-vbLong)))) rd-payload)))
