"""Integrate the R7 solver with the immutable L27 preview and event loop."""
from build import ROOT, replace_one


def wire_boundary(text):
    code = "\n".join((ROOT / "src" / name).read_text(encoding="utf-8")
                     for name in ("bisect.lsp", "boundary.lsp", "bisect_demo.lsp"))
    # Only R7 replaces the combined evaluator/presenter. The static and commit
    # paths always retain the original full-scene gates.
    start = text.index("(defun c3d-ci-show ")
    stop = text.index("(defun c3d-ci-recheck ", start)
    text = replace_one(text, text[start:stop], code + "\n")
    text = replace_one(text, "pv-show pv-next pv-reason", "pv-show pv-next pv-reason pv-packet")
    text = replace_one(text, "pv-show (c3d-ci-show pv-next)",
        """pv-packet (c3d-r7-preview pv-next pv-part pv-local pv-request pv-plan)
            pv-next (car pv-packet) pv-show (cadr pv-packet)""")
    # A clipped preview gets exactly one normal present receipt. Return the
    # same snapshot to the caller, including signed joint coordinates.
    mark = "  (setq *c3d-if-profile* (append *c3d-if-profile* (list\n    '(FRAME-PATH"
    text = replace_one(text, mark,
        """  (if (and (caddr pv-packet) (not (equal (car pv-show) "STOP")))
    (progn
      (setq pv-r (c3d-put 'BOUNDARY-DIRECTION (caddr pv-packet) pv-r))
      (if (equal (car pv-show) "PREVIEW_SHOWN")
        (setq pv-plan (c3d-put 'POSES (c3d-get 'POSES pv-next)
          (c3d-put 'COORDINATES (c3d-get 'COORDINATES pv-next) pv-plan))))))
""" + mark)

    # A repeated jog at a boundary must neither creep nor redraw. Consume
    # same-direction mouse overtravel so reversing the cursor works at once.
    text = replace_one(text, "jm-event jm-orbit jm-kind", "jm-event jm-orbit jm-wall jm-delta jm-kind")
    text = replace_one(text, "jm-paused nil jm-block-mask nil jm-target",
                              "jm-paused nil jm-block-mask nil jm-wall nil jm-target")
    text = replace_one(text, "(setq jm-pointer jm-point jm-origin (c3d-jm-selected-point",
                              "(setq jm-wall nil jm-pointer jm-point jm-origin (c3d-jm-selected-point")
    mark = "        (c3d-jm-diag-policy jm-event jm-previous jm-policy jm-attempt)"
    text = replace_one(text, mark,
        """        (if (and jm-wall jm-attempt (equal (c3d-get 'MODE jm-policy) "MOUSE"))
          (progn
            (setq jm-delta (c3d-v- jm-point jm-pointer)
              jm-delta (c3d-v- jm-delta (c3d-vscale (c3d-get 'VIEW-NORMAL *c3d-m6c-start-state*)
                (c3d-vdot jm-delta (c3d-get 'VIEW-NORMAL *c3d-m6c-start-state*)))))
            (if (>= (c3d-vdot jm-delta jm-wall) 0.0)
              (setq jm-attempt nil jm-pointer jm-point))))
""" + mark)
    mark = '                (cond ((equal jm-status "PREVIEW_SHOWN")'
    text = replace_one(text, mark,
        """                (if (and (c3d-get 'BOUNDARY-DIRECTION jm-r)
                         (equal (c3d-get 'MODE jm-policy) "MOUSE"))
                  (setq jm-wall (c3d-get 'BOUNDARY-DIRECTION jm-r)
                        jm-pointer jm-point jm-origin (c3d-jm-selected-point jm-part jm-local)))
""" + mark)
    return replace_one(text, "(if jm-intent (setq jm-seed (c3d-get 'SEED jm-intent))))",
        """(if (c3d-get 'BOUNDARY-DIRECTION jm-r)
                      (progn
                        (setq jm-seed nil *sm-holds* (1+ *sm-holds*))
                        (if jm-intent (setq jm-block-mask jm-mask)))
                      (progn
                        (setq jm-wall nil)
                        (if jm-intent (setq jm-seed (c3d-get 'SEED jm-intent))))))""")
