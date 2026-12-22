"""Wire R17 rolling/flat cam profiles into the shared PIN and SLIDER transaction."""
import re

from build import ROOT, replace_one


def _shared_pair(text):
    # Keep exactly one parser for joint frames, q coordinates, binding identity
    # and unregistered wall membership. Only the geometric signature changes.
    text = replace_one(text, "(defun c3d-r14-config (rv-state rv-picked /",
        """(defun c3d-r14-config (rv-state rv-picked)
  (c3d-pin-slide-config rv-state rv-picked 'c3d-r14-dimensions))

(defun c3d-pin-slide-config (rv-state rv-picked rv-shape /""")
    text = replace_one(text,
        """(setq rv-dims (c3d-r14-dimensions rv-l rv-s rv-w *ci-source*
                         (c3d-get 'PIVOT rv-pair) (c3d-get 'BASE rv-pair) (car rv-v) (cadr rv-v))))""",
        """(setq rv-dims (apply rv-shape (list rv-l rv-s rv-w *ci-source*
                         (c3d-get 'PIVOT rv-pair) (c3d-get 'BASE rv-pair) (car rv-v) (cadr rv-v)))))""")
    for name, args in (("state", "rv-state rv-a rv-y"), ("wall", "rv-step")):
        start = text.index(f"(defun c3d-r14-{name} ")
        end = text.index("\n\n", start)
        body = text[start:end]
        common = body.replace(f"c3d-r14-{name} (", f"c3d-pin-slide-{name} (rv-pair ").replace(
            "*r14-pair*", "rv-pair")
        text = replace_one(text, body, common + f"\n\n(defun c3d-r14-{name} ({args})\n"
                          f"  (c3d-pin-slide-{name} *r14-pair* {args}))")
    return text


def _shared_prep(text):
    # The R14 staging/publish/Undo/install machinery handles both PIN-SLIDER
    # assemblies. Scope this switch to each command; never persist a scene ID.
    start = text.index("(defun c3d-rts-select ")
    end = text.index("(defun c:C3DROTARYPREP ", start)
    source = text[start:end]
    p = replace_one(source, "*c3d-rtp-settings* rtp-result rtp-custom)",
                    "*c3d-rtp-settings* rtp-result rtp-custom *rtp-cam* *rtp-command*)")
    p = replace_one(p, '(setq rtp-custom (equal rtp-command "C3DROTARYSET")',
        """(setq *rtp-command* rtp-command *rtp-cam* (member rtp-command '("C3DCAMSET" "C3DCAMPREP"))
        rtp-custom (member rtp-command '("C3DROTARYSET" "C3DCAMSET"))""")
    p = replace_one(p, '(if *c3d-rtp-picks* "C3DROTARYSET" "C3DROTARYPREP")', '*rtp-command*')
    p = replace_one(p, "(c3d-rtp-scene rtp-doc)))",
                    "(if *rtp-cam* (c3d-camp-scene rtp-doc) (c3d-rtp-scene rtp-doc))))")
    p = replace_one(p, "(c3d-r14-layout (car rts-rows) (cadr rts-rows) (caddr rts-rows) rts-scan)",
        """(if *rtp-cam* (c3d-r17-layout rts-rows rts-scan)
                 (c3d-r14-layout (car rts-rows) (cadr rts-rows) (caddr rts-rows) rts-scan))""")
    terms = (
        ("회전축에 삽입점이 있는 레버 블록", "회전축에 삽입점이 있는 편심 캠 블록"),
        ("밑면의 왼쪽 아래 꼭짓점에 삽입점이 있는 슬라이더 블록", "평면형 또는 롤러형 팔로워 블록"),
        ("원본 C3DEX13_ROTARY.dxf를 직접 여세요.", "원본 C3DEX16_CAM.dxf 또는 C3DEX16B_ROLLER.dxf를 직접 여세요. 원통 형상과 Collision 9 로드 상태를 확인하세요."),
        ("직육면체 형상과 고정 스토퍼 위치", "편심 원통 형상과 고정 스토퍼 위치"),
        ("레버와", "캠과"), ("레버를", "캠을"), ("레버", "캠"), ("슬라이더", "팔로워"),
        ("예제 13을", "캠 예제를"), ("예제 13", "예제 16 또는 16B"),
    )

    def change(match):
        message = updated = match.group()
        for old, new in terms:
            updated = updated.replace(old, new)
        return f"(if *rtp-cam* {updated} {message})" if message != updated else message

    # Translate UI only, preserving the original prompts for lever assemblies.
    p = re.sub(r'"[^"\n]*"', change, p)
    # Legacy tools can also call the shape reader outside an active command.
    p = p.replace("(if *rtp-cam* ", "(if (and (boundp '*rtp-cam*) *rtp-cam*) ")
    return replace_one(text, source, p)


def wire_cam(text):
    text = _shared_prep(_shared_pair(text))
    previous = "*r16-group* *r16-guard*"
    text = replace_one(text, previous, previous + " *r17-pair* *r17-guard* *r17-profile*")
    for call in ("  (c3d-r16-start)\n", "pv-packet (c3d-r16-preview ",
                 "(c3d-r16-check (c3d-get 'POSES *c3d-pv-last*)",
                 "(c3d-r16-check (c3d-get 'POSES ci-source)",
                 "(c3d-r16-result pp-a pp-b *c3d-pv-last*",
                 "(c3d-r16-result pp-a pp-b pp-next"):
        text = replace_one(text, call, call.replace("r16-", "r17-"))
    proof = "(c3d-r16-verify-pair ci-a ci-b ci-margin ci-phase)"
    text = replace_one(text, proof, proof + "\n                            " + proof.replace("r16-", "r17-"))
    guard = "  (c3d-r16-commit-guard ci-source ci-next)"
    text = replace_one(text, guard, "  (c3d-r17-commit-guard ci-source ci-next)\n" + guard)
    end = "      (c3d-r15-guard)\n      (c3d-r16-guard)"
    text = replace_one(text, end, end + "\n      (c3d-r17-guard)")
    hint = "15는 레버 3개의 직접 접촉을 지원합니다."
    text = replace_one(text, hint, "15는 레버 3개, 16·16B는 편심 캠과 팔로워 접촉을 지원합니다.")
    files = ("src/cam_geometry.lsp", "src/cam_layout.lsp", "src/cam.lsp",
             "src/cam_demo.lsp", "samples/C3D_CamPrep_L27.lsp")
    code = "\n\n".join((ROOT / f).read_text(encoding="utf-8-sig").rstrip() for f in files)
    marker = '(setq *c3d-jb-loaded-product* "1.86.2-COLLISION-R17")'
    return replace_one(text, marker, code + "\n\n" + marker)
