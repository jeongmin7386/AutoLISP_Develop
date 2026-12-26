"""Build L27 from the unmodified, pinned L24 deployment and the collision sources."""
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from verify import ROOT, RELEASE, verify_release

VERSION = "1.86.2"
PRODUCT = VERSION + "-COLLISION"
STEM = "1_86_2_L27"
CORE = f"C3D_Core_{STEM}.lsp"
LOADER = f"C3D_Load_{STEM}.lsp"
PACKAGE = f"C3DMOVE-{VERSION}-L27"
SOURCES = ("collision_geometry.lsp", "collision_cad.lsp", "collision_2022.lsp", "collision.lsp")


def replace_one(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Expected one integration point for {old!r}")
    return text.replace(old, new)


def integrate(text):
    """Keep existing transactions, input handling, and preview acknowledgements intact."""
    hooks = [
        # Reuse the scratch-only D6c query for both stationary and moving parts.
        ('''(defun c3d-d6c-interference (dc-a dc-b / dc-left dc-right dc-hit dc-volume dc-state dc-interferes)
  (setq dc-left (c3d-d6c-clone dc-a) dc-right (c3d-d6c-clone dc-b))''',
         '''(defun c3d-d6c-interference (dc-a dc-b)
  (c3d-ci-compare-copies (c3d-d6c-clone dc-a) (c3d-d6c-clone dc-b)))
(defun c3d-ci-compare-copies (dc-left dc-right / dc-hit dc-volume dc-state dc-interferes)'''),
        ('((null dc-hit) (setq dc-state "NO"))',
         '((null dc-hit) (setq dc-state (c3d-ci-verdict dc-interferes nil)))'),
        ('''(if (not (and (c3d-d6-number-p dc-volume) (> dc-volume 0.0)))
       (setq dc-state "UNKNOWN") (setq dc-state "YES"))''',
         '''(setq dc-state (c3d-ci-verdict dc-interferes (if dc-volume dc-volume 'MISSING_VOLUME)))'''),
        ("(defun c:c3dsafetycheck () (c3d-sm-disabled))",
         '(defun c:c3dsafetycheck () (c3d-ci-static))'),
        ("PENDING-INPUT-CLOSE MODE PATH-ENGINE", "PENDING-INPUT-CLOSE MODE COLLISION COLLISION-HOLD PATH-ENGINE"),
        ("*c3d-pv-sequence* *c3d-pv-confirmed*\n  gu-r",
         "*c3d-pv-sequence* *c3d-pv-confirmed*\n"
         "  *ci-mode* *ci-margin* *ci-source* *ci-bodies* *ci-check* *ci-hold* *ci-accepted*\n  gu-r"),
        ("""'(COLLISION . "DISABLED") '(PATH-CHECKED) '(PUBLIC-WIRED . T)""",
         """(cons 'COLLISION (if *ci-mode* *ci-mode* "NOT_RUN"))
    (cons 'LAST-CHECK *ci-check*) (cons 'COLLISION-HOLD *ci-hold*) '(PATH-CHECKED) '(PUBLIC-WIRED . T)"""),
        ("""(cons 'PERFORMANCE *c3d-if-profile*) '(COLLISION . "DISABLED")""",
         """(cons 'PERFORMANCE *c3d-if-profile*)"""),
        ('(if gu-reason gu-reason "전체 메이트 조건을 검사한 표시 자세를 확정했습니다.")',
         '''(cond (gu-reason gu-reason)
      ((equal gu-status "NO_CHANGE") (if *ci-hold* (c3d-ci-reason *ci-hold*) "시작 자세를 유지했습니다."))
      (T "전체 메이트 조건을 검사한 표시 자세를 확정했습니다."))'''),
        ('메이트 유지, 충돌 검사 꺼짐.")', '메이트 유지.")\n  (c3d-ci-begin)'),
        ("""(c3d-jm-native 'C3D_PV_SHOW_9 (list *c3d-jm-token* (1+ *c3d-pv-sequence*)
              *c3d-jm-mask* (c3d-pv-rows (c3d-get 'POSES pv-next))))""", "(c3d-ci-show pv-next)"),
        ("""((equal (car pv-show) "STOP")""",
         """((equal (car pv-show) "COLLISION_HOLD")
              (setq pv-r (list '(STATUS . "HOLD") (cons 'REASON (cadr pv-show)))))
            ((equal (car pv-show) "STOP")"""),
        ("""(setq pv-r (c3d-g6-motion-transact *sm-g6-state* pv-next "STEP" 'c3d-g6b-io)""",
         """(c3d-ci-commit pv-source pv-next)
      (setq pv-r (c3d-g6-motion-transact *sm-g6-state* pv-next "STEP" 'c3d-g6b-io)"""),
        ("메이트 조건을 유지하며 물리 충돌·안전거리 검사는 꺼져 있습니다.",
         "C3DCOLLISION에서 On, Frame, Off를 선택하세요. 현재 자세는 C3DSAFETYCHECK, 엔진은 C3DCOLLISIONTEST로 검사합니다."),
        ("물리 충돌/경로 검사는 비활성화되었습니다. 기구 모션은 C3DMOVE를 사용하세요.",
         "이 명령은 비활성 상태입니다. C3DCOLLISION으로 CMOVE 검사를 설정하거나 C3DSAFETYCHECK로 현재 자세를 검사하세요."),
        ("현재 자세 진단만 수행했습니다. 이동 경로 검사·C3DMOVE 보호 없음. APPLY-ALLOWED=nil / PENDING_2022_TEST.",
         "이번 검사는 현재 자세만 진단합니다. CMOVE의 설정은 C3DCOLLISION에서 확인하세요."),
    ]
    for old, new in hooks:
        text = replace_one(text, old, new)
    start = text.index("(defun c:C3DSAFETYINFO ()")
    end = text.index(";;; Phase 6D CAD adapter", start)
    text = text[:start] + '(defun c:C3DSAFETYINFO () (c3d-ci-info))\n\n' + text[end:]
    # Set the loader's completion flag only after every extension has loaded.
    marker = '(setq *c3d-jb-loaded-product* "1.85.1-PREVIEWMOVE")'
    text = replace_one(text, marker, "")
    extra = "\n".join((ROOT / "src" / path).read_text(encoding="utf-8") for path in SOURCES)
    extra += "\n" + (ROOT / "samples" / "C3D_BoxDemo_2022.lsp").read_text(encoding="utf-8-sig")
    return replace_one(text, ";;; C3D-PACKAGE-END", extra + "\n" + marker + "\n(princ)\n;;; C3D-PACKAGE-END")


def deployment(source):
    return (source.replace("1.85.1-PREVIEWMOVE", PRODUCT).replace("1.85.1", VERSION)
            .replace("LOADER=24", "LOADER=27").replace("C3D_Load_JogMove.lsp", LOADER)
            .replace("1_85_1_L24", STEM).replace("로더 24", "로더 27")
            .replace("\n", "\r\n").encode("utf-8-sig"))


def render():
    verify_release()
    core = deployment(integrate((RELEASE / "C3D_Core_1_85_1_L24.lsp").read_text(encoding="utf-8-sig")))
    loader = (RELEASE / "C3D_Load_1_85_1_L24.lsp").read_text(encoding="utf-8-sig")
    # Ask for the matching core on first load. Never inherit an unrelated
    # user path or silently search the support path by basename.
    start = loader.index('  (setq jl-root "')
    end = loader.index("    jl-host ", start)
    loader = loader[:start] + f'''  (setq jl-expected (if (and (boundp '*c3d-l27-file*)
      (c3d-jm-product-file-p *c3d-l27-file*)) *c3d-l27-file* "{CORE}")
''' + loader[end:]
    loader = replace_one(loader, "(setq jl-lsp (findfile jl-expected))",
                         "(setq jl-lsp (if (c3d-jm-product-file-p jl-expected) (findfile jl-expected)))")
    loader = replace_one(loader, "(setq jl-core-ready (null jl-core-error))",
                         "(setq jl-core-ready (null jl-core-error))\n  (if jl-core-ready (setq *c3d-l27-file* jl-lsp))")
    loader = replace_one(loader, "loader revision 24. Generated by release_matelegacy/build.py.",
                         "loader revision 27. Generated by build.py.")
    loader = loader.replace("REVISION . 24", "REVISION . 27").replace("REVISION 24", "REVISION 27")
    loader = loader.replace("29864", str(len(core.splitlines()))).replace("2004950", str(len(core)))
    loader = replace_one(loader, "c:C3DJOGSTATUS c3d-jb-check",
                         "c:C3DJOGSTATUS c:C3DCOLLISION c:C3DCOLLISIONTEST c:C3DSAFETYCHECK c:C3DLOCALCHECK c:C3DBOXDEMO c3d-ci-commit c3d-jb-check")
    loader = replace_one(loader, "C3DMANAGE / C3DRESULT 명령", "C3DMANAGE / C3DRESULT / C3DCOLLISION / C3DSAFETYCHECK / C3DLOCALCHECK / C3DBOXDEMO 명령")
    loader = replace_one(loader, "jl-core-ready jl-jog-ready jl-boundaries)",
                         "jl-core-ready jl-jog-ready jl-boundaries jl-collision)")
    loader = replace_one(loader, "(setq *c3d-jm-loader-status*\n    (list (cons 'REVISION 27)",
                         """(setq jl-collision (if (and jl-core-ready (equal (substr jl-host 1 4) "24.1"))
    (c3d-ci22-load jl-root) "NOT_REQUIRED"))
  (setq *c3d-jm-loader-status*
    (list (cons 'REVISION 27) (cons 'COLLISION-DLL jl-collision)""")
    loader = replace_one(loader, "메이트 명령은 로드되었습니다. CMOVE 구동에는 입력 DLL 확인이 필요합니다.",
                         "입력 DLL은 CMOVE 구동에 필요합니다. 정지 간섭 검사는 입력 DLL 없이 실행할 수 있습니다.")
    return {CORE: core, LOADER: deployment(loader)}


def build():
    files = render()
    dll = ROOT / ".build/out/C3D_Collision_3.dll"
    if not dll.is_file():
        raise SystemExit("Build the AutoCAD 2022 extension with dotnet build native -c Release first.")
    files["native2022/C3D_Collision_3.dll"] = dll.read_bytes()
    for doc in ("README.md", "COLLISION_TESTS.md", "AUTOCAD.md", "native/Collision2022.cs", "native/Collision2022.csproj"):
        files[doc] = (ROOT / doc).read_bytes()
    out = ROOT / "dist" / PACKAGE
    out.mkdir(parents=True, exist_ok=True)
    archive = out.parent / (PACKAGE + ".zip")
    with ZipFile(archive, "w") as bundle:
        for name, data in files.items():
            (out / name).parent.mkdir(parents=True, exist_ok=True)
            (out / name).write_bytes(data)
            bundle.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
    print(archive)


if __name__ == "__main__":
    build()
