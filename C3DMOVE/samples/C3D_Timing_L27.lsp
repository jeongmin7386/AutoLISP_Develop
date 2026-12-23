;;; L27 / AutoCAD 2022. C3DTIMING: read-only timing of the work inside one
;;; PROFILE commit, on the ledger and solids of the current prepared drawing.
;;; No drawing write, command, system variable, file or Undo mark. Every global
;;; the core may set while it is measured is a local of the command.
(defun c3d-tm-since (tm-start / tm-ms)
  (setq tm-ms (- (* 1.0 (getvar "MILLISECS")) tm-start))
  (if (< tm-ms 0.0) (+ tm-ms 4294967296.0) tm-ms))

(defun c3d-tm-repeat (tm-fn tm-n / tm-r)
  (repeat tm-n (setq tm-r (apply tm-fn nil)))
  tm-r)

;; MILLISECS moves in steps of about 16 ms, so a case is repeated until one
;; batch takes 250 ms. Returns (ms-per-call calls) or the reason as a string.
(defun c3d-tm-time (tm-fn / tm-n tm-start tm-ms tm-r tm-out *g6n-error* *pd-error* *dc-error*)
  (gc)
  (setq tm-n 1)
  (while (not tm-out)
    (setq tm-start (getvar "MILLISECS")
          tm-r (vl-catch-all-apply 'c3d-tm-repeat (list tm-fn tm-n))
          tm-ms (c3d-tm-since tm-start))
    (cond
      ((vl-catch-all-error-p tm-r)
        (setq tm-out (cond (*g6n-error*) (*pd-error*) (*dc-error*) ((vl-catch-all-error-message tm-r)))))
      ((not tm-r) (setq tm-out "NIL"))
      ((or (>= tm-ms 250.0) (>= tm-n 512)) (setq tm-out (list (/ tm-ms tm-n) tm-n)))
      (T (setq tm-n (* 2 tm-n)))))
  tm-out)

;;; Comparison of the stored record. C3DTIMING 1 showed that 68 of its 82 ms
;;; are TYPE calls, while EQUAL needs 2 ms. EQUAL takes 1 and 1.0 as the same,
;;; so a faster comparison must still tell every integer from a real number.
(defun c3d-tm-current () (c3d-r19c-rows-p tm-a tm-b))
(defun c3d-tm-equal () (equal tm-a tm-b))
(defun c3d-tm-eq-codes () (vl-every 'eq tm-codes tm-codes-b))
(defun c3d-tm-not-codes () (vl-every '~ tm-codes))
(defun c3d-tm-eq-values () (vl-every 'eq tm-values tm-values-b))
(defun c3d-tm-filter () (vl-remove-if-not 'numberp tm-values))
(defun c3d-tm-eq-numbers () (vl-every 'eq tm-numbers tm-numbers-b))
(defun c3d-tm-map-numbers () (mapcar 'eq tm-numbers tm-numbers-b))
;; Finds each real row of the reference in the live record, in order.
(defun c3d-tm-walk (/ tm-row tm-rest tm-ok)
  (setq tm-rest tm-a tm-ok T)
  (foreach tm-row tm-reals
    (if tm-ok
      (setq tm-rest (member tm-row tm-rest)
            tm-ok (and tm-rest (eq (type (cdar tm-rest)) 'REAL))
            tm-rest (cdr tm-rest))))
  tm-ok)

;; How far EQ compares separately made values in this AutoCAD.
(defun c3d-tm-eq-text () (eq (strcat "C3" "D") (strcat "C" "3D")))
(defun c3d-tm-eq-real () (eq (/ 2.5 2.0) (/ 5.0 4.0)))
(defun c3d-tm-eq-int ()
  (and (eq (+ 75000 672) (+ 75600 72)) (not (eq 1 1.0)) (not (eq 1.0 1)) (not (eq 1 2))))
(defun c3d-tm-choose ()
  (cond ((not (c3d-tm-eq-int)) nil)
        ((and (c3d-tm-eq-real) (c3d-tm-eq-text)) 'VALUES)
        ((c3d-tm-eq-real) 'NUMBERS)
        (T 'INTEGERS)))

;; Prototype of the next comparison, as strict as the current one.
(defun c3d-tm-new (/ tm-v)
  (and (equal tm-a tm-b)
       (vl-every 'eq (mapcar 'car tm-a) tm-codes-b)
       (setq tm-v (mapcar 'cdr tm-a))
       (cond
         ((eq tm-mode 'VALUES) (vl-every 'eq tm-v tm-values-b))
         ((eq tm-mode 'NUMBERS) (vl-every 'eq (vl-remove-if-not 'numberp tm-v) tm-numbers-b))
         ((eq tm-mode 'INTEGERS)
           (and (equal tm-mask (mapcar 'eq (vl-remove-if-not 'numberp tm-v) tm-numbers-b))
                (c3d-tm-walk))))))
;; What the prototype keeps of a record it meets for the first time.
(defun c3d-tm-new-first ()
  (list (mapcar 'car tm-b) (vl-remove-if-not 'numberp (mapcar 'cdr tm-b))))
(defun c3d-tm-print-1000 () (vl-prin1-to-string tm-head))
;;; Encoding: how much belongs to the solid definitions, which never change in
;;; a move, and what it costs to join finished parts.
(defun c3d-tm-encode () (c3d-g6n-pack tm-value))
(defun c3d-tm-encode-defs () (c3d-g6n-pack tm-defs))
(defun c3d-tm-join () (append tm-payload (list '(90 . 0))))
;; The commit reads blocks by the short path and reuses proved definitions.
;; These switches are bound here only, never in the session.
(defun c3d-tm-bodies (/ *r19b-io* *r19c-io* *r19e-still* *c3d-g6b-context*)
  (setq *r19b-io* T *r19c-io* T *c3d-g6b-context* (list (cons 'BODIES tm-solids)))
  (c3d-g6b-all-bodies))
(defun c3d-tm-solid-read ()
  (vl-every '(lambda (tm-x) (entget tm-x '("*"))) tm-names))

(defun c3d-tm-cases ()
  '((CURRENT c3d-tm-current "현재 비교 1회")
    (NEW c3d-tm-new "새 비교 시제품 전체")
    (NEW-FIRST c3d-tm-new-first "새 비교, 기준 자료를 처음 만들 때")
    (EQUAL c3d-tm-equal "└ equal")
    (EQ-CODES c3d-tm-eq-codes "└ 그룹 코드 eq")
    (NOT-CODES c3d-tm-not-codes "└ 그룹 코드 ~ (다른 방법)")
    (EQ-VALUES c3d-tm-eq-values "└ 모든 값 eq")
    (FILTER c3d-tm-filter "└ 숫자만 고르기")
    (EQ-NUMBERS c3d-tm-eq-numbers "└ 숫자 eq")
    (MAP-NUMBERS c3d-tm-map-numbers "└ 숫자 eq 표")
    (WALK c3d-tm-walk "└ 실수 행 찾기")
    (PRINT-1000 c3d-tm-print-1000 "참고: vl-prin1-to-string, 앞 1000행")
    (ENCODE c3d-tm-encode "저장 기록 부호화 전체")
    (ENCODE-DEFS c3d-tm-encode-defs "└ 변하지 않는 솔리드 정의")
    (JOIN c3d-tm-join "└ 완성된 목록 잇기")
    (BODIES c3d-tm-bodies "부품과 솔리드 읽기 전체")
    (SOLID-READ c3d-tm-solid-read "└ 솔리드 entget만")))

;; Reads the drawing twice, so both sides are separate lists as in a commit.
(defun c3d-tm-load (/ tm-n)
  (setq tm-a (c3d-g6b-raw) tm-b (c3d-g6b-raw))
  (if (not tm-a) (c3d-g6n-fail "저장 기록이 없습니다. C3DPROFILEPREP를 먼저 실행하세요."))
  (if (not (c3d-r19c-rows-p tm-a tm-b)) (c3d-g6n-fail "저장 기록을 두 번 읽은 결과가 다릅니다."))
  (setq tm-codes (mapcar 'car tm-a) tm-codes-b (mapcar 'car tm-b)
        tm-values (mapcar 'cdr tm-a) tm-values-b (mapcar 'cdr tm-b)
        tm-numbers (vl-remove-if-not 'numberp tm-values)
        tm-numbers-b (vl-remove-if-not 'numberp tm-values-b)
        tm-mask (mapcar '(lambda (tm-x) (eq (type tm-x) 'INT)) tm-numbers-b)
        tm-reals (vl-remove-if-not '(lambda (tm-x) (eq (type (cdr tm-x)) 'REAL)) tm-b)
        tm-mode (c3d-tm-choose)
        tm-payload (c3d-g6n-payload tm-a) tm-value (c3d-g6n-unpack tm-payload)
        ;; Entry 4 of the record holds one proof per body, whose entry 4 is the
        ;; definition with all solid data.
        tm-defs (mapcar '(lambda (tm-x) (nth 3 tm-x)) (nth 3 tm-value))
        tm-n 0)
  (while (and (< tm-n 1000) (nth tm-n tm-payload))
    (setq tm-head (cons (nth tm-n tm-payload) tm-head) tm-n (1+ tm-n)))
  (setq tm-solids (c3d-tm-bodies)
        tm-names (mapcar '(lambda (tm-x)
          (cdr (assoc -2 (tblsearch "BLOCK" (cdr (assoc 2 (c3d-get 'RAW tm-x))))))) tm-solids))
  T)

(defun c3d-tm-pad (tm-text tm-width)
  (while (< (strlen tm-text) tm-width) (setq tm-text (strcat tm-text " ")))
  tm-text)

(defun c3d-tm-cell (tm-item)
  (c3d-tm-pad (if (listp tm-item) (rtos (car tm-item) 2 3) "-") 11))

(defun c3d-tm-yes (tm-test) (if tm-test "YES" "NO"))

;; Esc inside a caught call must end the whole command, not one case.
(defun c3d-tm-cancel-p (tm-item)
  (and (eq (type tm-item) 'STR) (wcmatch (strcase tm-item) "*CANCEL*,*BREAK*,*취소*")))

(defun c3d-tm-run (/ tm-begin tm-pass tm-case tm-item tm-stop tm-one tm-two tm-key tm-again)
  (princ (strcat "\n[C3DTIMING 2] " (vl-princ-to-string *c3d-jb-loaded-product*)
    " / ACADVER " (vl-princ-to-string (getvar "ACADVER")) " / " (vl-princ-to-string (getvar "DWGNAME"))
    "\nROWS " (itoa (length tm-a)) " / NUMBERS " (itoa (length tm-numbers))
    " / REAL " (itoa (length tm-reals)) " / DEFINITION-ROWS " (itoa (length (c3d-g6n-pack tm-defs)))
    " / BODIES " (itoa (length tm-solids))
    "\nCHECK eq 정수=" (c3d-tm-yes (c3d-tm-eq-int)) " / 실수=" (c3d-tm-yes (c3d-tm-eq-real))
    " / 문자열=" (c3d-tm-yes (c3d-tm-eq-text)) " / 방법=" (vl-princ-to-string tm-mode)
    "\n측정 중입니다. Esc로 중단할 수 있습니다. "))
  (setq tm-begin (getvar "MILLISECS"))
  (foreach tm-pass (list (c3d-tm-cases) (reverse (c3d-tm-cases)))
    (foreach tm-case tm-pass
      (if (not tm-stop)
        (progn
          (setq tm-item (if (> (c3d-tm-since tm-begin) 120000.0) "TIME-LIMIT" (c3d-tm-time (cadr tm-case)))
                tm-stop (c3d-tm-cancel-p tm-item))
          (princ ".")
          (if (eq (caar tm-pass) 'CURRENT)
            (setq tm-one (cons (cons (car tm-case) tm-item) tm-one))
            (setq tm-two (cons (cons (car tm-case) tm-item) tm-two)))))))
  (if tm-stop
    (princ "\n[C3DTIMING] 중단했습니다. 도면은 바뀌지 않았습니다.")
    (progn
      (princ (strcat "\n" (c3d-tm-pad "항목" 14) (c3d-tm-pad "1차 ms/회" 11) (c3d-tm-pad "2차 ms/회" 11) "반복"))
      (foreach tm-case (c3d-tm-cases)
        (setq tm-key (car tm-case) tm-item (cdr (assoc tm-key tm-one)) tm-again (cdr (assoc tm-key tm-two)))
        (princ (strcat "\n" (c3d-tm-pad (vl-princ-to-string tm-key) 14) (c3d-tm-cell tm-item) (c3d-tm-cell tm-again)
          (c3d-tm-pad (if (listp tm-item) (itoa (cadr tm-item)) "-") 5) (caddr tm-case)))
        (if (not (listp tm-item)) (princ (strcat " / 1차 " tm-item)))
        (if (not (listp tm-again)) (princ (strcat " / 2차 " tm-again))))
      (princ (strcat "\n[C3DTIMING END] " (rtos (/ (c3d-tm-since tm-begin) 1000.0) 2 1)
        "초 / 도면은 바뀌지 않았습니다. F2 창에서 [C3DTIMING 2]부터 여기까지 복사해 보내주세요."))))
  T)

(defun c:C3DTIMING (/ tm-r tm-a tm-b tm-codes tm-codes-b tm-values tm-values-b
    tm-numbers tm-numbers-b tm-mask tm-reals tm-mode tm-payload tm-head tm-value tm-defs
    tm-solids tm-names
    *g6n-error* *pd-error* *dc-error* *r19c-io-cache* *r19d-live*)
  (if (not (and (boundp '*c3d-jb-loaded-product*) *c3d-jb-loaded-product*))
    (princ "\n[C3DTIMING] 먼저 C3D_Load_1_86_2_L27_R19F.lsp를 불러오세요.")
    (progn
      (setq tm-r (vl-catch-all-apply 'c3d-tm-load nil))
      (if (vl-catch-all-error-p tm-r)
        (princ (strcat "\n[C3DTIMING] 측정하지 않았습니다: "
          (cond (*g6n-error*) (*pd-error*) (*dc-error*) ((vl-catch-all-error-message tm-r)))))
        (progn
          (setq tm-r (vl-catch-all-apply 'c3d-tm-run nil))
          (if (vl-catch-all-error-p tm-r)
            (princ (strcat "\n[C3DTIMING] 중단했습니다: " (vl-catch-all-error-message tm-r))))))))
  (princ))

(princ "\n[C3DTIMING] READY. 준비된 도면에서 C3DTIMING을 실행하세요. 읽기 전용입니다.")
(princ)
