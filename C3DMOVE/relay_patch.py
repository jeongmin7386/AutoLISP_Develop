"""Route serial inclined transfers through the established atomic preview and commit code."""
from build import ROOT, replace_one


def wire_relay(text):
    text = replace_one(text, "*r10-wedge* *r10-verified*",
                        "*r10-wedge* *r10-verified* *r11-relay* *r11-verified*")
    text = replace_one(text, "  (c3d-r10-start)\n", "  (c3d-r11-start)\n")
    text = replace_one(text, "pv-packet (c3d-r10-preview ", "pv-packet (c3d-r11-preview ")
    text = replace_one(text, "평행 슬라이더 2~16개 또는 서로 다른 축의 경사면 슬라이더 2개를 지원합니다.",
                       "독립 WORLD 슬라이더 2~16개에서 평행축 밀기와 서로 다른 축의 경사면 연쇄 밀기를 지원합니다.")
    # Qualify every exception against a particular pair, phase and margin.
    text = replace_one(text, "(c3d-r10-verify-pair ci-a ci-b ci-margin ci-phase)",
                        """(c3d-r10-verify-pair ci-a ci-b ci-margin ci-phase)
                            (c3d-r11-verify-pair ci-a ci-b ci-margin ci-phase)""")
    for source in ("*c3d-pv-last*", "ci-source"):
        text = replace_one(text, f"(c3d-r10-check (c3d-get 'POSES {source})",
                           f"(c3d-r11-check (c3d-get 'POSES {source})")
    # Reuse R9 statistics only after the presenter receives a complete receipt.
    begin = text.index("(defun c3d-r9-idle-step ")
    end = text.index("(defun c3d-r9-preview ", begin)
    group = text[begin:end].replace("(and (boundp '*r9-chain*) *r9-chain*)", "(c3d-r11-group)")
    group = group.replace("(car *r9-chain*)", "(car (c3d-r11-group))")
    text = text[:begin] + group + text[end:]
    files = ("src/relay_geometry.lsp", "src/relay.lsp", "src/relay_demo.lsp",
             "samples/C3D_RelayPrep_L27.lsp")
    code = "\n\n".join((ROOT / f).read_text(encoding="utf-8-sig").rstrip() for f in files)
    marker = '(setq *c3d-jb-loaded-product* "1.86.2-COLLISION-R11")'
    return replace_one(text, marker, code + "\n\n" + marker)
