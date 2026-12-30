"""Apply the R2 preview cancellation fix to the assembled LF-only L27 source."""
from build import replace_one


def patch_recovery(text: str) -> str:
    # A displayed preview increments the frame count without publishing a STEP.
    # Do not retry evidence of a changed binding, pose, ledger or mate constraint.
    text = replace_one(text,
        "      (not *sm-g6-written*) (= *sm-frames* 0) (not *sm-g6-blocked*)",
        """      (not *sm-g6-written*) (not *sm-g6-blocked*)
      (not (c3d-jm-pending-p)) (not (and (boundp '*c3d-jm-token*) *c3d-jm-token*))
      (or (= *sm-frames* 0)
        (and (> *sm-frames* 0) (boundp '*c3d-pv-active*) *c3d-pv-active*
          (not (and (boundp '*c3d-pv-confirmed*) *c3d-pv-confirmed*))
          (null (c3d-get 'FRAME *c3d-g6b-context*))
          (equal gz-last (c3d-get 'START *sm-g6-state*))
          (equal gz-last (c3d-get 'START *c3d-g6b-context*))
          (equal gz-last (c3d-get 'LAST *c3d-g6b-context*))
          (or (equal (c3d-get 'KIND gz-first-note) "EXCEPTION")
            (and (equal (c3d-get 'KIND gz-first-note) "BACKEND_FAILURE")
              (member (strcase (cdr gz-first))
                '("BLOCK_TYPES_READ_FAILED" "FUNCTION CANCELLED" "FUNCTION CANCELED"
                  "USER_CANCELLED" "CONSOLE BREAK" "QUIT / EXIT ABORT" "기능을 취소함"))))))""")
    # Keep the original reason and status. Report the independent recovery
    # result now, before a subsequent CMOVE can replace the diagnostic record.
    line = r'''      (princ (strcat "\n[" ik-command "] " (c3d-get 'STATUS ik-result) " / " (c3d-get 'REASON ik-result)))'''
    return replace_one(text, line + "))", line + r'''
      (if (equal (c3d-get 'STATUS ik-result) "RECOVERY_BLOCKED")
        (princ (strcat "\n복구 상태를 C3DRESULT에서 확인하세요. GEOMETRY-RECOVERY="
          (substr (vl-princ-to-string (c3d-get 'GEOMETRY-RECOVERY ik-result)) 1 192)
          " / INPUT-CLEANUP=" (vl-princ-to-string (c3d-get 'INPUT-CLEANUP ik-result))
          " / UNDOCTL=" (itoa (getvar "UNDOCTL")))))))''')
