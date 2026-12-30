"""Build an isolated R7 loader and core, keeping L27's original deployment intact."""
import re

import build
from build import ROOT, replace_one
from recovery_patch import patch_recovery
from boundary_patch import wire_boundary
from loader_location import adjacent_loader

STEM = build.STEM + "_R7"
CORE = f"C3D_Core_{STEM}.lsp"
LOADER = f"C3D_Load_{STEM}.lsp"
PRODUCT = build.PRODUCT + "-R7"
COLLISION_DLL = "C3D_Collision_5.dll"
COLLISION_FUNCTIONS = {f"C3D_CI22_{op}_5" for op in ("SCAN", "SELECTED", "PAIR", "TEST", "PREVIEW", "PROOF")}
JOG_DLL = "C3D_JogInput_17.dll"
JOG_FUNCTIONS = {f"C3D_JOG_{op}_17" for op in
                 ("INFO", "START", "POLL", "CHECK", "PRESENT", "BLOCKTYPES", "END", "ORBIT")}
JOG_FUNCTIONS.update(f"C3D_PV_{op}_17" for op in ("BEGIN", "SHOW", "CONFIRM", "ALERT", "INSPECT", "BOUNDARY"))
MOVE_KEYS = "좌클릭/Enter 확정 · Esc 원복"
HOLD_HINT = "주황 십자 표시로 이동이 멈춰도 좌클릭이나 Enter로 마지막 허용 위치를 확정할 수 있습니다."


def brand(text):
    return (text.replace(build.STEM, STEM).replace(build.PRODUCT, PRODUCT)
            .replace("*c3d-l27-file*", "*c3d-l27-r7-file*")
            .replace("로더 27", "로더 27 R7").replace("INPUT-ABI=9", "INPUT-ABI=17"))


def example_commands():
    original = (ROOT / "samples/C3D_ExampleMate.lsp").read_text(encoding="utf-8-sig")
    helper = (ROOT / "samples/C3D_MovePrep_L27.lsp").read_text(encoding="utf-8-sig")
    base, split, _ = original.partition('\n(princ "\\n예제 01')
    if not split or "(defun c:C3DEXAMPLE " not in base or "(defun c:C3DMOVEPREP " not in helper:
        raise ValueError("Check the example helper boundary")
    # Register commands before the final marker. Do not issue any mate or UNDO
    # command on APPLOAD; the user runs C3DMOVEPREP from the command line.
    return base + "\n" + helper.split('\n(princ "\\n새로 연 예제', 1)[0].rstrip() + "\n"


def wire_orbit(text):
    # A PAUSE/REBASE for leaving the canvas does not authorize a changed view.
    code = (ROOT / "src/orbit.lsp").read_text(encoding="utf-8")
    insert = "(defun c3d-jm-events-run (jm-start / jm-event"
    text = replace_one(text, insert, code + "\n" + insert + " jm-orbit")
    text = replace_one(text, "C3D_PV_SHOW_9 C3D_PV_CONFIRM_9)",
                       "C3D_PV_SHOW_9 C3D_PV_CONFIRM_9 C3D_JOG_ORBIT_17)")
    branch = "    ((and (eq jb-name 'C3D_PV_CONFIRM_9)"
    text = replace_one(text, branch,
        "    ((and (eq jb-name 'C3D_JOG_ORBIT_17) (= (length jb-args) 2)) "
        "(C3D_JOG_ORBIT_17 (car jb-args) (cadr jb-args)))\n" + branch)
    text = replace_one(text,
        '        ;; No geometry, solver, or command-line output while outside the view.',
        '''        (if (equal (nth 3 jm-event) "ORBIT") (setq jm-orbit T))''')
    # Keep the original cause when RELEASE_INPUT or a later mouse tick
    # overwrites LAST-PAUSE / LAST-MASK. Retain no complete input history.
    text = replace_one(text, "'(COUNTS) '(LAST-EVENT) '(LAST-PAUSE)",
                       "'(COUNTS) '(PAUSE-COUNTS) '(LAST-EVENT) '(LAST-PAUSE)")
    branch = "  (cond ((equal jd-kind \"PAUSE\")"
    text = replace_one(text, branch,
        '''  (if (and (equal jd-kind "PAUSE") (= (length jd-event) 4)
           (member (nth 3 jd-event) '("KEY_PAUSE" "DRAWING_FOCUS_CHANGED" "DRAWING_REFOCUS" "FOCUS_WAIT"
             "ORBIT" "NAVIGATION" "OUTSIDE_OR_BUSY" "RELEASE_INPUT" "RELEASE_MOUSE")))
    (progn
      (c3d-jm-diag-count 'PAUSE-COUNTS (nth 3 jd-event))
      (if (member (nth 3 jd-event) '("KEY_PAUSE" "DRAWING_FOCUS_CHANGED" "DRAWING_REFOCUS" "FOCUS_WAIT"))
        (setq *c3d-jm-diagnostic* (c3d-put 'LAST-INPUT-PAUSE (nth 3 jd-event) *c3d-jm-diagnostic*)))))
  (if (and (equal jd-kind "TICK") (= (length jd-event) 5)
           (member (nth 4 jd-event) '(1 2 5 6 9 10 13 14)))
    (setq *c3d-jm-diagnostic* (c3d-put 'LAST-ARROW-MASK (nth 4 jd-event) *c3d-jm-diagnostic*)))
''' + branch)
    text = replace_one(text, '        ;; Native input proves key/button release and an empty input queue.',
        '''        (if jm-orbit (progn (c3d-orbit-resume) (setq jm-orbit nil jm-seed nil)))''')
    text = replace_one(text, '        ;; A malformed successful reply is never consent to commit the pose.',
        '''        (if (or jm-orbit jm-paused) (c3d-d6c-fail "JOG_REBASE_REQUIRED"))''')
    # Enter during part selection still cancels. Only the live input loop
    # waits for a key release and the native bridge's usual CLICK receipt.
    branch = '      ((equal jm-kind "CLICK")'
    text = replace_one(text, branch,
        '''      ((equal jm-kind "CONFIRM_WAIT")
        (if (or jm-orbit jm-paused) (c3d-d6c-fail "JOG_REBASE_REQUIRED"))
        (if (or (not (c3d-d6-list-p jm-event)) (/= (length jm-event) 3)
                (not (equal (cadr jm-event) *c3d-jm-token*))
                (not (c3d-m6f2-finite-number-p (nth 2 jm-event))) (< (nth 2 jm-event) 0.0))
          (c3d-d6c-fail "JOG_CONFIRM_WAIT_INVALID")))
''' + branch)
    text = replace_one(text, '클릭 확정 / Esc 전체 취소.', MOVE_KEYS + '.')
    text = replace_one(text, '클릭 확정 / Esc 원복.', MOVE_KEYS + '.')
    text = replace_one(text, '클릭은 표시 자세 확정, Esc는 시작 자세 복구입니다.', HOLD_HINT)
    return replace_one(text, 'Shift 저속 · Ctrl 미세 · 클릭 확정 · Esc/Enter/우클릭 원복.',
                       f'Shift+휠 버튼 드래그 시점 회전 · Shift 저속 · Ctrl 미세 · {MOVE_KEYS}.')


def wire_refocus(text):
    # Every PAUSE replaces the prior reason. Only a REBASE consumes it.
    # Native code verifies the held key. REBASE itself grants no travel.
    text = replace_one(text, "(setq jm-paused T jm-policy nil",
                       """(if (equal (nth 3 jm-event) "DRAWING_REFOCUS") (setq jm-seed nil))
        (setq jm-paused (nth 3 jm-event) jm-policy nil""")
    text = replace_one(text, "(not (equal (nth 4 jm-event) 0))",
                       """(not (eq (type (nth 4 jm-event)) 'INT))
            (not (or (= (nth 4 jm-event) 0)
              (and (equal jm-paused "DRAWING_REFOCUS") (not jm-orbit)
                   (member (nth 4 jm-event) '(1 2 5 6 9 10 13 14)))))""")
    text = replace_one(text, "(c3d-jm-policy nil (nth 2 jm-event) jm-point 0 nil)",
                       "(c3d-jm-policy nil (nth 2 jm-event) jm-point (nth 4 jm-event) nil)")
    code = (ROOT / "src/dynamic_input.lsp").read_text(encoding="utf-8")
    return replace_one(text, '(defun c:c3dmove () (c3d-ik-public "C3DMOVE"))',
                       code + "\n(defun c:c3dmove () (c3d-dyn-command))")


def wire_alerts(text):
    code = "\n".join((ROOT / "src" / name).read_text(encoding="utf-8")
                     for name in ("alert_geometry.lsp", "alert_target.lsp", "alert.lsp"))
    marker = "(defun c3d-ci-evaluate "
    text = replace_one(text, marker, code + "\n" + marker)
    text = replace_one(text, "(c3d-ci-assess ci-mode ci-margin\n    (c3d-ci-rows",
                       "(c3d-alert-assess ci-mode ci-margin\n    (c3d-ci-rows")
    text = replace_one(text, "C3D_PV_CONFIRM_9 C3D_JOG_ORBIT_17)",
                       "C3D_PV_CONFIRM_9 C3D_JOG_ORBIT_17 C3D_PV_ALERT_17 C3D_PV_INSPECT_17 C3D_PV_BOUNDARY_17)")
    branch = "    ((and (eq jb-name 'C3D_PV_CONFIRM_9)"
    for symbol, arity in (("C3D_PV_ALERT_17", 12), ("C3D_PV_BOUNDARY_17", 13)):
        args = " ".join(f"(nth {i} jb-args)" for i in range(arity))
        text = replace_one(text, branch,
            f"    ((and (eq jb-name '{symbol}) (= (length jb-args) {arity}))\n"
            f"      ({symbol} {args}))\n" + branch)
    return replace_one(text, "      (c3d-g6u-verify))))\n\n(defun c3d-ci-show",
        rf'''      (if (equal *ci-mode* "On")
        (princ "\n[R7] 단일 WORLD 슬라이더의 정지 경계를 이분법으로 탐색합니다. 허용 오차는 0.001 도면 단위입니다."))
      (princ "\n[R7] 빨강 = 차단된 두 솔리드 / 주황 십자 = 간격·경로·접촉 보류 / 노랑 마름모 = 간섭이 확인된 요청의 예상 위치")
      (princ "\n{HOLD_HINT}")
      (c3d-g6u-verify))))

(defun c3d-ci-show''')


def isolate_jog(text):
    # Includes END ownership and all deferred preview/collision dispatch sites.
    # Never bind a mixture of v9 callbacks from other NETLOADs and v17.
    text = re.sub(r"\b(C3D_(?:JOG|PV)_[A-Z]+)_9\b", r"\1_17", text)
    text = replace_one(text, '(list "C3D_JOG_9" jb-protocol)',
                       '(list "C3D_JOG_17" jb-protocol "L27-R7")')
    text = replace_one(text, '    ((equal (substr jb-host 1 3) "26.") "ACAD2027")\n', '')
    text = text.replace('지원 입력 DLL: AutoCAD 2022 또는 2027', 'R7 입력 DLL 지원 버전은 AutoCAD 2022입니다.')
    text = replace_one(text, '입력 DLL은 AutoCAD 2022/2027용으로 나뉘며 로더가 현재 버전에 맞게 선택합니다.',
                       'R7은 AutoCAD 2022용입니다.')
    text = replace_one(text, '입력 DLL은 AutoCAD 2022/2027에 맞춰 선택합니다.',
                       'R7 로더가 동봉된 입력 DLL을 선택합니다.')
    text = replace_one(text, 'AutoCAD 2022/2027용 입력 DLL v9가 필요합니다.',
                       'AutoCAD 2022용 입력 DLL v17이 필요합니다.')
    names = set(re.findall(r'\bC3D_(?:JOG|PV)_[A-Z]+_(?:R)?\d+\b', text))
    if names != JOG_FUNCTIONS:
        raise ValueError(f"Wrong R7 inputs: {names ^ JOG_FUNCTIONS}")
    return text


def wire_preview(text):
    # CI22 v5 is isolated from the installed static v3 reader. Keep preview
    # uncertainty separate from positive volume proof and commit evidence.
    text = text.replace("C3D_Collision_3.dll", COLLISION_DLL)
    text = re.sub(r"\b(C3D_CI22_[A-Z]+)_3\b", r"\1_5", text)
    text = replace_one(text, "C3D_CI22_PAIR_5 C3D_CI22_TEST_5)",
                       "C3D_CI22_PAIR_5 C3D_CI22_TEST_5 C3D_CI22_PREVIEW_5 C3D_CI22_PROOF_5)")
    text = replace_one(text, "(c3d-ci-probe (reverse ci-pairs))",
        '''(if (equal ci-phase "PREVIEW")
    (c3d-ci22-preview-probe (reverse ci-pairs))
    (c3d-ci-probe (reverse ci-pairs)))''')
    branch = '    ((not (equal ci-hit \'("NO")))'
    text = replace_one(text, branch, """    ((and (equal ci-phase "PREVIEW")
          (member (car ci-hit) '("BOUND_TOUCH" "BOUND_MODEL")))
      (setq ci-status "BOUND_HOLD" ci-pair (cdr ci-hit)))
""" + branch)
    text = replace_one(text, "        (cons 'VOLUME-BOUND ",
        """        (cons 'BOUND-SOURCE (if (member (car ci-hit) '("BOUND_TOUCH" "BOUND_MODEL")) (car ci-hit)))
        (cons 'VOLUME-BOUND """)
    branch = '          ((equal ci-status "BOUND_HOLD")'
    text = replace_one(text, branch,
        """          ((equal (c3d-get 'BOUND-SOURCE ci-report) "BOUND_TOUCH") "접촉 또는 얕은 겹침 / 체적 간섭 미확정")
          ((equal (c3d-get 'BOUND-SOURCE ci-report) "BOUND_MODEL") "솔리드 비교 실패 / 체적 간섭 미확정")
""" + branch)
    text = replace_one(text, "*ci-check* *ci-hold* *ci-accepted*",
                       "*ci-check* *ci-hold* *ci-accepted* *ci-model-pair*")
    intro = "(defun c3d-ci22-probe "
    code = (ROOT / "src/preview_probe.lsp").read_text(encoding="utf-8")
    text = replace_one(text, intro, code + "\n" + intro)
    names = set(re.findall(r"\bC3D_CI22_[A-Z]+_\d+\b", text))
    if names != COLLISION_FUNCTIONS:
        raise ValueError(f"Wrong R7 collision functions: {names ^ COLLISION_FUNCTIONS}")
    return text


def render_orbit():
    base = build.render()
    source = base[build.CORE].decode("utf-8-sig").replace("\r\n", "\n")
    loader = base[build.LOADER].decode("utf-8-sig").replace("\r\n", "\n")
    result = wire_refocus(wire_orbit(patch_recovery(source)))
    result = isolate_jog(wire_alerts(result))
    marker = f'(setq *c3d-jb-loaded-product* "{build.PRODUCT}")'
    demo = (ROOT / "src/alert_demo.lsp").read_text(encoding="utf-8-sig")
    result = brand(wire_preview(replace_one(result, marker,
        example_commands() + "\n" + demo + "\n" + marker)))
    result = wire_boundary(result)
    core = result.replace("\n", "\r\n").encode("utf-8-sig")
    loader = brand(loader)
    loader = replace_one(loader, str(len(base[build.CORE])), str(len(core)))
    old_count = str(len(source.splitlines()))
    if loader.count(old_count) != 2:
        raise ValueError("Unexpected L27 preflight line checks")
    loader = loader.replace(old_count, str(len(result.splitlines())))
    loader = replace_one(loader, "Generated by build.py.", "R7 generated by build_orbit.py.")
    loader = replace_one(loader, 'c:C3DBOXDEMO c3d-ci-commit', 'c:C3DBOXDEMO c:C3DMOVEPREP c:C3DEXAMPLE c:C3DALERTDEMO c:C3DBISECTTEST c3d-r7-bisect c3d-r7-preview c3d-ci22-preview-probe c3d-alert-hold c3d-alert-target c3d-alert-region c3d-dyn-command c3d-ci-commit')
    loader = replace_one(loader, '지원 입력 DLL은 AutoCAD 2022/2027용입니다.', 'R7 입력 DLL은 AutoCAD 2022 전용입니다.')
    loader = replace_one(loader, '''(strcat jl-root (if (equal (substr jl-host 1 4) "24.1")
        "/native2022/C3D_JogInput_9.dll" "/native/C3D_JogInput_9.dll"))''',
        f'(strcat jl-root "/native2022/{JOG_DLL}")')
    loader = replace_one(loader, "DLL 9] Shift 저속 / Ctrl 미세. 클릭 확정, Esc 원복.",
                         f"DLL 17] Shift+휠 버튼 드래그로 시점 회전. {MOVE_KEYS}.")
    loader = replace_one(loader, "  jl-core-ready)",
        r'''  (if jl-core-ready
    (progn
      (princ (strcat "\n[C3D L27-R7] JOG=" (if jl-jog-ready "READY" "HOLD")
        " / COLLISION=" jl-collision))
      (if (and jl-jog-ready (equal jl-collision "READY"))
        (princ "\n이분법 가상 검사 C3DBISECTTEST / 예제 01 정지 표시 C3DALERTDEMO / 예제 01·06 이동 준비 C3DMOVEPREP")
        (progn
          (if (not jl-jog-ready) (princ (strcat "\n[R7 입력 DLL 경로] " jl-dll)))
          (princ "\n모듈이 준비되지 않았습니다. C3DLOADSTATUS에서 경로와 누락된 함수를 확인하세요.")))))
  jl-core-ready)''')
    return {CORE: core, LOADER: adjacent_loader(loader, LOADER, CORE)}
