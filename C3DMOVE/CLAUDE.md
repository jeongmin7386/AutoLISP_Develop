# C3DMOVE · Claude Code 작업 안내

AutoCAD 2022 x64에서 동작하는 기구 운동·간섭 검사 시험판이다. 사용자와 한국어로 소통한다.
**이어서 개발하기 전에 [HANDOFF_R19C.md](HANDOFF_R19C.md)를 읽는다.** 특히 확정 실패와 Undo 처리 조건, 0절의 R19C~R19P 진행 상태를 확인한다.

## 현재 상태

- **최종 배포본은 `1.86.2-COLLISION-R19P`다. 사용자가 여기서 마무리하기로 했다**(HANDOFF 0절의 `마무리 상태`). 확정을 클릭한 뒤 도면 전체를 다시 읽어 확인하는 횟수를 11회에서 7회로 줄였다(블록 2개인 도면). 뺀 4회는 바로 다음에 전체 재확인이 또 있고 그 사이에 쓰는 것이 없던 자리다. 저장 기록을 쓰기 전에 기록만 읽던 2회도 뺐다. 저장한 기록의 값과 형식표는 부호화할 때 만든 것을 쓴다. `CMOVE`의 시작, 이동, Esc 뒤의 확인은 R19O와 같다. AutoCAD 2022의 360면 평판에서 [정상 확정 3건](reference/R19P_measurements.csv)을 확인했다. 클릭부터 확정 끝까지 준비 다음이 1,141 ms(R19O 1,329 ms), `U` 다음이 1,031 ms(R19O 1,219 ms), 확정 바로 다음이 906 ms다. 추정(첫 확정 약 920 ms, 그다음부터 약 830 ms)보다 덜 줄었다. `C3DRESULT`가 따로 재지 않는 시간이 늘었고 까닭은 아직 모른다(HANDOFF 0절). 레버, 원형 캠, 90면 롤러, 합류에서도 [9건](reference/R19P_check_measurements.csv)을 확인했다. 클릭부터 확정 끝까지 원형 캠은 219와 203 ms(R19K 250 ms), 레버는 두 번 모두 422 ms(R19K 359 ms)로 레버는 빨라지지 않았다.
- R19O(끝은 영문자 O)는 `U`·`REDO` 바로 다음의 첫 `CMOVE`가 도면과 다시 맞추는 동안 저장 기록의 정수·실수 형식을 처음 읽을 때 한 번만 확인한다. 11회 읽고 매번 코드와 값을 전부 비교하는 것은 그대로다. 다른 `CMOVE`는 R19M, R19N과 같다. AutoCAD 2022의 360면 평판에서 [정상 확정 3건](reference/R19O_measurements.csv)을 확인했다. 시작은 `U` 다음이 1,140 ms(R19M 2,313과 2,251 ms), 캠이 다시 움직인 `REDO` 다음이 1,031 ms(R19M 2,313 ms), 준비 다음이 719 ms(R19M 735와 765 ms)다.
- R19N은 같은 구간에서 저장 기록의 형식표를 한 번만 만든다. 확인하는 내용은 R19M과 같다. 실기 없이 R19O에 포함됐다. 이 판만의 추정은 약 1,770 ms였다.
- R19M은 `CMOVE`를 Esc로 끝내도 `C3DRESULT`에 시작 시간, 시도당 평균, 도면 크기를 보여 준다. 표시만 바꿨고 나머지는 R19L과 같다. AutoCAD 2022의 360면 평판에서 [정상 확정 4건과 Esc 1건](reference/R19M_measurements.csv)을 확인했다. Esc로 끝냈을 때의 표시도 정상이다.
- R19L은 준비 명령 바로 다음의 첫 `CMOVE`와 `U`·`REDO` 바로 다음의 첫 `CMOVE`에서 저장 기록을 다시 부호화하지 않는다. 풀면서 정규형인지 판정한다. 시작 시간은 R19M 실기로 쟀다. `C3DEX19_FLAT`에서 준비 다음은 735와 765 ms(R19K 1,203 ms), `U` 다음은 2,313과 2,251 ms, `REDO` 다음은 2,313 ms다. `U`·`REDO` 다음의 시간 가운데 약 1,600 ms(1,656, 1,594, 1,625)가 세션을 도면과 다시 맞추는 재동기화다. R19L 자체의 실기는 Esc로 취소한 [1건](reference/R19L_measurements.csv)이다.
- R19K는 비원형 캠에만 쓰던 단일 확정(`c3d-r19c-commit`)과 빠른 비교를 모든 기구의 확정에 적용했다. `CMOVE` 시작을 줄인 R19H, 확정 클릭 직후와 시점 회전 뒤의 재확인을 바꾼 R19I, Esc나 거부 뒤의 확인을 바꾼 R19J를 포함한다. AutoCAD 2022에서 [정상 확정 3건](reference/R19K_measurements.csv)을 확인했다. 확정은 예제 15 레버 312 ms, 예제 16 원형 캠 219 ms, 예제 19 360면 평판 1,141 ms다.
- R19G는 R19F에서 저장 기록의 정수·실수 형식 확인을 새 기록마다 한 번으로 줄이고, 변하지 않은 솔리드 정의의 부호화를 다시 쓴다. AutoCAD 2022에서 [정상 확정 1건](reference/R19G_measurements.csv)을 확인했다. 확정 1,203 ms, 평균 시도 31.3 ms다.
- R19F는 R19D에서 확정 중 도면 재확인 17회 가운데 7회를 생략하고 저장 직후의 재부호화를 없앴다. AutoCAD 2022에서 [정상 확정 1건](reference/R19F_measurements.csv)을 확인했다. 확정 2,813 ms, 평균 시도 23.0 ms다.
- R19E는 같은 내용에 느린 형식 검사가 더해진 판이다. AutoCAD 2022에서 [확정 10,985 ms](reference/R19E_measurements.csv)로 R19D보다 느려 폐기했다. 이 판에서 사용자가 `U`·`REDO`의 정상 동작을 확인했다.
- R19D는 AutoCAD 2022에서 [정상 확정 1건](reference/R19D_measurements.csv)을 확인했다. 확정 4,860 ms, 평균 시도 27.5 ms다.
- **R19C 이후 실기로 확인하지 않은 것** · 레버의 `REDO`, 확정 다음의 Esc가 Undo 단계를 더하지 않는지, 롤러의 시계 방향 구동, 360면 롤러와 90면 평판, 레버·원형 캠·합류를 뺀 다른 기구다. 레버의 `REDO`는 실기에서 한 번 시험했는데 AutoCAD가 `복구할 것이 없음`이라고 답했고 까닭을 모른다(HANDOFF 0절의 `R19P 진행 상태`). 앞의 셋은 [남은 실기 확인 2](samples/CHECK_2022_R19P_2.txt)로 본다. 나머지 항목은 R19P로 [확인했다](COLLISION_TESTS.md#남은-항목의-실기-확인).
- 비교 기준은 `1.86.2-COLLISION-R19B`다. [기준 ZIP](reference/C3DMOVE_R19B.zip)과 [실기 측정 3건](reference/R19B_measurements.csv)을 보존한다. R19C 실기는 [정상 확정 2건](reference/R19C_measurements.csv)뿐이다.
- 남은 최적화 후보와 먼저 정할 점은 HANDOFF 0절의 `R19P 진행 상태`부터 `R19G 진행 상태`까지에 있다.
- 저장한 도면을 다시 열면 `APPLOAD` 뒤에 `C3DGSESSION`(Restore)부터 실행해야 `CMOVE`가 이어진다. 간섭 검사와 밀기 설정도 다시 켠다. R19C~R19J의 시험 안내에는 이 단계가 빠져 있다. [올바른 순서](COLLISION_TESTS.md#저장한-도면을-다시-여는-순서)를 안내한다.
- **AutoCAD의 Esc는 모의 도면과 다르다.** C3D가 Esc를 읽은 뒤 AutoCAD도 취소 오류를 한 번 낸다. R19L은 그때 시작 시간을 잃었고(실기 1건) R19M은 확인을 마친 뒤에 다시 적는다. Esc에 관한 코드를 고치면 `test_profile_first_undo.py`의 `Escape`로 이 오류까지 넣어 시험한다. 이유와 남은 후보는 HANDOFF의 `R19M 진행 상태`에 있다.
- **내장 함수의 비용은 모의 도면에서 알 수 없다.** 긴 목록에 쓰는 새 내장 함수나 호출 방식은 AutoCAD 2022에서 먼저 재고 넣는다. R19E가 이 순서를 지키지 않아 느려졌다. 측정은 읽기 전용 명령 `C3DTIMING`([samples/C3D_Timing_L27.lsp](samples/C3D_Timing_L27.lsp))에 항목을 더해 한다. 결과 읽는 법은 [COLLISION_TESTS.md](COLLISION_TESTS.md#확정-비용-측정-c3dtiming)에 있다.
- 예제 파일 이름의 19C(90면 평판), 19D(90면 롤러)는 빌드 버전과 관계가 없다. 빌드 버전은 `C3DRESULT`의 `PRODUCT`로 확인한다.
- 원래 Git의 마지막 커밋 `2039960`은 L24다. 이후 변경에는 Git 미등록 파일이 많다. 인계 ZIP은 작업 폴더 사본이며 Git 이력은 포함하지 않는다. 초기화·정리로 작업 파일을 잃지 않도록 한다.

## 작업 위치와 기준

1. 이 파일과 `build_profile_perf.py`가 함께 있는 폴더에서 작업한다. Windows에서는 Python 3.12와 `python -B`를 권장한다. Linux에서는 `python3 -B`를 쓸 수 있다.
2. `release/*.lsp`는 바이트 단위로 고정된 L24 빌드 입력이다. 수정은 `src/`와 버전별 `*_patch.py`, `build_*.py`에서 한다. 조립된 코어와 로더는 빌드 결과물이다.
3. R19B는 `build_profile_perf.py`, R19C는 `build_profile_fast.py`, R19D는 `build_profile_quick.py`, R19F는 `build_profile_steady.py`, R19G는 `build_profile_once.py`, R19H는 `build_profile_start.py`, R19I는 `build_profile_click.py`, R19J는 `build_profile_cancel.py`, R19K는 `build_profile_every.py`, R19L은 `build_profile_first.py`, R19M은 `build_profile_report.py`, R19N은 `build_profile_match.py`, R19O는 `build_profile_typed.py`, R19P는 `build_profile_lean.py`다(R19E는 폐기했고 Git 이력에만 있다). `build.py` 단독 실행은 초기 L27용이다. 빌드 스크립트는 부모 폴더에도 결과물을 쓴다.
4. 입력은 Jog 25, 충돌은 Collision 13이다. DLL 재사용 시 입력 응답 `C3D_JOG_25 / ACAD2022 / L27-R19`를 유지한다. 같은 폴더의 코어 자동 로드 및 버전·크기·함수 검증을 보존한다.
5. 우선 아래 명령으로 R19B 기준과 R19C, R19D, R19F, R19G, R19H, R19I, R19J, R19K, R19L, R19M, R19N, R19O, R19P를 확인한다. 전체 회귀는 `verify.py`이며 R19P까지 포함한다. 새 테스트 모듈은 이 파일의 목록에 추가한다.

```sh
python -B -c "from verify import verify_release; verify_release()"
python -B -m unittest discover -s headless -p "test_profile_perf*.py" -v
python -B -m unittest discover -s headless -p "test_perf_io.py" -v
python -B -m unittest discover -s headless -p "test_profile_fast*.py" -v
python -B -m unittest discover -s headless -p "test_profile_quick*.py" -v
python -B -m unittest discover -s headless -p "test_profile_steady*.py" -v
python -B -m unittest discover -s headless -p "test_profile_once*.py" -v
python -B -m unittest discover -s headless -p "test_profile_start*.py" -v
python -B -m unittest discover -s headless -p "test_profile_click*.py" -v
python -B -m unittest discover -s headless -p "test_profile_cancel*.py" -v
python -B -m unittest discover -s headless -p "test_profile_every*.py" -v
python -B -m unittest discover -s headless -p "test_profile_first*.py" -v
python -B -m unittest discover -s headless -p "test_profile_report*.py" -v
python -B -m unittest discover -s headless -p "test_profile_match*.py" -v
python -B -m unittest discover -s headless -p "test_profile_typed*.py" -v
python -B -m unittest discover -s headless -p "test_profile_lean*.py" -v
```

## 지켜야 할 동작

- 마우스·좌우 키, Shift 저속, Ctrl 미세 조정, Shift+휠 버튼 시점 회전, 가려짐과 모서리 표시를 유지한다. Enter·좌클릭은 마지막으로 표시된 허용 자세 확정, Esc는 이번 구동 시작 자세 복귀다.
- 미리보기에서 엔티티와 저장 기록을 쓰지 않는다. 확정 시 원본과 실제 형상·메이트·간섭을 새로 검증한다. 도면 전체 재확인을 생략하는 자리는 사용자가 승인한 두 묶음뿐이다. 하나는 직전 재확인 뒤에 외부 호출이 없을 때만 생략하는 7곳이다(`steady_patch.py`의 `PLACES`). 다른 하나는 다음 쓰기 전에 전체 재확인이 또 있는 4곳이다. 클릭 직후, 간섭 검사 뒤, Undo를 연 뒤, 저장 기록을 쓴 직후다(`lean_patch.py`의 `AHEAD`). 저장 기록만 읽던 2회(`lean_patch.py`의 `LEDGER`)도 뺐고 쓰기 바로 앞의 읽기는 남겼다. **엔티티와 저장 기록을 쓰기 직전과 쓴 뒤의 확인, Undo를 닫은 뒤의 확인은 빼지 않는다.** R19K부터 이 자리들과 아래의 확정 때 형식 확인은 모든 기구의 확정에 같은 코드 위치로 적용된다. 자리를 늘리려면 사용자에게 먼저 묻는다. 저장 기록의 코드와 값은 읽을 때마다 전부 비교한다. 정수·실수 형식은 사용자 승인에 따라 세 곳에서만 줄인다. 확정에서는 새 기록마다 한 번(처음 읽은 기록, 새로 저장한 기록), `CMOVE` 시작 구간에서는 처음 읽은 기록에서 한 번, `U`·`REDO` 다음의 재동기화에서도 처음 읽은 기록에서 한 번 확인한다. 재동기화에서 확인했어도 이어지는 시작은 처음 읽은 기록의 형식을 다시 확인한다. 이 예외를 솔리드 비교, 시점 회전 뒤의 재확인, 시작 실패나 취소 뒤의 확인, 복구, `CMOVE` 밖의 재동기화, 그 밖의 비교로 넓히려면 사용자에게 먼저 묻는다. R19L이 시작에서 부호화를 생략하는 근거는 해독기와 부호화기가 같은 형식만 다룬다는 것이다. 둘 가운데 하나를 고치면 `headless/test_profile_first.py`의 `ProofTests`를 다시 확인한다. 변경 감지나 복구 불확실성을 성공으로 보고하지 않는다.
- 성능은 동일 모델·조건의 `COMMIT-TOTAL-MS`와 `MEAN-FRAME-MS`로 비교한다. 실기, 모의 테스트, 계획을 구분한다. 배포 시 로더·코어·DLL·예제·한국어 시험 안내를 함께 제공한다.
