;;; AutoCAD 2022 preview only. A bound can veto motion without certifying a
;;; collision. Static scans and confirmation continue using the strict reader.
(defun c3d-ci22-preview-probe (pr-pairs / pr-a pr-b pr-paths pr-state pr-hit)
  (while (and pr-pairs (not pr-hit))
    (setq pr-a (caar pr-pairs) pr-b (cadar pr-pairs) pr-pairs (cdr pr-pairs)
          pr-paths (list (c3d-get 'PATH pr-a) (c3d-get 'PATH pr-b)))
    ;; Do not send a still-overlapping failing pair back to the modeler on
    ;; every mouse tick. A separated, accepted frame ends this restriction.
    (setq pr-state
      (if (and (boundp '*ci-model-pair*) *ci-model-pair*
               (or (equal *ci-model-pair* pr-paths) (equal *ci-model-pair* (reverse pr-paths))))
        "BOUND_MODEL"
        (C3D_CI22_PREVIEW_5 (c3d-get 'ID pr-a) (c3d-ci22-delta pr-a)
                            (c3d-get 'ID pr-b) (c3d-ci22-delta pr-b))))
    (cond
      ((member pr-state '("YES" "YES_VOLUME" "BOUND_TOUCH" "BOUND_MODEL"))
        (setq pr-hit (cons pr-state pr-paths)))
      ((not (equal pr-state "NO"))
        (c3d-d6c-fail (strcat "COLLISION_SOLID / " (vl-princ-to-string pr-state))))))
  (if pr-hit pr-hit '("NO")))
