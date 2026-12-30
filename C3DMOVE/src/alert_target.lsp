;;; A preview step is speed-limited. When it stops at contact it may never
;;; reach a deeper mouse request. For a single WORLD slider only, project
;;; the picked point onto the same axis as the solver, without modifying
;;; its limit, cached checks, coordinates or last presented snapshot.
(defun c3d-alert-projection (at-next at-part at-local at-target /
    at-model at-poses at-j at-a at-b at-axis at-from at-to at-step at-distance
    at-pose at-placed at-q at-ref *c3d-if-check-active* *c3d-if-check-cache*
    *c3d-if-check-runs* *c3d-if-check-hits*)
  (setq at-model (c3d-get 'MODEL *c3d-pv-last*)
        at-poses (c3d-get 'POSES *c3d-pv-last*))
  (if (and at-model (c3d-d6-vector-p at-local) (c3d-d6-vector-p at-target)
           (= (length (c3d-get 'PARTS at-model)) 1) (assoc at-part (c3d-get 'PARTS at-model))
           (not (c3d-get 'RELATIONS at-model)) (not (c3d-get 'FIXED at-model))
           (= (length (c3d-get 'JOINTS at-model)) 1)
           (setq at-j (car (c3d-get 'JOINTS at-model)))
           (equal (c3d-get 'TYPE at-j) "SLIDER")
           (setq at-a (c3d-get 'A at-j) at-b (c3d-get 'B at-j))
           (or (and (equal at-a "WORLD") (equal at-b at-part))
               (and (equal at-b "WORLD") (equal at-a at-part)))
           (setq at-axis (c3d-if-axis at-j at-poses))
           (equal (c3d-vdot at-axis at-axis) 1.0 1.0e-8)
           (setq at-from (c3d-g6-data-pose at-part at-poses)
                 at-to (c3d-g6-data-pose at-part (c3d-get 'POSES at-next)))
           (equal (c3d-get 'ROTATION at-from) (c3d-get 'ROTATION at-to) 1.0e-8))
    (progn
      (setq at-step (c3d-vdot at-axis
              (c3d-v- (c3d-get 'POSITION at-to) (c3d-get 'POSITION at-from)))
            at-distance (c3d-vdot at-axis
              (c3d-v- at-target (c3d-g6-pose-to-world at-from at-local))))
      ;; Do not extrapolate a requested point at contact or during retreat.
      (if (and (c3d-d6-number-p at-distance) (> (* at-distance at-step) 0.0)
               (> (abs at-distance) (+ (abs at-step) 1.0e-8)))
        (progn
          (setq at-pose (c3d-g6-pose
                  (c3d-v+ (c3d-get 'POSITION at-from) (c3d-vscale at-axis at-distance))
                  (c3d-get 'ROTATION at-from))
                at-placed (list (cons at-part at-pose))
                at-q (c3d-get 'COORDINATES *c3d-pv-last*)
                at-ref (c3d-g6-coordinate-ref at-j "LINEAR")
                at-q (c3d-g6-coordinate-write at-ref
                  (+ (c3d-g6-coordinate-value at-ref at-q)
                    (if (equal at-a "WORLD") at-distance (- at-distance))) at-q))
          (if (equal "VALID" (c3d-get 'STATUS (c3d-g6-assembly-check
                at-model (c3d-get 'REV at-model) at-placed at-q)))
            at-placed))))))

;;; Return display data only for the same instance pair. An AABB overlap
;;; filters candidates but is never sufficient evidence for a yellow marker.
(defun c3d-alert-target (at-report at-next at-part at-local at-request /
    at-placed at-rows at-match at-one at-two at-view at-region *dc-error* *g6n-error*)
  (if (and (equal (c3d-get 'PHASE at-report) "PREVIEW")
           (equal (c3d-get 'MODE at-report) "Frame")
           (equal (c3d-get 'STATUS at-report) "BOUND_HOLD")
           (member (c3d-get 'BOUND-SOURCE at-report) '("BOUND_TOUCH" "BOUND_MODEL"))
           (equal (c3d-get 'KIND at-request) "MOUSE")
           (setq at-placed (c3d-alert-projection at-next at-part at-local
                             (c3d-get 'TARGET at-request)))
           (setq at-rows (c3d-ci-rows *ci-bodies* (c3d-get 'POSES *c3d-pv-last*) at-placed nil)
                 at-match (c3d-alert-match (c3d-get 'PAIR at-report) at-rows))
           (setq at-one (caar at-match) at-two (caadr at-match))
           (equal at-part (c3d-get 'PART at-one)) (not (c3d-get 'PART at-two))
           (setq at-view (c3d-put 'STATUS "INTERFERENCE" at-report)
                 at-region (c3d-alert-region at-view at-match))
           (equal "YES_VOLUME" (C3D_CI22_PROOF_5
             (c3d-get 'ID at-one) (c3d-ci22-delta at-one)
             (c3d-get 'ID at-two) (c3d-ci22-delta at-two))))
    (c3d-put 'REGION at-region at-view)))
