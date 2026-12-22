;;; Solid-only ModelSpace inventory and single-pose interference queries.
;;; Both operations run synchronously on the active AutoCAD document. Nothing
;;; from ObjectDBX, including its per-pose clone cache, escapes this scope.
(defun c3d-ci-cad-run (ci-operation ci-input /
    *dc-error* *dc-resources* *dc-release-active* *dc-release-failed*
    *dc-start-ms* *dc-doc* *dc-blocks* *dc-ref-review* *dc-ref-approved*
    *dc-scratch* *dc-space* *dc-copies* ci-before ci-after ci-result ci-release)
  ;; Let the caller's Jog handler keep ownership of input and cancellation.
  (setq ci-result (vl-catch-all-apply
    '(lambda ()
       (vl-load-com)
       (setq *dc-start-ms* (getvar "MILLISECS") ci-before (c3d-d6c-env))
       (if (not (and (equal (c3d-jb-protocol (getvar "ACADVER")) "ACAD2027")
                     (car ci-before) (/= (getvar "CVPORT") 1)
                     (= (getvar "BLOCKEDITOR") 0) (equal (getvar "REFEDITNAME") "")))
         (c3d-d6c-fail "COLLISION_HOST_OR_EDIT_CONTEXT"))
       (setq *dc-doc* (c3d-d6c-own (vla-get-ActiveDocument
                         (c3d-d6c-own (vlax-get-acad-object)))))
       (apply ci-operation (list ci-input))) nil))
  (setq ci-release (vl-catch-all-apply 'c3d-d6c-release nil)
        ci-after (vl-catch-all-apply 'c3d-d6c-env nil))
  ;; Return a receipt so the public entry can propagate the failure into the
  ;; OUTER *dc-error* only after every native resource has been released.
  (cond
    ((not (eq ci-release T)) (cons nil "COLLISION_RESOURCE_RELEASE_UNCONFIRMED"))
    ((and ci-before (or (vl-catch-all-error-p ci-after)
                        (not (c3d-au1-same-p ci-before ci-after))))
     (cons nil "COLLISION_CONTEXT_CHANGED"))
    ((vl-catch-all-error-p ci-result)
     (cons nil (if *dc-error* *dc-error*
       (strcat "COLLISION_CAD: " (vl-catch-all-error-message ci-result)))))
    (T (cons T ci-result))))

(defun c3d-ci-cad-call (ci-operation ci-input / ci-receipt)
  (setq ci-receipt (c3d-ci-cad-run ci-operation ci-input))
  (if (car ci-receipt) (cdr ci-receipt) (c3d-d6c-fail (cdr ci-receipt))))

(defun c3d-ci-inventory (ci-bound / ci-body ci-entity ci-handle ci-selected)
  (foreach ci-body ci-bound
    (setq ci-entity (c3d-get 'ENTITY ci-body) ci-handle (c3d-get 'HANDLE ci-body))
    (if (not (and (eq (type ci-entity) 'ENAME) (c3d-d6-id-p ci-handle)
                  (eq ci-entity (handent ci-handle))
                  (equal ci-handle (cdr (assoc 5 (entget ci-entity))))
                  (not (member ci-entity ci-selected))))
      (c3d-d6c-fail "COLLISION_BOUND_IDENTITY"))
    (setq ci-selected (cons ci-entity ci-selected)))
  ;; Review mode retains the D6c zero-thickness reference whitelist in RAW
  ;; and CANDIDATES. Unsupported objects still abort the complete inventory.
  (setq *dc-ref-review* T *dc-blocks* (c3d-d6c-own (vla-get-Blocks *dc-doc*)))
  (c3d-d6c-capture ci-selected))

(defun c3d-ci-capture (ci-bound)
  (if (c3d-ci-2022-p)
    (c3d-ci22-capture (mapcar '(lambda (ci-b) (c3d-get 'HANDLE ci-b)) ci-bound))
    (c3d-ci-cad-call 'c3d-ci-inventory ci-bound)))

;;; A nil volume means there was no returned solid. Both COM outputs must
;;; agree. A negative result concerns only positive-volume overlap at this pose.
(defun c3d-ci-verdict (ci-flag ci-volume)
  (cond
    ((or (null ci-flag) (eq :vlax-true :vlax-false)) "UNKNOWN")
    ((and (eq ci-flag :vlax-false) (null ci-volume)) "NO")
    ((and (eq ci-flag :vlax-true) (c3d-d6-number-p ci-volume)
          (> ci-volume 0.0)) "YES")
    (T "UNKNOWN")))

(defun c3d-ci-probe-core (ci-pairs /
    ci-pair ci-a ci-b ci-body ci-id ci-path ci-known ci-seen ci-state ci-stop)
  (if (not (and (c3d-d6-list-p ci-pairs) (<= (length ci-pairs) 4096)))
    (c3d-d6c-fail "COLLISION_PAIR_BUDGET_OR_SCHEMA"))
  (while (and ci-pairs (not ci-stop))
    (c3d-d6c-tick)
    (setq ci-pair (car ci-pairs) ci-pairs (cdr ci-pairs))
    (if (not (and (c3d-d6-list-p ci-pair) (= (length ci-pair) 2)))
      (c3d-d6c-fail "COLLISION_PAIR_SCHEMA"))
    (setq ci-a (car ci-pair) ci-b (cadr ci-pair))
    (if (equal (c3d-get 'OWNER ci-a) (c3d-get 'OWNER ci-b))
      (c3d-d6c-fail "COLLISION_PAIR_SAME_OWNER"))
    ;; D6c caches clones by ID, so one ID must describe exactly one transformed
    ;; solid in this batch. A different pose requires a fresh probe.
    (foreach ci-body ci-pair
      (setq ci-id (c3d-get 'ID ci-body) ci-known (assoc ci-id ci-seen))
      (if ci-known
        (if (not (equal ci-body (cdr ci-known))) (c3d-d6c-fail "COLLISION_CLONE_KEY_REUSED"))
        (progn
          (setq ci-path (c3d-get 'PATH ci-body))
          (if (not (and ci-path (equal (car ci-path) (c3d-get 'OWNER ci-body))
                        (equal ci-id (c3d-d6-path-id ci-path))
                        (eq (c3d-get 'ENTITY ci-body) (handent (last ci-path)))))
            (c3d-d6c-fail "COLLISION_SOLID_IDENTITY"))
          (setq ci-seen (cons (cons ci-id ci-body) ci-seen)))))
    (setq ci-state (c3d-d6c-interference ci-a ci-b))
    (if (not (equal ci-state "NO"))
      (setq ci-stop (list ci-state (c3d-get 'PATH ci-a) (c3d-get 'PATH ci-b)))))
  (if ci-stop ci-stop '("NO")))

(defun c3d-ci-probe (ci-pairs)
  (cond ((not ci-pairs) '("NO"))
        ((c3d-ci-2022-p) (c3d-ci22-probe ci-pairs))
        (T (c3d-ci-cad-call 'c3d-ci-probe-core ci-pairs))))

;;; Exercise the actual host kernel with synthetic native solids. The only
;;; owner of the two boxes is an empty, newly created ObjectDBX database.
(defun c3d-ci-box-test (ci-unused / ci-left ci-right ci-far ci-near ci-solid)
  (c3d-d6c-scratch)
  (if (not (and *dc-scratch* *dc-space* (not (eq *dc-scratch* *dc-doc*))))
    (c3d-d6c-fail "COLLISION_TEST_NO_SCRATCH"))
  (setq ci-left (c3d-d6c-own (vla-AddBox *dc-space* (vlax-3d-point '(0.0 0.0 0.0)) 2.0 2.0 2.0))
        ci-right (c3d-d6c-own (vla-AddBox *dc-space* (vlax-3d-point '(5.0 0.0 0.0)) 2.0 2.0 2.0)))
  (foreach ci-solid (list ci-left ci-right)
    (if (not (and (equal (vla-get-ObjectName ci-solid) "AcDb3dSolid")
                  (= (vla-get-OwnerID ci-solid) (vla-get-ObjectID *dc-space*))))
      (c3d-d6c-fail "COLLISION_TEST_INVALID_BOX")))
  (setq ci-far (c3d-ci-compare-copies ci-left ci-right))
  (vla-TransformBy ci-right (vlax-tmatrix
    '((1.0 0.0 0.0 -4.0) (0.0 1.0 0.0 0.0) (0.0 0.0 1.0 0.0) (0.0 0.0 0.0 1.0))))
  (setq ci-near (c3d-ci-compare-copies ci-left ci-right))
  (if (/= (vla-get-Count *dc-space*) 2) (c3d-d6c-fail "COLLISION_TEST_RESULT_CLEANUP"))
  (list ci-far ci-near))

(defun c:C3DCOLLISIONTEST (/ ci-receipt)
  (if (c3d-jm-entry "C3DCOLLISIONTEST")
    (progn
      (setq ci-receipt (cond
        ((not (c3d-ci-2022-p)) (c3d-ci-cad-run 'c3d-ci-box-test nil))
        ((not (c3d-ci22-ready)) (cons nil "NETLOAD native2022/C3D_Collision_3.dll"))
        (T (C3D_CI22_TEST_3))))
      (cond
        ((or (equal ci-receipt "PASS") (equal ci-receipt '(T "NO" "YES")))
          (princ "\n[C3DCOLLISIONTEST] PASS / 임시 솔리드 분리 및 체적 간섭 판정 확인. CMOVE 구동은 별도 검사입니다."))
        ((or (null ci-receipt) (not (listp ci-receipt)))
          (princ (strcat "\n[C3DCOLLISIONTEST] HOLD / " (vl-princ-to-string ci-receipt))))
        ((not (car ci-receipt))
          (princ (strcat "\n[C3DCOLLISIONTEST] HOLD / " (cdr ci-receipt))))
        (T (princ (strcat "\n[C3DCOLLISIONTEST] FAIL / 분리, 겹침 순서로 NO, YES 예상 / 실제 "
                          (vl-princ-to-string (cdr ci-receipt))))))))
  (princ))
