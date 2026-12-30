;;; AutoCAD 2022 uses a separate managed reader. Never use the old 2022
;;; E2/E3 path, the D6c COM inventory, or ObjectDBX as a fallback.
(defun c3d-ci-2022-p ()
  (equal (c3d-jb-protocol (getvar "ACADVER")) "ACAD2022"))

(defun c3d-ci22-ready (/ ci-fn ci-ready)
  (setq ci-ready T)
  (foreach ci-fn '(C3D_CI22_SCAN_3 C3D_CI22_SELECTED_3 C3D_CI22_PAIR_3 C3D_CI22_TEST_3)
    (if (not (eq (vl-catch-all-apply 'c3d-jb-symbol-type (list ci-fn)) 'EXRXSUBR))
      (setq ci-ready nil)))
  ci-ready)

(defun c3d-ci22-load (ci-root / ci-file ci-result)
  (setq ci-file (strcat ci-root "/native2022/C3D_Collision_3.dll"))
  (if (and (not (c3d-ci22-ready)) (findfile ci-file))
    (setq ci-result (vl-catch-all-apply 'c3d-jm-netload (list ci-file))))
  (cond
    ((c3d-ci22-ready) (princ "\n[3D 간섭 검사] C3DCOLLISIONTEST로 엔진을 확인하세요.") "READY")
    (T (princ (strcat "\n[3D 간섭 검사 보류] NETLOAD로 로드하세요. " ci-file
         (if (vl-catch-all-error-p ci-result) (strcat " / " (vl-catch-all-error-message ci-result)) "")))
       "UNAVAILABLE")))

(defun c3d-ci22-decode (ci-scan ci-handles /
    ci-row ci-id ci-split ci-owner ci-seen ci-found ci-box ci-bodies ci-h)
  (if (eq (type ci-scan) 'STR) (c3d-d6c-fail (strcat "COLLISION_SCAN / " ci-scan)))
  ;; A ResultBuffer can expose the explicit outer list as a single item.
  (if (and (c3d-d6-list-p ci-scan) (= 1 (length ci-scan)) (c3d-d6-list-p (car ci-scan)))
    (setq ci-scan (car ci-scan)))
  (if (not (and (c3d-d6-list-p ci-scan) (equal (car ci-scan) "OK")
           (eq (type (cadr ci-scan)) 'INT) (<= 0 (cadr ci-scan) 256)
           (<= 2 (length ci-scan) 258))) (c3d-d6c-fail "COLLISION_SCAN_FORMAT"))
  (foreach ci-row (cddr ci-scan)
    (if (not (and (c3d-d6-list-p ci-row) (= (length ci-row) 3)
             (eq (type (setq ci-id (car ci-row))) 'STR) (> (strlen ci-id) 0)
             (not (member ci-id ci-seen)) (c3d-d6-box-p (cdr ci-row))))
      (c3d-d6c-fail "COLLISION_SCAN_ROW"))
    (setq ci-split (vl-string-search "/" ci-id)
          ci-owner (if ci-split (substr ci-id 1 ci-split) ci-id)
          ci-found (if (member ci-owner ci-handles) T)
          ci-seen (cons ci-id ci-seen)
          ci-box (c3d-d6-expand (cdr ci-row) (c3d-d6-roundoff (cdr ci-row))))
    ;; The managed side resolves all parent inserts from this path. Only the
    ;; WCS motion delta, if any, is appended to CHAIN by c3d-ci-placed.
    (setq ci-bodies (cons (list (cons 'ID ci-id) (cons 'PATH (list ci-id))
      (cons 'OWNER ci-owner) (cons 'MOVING ci-found) '(CHAIN) (cons 'BOX ci-box)) ci-bodies)))
  (foreach ci-h ci-handles
    (if (not (vl-some '(lambda (ci-b) (equal ci-h (c3d-get 'OWNER ci-b))) ci-bodies))
      (c3d-d6c-fail (strcat "COLLISION_MISSING_SOLID " ci-h))))
  (list (cons 'BODIES (reverse ci-bodies)) (cons 'REFERENCE-COUNT (cadr ci-scan))
        (cons 'RAW ci-scan)))

(defun c3d-ci22-capture (ci-handles)
  (if (not (c3d-ci22-ready)) (c3d-d6c-fail "NETLOAD native2022/C3D_Collision_3.dll"))
  (c3d-ci22-decode (C3D_CI22_SCAN_3) ci-handles))

(defun c3d-ci22-delta (ci-body / ci-chain)
  (setq ci-chain (c3d-get 'CHAIN ci-body))
  (cond
    ((null ci-chain) '(1.0 0.0 0.0 0.0 0.0 1.0 0.0 0.0 0.0 0.0 1.0 0.0 0.0 0.0 0.0 1.0))
    ((and (= (length ci-chain) 1) (c3d-d6-matrix-p (car ci-chain)))
      (apply 'append (car ci-chain)))
    (T (c3d-d6c-fail "COLLISION_BAD_DELTA"))))

(defun c3d-ci22-probe (ci-pairs / ci-a ci-b ci-state ci-hit)
  (while (and ci-pairs (not ci-hit))
    (setq ci-a (caar ci-pairs) ci-b (cadar ci-pairs) ci-pairs (cdr ci-pairs)
          ci-state (C3D_CI22_PAIR_3 (c3d-get 'ID ci-a) (c3d-ci22-delta ci-a)
                                    (c3d-get 'ID ci-b) (c3d-ci22-delta ci-b)))
    (cond
      ((member ci-state '("YES" "YES_VOLUME"))
        (setq ci-hit (list ci-state (c3d-get 'PATH ci-a) (c3d-get 'PATH ci-b))))
      ((not (equal ci-state "NO"))
        (c3d-d6c-fail (strcat "COLLISION_SOLID / " (vl-princ-to-string ci-state))))))
  (if ci-hit ci-hit '("NO")))

(defun c3d-ci22-static-scene (ci-handles ci-local / ci-scene)
  (if ci-local
    (progn
      (if (not (c3d-ci22-ready)) (c3d-d6c-fail "NETLOAD native2022/C3D_Collision_3.dll"))
      ;; The native reader resolves precisely these INSERT/3DSOLID handles
      ;; against ModelSpace. Decoding checks for missing selected roots too.
      (setq ci-scene (c3d-ci22-decode (C3D_CI22_SELECTED_3 ci-handles) ci-handles))
      (if (vl-some '(lambda (ci-b) (not (c3d-get 'MOVING ci-b))) (c3d-get 'BODIES ci-scene))
        (c3d-d6c-fail "COLLISION_UNEXPECTED_ROOT"))
      ci-scene)
    (c3d-ci22-capture ci-handles)))

(defun c3d-ci22-inspect (ci-local / ci-set ci-i ci-handles ci-distance)
  (princ (if ci-local
    "\n선택한 블록 내부와 선택한 3D 솔리드끼리만 검사합니다. 선택 밖의 장애물은 검사하지 않습니다."
    "\n현재 자세를 검사할 블록 또는 솔리드를 선택하세요. 모형 공간의 다른 부품과 비교합니다."))
  (if (setq ci-set (ssget '((0 . "INSERT,3DSOLID"))))
    (progn
      (if (> (sslength ci-set) 256) (c3d-d6c-fail "SELECTION_BUDGET"))
      (setq ci-i 0)
      (repeat (sslength ci-set)
        (setq ci-handles (cons (cdr (assoc 5 (entget (ssname ci-set ci-i)))) ci-handles)
              ci-i (1+ ci-i)))
      (if (not ci-local)
        (progn
          (initget 4)
          (setq ci-distance (getreal "\n요청 간격 (0 = 체적 간섭만 검사) <0> "))))
      (c3d-ci22-compare ci-handles ci-local (if ci-distance ci-distance 0.0)))))

(defun c3d-ci22-compare (ci-handles ci-local ci-distance / ci-scene ci-b ci-active ci-rest
                                                          ci-row ci-result ci-count ci-label)
  (setq ci-scene (c3d-ci22-static-scene ci-handles ci-local))
  (foreach ci-b (c3d-get 'BODIES ci-scene)
    (setq ci-row (list ci-b (c3d-get 'MOVING ci-b) (c3d-get 'BOX ci-b)))
    (if (cadr ci-row) (setq ci-active (cons ci-row ci-active))
      (setq ci-rest (cons ci-row ci-rest))))
  (setq ci-result (c3d-ci-assess (if (> ci-distance 0.0) "On" "Frame") ci-distance
    (append ci-active ci-rest) (if ci-local "LOCAL" "STATIC")))
  (if (not (equal ci-scene (c3d-ci22-static-scene ci-handles ci-local)))
    (c3d-d6c-fail "COLLISION_SOURCE_CHANGED"))
  (setq ci-count (c3d-get 'PAIRS ci-result)
        ci-label (if ci-local "[C3DLOCALCHECK] 선택 범위만" "[C3DSAFETYCHECK] 모형 공간"))
  (princ (strcat "\n" ci-label " / 솔리드 " (itoa (length (c3d-get 'BODIES ci-scene)))
    "개 / 비교 대상 " (itoa ci-count)
    "쌍 / 제외한 참고 객체 " (itoa (c3d-get 'REFERENCE-COUNT ci-scene)) "개 / "
    (cond ((= ci-count 0)
            (if ci-local "NO_PAIRS / 솔리드가 2개 이상 필요합니다."
              "NO_PAIRS / 한 블록 내부의 솔리드끼리는 C3DLOCALCHECK로 검사하세요."))
          ((equal (c3d-get 'STATUS ci-result) "PASS")
            (if ci-local "LOCAL_CLEAR / 선택 범위 안에서 체적 간섭 없음" "PASS"))
          (T (c3d-ci-reason ci-result))))))

;;; Use the same two-pass local check for both solids created by the demo.
(defun c3d-ci22-demo-check (ci-handles / *dc-error* ci-r)
  (if (c3d-jm-entry "C3DBOXDEMO")
    (progn
      (setq ci-r (vl-catch-all-apply 'c3d-ci22-compare (list ci-handles T 0.0)))
      (if (vl-catch-all-error-p ci-r)
        (princ (strcat "\n[C3DBOXDEMO] HOLD / "
          (if *dc-error* *dc-error* (vl-catch-all-error-message ci-r))))))))

(defun c3d-ci-static-command (ci-local / *dc-error* ci-r ci-cmd)
  (setq ci-cmd (if ci-local "C3DLOCALCHECK" "C3DSAFETYCHECK"))
  (if (c3d-jm-entry ci-cmd)
    (cond
      ((c3d-ci-2022-p)
        (setq ci-r (vl-catch-all-apply 'c3d-ci22-inspect (list ci-local)))
        (if (vl-catch-all-error-p ci-r)
          (princ (strcat "\n[" ci-cmd "] HOLD / "
            (if *dc-error* *dc-error* (vl-catch-all-error-message ci-r))))))
      (ci-local (princ "\n[C3DLOCALCHECK] AutoCAD 2022 전용입니다."))
      ((equal (c3d-jb-protocol (getvar "ACADVER")) "ACAD2027")
        (c3d-sm-retired-c3dsafetycheck))
      (T (princ "\n[C3DSAFETYCHECK] 지원되지 않는 AutoCAD 버전입니다."))))
  (princ))

(defun c3d-ci-static () (c3d-ci-static-command nil))
(defun c:C3DLOCALCHECK () (c3d-ci-static-command T))
