"""Upgrade only the R19A model reader and profile builder before ABI branding."""
from build import ROOT, replace_one


def wire_profile_fix(text):
    text = replace_one(text, "C3D_CI22_TRACK_11 C3D_CI22_BUILDER_11)",
                       "C3D_CI22_TRACK_11 C3D_CI22_BUILDER_11 C3D_CI22_PREFLIGHT_11)")
    # The R14-18 selectors retain the exact three-entity rule. Profile scenes
    # append reference identities so undo and publication re-check the same set.
    text = replace_one(text, "(defun c3d-rts-fixture (rts-doc /",
                       """(defun c3d-rts-fixture (rts-doc)
  (if (c3d-profilep-command-p) (c3d-profilep-fixture rts-doc)
    (c3d-rts-strict-fixture rts-doc)))

(defun c3d-rts-strict-fixture (rts-doc /""")
    text = replace_one(text, "(= 0 (c3d-get 'REFERENCE-COUNT rts-scan))",
                       "(= (length (caddr rts-fixture)) (c3d-get 'REFERENCE-COUNT rts-scan))")
    text = replace_one(text, "(list rts-items rts-rows rts-scan rts-profile)))",
                       """(append (list rts-items rts-rows rts-scan rts-profile) (cddr rts-fixture))))""")
    # Reuse the original parameter prompts; the preflight runs before the first
    # prompt. The assembly checks the context once more in its write transaction.
    start = text.index("(defun c3d-profilep-build (/ pc-kind")
    questions = text[text.index("\n", start)+1:text.index("  (setq pc-answer (C3D_CI22_BUILDER_11 ", start)]
    end = text.index('(setq *c3d-jb-loaded-product* "1.86.2-COLLISION-R19")', start)
    patch = (ROOT / "samples" / "C3D_ProfileFix_L27.lsp").read_text(encoding="utf-8-sig")
    patch = replace_one(patch, "  ;; @R19_PROFILE_PROMPTS@\n", questions)
    return text[:start] + patch.rstrip() + "\n\n" + text[end:]
