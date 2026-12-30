"""Route the R19 polygon profile through the checked PIN/SLIDER path."""
from build import ROOT, replace_one


def _prep(text):
    text = replace_one(text, '"C3DSPRINGSET" "C3DSPRINGPREP"))\n        rtp-custom',
                       '"C3DSPRINGSET" "C3DSPRINGPREP" "C3DPROFILESET" "C3DPROFILEPREP"))\n        rtp-custom')
    text = replace_one(text, '"C3DROTARYSET" "C3DCAMSET" "C3DSPRINGSET"',
                       '"C3DROTARYSET" "C3DCAMSET" "C3DSPRINGSET" "C3DPROFILESET"')
    text = replace_one(text, '(c3d-springp-layout rts-rows rts-scan)',
                       '(c3d-profilep-layout rts-rows rts-scan)')
    for old, new in (
        ('(c3d-camp-scene rtp-doc)', '(c3d-profilep-scene rtp-doc)'),
        ('"빈 세션의 원본 예제 16 또는 16B에서만 실행할 수 있습니다."',
         '"준비 전인 예제 18, 18B, 18C 또는 새로 생성한 캠 도면을 사용하세요."'),
        ('"예제 16 또는 16B 구동 등록"', '"비원형 캠 구동 등록"'),
        ('"캠과 팔로워의 선택 순서, 삽입점 높이, 편심 원통 형상과 고정 스토퍼 위치를 확인하세요."',
         '"볼록 다각형 캠의 회전축, 팔로워 접촉, 평판 폭과 지지판 높이를 확인하세요."'),
        ('"OPEN으로 원본 C3DEX16_CAM.dxf 또는 C3DEX16B_ROLLER.dxf를 직접 여세요. 원통 형상과 Collision 11 로드 상태를 확인하세요."',
         '"예제 18·18B·18C를 직접 열거나 빈 mm 도면에서 C3DPROFILEBUILD를 실행하세요."'),
        ('"\\n회전축에 삽입점이 있는 편심 캠 블록을 선택하세요. "',
         '"\\n회전축에 삽입점이 있는 볼록 다각형 캠 블록을 선택하세요. "'),
    ):
        text = replace_one(text, old, f'(if (c3d-profilep-command-p) {new} {old})')
    return text


def wire_profile(text):
    text = _prep(text)
    args = 'cl-a cl-b cl-w cl-scan cl-pivot cl-base cl-angle cl-y'
    decl = f'(defun c3d-r17-dimensions ({args} /'
    text = replace_one(text, decl, f"""(defun c3d-r17-dimensions ({args} / cl-layout)
  (if (setq cl-layout (c3d-round-dimensions {args})) cl-layout
    (c3d-r19-dimensions {args})))

(defun c3d-round-dimensions ({args} /""")
    # Fall through to the R18/R17 routes for both types of circular drum.
    for old, new in (
        ('(c3d-r18-start)', '(c3d-r19-start)'),
        ('(c3d-r18-receipt cm-pose)', '(c3d-r19-receipt cm-pose)'),
        ('(c3d-r18-run cm-next cm-part)', '(c3d-r19-run cm-next cm-part)'),
        ('(c3d-r18-check cm-from cm-to cm-phase)', '(c3d-r19-check cm-from cm-to cm-phase)'),
        ('(c3d-r18-result cm-d cm-f cm-state cm-step)', '(c3d-r19-result cm-d cm-f cm-state cm-step)'),
        ('sp-s (c3d-r18-spin (car sp-v))',
         'sp-s (c3d-r19-spin (car sp-v))'),
    ):
        prefix = 'sp-s ' if old.startswith('sp-s ') else ''
        text = replace_one(text, old, prefix + '(if (c3d-r19-active) ' +
                           new[len(prefix):] + ' ' + old[len(prefix):] + ')')
    text = replace_one(text, '17·17B는 캠 연속 회전과 스프링 복귀를 지원합니다.',
                       '17·17B는 캠 연속 회전, 18·18B·18C는 비원형 캠과 스프링 복귀를 지원합니다.')
    marker = '(setq *c3d-jb-loaded-product* "1.86.2-COLLISION-R19")'
    files = ('src/profile_layout.lsp', 'src/profile.lsp', 'src/profile_demo.lsp',
             'samples/C3D_ProfilePrep_L27.lsp')
    code = '\n\n'.join((ROOT / path).read_text(encoding='utf-8-sig').rstrip() for path in files)
    return replace_one(text, marker, code + '\n\n' + marker)
