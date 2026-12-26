"""R18 extends the R17 pin/slide transaction, keeping its native cylinder proof."""
from build import ROOT, replace_one


def _prep(text):
    text = replace_one(text, '("C3DCAMSET" "C3DCAMPREP")',
                       '("C3DCAMSET" "C3DCAMPREP" "C3DSPRINGSET" "C3DSPRINGPREP")')
    text = replace_one(text, '("C3DROTARYSET" "C3DCAMSET")',
                       '("C3DROTARYSET" "C3DCAMSET" "C3DSPRINGSET")')
    text = replace_one(text, '(c3d-r17-layout rts-rows rts-scan)',
                       '(c3d-springp-layout rts-rows rts-scan)')
    text = replace_one(text, '(c3d-camp-scene rtp-doc)',
                       '(if (c3d-springp-command-p) (c3d-springp-scene rtp-doc) (c3d-camp-scene rtp-doc))')
    for line in ('빈 세션의 원본 예제 16 또는 16B에서만 실행할 수 있습니다.', '예제 16 또는 16B 구동 등록',
                 'OPEN으로 원본 C3DEX16_CAM.dxf 또는 C3DEX16B_ROLLER.dxf를 직접 여세요. 원통 형상과 Collision 10 로드 상태를 확인하세요.',
                 '캠과 팔로워의 선택 순서, 삽입점 높이, 편심 원통 형상과 고정 스토퍼 위치를 확인하세요.'):
        new = line.replace('16 또는 16B', '17 또는 17B').replace('16_CAM', '17_SPRING').replace(
            '16B_ROLLER', '17B_SPRING_ROLLER').replace('삽입점 높이, 편심 원통 형상과 고정 스토퍼 위치',
            '시작 자세의 접촉, 한 바퀴 전체의 받침 폭과 상단 여유')
        text = replace_one(text, f'"{line}"', f'(if (c3d-springp-command-p) "{new}" "{line}")')
    return text


def _route(text, name, args, expression):
    """Wrap a legacy entry point rather than changing its R17 logic."""
    marker = f'(defun c3d-r17-{name} ('
    wrapper = f"""(defun c3d-r17-{name} ({args})
  (if (c3d-r18-active) {expression}
    (c3d-r17-open-{name} {args})))

(defun c3d-r17-open-{name} ("""
    return replace_one(text, marker, wrapper)


def wire_spring(text):
    text = _prep(text)
    text = replace_one(text, '*r16-guard* *r17-pair* *r17-guard* *r17-profile*',
                       '*r16-guard* *r17-pair* *r17-guard* *r17-profile* *r18-ack*')
    # Parse each WCS solid once. Open-contact and spring layouts are disjoint.
    text = replace_one(text, 'cl-cyl cl-e cl-part cl-top cl-lift)', 'cl-cyl cl-e cl-part cl-top cl-lift cl-spring)')
    text = replace_one(text, '(c3d-d6-number-p cl-angle) (<= 0.0 cl-angle (/ pi 2.0))',
                       '(c3d-r18g-angle-p cl-angle)')
    text = replace_one(text, '(c3d-r17g-profile) (c3d-r17-safe cl-angle cl-y)',
        """(or (and (c3d-r17g-profile) (c3d-r17-safe cl-angle cl-y))
               (setq cl-spring (c3d-r18-dimensions cl-pivot cl-base cl-angle cl-y cl-box-b cl-box-w)))""")
    text = replace_one(text, "(list (cons 'PROFILE *r17-profile*) (cons 'CAM cl-cyl)",
                       "(list (cons 'SPRING cl-spring) (cons 'PROFILE *r17-profile*) (cons 'CAM cl-cyl)")
    first = text.index('      (princ (strcat "\\n[C3DPUSH] CAM READY')
    last = text.index('\n      *r17-pair*)', first)
    text = text[:first] + '      (if (c3d-r18-active) (c3d-r18-start)\n  ' + text[first:last] + ')' + text[last:]
    text = replace_one(text, '(c3d-r17-safe (car cm-pose) (cadr cm-pose))',
                       '(if (c3d-r18-active) (c3d-r18-receipt cm-pose) (c3d-r17-safe (car cm-pose) (cadr cm-pose)))')
    text = _route(text, "run", "cm-next cm-part", "(c3d-r18-run cm-next cm-part)")
    text = _route(text, "result", "cm-d cm-f cm-state cm-step", "(c3d-r18-result cm-d cm-f cm-state cm-step)")
    text = _route(text, "check", "cm-from cm-to cm-phase", "(c3d-r18-check cm-from cm-to cm-phase)")
    packet = '(list *c3d-jm-token* rp-seq *c3d-jm-mask* (c3d-pv-rows rp-poses))'
    text = replace_one(text, packet, f'(c3d-r18-show-args {packet})')
    show = "((and (eq jb-name 'C3D_PV_SHOW_24) (= (length jb-args) 4))"
    text = replace_one(text, show,
        """((and (eq jb-name 'C3D_PV_SHOW_24) (= (length jb-args) 5))
      (C3D_PV_SHOW_24 (nth 0 jb-args) (nth 1 jb-args) (nth 2 jb-args) (nth 3 jb-args) (nth 4 jb-args)))
    """ + show)
    hint = '16·16B는 편심 캠과 팔로워 접촉을 지원합니다.'
    text = replace_one(text, hint, '16·16B는 캠 접촉, 17·17B는 캠 연속 회전과 스프링 복귀를 지원합니다.')
    files = ('src/spring_geometry.lsp', 'src/spring.lsp', 'src/spring_demo.lsp', 'samples/C3D_SpringPrep_L27.lsp')
    code = '\n\n'.join((ROOT / f).read_text(encoding='utf-8-sig').rstrip() for f in files)
    marker = '(setq *c3d-jb-loaded-product* "1.86.2-COLLISION-R18")'
    return replace_one(text, marker, code + '\n\n' + marker)
