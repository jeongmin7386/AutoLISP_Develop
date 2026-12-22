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

;;; Comparison of the stored record: one call each, as R19D and R19F run it.
(defun c3d-tm-current () (c3d-r19c-rows-p tm-a tm-b))
(defun c3d-tm-first (/ *r19c-io-cache*) (c3d-r19c-rows-p tm-a tm-b))
(defun c3d-tm-equal () (equal tm-a tm-b))
(defun c3d-tm-lengths ()
  (and (c3d-d6-list-p tm-a) (c3d-d6-list-p tm-b) (= (length tm-a) (length tm-b))))
(defun c3d-tm-cars () (mapcar 'car tm-a))
(defun c3d-tm-cdrs () (mapcar 'cdr tm-a))
(defun c3d-tm-code-types () (mapcar 'type tm-codes))
(defun c3d-tm-value-types () (mapcar 'type tm-values))
(defun c3d-tm-type-equal () (equal tm-types tm-types-b))
;;; Other ways to prove the same thing.
(defun c3d-tm-remove-int () (null (vl-remove 'INT tm-code-types)))
(defun c3d-tm-every-number () (vl-every 'numberp tm-codes))
(defun c3d-tm-every-logand () (vl-every 'logand tm-codes))
(defun c3d-tm-candidate ()
  (and (equal tm-a tm-b) (vl-every 'logand (mapcar 'car tm-a))
       (equal tm-types-b (mapcar 'type (mapcar 'cdr tm-a)))))
(defun c3d-tm-row-loop () (vl-every 'c3d-r19b-io-row-p tm-a tm-b))
(defun c3d-tm-string-1000 () (vl-list->string tm-head))
(defun c3d-tm-string-all () (vl-list->string tm-payload-codes))
;;; The rest of the commit.
(defun c3d-tm-read () (c3d-g6b-raw))
(defun c3d-tm-decode () (c3d-g6n-unpack tm-payload))
(defun c3d-tm-encode () (c3d-g6n-pack tm-value))
(defun c3d-tm-typed () (c3d-r19d-typed-p tm-payload))
(defun c3d-tm-variants () (c3d-r19d-variants tm-payload))
(defun c3d-tm-arrays (/ tm-top tm-x tm-y)
  (setq tm-top (cons 0 (1- (length tm-payload)))
        tm-x (vlax-make-safearray vlax-vbInteger tm-top)
        tm-y (vlax-make-safearray vlax-vbVariant tm-top))
  (vlax-safearray-fill tm-x (mapcar 'car tm-payload))
  (vlax-safearray-fill tm-y tm-variants)
  T)
;; The commit reads blocks by the short path and reuses proved definitions.
;; These switches are bound here only, never in the session.
(defun c3d-tm-bodies (/ *r19b-io* *r19c-io* *r19e-still* *c3d-g6b-context*)
  (setq *r19b-io* T *r19c-io* T *c3d-g6b-context* (list (cons 'BODIES tm-solids)))
  (c3d-g6b-all-bodies))
(defun c3d-tm-body-equal ()
  (vl-every
    '(lambda (tm-x tm-y)
       (and (c3d-dxf-write-equal-p (c3d-get 'RAW tm-x) (c3d-get 'RAW tm-y))
            (c3d-au1-same-p (c3d-get 'DEFINITION tm-x) (c3d-get 'DEFINITION tm-y))))
    tm-solids tm-solids-b))
(defun c3d-tm-proof () (c3d-g6b-proof tm-solids))
(defun c3d-tm-session () (c3d-g6b-canonical *c3d-session*))

(defun c3d-tm-cases ()
  '((CURRENT c3d-tm-current "현재 비교 1회 (형식 표 재사용)")
    (FIRST c3d-tm-first "현재 비교, 형식 표를 처음 만들 때")
    (EQUAL c3d-tm-equal "└ equal")
    (LENGTHS c3d-tm-lengths "└ 목록 길이 검사")
    (CARS c3d-tm-cars "└ 그룹 코드 모으기")
    (CODE-TYPES c3d-tm-code-types "└ 그룹 코드 형식")
    (CDRS c3d-tm-cdrs "└ 값 모으기")
    (VALUE-TYPES c3d-tm-value-types "└ 값 형식")
    (TYPE-EQUAL c3d-tm-type-equal "└ 형식 표 equal (현재 비교에 2회)")
    (CANDIDATE c3d-tm-candidate "후보 비교 전체 (코드 형식을 logand로)")
    (EVERY-LOGAND c3d-tm-every-logand "후보: vl-every logand")
    (EVERY-NUMBER c3d-tm-every-number "후보: vl-every numberp")
    (REMOVE-INT c3d-tm-remove-int "후보: vl-remove INT")
    (ROW-LOOP c3d-tm-row-loop "참고: 행마다 LISP 함수 (R19B)")
    (STRING-1000 c3d-tm-string-1000 "참고: vl-list->string, 앞 1000개")
    (STRING-ALL c3d-tm-string-all "참고: vl-list->string, 전체 (R19E)")
    (READ c3d-tm-read "저장 기록 읽기")
    (DECODE c3d-tm-decode "저장 기록 해독")
    (ENCODE c3d-tm-encode "저장 기록 부호화")
    (TYPED c3d-tm-typed "쓰기 준비: 형식 검사")
    (VARIANTS c3d-tm-variants "쓰기 준비: 형식 검사와 variant")
    (ARRAYS c3d-tm-arrays "쓰기 준비: safearray 채우기")
    (BODIES c3d-tm-bodies "부품과 솔리드 읽기")
    (BODY-EQUAL c3d-tm-body-equal "부품과 솔리드 비교")
    (PROOF c3d-tm-proof "솔리드 증명 자료 만들기")
    (SESSION c3d-tm-session "세션 자료 정리")))

;; Reads the drawing twice, so both sides are separate lists as in a commit.
(defun c3d-tm-load (/ tm-n)
  (setq tm-a (c3d-g6b-raw) tm-b (c3d-g6b-raw))
  (if (not tm-a) (c3d-g6n-fail "저장 기록이 없습니다. C3DPROFILEPREP를 먼저 실행하세요."))
  (if (not (c3d-r19c-rows-p tm-a tm-b)) (c3d-g6n-fail "저장 기록을 두 번 읽은 결과가 다릅니다."))
  (setq tm-codes (mapcar 'car tm-a) tm-values (mapcar 'cdr tm-a)
        tm-code-types (mapcar 'type tm-codes)
        tm-types (mapcar 'type tm-values) tm-types-b (mapcar 'type (mapcar 'cdr tm-b))
        tm-payload (c3d-g6n-payload tm-a) tm-payload-codes (mapcar 'car tm-payload)
        tm-value (c3d-g6n-unpack tm-payload) tm-variants (c3d-r19d-variants tm-payload)
        tm-n 0)
  (while (and (< tm-n 1000) (nth tm-n tm-payload-codes))
    (setq tm-head (cons (nth tm-n tm-payload-codes) tm-head) tm-n (1+ tm-n)))
  (setq tm-solids (c3d-tm-bodies) tm-solids-b (c3d-tm-bodies))
  T)

(defun c3d-tm-pad (tm-text tm-width)
  (while (< (strlen tm-text) tm-width) (setq tm-text (strcat tm-text " ")))
  tm-text)

(defun c3d-tm-cell (tm-item)
  (c3d-tm-pad (if (listp tm-item) (rtos (car tm-item) 2 3) "-") 11))

(defun c3d-tm-count (tm-kind)
  (itoa (- (length tm-types) (length (vl-remove tm-kind tm-types)))))

;; Esc inside a caught call must end the whole command, not one case.
(defun c3d-tm-cancel-p (tm-item)
  (and (eq (type tm-item) 'STR) (wcmatch (strcase tm-item) "*CANCEL*,*BREAK*,*취소*")))

(defun c3d-tm-run (/ tm-begin tm-pass tm-case tm-item tm-stop tm-one tm-two tm-key tm-again)
  (princ (strcat "\n[C3DTIMING 1] " (vl-princ-to-string *c3d-jb-loaded-product*)
    " / ACADVER " (vl-princ-to-string (getvar "ACADVER")) " / " (vl-princ-to-string (getvar "DWGNAME"))
    "\nROWS " (itoa (length tm-a)) " / STR " (c3d-tm-count 'STR) " / INT " (c3d-tm-count 'INT)
    " / REAL " (c3d-tm-count 'REAL) " / BODIES " (itoa (length tm-solids))
    "\nCHECK logand가 실수를 거부="
    (if (vl-catch-all-error-p (vl-catch-all-apply 'vl-every (list 'logand (list 90 91.0)))) "YES" "NO")
    " / equal 1 1.0=" (if (equal 1 1.0) "YES" "NO")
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
        "초 / 도면은 바뀌지 않았습니다. F2 창에서 [C3DTIMING 1]부터 여기까지 복사해 보내주세요."))))
  T)

(defun c:C3DTIMING (/ tm-r tm-a tm-b tm-codes tm-values tm-code-types tm-types tm-types-b
    tm-payload tm-payload-codes tm-head tm-value tm-variants tm-solids tm-solids-b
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
