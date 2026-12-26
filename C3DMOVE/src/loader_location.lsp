;;; Resolve an exact release loader first. Never search by the core basename.
;;; The active profile's APPLOAD directory is a hint, not a security setting.
(defun c3d-jm-location-call (loc-fn loc-args / loc-value)
  (setq loc-value (vl-catch-all-apply loc-fn loc-args))
  (if (not (vl-catch-all-error-p loc-value)) loc-value))

(defun c3d-jm-appload-directory (/ loc-key loc-profile)
  (c3d-jm-location-call 'vl-load-com nil)
  (setq loc-key (c3d-jm-location-call 'vlax-user-product-key nil)
        loc-profile (getvar "CPROFILE"))
  (if (not (eq (type loc-key) 'STR))
    (setq loc-key (c3d-jm-location-call 'vlax-product-key nil)))
  (if (and (eq (type loc-key) 'STR) (eq (type loc-profile) 'STR))
    (c3d-jm-location-call 'vl-registry-read
      (list (strcat "HKEY_CURRENT_USER\\" loc-key "\\Profiles\\" loc-profile
              "\\Dialogs\\Appload") "MainDialog"))))

(defun c3d-jm-release-dir (loc-path / loc-dir loc-file loc-name)
  (if (and (eq (type loc-path) 'STR) (> (strlen loc-path) 2))
    (progn
      (setq loc-dir (vl-string-right-trim "/" (vl-string-translate "\\" "/" loc-path))
            loc-name "@LOADER@")
      (if (and (vl-filename-extension loc-dir)
               (equal (strcase (vl-filename-base loc-dir)) (strcase (vl-filename-base loc-name)))
               (equal (strcase (vl-filename-extension loc-dir)) ".LSP"))
        (setq loc-dir (vl-string-right-trim "/" (vl-string-translate "\\" "/" (vl-filename-directory loc-dir)))))
      (if (and loc-dir (or (equal (substr loc-dir 2 2) ":/")
                           (equal (substr loc-dir 1 2) "//")
                           (and (= (strlen loc-dir) 2) (equal (substr loc-dir 2 1) ":")))
               (setq loc-file (findfile (strcat loc-dir "/" loc-name)))
               (equal (vl-file-size loc-file) @LOADER_BYTES@))
        (vl-string-right-trim "/" (vl-string-translate "\\" "/" (vl-filename-directory loc-file)))))))

(defun c3d-jm-adjacent (/ loc-hints loc-pair loc-dir loc-hit loc-ambiguous loc-choice)
  (setq loc-hints (list
    (cons "APPLOAD" (c3d-jm-location-call 'c3d-jm-appload-directory nil))
    (cons "EXAMPLE" (if (member (strcase (getvar "DWGNAME")) '("C3DEX01_SLIDER.DXF" "C3DEX06_COVER.DXF"))
                      (getvar "DWGPREFIX")))
    (cons "LOADER" (findfile "@LOADER@"))))
  (foreach loc-pair loc-hints
    (if (setq loc-dir (c3d-jm-location-call 'c3d-jm-release-dir (list (cdr loc-pair))))
      (cond
        ((not loc-hit) (setq loc-hit (cons (car loc-pair) loc-dir)))
        ((not (equal (strcase (cdr loc-hit)) (strcase loc-dir))) (setq loc-ambiguous T)))))
  ;; An unknown or ambiguous location must not silently borrow a remembered
  ;; core from a different extraction. Only ask for the loader in this case.
  (if (or (null loc-hit) loc-ambiguous)
    (progn
      (princ (if loc-ambiguous
        "\n[C3D] 같은 버전의 로더가 여러 폴더에 있습니다."
        "\n[C3D] 현재 로더의 폴더를 확인할 수 없습니다."))
      (setq loc-choice (c3d-jm-location-call 'getfiled
        (list "현재 배포 폴더에서 @LOADER@ 선택" "@LOADER@" "lsp" 128))
        loc-hit nil)
      (if (and loc-choice
               (equal (strcase (vl-filename-base loc-choice)) (strcase (vl-filename-base "@LOADER@")))
               (equal (strcase (vl-filename-extension loc-choice)) ".LSP")
               (setq loc-dir (c3d-jm-location-call 'c3d-jm-release-dir (list loc-choice))))
        (setq loc-hit (cons "LOADER_SELECTED" loc-dir)))))
  (if loc-hit (list (car loc-hit) (strcat (cdr loc-hit) "/@CORE@"))))
