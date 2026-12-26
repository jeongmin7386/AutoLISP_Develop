"""Use the same sibling lookup for the trial loader in every release."""
from build import ROOT, replace_one


def adjacent_loader(text, loader_name, core_name):
    path = ROOT / "src/loader_location.lsp"
    code = path.read_text(encoding="utf-8").replace("@LOADER@", loader_name).replace("@CORE@", core_name)
    hook = "(defun c3d-jm-load-ready ("
    text = replace_one(text, hook, code + "\n" + hook)
    start = text.index("  (setq jl-expected (if (and (boundp ")
    end = text.index("  (if jl-lsp\n    (setq jl-root", start)
    text = text[:start] + r'''  (setq jl-host (getvar "ACADVER") *c3d-jm-loader-status* nil
        jl-r (c3d-jm-adjacent) jl-source (car jl-r) jl-expected (cadr jl-r))
  (cond
    ((null jl-expected)
      (setq jl-core-error "현재 로더의 폴더를 확인하지 못했습니다. 기존 코어는 유지합니다."))
    ((not (setq jl-lsp (findfile jl-expected)))
      (setq jl-core-error (strcat "로더와 같은 폴더에 다음 파일이 필요합니다. " jl-expected)))
    (T (princ (strcat "\n[C3D 메인 자동 선택] " jl-lsp))))
''' + text[end:]
    text = replace_one(text, 'jl-expected jl-selected jl-source jl-preflight',
                       'jl-expected jl-source jl-preflight')
    text = replace_one(text, "(cons 'SELECTED-LSP jl-selected)", "(cons 'SELECTED-LSP jl-lsp)")
    text = replace_one(text, "를 선택하세요. 기존 코어는 교체하지 않았습니다.",
                       "를 확인하세요. 기존 코어는 교체하지 않았습니다.")
    # Include our own on-disk byte count as a second check for directory hints.
    # Only the decimal digit count affects the final length.
    template = text.replace("\n", "\r\n")
    size = 0
    for _ in range(5):
        data = replace_one(template, "@LOADER_BYTES@", str(size)).encode("utf-8-sig")
        if len(data) == size:
            return data
        size = len(data)
    raise ValueError("Unstable release loader size")
