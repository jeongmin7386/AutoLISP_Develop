# C3DMOVE 1.86.2-L27 충돌·간섭 검사 시험판

새 도면의 기본 설정은 **Off**다. 모형 공간에서 `C3DCOLLISION`을 실행해 검사 방식을 고른 뒤 `CMOVE`로 이동한다.

## AutoCAD 2022용 L27 R19P 확정 단축

[360면 평판](samples/C3DEX19_FLAT.dxf) · [레버](samples/C3DEX15_LEVER.dxf) · [원형 캠](samples/C3DEX16_CAM.dxf) · [설치 및 측정 절차](samples/JOG_2022_R19P.txt)

1. R19P ZIP을 새 폴더에 풀고 AutoCAD를 재시작한다. `OPEN`으로 `C3DEX19_FLAT.dxf`를 연다.
2. `APPLOAD`에서 `C3D_Load_1_86_2_L27_R19P.lsp`를 고른다. DLL은 이전과 같은 입력 25, 충돌 13이다.
3. `C3DPROFILEPREP`으로 준비한다. `CMOVE`로 하늘색 캠을 돌려 Enter로 확정하고 `C3DRESULT`를 실행한다. `CLICK-TOTAL-MS`와 `COMMIT-TOTAL-MS`가 이 판에서 줄인 시간이다.
4. 바로 이어서 `CMOVE`로 조금 더 구동해 Enter로 확정하고 `C3DRESULT`를 실행한다. 캠이 앞의 확정 자리에서 이어서 움직이는지 본다.
5. 캠이 앞의 확정 자리로 돌아올 때까지 `U`를 실행한다. `CMOVE`로 구동해 Enter로 확정하고 `C3DRESULT`를 실행한다.

확정을 클릭하면 도면 전체를 여러 번 다시 읽어 확인한 뒤에 끝난다. R19O까지는 블록 2개인 도면에서 11회였다. 이 가운데 4회는 바로 다음에 전체 확인이 또 있고, 그 사이에 C3D가 도면에 쓰는 것이 없다. R19P는 이 4회를 뺐다. 도면에 쓰기 직전과 쓴 직후의 전체 확인은 모두 남아 있고, 확정하는 도중에 도면이 바뀌면 전과 같이 거부한다. `CMOVE`의 시작, 이동, Esc 뒤의 확인은 R19O와 같다. AutoCAD 2022의 360면 평판에서 [정상 확정 3건](reference/R19P_measurements.csv)을 확인했다. 클릭부터 확정이 끝날 때까지 걸린 시간은 1.2~1.3초(R19O [실기](reference/R19O_measurements.csv))에서 0.9~1.1초로 줄었다. 미리 계산한 값(0.83~0.92초)보다는 덜 줄었다. [바뀐 점](MOTION_PLAN.md#r19p-겹치는-재확인의-생략)과 [실기 결과](COLLISION_TESTS.md#r19p-확정-단축)를 참조한다.

레버, 원형 캠, 90면 롤러, 합류 예제에서도 [9건](reference/R19P_check_measurements.csv)을 확인했다. 확정, Esc, `U`, 이동 중 시점 회전, 저장한 사본의 재구동이 정상이다. 클릭부터 확정이 끝날 때까지 원형 캠은 0.20~0.22초, 롤러는 0.39초, 레버는 0.42초, 합류는 0.50초다. 원형 캠과 합류의 `REDO`는 되었고 레버의 `REDO`는 되지 않았다. 까닭은 아직 모른다. [실기 결과](COLLISION_TESTS.md#남은-항목의-실기-확인)와 [남은 확인 순서](samples/CHECK_2022_R19P_2.txt)를 참조한다.

배포본은 `.build/out/`에 DLL 두 개가 있는 상태에서 `python3 -B build_profile_lean.py`로 조립한다.

## AutoCAD 2022용 L27 R19O U 다음의 시작과 형식 확인

[360면 평판](samples/C3DEX19_FLAT.dxf) · [레버](samples/C3DEX15_LEVER.dxf) · [원형 캠](samples/C3DEX16_CAM.dxf) · [설치 및 측정 절차](samples/JOG_2022_R19O.txt)

1. R19O(끝은 영문자 O) ZIP을 새 폴더에 풀고 AutoCAD를 재시작한다. `OPEN`으로 `C3DEX19_FLAT.dxf`를 연다.
2. `APPLOAD`에서 `C3D_Load_1_86_2_L27_R19O.lsp`를 고른다. DLL은 이전과 같은 입력 25, 충돌 13이다.
3. `C3DPROFILEPREP`으로 준비한다. `CMOVE`로 하늘색 캠을 돌려 Enter로 확정하고 `C3DRESULT`를 실행한다. 준비 다음의 첫 시작이며 R19M과 같아야 한다.
4. 캠이 이동 전으로 돌아올 때까지 `U`를 실행한다. `CMOVE`로 구동해 Enter로 확정하고 `C3DRESULT`를 실행한다. `START-RECONCILE-MS`와 `START-TOTAL-MS`가 이 판에서 줄인 시간이다.
5. `CMOVE`로 구동하다가 Esc로 끝내고 `C3DRESULT`를 실행한다. `NO_APPLY`이고 `START-TOTAL-MS`와 `CANCEL-TOTAL-MS`가 함께 나오는지 본다.
6. 캠이 한 번 돌아올 때까지 `U`를 실행하고 바로 `REDO`를 실행한다. `CMOVE`로 구동해 Enter로 확정하고 `C3DRESULT`를 실행한다. `REDO` 다음의 첫 시작이다.

`U`나 `REDO`를 실행하면 다음 `CMOVE`는 C3D의 기억을 도면과 다시 맞춘 뒤에 시작한다. 이때 저장 기록을 11회 읽고 매번 코드와 값을 전부 비교한다. R19O는 정수·실수 형식을 그중 처음 읽을 때 한 번만 확인한다. 이어지는 시작은 처음 읽은 기록의 형식을 다시 확인한다. `U`·`REDO` 다음이 아닌 `CMOVE`는 R19M, R19N과 같다. AutoCAD 2022의 360면 평판에서 [정상 확정 3건](reference/R19O_measurements.csv)을 확인했다. `U` 다음 시작은 2.3초(R19M [실기](reference/R19M_measurements.csv))에서 1.1초로, `REDO` 다음 시작은 2.3초에서 1.0초로 줄었다. 줄어든 시간에는 R19N의 몫도 들어 있다. [바뀐 계산](MOTION_PLAN.md#r19o-재동기화의-형식-확인-1회)과 [실기 결과](COLLISION_TESTS.md#r19o-u-다음의-시작과-형식-확인)를 참조한다.

배포본은 `.build/out/`에 DLL 두 개가 있는 상태에서 `python3 -B build_profile_typed.py`로 조립한다.

## AutoCAD 2022용 L27 R19N U 다음의 시작 단축

[360면 평판](samples/C3DEX19_FLAT.dxf) · [레버](samples/C3DEX15_LEVER.dxf) · [원형 캠](samples/C3DEX16_CAM.dxf) · [설치 및 측정 절차](samples/JOG_2022_R19N.txt)

1. R19N ZIP을 새 폴더에 풀고 AutoCAD를 재시작한다. `OPEN`으로 `C3DEX19_FLAT.dxf`를 연다.
2. `APPLOAD`에서 `C3D_Load_1_86_2_L27_R19N.lsp`를 고른다. DLL은 이전과 같은 입력 25, 충돌 13이다.
3. `C3DPROFILEPREP`으로 준비한다. `CMOVE`로 하늘색 캠을 돌려 Enter로 확정하고 `C3DRESULT`를 실행한다. 준비 다음의 첫 시작이며 R19M과 같아야 한다.
4. 캠이 이동 전으로 돌아올 때까지 `U`를 실행한다. `CMOVE`로 구동해 Enter로 확정하고 `C3DRESULT`를 실행한다. `START-RECONCILE-MS`와 `START-TOTAL-MS`가 이 판에서 줄인 시간이다.
5. `CMOVE`로 구동하다가 Esc로 끝내고 `C3DRESULT`를 실행한다. `NO_APPLY`이고 `START-TOTAL-MS`와 `CANCEL-TOTAL-MS`가 함께 나오는지 본다.
6. 캠이 한 번 돌아올 때까지 `U`를 실행하고 바로 `REDO`를 실행한다. `CMOVE`로 구동해 Enter로 확정하고 `C3DRESULT`를 실행한다. `REDO` 다음의 첫 시작이다.

`U`나 `REDO`를 실행하면 다음 `CMOVE`는 C3D의 기억을 도면과 다시 맞춘 뒤에 시작한다. 이때 저장 기록을 11회 읽고 매번 비교한다. R19M은 비교에 쓰는 형식표를 거의 매번 새로 만들었고 R19N은 한 번 만들어 계속 쓴다. 읽는 횟수와 확인하는 내용은 그대로다. `U`·`REDO` 다음이 아닌 `CMOVE`는 R19M과 같다. 360면 평판의 `U` 다음 시작은 2.3초(R19M [실기](reference/R19M_measurements.csv))에서 약 1.8초로 줄 것으로 추정했다. 이 판만의 실기는 없다. 이 변경이 들어 있는 위의 R19O를 AutoCAD 2022에서 확인했다. [바뀐 계산](MOTION_PLAN.md#r19n-재동기화의-형식표-재사용)과 [추정 방법](COLLISION_TESTS.md#r19n-u-다음의-시작-단축)을 참조한다.

배포본은 `.build/out/`에 DLL 두 개가 있는 상태에서 `python3 -B build_profile_match.py`로 조립한다.

## AutoCAD 2022용 L27 R19M Esc 뒤의 시간 표시

[360면 평판](samples/C3DEX19_FLAT.dxf) · [레버](samples/C3DEX15_LEVER.dxf) · [원형 캠](samples/C3DEX16_CAM.dxf) · [설치 및 측정 절차](samples/JOG_2022_R19M.txt)

1. R19M ZIP을 새 폴더에 풀고 AutoCAD를 재시작한다. `OPEN`으로 `C3DEX19_FLAT.dxf`를 연다.
2. `APPLOAD`에서 `C3D_Load_1_86_2_L27_R19M.lsp`를 고른다. DLL은 이전과 같은 입력 25, 충돌 13이다.
3. `C3DPROFILEPREP`으로 준비한다. `CMOVE`로 하늘색 캠을 돌려 Enter로 확정하고 `C3DRESULT`를 실행한다. `START-TOTAL-MS`가 준비 다음의 첫 시작이다.
4. 캠이 이동 전으로 돌아올 때까지 `U`를 실행한다. `CMOVE`로 구동해 Enter로 확정하고 `C3DRESULT`를 실행한다. `START-RECONCILE-MS`와 `START-TOTAL-MS`가 `U` 다음의 첫 시작이다.
5. `CMOVE`로 구동하다가 Esc로 끝내고 `C3DRESULT`를 실행한다. `NO_APPLY`이고 `START-TOTAL-MS`와 `CANCEL-TOTAL-MS`가 함께 나오는지 본다.

R19L을 AutoCAD 2022에서 Esc로 끝냈을 때 시작 시간, 시도당 평균, 도면 크기가 `C3DRESULT`에 나오지 않았다. C3D가 이 값들을 적기 전에 AutoCAD가 자기 취소 오류를 낸 것으로 보인다. R19M은 도면 확인을 마친 뒤 빠진 값을 적는다. 시작, 이동, 확정, Esc 뒤의 확인은 R19L과 같다. AutoCAD 2022의 360면 평판에서 확정 4건과 Esc 1건을 [쟀다](reference/R19M_measurements.csv). Esc로 끝낸 구동에도 시작 시간과 취소 시간이 함께 나왔다. 시작은 준비 다음이 0.74초와 0.77초, `U` 다음이 2.3초(2회), `REDO` 다음이 2.3초(1회)였다. 모의 도면에서는 Esc 뒤의 호출을 하나씩 끊어 확인했다. [바뀐 점](MOTION_PLAN.md#r19m-esc-뒤의-시간-표시)과 [실기 확인 항목](COLLISION_TESTS.md#r19m-esc-뒤의-시간-표시)을 참조한다.

배포본은 `.build/out/`에 DLL 두 개가 있는 상태에서 `python3 -B build_profile_report.py`로 조립한다.

## AutoCAD 2022용 L27 R19L 첫 시작 단축

[360면 평판](samples/C3DEX19_FLAT.dxf) · [레버](samples/C3DEX15_LEVER.dxf) · [원형 캠](samples/C3DEX16_CAM.dxf) · [설치 및 비교 절차](samples/JOG_2022_R19L.txt)

1. R19L ZIP을 새 폴더에 풀고 AutoCAD를 재시작한다. `OPEN`으로 `C3DEX19_FLAT.dxf`를 연다.
2. `APPLOAD`에서 `C3D_Load_1_86_2_L27_R19L.lsp`를 고른다. DLL은 이전과 같은 입력 25, 충돌 13이다.
3. `C3DPROFILEPREP`으로 준비한다. `CMOVE`로 하늘색 캠을 돌려 Enter로 확정하고 `C3DRESULT`에서 `START-TOTAL-MS`를 적는다.
4. 캠이 이동 전으로 돌아올 때까지 `U`를 실행한다. 이어서 `CMOVE`로 구동해 Enter로 확정하고 `C3DRESULT`에서 `START-RECONCILE-MS`를 적는다. R19L은 Esc로 끝내면 시작 시간이 빠질 수 있다.

R19L은 `CMOVE`의 시작 가운데 두 경우만 줄인다. 준비 명령 바로 다음의 첫 `CMOVE`와 `U`·`REDO` 바로 다음의 첫 `CMOVE`다. 이때 저장 기록을 푼 값을 다시 저장 형식으로 만들어 원래 기록과 비교하던 계산을, 푸는 동안 형식을 확인하는 방법으로 바꿨다. 거부하는 기록과 이유, 저장 기록을 읽는 횟수는 R19K와 같다. 다른 시작, 이동, 확정, 취소도 R19K와 같다. R19L의 실기는 되돌린 다음의 첫 `CMOVE`를 Esc로 취소한 [1건](reference/R19L_measurements.csv)이다. Esc 뒤의 확인은 172 ms였다. 시작 시간은 계산이 같은 R19M으로 [쟀다](reference/R19M_measurements.csv). 360면 평판의 첫 시작은 1.2초(R19K)에서 0.74초로 줄었다. `U` 다음은 2.3초다. R19K의 `U` 다음은 재지 않았고 약 6초로 추정한다. [바뀐 계산과 유지한 검사](MOTION_PLAN.md#r19l-첫-시작의-부호화-생략)와 [실기 확인 항목](COLLISION_TESTS.md#r19l-첫-시작-단축)을 참조한다.

배포본은 `.build/out/`에 DLL 두 개가 있는 상태에서 `python3 -B build_profile_first.py`로 조립한다.

## AutoCAD 2022용 L27 R19K 모든 기구의 확정 단축

[레버](samples/C3DEX15_LEVER.dxf) · [원형 캠](samples/C3DEX16_CAM.dxf) · [360면 평판](samples/C3DEX19_FLAT.dxf) · [설치 및 비교 절차](samples/JOG_2022_R19K.txt)

1. R19K ZIP을 새 폴더에 풀고 AutoCAD를 재시작한다. `OPEN`으로 `C3DEX15_LEVER.dxf`를 연다.
2. `APPLOAD`에서 `C3D_Load_1_86_2_L27_R19K.lsp`를 고른다. DLL은 이전과 같은 입력 25, 충돌 13이다.
3. `C3DLEVERPREP`을 실행한다. `CMOVE`에서 하늘색 A의 오른쪽 끝을 잡고 반시계 방향으로 돌린다.
4. Enter로 확정하고 `C3DRESULT`에서 `COMMIT-PATH`가 `SINGLE_PUBLISH`인지 본다. `COMMIT-TOTAL-MS`, `CLICK-TOTAL-MS`, `LEDGER-ROWS`를 적는다.
5. `C3DEX16_CAM.dxf`는 `C3DCAMPREP`, `C3DEX19_FLAT.dxf`는 `C3DPROFILEPREP`으로 준비해 같은 방법으로 잰다.

R19J까지 확정을 빠르게 한 것은 비원형 캠뿐이었다. R19K는 슬라이더, 밀기, 경사면, 회전, 레버, 원형 캠, 스프링, 메이트로 이은 조립체도 같은 방법으로 확정한다. 저장 기록은 두 번 대신 한 번 쓰고, 도면 비교는 빠른 방식을 쓴다. 원본, 메이트, 형상, 간섭 검사와 실패했을 때의 복구는 그대로다. `CMOVE` 시작(R19H), 클릭 직후(R19I), Esc 뒤(R19J)의 단축을 모두 포함한다. AutoCAD 2022 [실기](reference/R19K_measurements.csv)에서 클릭부터 확정이 끝날 때까지 레버는 0.36초, 원형 캠은 0.25초, 360면 평판은 1.3초였다. 각 1회 측정이다. Esc, `U`·`REDO`, 저장 후 재개방은 이 판에서 확인하지 않았고 R19P에서 [보았다](COLLISION_TESTS.md#남은-항목의-실기-확인). [바뀐 계산과 유지한 검사](MOTION_PLAN.md#r19k-모든-기구의-단일-확정)와 [실기 확인 항목](COLLISION_TESTS.md#r19k-모든-기구의-확정-단축)을 참조한다.

저장한 도면을 다시 열어 이어서 구동하려면 `APPLOAD` 뒤에 `C3DGSESSION`으로 세션을 먼저 복원한다. 이전 시험 안내에는 이 단계가 빠져 있었다. [전체 순서](COLLISION_TESTS.md#저장한-도면을-다시-여는-순서)를 따른다.

배포본은 `.build/out/`에 DLL 두 개가 있는 상태에서 `python3 -B build_profile_every.py`로 조립한다.

## AutoCAD 2022용 L27 R19J 취소 대기 단축

[360면 평판](samples/C3DEX19_FLAT.dxf) · [360면 롤러](samples/C3DEX19B_ROLLER.dxf) · [90면 평판](samples/C3DEX19C_LIGHT.dxf) · [90면 롤러](samples/C3DEX19D_ROLLER_LIGHT.dxf) · [설치 및 비교 절차](samples/JOG_2022_R19J.txt)

1. R19J ZIP을 새 폴더에 풀고 AutoCAD를 재시작한다. `OPEN`으로 `C3DEX19_FLAT.dxf`를 연다.
2. `APPLOAD`에서 `C3D_Load_1_86_2_L27_R19J.lsp`를 고른다. DLL은 이전과 같은 입력 25, 충돌 13이다.
3. `VS` → `R`, `C3DPROFILETEST`, `C3DPROFILEPREP` 순으로 진행한다. `CMOVE`에서 하늘색 캠을 회전한다.
4. Enter로 확정하고 `C3DRESULT`에서 `START-TOTAL-MS`, `CLICK-TOTAL-MS`, `COMMIT-TOTAL-MS`를 확인한다.
5. 다시 `CMOVE`로 구동하다가 Esc로 취소하고 `C3DRESULT`에서 `CANCEL-TOTAL-MS`, `CANCEL-CHECK-MS`를 확인한다.

Esc로 취소하면 도면 전체를 한 번 다시 읽어 아무것도 바뀌지 않았는지 확인한다. R19J는 이 확인을 확정과 같은 빠른 비교로 바꿔 취소 뒤의 대기를 줄인다. 읽는 횟수와 코드, 값, 정수·실수 형식의 대조는 줄이지 않았다. 이 확인 도중에 Esc를 한 번 더 눌러도 한 번 다시 확인한다. 시작을 빠르게 한 R19H와 클릭 직후를 빠르게 한 R19I의 변경을 모두 포함한다. 이 판 자체의 실기는 없다. 이 변경을 포함한 [R19L](reference/R19L_measurements.csv)과 [R19M](reference/R19M_measurements.csv)의 AutoCAD 2022 실기에서 360면 평판의 Esc 뒤 확인은 두 번 모두 172 ms였다. [바뀐 계산과 유지한 검사](MOTION_PLAN.md#r19j-esc-뒤의-확인)와 [실기 확인 항목](COLLISION_TESTS.md#r19j-취소-대기-단축)을 참조한다.

배포본은 `.build/out/`에 DLL 두 개가 있는 상태에서 `python3 -B build_profile_cancel.py`로 조립한다.

## AutoCAD 2022용 L27 R19I 확정 대기 단축

[360면 평판](samples/C3DEX19_FLAT.dxf) · [360면 롤러](samples/C3DEX19B_ROLLER.dxf) · [90면 평판](samples/C3DEX19C_LIGHT.dxf) · [90면 롤러](samples/C3DEX19D_ROLLER_LIGHT.dxf) · [설치 및 비교 절차](samples/JOG_2022_R19I.txt)

1. R19I ZIP을 새 폴더에 풀고 AutoCAD를 재시작한다. `OPEN`으로 `C3DEX19_FLAT.dxf`를 연다.
2. `APPLOAD`에서 `C3D_Load_1_86_2_L27_R19I.lsp`를 고른다. DLL은 이전과 같은 입력 25, 충돌 13이다.
3. `VS` → `R`, `C3DPROFILETEST`, `C3DPROFILEPREP` 순으로 진행한다. `CMOVE`에서 하늘색 캠을 회전한다.
4. Enter로 확정하고 `C3DRESULT`에서 `CLICK-TOTAL-MS`, `CLICK-CHECK-MS`, `COMMIT-TOTAL-MS`, `START-TOTAL-MS`를 확인한다.

확정을 클릭하면 도면 전체를 한 번 다시 확인한 뒤 확정 처리를 시작한다. R19I는 이 확인을 확정과 같은 빠른 비교로 바꿔 클릭 뒤의 대기를 줄인다. 읽는 횟수와 코드, 값, 정수·실수 형식의 대조는 줄이지 않았다. 시점 회전 뒤의 확인도 같다. 클릭부터 확정이 끝날 때까지의 시간은 `CLICK-TOTAL-MS`로 표시한다. `CMOVE` 시작을 빠르게 한 R19H의 변경을 모두 포함한다. 이 판 자체의 실기는 없다. 이 변경을 포함한 R19K의 AutoCAD 2022 [실기](reference/R19K_measurements.csv)에서 360면 평판은 클릭부터 확정이 끝날 때까지 1.3초였다. [바뀐 계산과 유지한 검사](MOTION_PLAN.md#r19i-확정-클릭-직후의-재확인)와 [실기 확인 항목](COLLISION_TESTS.md#r19i-확정-대기-단축)을 참조한다.

배포본은 `.build/out/`에 DLL 두 개가 있는 상태에서 `python3 -B build_profile_click.py`로 조립한다.

## AutoCAD 2022용 L27 R19H 구동 시작 가속

[360면 평판](samples/C3DEX19_FLAT.dxf) · [360면 롤러](samples/C3DEX19B_ROLLER.dxf) · [90면 평판](samples/C3DEX19C_LIGHT.dxf) · [90면 롤러](samples/C3DEX19D_ROLLER_LIGHT.dxf) · [설치 및 비교 절차](samples/JOG_2022_R19H.txt)

1. R19H ZIP을 새 폴더에 풀고 AutoCAD를 재시작한다. `OPEN`으로 `C3DEX19_FLAT.dxf`를 연다.
2. `APPLOAD`에서 `C3D_Load_1_86_2_L27_R19H.lsp`를 고른다. DLL은 이전과 같은 입력 25, 충돌 13이다.
3. `VS` → `R`, `C3DPROFILETEST`, `C3DPROFILEPREP` 순으로 진행한다. `CMOVE`에서 하늘색 캠을 회전한다.
4. Enter로 확정하고 `C3DRESULT`에서 `START-TOTAL-MS`와 `DRIVE-START-MS`를 확인한다.

R19H는 `CMOVE`를 시작해 부품을 움직일 수 있게 될 때까지의 대기를 줄인다. 시작할 때 저장 기록 11회와 솔리드 5회를 읽는 것은 그대로이고, 매번 모든 코드와 값을 비교한다. 값이 정수인지 실수인지는 `CMOVE`마다 처음 읽은 기록에서 한 번 확인하고 확정할 때 다시 확인한다. 이동 중 계산과 자세 확정은 R19G와 같다. 이 판 자체의 실기는 없다. 이 변경을 포함한 R19K의 AutoCAD 2022 [실기](reference/R19K_measurements.csv)에서 360면 평판의 시작은 1.2초였다. 도면을 준비한 뒤의 첫 `CMOVE`다. [바뀐 계산과 유지한 검사](MOTION_PLAN.md#r19h-구동-시작의-비교)와 [실기 확인 항목](COLLISION_TESTS.md#r19h-구동-시작-가속)을 참조한다.

배포본은 `.build/out/`에 DLL 두 개가 있는 상태에서 `python3 -B build_profile_start.py`로 조립한다.

## AutoCAD 2022용 L27 R19G 확정 가속

[360면 평판](samples/C3DEX19_FLAT.dxf) · [360면 롤러](samples/C3DEX19B_ROLLER.dxf) · [90면 평판](samples/C3DEX19C_LIGHT.dxf) · [90면 롤러](samples/C3DEX19D_ROLLER_LIGHT.dxf) · [설치 및 비교 절차](samples/JOG_2022_R19G.txt)

1. R19G ZIP을 새 폴더에 풀고 AutoCAD를 재시작한다. `OPEN`으로 `C3DEX19_FLAT.dxf`를 연다.
2. `APPLOAD`에서 `C3D_Load_1_86_2_L27_R19G.lsp`를 고른다. DLL은 이전과 같은 입력 25, 충돌 13이다.
3. `VS` → `R`, `C3DPROFILETEST`, `C3DPROFILEPREP` 순으로 진행한다. `CMOVE`에서 하늘색 캠을 회전한다.
4. Enter로 확정하고 `C3DRESULT`에서 `COMMIT-TOTAL-MS`를 확인한다. 이전 버전과 같은 도면, 같은 누적각으로 비교한다.

R19G는 R19F의 확정에서 가장 큰 두 계산을 줄인다. 저장 기록의 값이 정수인지 실수인지는 새 기록마다 한 번만 확인한다. 코드와 값은 지금처럼 읽을 때마다 전부 비교한다. 이동해도 변하지 않는 솔리드 정의는 앞서 만든 저장 형식을 다시 쓴다. 저장되는 내용은 R19F와 같다. AutoCAD 2022 [실기](reference/R19G_measurements.csv)에서 확정은 1.2초였다. 거의 같은 누적각에서 R19F는 2.8초였다. 각 1회 측정이다. [바뀐 계산과 유지한 검사](MOTION_PLAN.md#r19g-확정의-형식-확인과-부호화)와 [실기 확인 항목](COLLISION_TESTS.md#r19g-확정-가속)을 참조한다.

배포본은 `.build/out/`에 DLL 두 개가 있는 상태에서 `python3 -B build_profile_once.py`로 조립한다.

## AutoCAD 2022용 L27 R19F 확정 가속

[360면 평판](samples/C3DEX19_FLAT.dxf) · [360면 롤러](samples/C3DEX19B_ROLLER.dxf) · [90면 평판](samples/C3DEX19C_LIGHT.dxf) · [90면 롤러](samples/C3DEX19D_ROLLER_LIGHT.dxf) · [설치 및 비교 절차](samples/JOG_2022_R19F.txt)

1. R19F ZIP을 새 폴더에 풀고 AutoCAD를 재시작한다. `OPEN`으로 `C3DEX19_FLAT.dxf`를 연다.
2. `APPLOAD`에서 `C3D_Load_1_86_2_L27_R19F.lsp`를 고른다. DLL은 이전과 같은 입력 25, 충돌 13이다.
3. `VS` → `R`, `C3DPROFILETEST`, `C3DPROFILEPREP` 순으로 진행한다. `CMOVE`에서 하늘색 캠을 회전한다.
4. Enter로 확정하고 `C3DRESULT`에서 `COMMIT-TOTAL-MS`를 확인한다. 이전 버전과 같은 도면, 같은 누적각으로 비교한다.

R19F는 확정 중 도면 전체 재확인 17회 가운데, 직전 재확인 뒤에 도면 쓰기, 명령, DLL 호출이 전혀 없던 7회를 생략한다. 방금 저장한 기록을 다시 부호화하던 계산도 없앴다. 구동 계산은 R19D와 같다. AutoCAD 2022 [실기](reference/R19F_measurements.csv)에서 확정은 2.8초, 이동 1회는 평균 23.0 ms였다. 같은 내용을 담은 R19E는 [실기](reference/R19E_measurements.csv)에서 확정이 11.0초로 R19D(4.9초)보다 느렸다. 함께 넣은 자료 형식 검사가 원인이어서 R19F에서 뺐다. R19E는 쓰지 않는다. [생략 조건](MOTION_PLAN.md#r19f-확정의-재확인-생략)과 [실기 확인 항목](COLLISION_TESTS.md#r19f-확정-가속)을 참조한다.

배포본은 `.build/out/`에 DLL 두 개가 있는 상태에서 `python3 -B build_profile_steady.py`로 조립한다.

## AutoCAD 2022용 L27 R19D 구동과 확정 가속

[360면 평판](samples/C3DEX19_FLAT.dxf) · [360면 롤러](samples/C3DEX19B_ROLLER.dxf) · [90면 평판](samples/C3DEX19C_LIGHT.dxf) · [90면 롤러](samples/C3DEX19D_ROLLER_LIGHT.dxf) · [설치 및 비교 절차](samples/JOG_2022_R19D.txt)

1. R19D ZIP을 새 폴더에 풀고 AutoCAD를 재시작한다. `OPEN`으로 `C3DEX19_FLAT.dxf`를 연다.
2. `APPLOAD`에서 `C3D_Load_1_86_2_L27_R19D.lsp`를 고른다. DLL은 이전과 같은 입력 25, 충돌 13이다.
3. `VS` → `R`, `C3DPROFILETEST`, `C3DPROFILEPREP` 순으로 진행한다. `CMOVE`에서 하늘색 캠을 회전한다.
4. Enter로 확정하고 `C3DRESULT`에서 `MEAN-FRAME-MS`와 `COMMIT-TOTAL-MS`를 확인한다. 이전 버전과 같은 도면, 같은 누적각으로 비교한다.

R19C의 AutoCAD 2022 실기 기록에서 확정은 5.8초와 8.3초, 이동 중 평균은 38.9 ms와 39.7 ms였다. R19D는 도면 재확인을 그대로 두고 그 안의 중복 계산을 줄였다. 모의 도면에서 센 LISP 연산 수는 이동 1회당 약 60%, 확정은 약 68% 이상 줄었다. R19D의 AutoCAD 2022 실기 기록은 [1건](reference/R19D_measurements.csv)이며 확정 4.9초, 이동 중 평균 27.5 ms다. 누적각과 입력 방식이 R19C 기록과 달라 같은 조건의 비교는 아니다. `U`·`REDO`, 저장 후 재개방, 롤러 모델은 아직 확인하지 않았다. [바뀐 계산과 유지한 검사](MOTION_PLAN.md#r19d-구동과-확정의-계산량)와 [실기 확인 항목](COLLISION_TESTS.md#r19d-구동과-확정-가속)을 참조한다.

배포본은 `.build/out/`에 DLL 두 개가 있는 상태에서 `python3 -B build_profile_quick.py`로 조립한다. 제품 이름 R19D와 예제 파일 `C3DEX19D`는 관계가 없다.

## AutoCAD 2022용 L27 R19C 비원형 캠 단일 확정

[360면 평판](samples/C3DEX19_FLAT.dxf) · [360면 롤러](samples/C3DEX19B_ROLLER.dxf) · [90면 평판](samples/C3DEX19C_LIGHT.dxf) · [90면 롤러](samples/C3DEX19D_ROLLER_LIGHT.dxf) · [설치 및 비교 절차](samples/JOG_2022_R19C.txt)

1. R19C ZIP을 새 폴더에 풀고 AutoCAD를 재시작한다. `OPEN`으로 `C3DEX19_FLAT.dxf`를 연다.
2. `APPLOAD`에서 `C3D_Load_1_86_2_L27_R19C.lsp`를 고른다. DLL은 R19B와 같은 입력 25, 충돌 13이다.
3. `VS` → `R`, `C3DPROFILETEST`, `C3DPROFILEPREP` 순으로 진행한다. `CMOVE`에서 하늘색 캠을 회전한다.
4. Enter로 확정하고 `C3DRESULT`에서 `COMMIT-PATH`와 `COMMIT-TOTAL-MS`를 확인한다. R19B와 같은 도면, 같은 누적각으로 비교한다.

비원형 캠의 확정에서 STEP과 FINISH 두 번의 도면 반영을 한 번으로 합쳤다. 모의 도면에서 확정 클릭 후 도면 전체 판독은 28회에서 15회로 줄었다. 사용자 실기에서 360면 평판의 확정은 5,813 ms와 8,328 ms였다. R19B는 16,343 ms였고 누적각은 서로 다르다. [처리 순서와 실패 처리](MOTION_PLAN.md#r19c-비원형-캠의-단일-확정)와 [실기 확인 항목](COLLISION_TESTS.md#r19c-단일-확정)을 참조한다.

배포본은 `.build/out/`에 DLL 두 개가 있는 상태에서 `python3 -B build_profile_fast.py`로 조립한다. 90면 롤러 예제는 `python3 -B samples/make_r19c_models.py --verify-only`로 검사한다.

## AutoCAD 2022용 L27 R19B 캠 구동과 확정 성능

[360면 평판](samples/C3DEX19_FLAT.dxf) · [360면 롤러](samples/C3DEX19B_ROLLER.dxf) · [90면 평판](samples/C3DEX19C_LIGHT.dxf) · [설치 및 비교 절차](samples/JOG_2022_R19B.txt)

1. R19B ZIP을 새 폴더에 풀고 AutoCAD를 재시작한다. `OPEN`으로 `C3DEX19_FLAT.dxf`를 연다.
2. `APPLOAD`에서 `C3D_Load_1_86_2_L27_R19B.lsp`를 고른다. 입력 DLL 25와 충돌 DLL 13을 사용한다.
3. `VS` → `R`, `C3DPROFILETEST`, `C3DPROFILEPREP` 순으로 진행한다. `CMOVE`에서 하늘색 캠을 회전한다.
4. Enter로 확정하고 `C3DRESULT`를 확인한다. 이전 로그와는 `COMMIT-STEP-MS`를 비교한다. `COMMIT-TOTAL-MS`는 FINISH까지 포함한다.

재현 빌드는 `dotnet build native -c Release -p:CollisionR19B=true`와 `dotnet build jog -c Release -p:JogR19=true` 후 `python3 -B build_profile_perf.py`를 실행한다. 예제 검사는 CadQuery와 ezdxf가 설치된 환경에서 `python3 -B samples/make_benchmark.py --verify-only`로 진행한다.

## AutoCAD 2022용 L27 R19A 캠 생성 오류 수정

[생성용 빈 mm 도면](samples/C3DEX18_BLANK.dxf) · [완성된 기본 캠](samples/C3DEX18C_CUSTOM.dxf) · [시험 안내](samples/JOG_2022_R19A.txt)

1. R19A ZIP을 새 폴더에 풀고 AutoCAD를 다시 시작한다. `OPEN`으로 `C3DEX18_BLANK.dxf`를 연다.
2. `APPLOAD`로 `C3D_Load_1_86_2_L27_R19A.lsp`를 로드한다. 입력 DLL 25와 충돌 DLL 12가 필요하다.
3. `C3DPROFILEBUILD` → Custom → Flat → 기본값 5개를 입력한다. 완성된 예제 18C에서는 이 단계를 생략한다.
4. `C3DPROFILEPREP` → `CMOVE`로 캠을 구동한다.

`BUILDER_MODEL_NOT_EMPTY`가 뜨면 첫 차단 객체의 종류와 핸들, 도면층을 확인한다. 기존 도면을 비울 필요가 없다. 지원하는 2D 참고 객체만 있으면 Yes로 보존 후 추가할 수 있다. 배포본은 `python3 -B build_profile_fix.py`로 조립한다.

## AutoCAD 2022용 L27 R19 비원형 캠과 사용자 지정 프로파일

[타원형 18](samples/C3DEX18_ELLIPSE.dxf) · [3봉형 18B](samples/C3DEX18B_TRILOBE.dxf) · [상승과 정지 18C](samples/C3DEX18C_CUSTOM.dxf) · [시험 안내](samples/JOG_2022_R19.txt)

1. 작업을 저장하고 AutoCAD를 다시 시작한다. ZIP을 새 폴더에 풀고 예제 18C를 직접 연다.
2. `VS` → `R`로 바꾸고 `APPLOAD`로 `C3D_Load_1_86_2_L27_R19.lsp`를 불러온다. 같은 폴더의 코어와 Jog 25, Collision 11을 사용한다.
3. `C3DPROFILETEST`에서 24/24 통과를 확인하고 `C3DPROFILEPREP`을 한 번 실행한다.
4. `CMOVE`로 하늘색 캠을 선택한 뒤 화살표나 마우스로 구동한다. Enter 또는 좌클릭으로 확정하고 Esc로 취소한다.

빈 mm 모형 공간에서 `C3DPROFILEBUILD` → Custom으로 기초 반지름, 행정, 상승각, 상단 정지각, 하강각을 입력할 수 있다. 직접 작성한 볼록 다각형 캠은 `C3DPROFILESET`에서 등록한다. [계산과 형상 조건](MOTION_PLAN.md#r19-비원형-캠과-사용자-지정-프로파일)과 [실기 확인 항목](COLLISION_TESTS.md#r19-실기-확인-항목)을 참조한다.

## AutoCAD 2022용 L27 R18 캠 연속 회전과 스프링 복귀

[평면형 예제 17](samples/C3DEX17_SPRING.dxf) · [롤러형 예제 17B](samples/C3DEX17B_SPRING_ROLLER.dxf) · [시험 안내](samples/JOG_2022_R18.txt) · [구동 원리](MOTION_PLAN.md#r18-캠-연속-회전과-스프링-복귀) · [실기 확인 항목](COLLISION_TESTS.md#r18-실기-확인-항목)

1. ZIP 전체를 새 폴더에 풀고 원본 DXF 하나를 연다. WCS 평면도에서 VS → R을 권장한다.
2. APPLOAD에서 `C3D_Load_1_86_2_L27_R18.lsp`를 고른다. 로더가 같은 폴더의 메인을 찾아 입력 DLL 24와 충돌 DLL 10을 확인한다.
3. `C3DSPRINGTEST`에서 32/32를 확인한다. 빈 mm 도면에서 예제를 직접 만들 때는 `C3DSPRINGBUILD`를 실행한다. 예제는 `C3DSPRINGPREP`, 조건에 맞는 사용자 도면은 `C3DSPRINGSET`으로 등록한다.
4. `CMOVE`에서 하늘색 캠의 오른쪽 끝을 잡고 좌우 화살표로 여러 바퀴 회전한다. 초록색 팔로워는 하강 구간에도 접촉한다. Enter와 좌클릭으로 확정하고 Esc로 취소한다. `C3DRESULT`의 TURNS는 누적 회전 수다.

화면에 나타나는 스프링과 롤러의 회전선은 임시 표시다. 접촉을 유지하는 스프링의 운동을 계산하며 접촉력과 관성은 모델링하지 않는다. 기존 예제 16과 16B에서는 한쪽 접촉과 정지판 검사를 유지한다.

## AutoCAD 2022용 L27 R17 편심 캠과 팔로워의 곡면 접촉

[평면형 예제 16](samples/C3DEX16_CAM.dxf) · [롤러형 예제 16B](samples/C3DEX16B_ROLLER.dxf) · [시험 안내](samples/JOG_2022_R17.txt) · [구동 원리](MOTION_PLAN.md#r17-편심-캠과-팔로워의-곡면-접촉) · [실기 확인 항목](COLLISION_TESTS.md#r17-실기-확인-항목)

1. R17 ZIP 전체를 새 폴더에 풀고 OPEN으로 두 도면 중 하나를 연다. WCS 평면도에서 VS → R을 선택한다.
2. APPLOAD로 `C3D_Load_1_86_2_L27_R17.lsp`만 불러온 뒤 JOG와 COLLISION이 모두 READY인지 확인한다.
3. `C3DCAMTEST`로 32개 가상 검사를 실행한다. `C3DCAMPREP`으로 원본 예제의 PIN과 SLIDER를 등록한다. 빈 mm 도면에서 직접 만들 때는 먼저 `C3DCAMBUILD`를 실행한다.
4. `CMOVE`로 하늘색 캠의 오른쪽 가장자리를 선택하고 오른쪽 화살표로 회전한다. 상단에서 확정한 뒤 다시 `CMOVE`로 초록색 팔로워를 내리면 캠이 역회전한다. Enter와 좌클릭은 확정, Esc는 취소다.

두 예제 모두 상승 구간의 한쪽 접촉을 계산한다. 평면형은 원통과 평면, 롤러형은 평행한 두 원통 사이의 접촉을 사용한다. 같은 배치의 사용자 도면은 `C3DCAMSET`으로 등록할 수 있다.

## AutoCAD 2022용 L27 R16 레버 간 직접 접촉과 회전 연쇄 운동

[예제 15](samples/C3DEX15_LEVER.dxf) · [설치와 시험](samples/JOG_2022_R16.txt) · [운동 계산](MOTION_PLAN.md#r16-레버-간-직접-접촉과-회전-연쇄-운동) · [실기 확인 항목](COLLISION_TESTS.md#r16-실기-확인-항목)

1. `C3DMOVE_R16.zip` 전체를 새 폴더에 풀고 `OPEN`으로 예제 15를 연다. WCS 평면도에서 `VS → R`을 선택한다.
2. `APPLOAD`로 `C3D_Load_1_86_2_L27_R16.lsp` 하나를 불러온다. 같은 폴더의 코어가 자동으로 로드되고 JOG와 COLLISION 모두 READY가 표시되는지 확인한다.
3. `C3DLEVERTEST`로 가상 검사를 실행하고 `C3DLEVERPREP`로 세 회전축을 등록한다. `CMOVE`로 하늘색 A의 오른쪽 끝을 잡고 반시계 방향으로 돌린다. A가 초록색 B를 밀고 B가 보라색 C를 돌린다.
4. C가 정지판에 닿으면 Enter로 확정한다. 이어서 `CMOVE`로 C, B, A를 차례대로 시계 방향으로 돌려 초기 자세로 복귀한다. 매번 Enter로 확정한다. Esc는 이번 명령의 변경을 취소한다.

`C3DLEVERSET`을 사용하면 같은 구조의 도면 사본에서 A, B, C를 직접 선택할 수 있다. 시험 안내의 형상 조건을 참고한다.

## AutoCAD 2022용 L27 R15 회전·직선 복합 연쇄 운동

[예제 14](samples/C3DEX14_MIXED.dxf) · [설치와 시험](samples/JOG_2022_R15.txt) · [운동 계산](MOTION_PLAN.md#r15-회전직선-복합-연쇄-운동) · [실기 확인 항목](COLLISION_TESTS.md#r15-실기-확인-항목)

1. `C3DMOVE_R15.zip` 전체를 새 폴더에 푼다. `OPEN`으로 예제 14 원본을 열고 WCS 평면도에서 `VS → R`을 선택한다.
2. `APPLOAD`로 `C3D_Load_1_86_2_L27_R15.lsp` 한 개를 선택한다. 같은 폴더의 메인 리습이 로드되고 `JOG=READY / COLLISION=READY`가 표시되는지 확인한다.
3. `C3DMIXEDTEST`로 가상 검사 24건을 실행한다. `C3DMIXEDPREP`로 메이트 4개를 등록한다. 준비 명령은 On, 최소 간격 0 mm, 밀기 On을 설정한다.
4. `CMOVE`에서 하늘색 A의 오른쪽 끝을 잡고 반시계 방향으로 돌린다. 초록색 B가 올라가고 보라색 C가 회전한 뒤 노란색 D가 올라간다. 위쪽 판에 닿으면 Enter로 확정한다.
5. 같은 도면에서 D를 아래로 구동해 C를 수평으로 만든다. 확정 후 B를 더 내리면 A도 수평이 된다. Esc는 이번 명령 시작 자세로 복귀한다.

`C3DMIXEDSET`으로 같은 구조의 사용자 도면을 등록할 수 있다. 등록 조건과 선택 순서는 시험 안내에 있다. 예제 07~13B의 기존 명령도 포함한다.

## AutoCAD 2022용 L27 R14 회전 레버와 슬라이더

[예제 13](samples/C3DEX13_ROTARY.dxf) · [예제 13B](samples/C3DEX13B_OFFSET.dxf) · [설치와 시험](samples/JOG_2022_R14.txt) · [실기 확인 항목](COLLISION_TESTS.md#r14-실기-확인-항목)

1. `C3DMOVE_R14.zip`을 새 폴더에 풀고 원본 예제 13을 `OPEN`으로 연다. `VS → R`을 선택한다.
2. `APPLOAD`로 `C3D_Load_1_86_2_L27_R14.lsp`를 불러온다. 같은 폴더의 메인 리습을 자동으로 찾는다. 입력 DLL 23과 새 충돌 DLL 8의 준비 상태를 확인한다.
3. `C3DROTARYTEST`로 가상 검사 24건을 실행한다. `C3DROTARYPREP`로 두 메이트를 등록한다. `CMOVE`로 레버 끝을 반시계 방향으로 돌린 후 Enter로 확정한다.
4. 다시 `CMOVE`로 슬라이더를 내려 레버를 되돌린다. Esc는 이번 명령의 시작 자세로 복귀한다.
5. 직접 만든 직육면체 기구와 예제 13B에서는 `C3DROTARYSET`으로 레버, 슬라이더 순서로 선택한다. 허용 형상과 좌표계는 설치 안내서에 정리했다.

## AutoCAD 2022용 L27 R13 다중 경로 합류

[예제 12](samples/C3DEX12_MERGE.dxf) · [설치와 시험](samples/JOG_2022_R13.txt) · [계산 방법](MOTION_PLAN.md#r13-다중-경로-합류와-복합-접촉) · [실기 확인 항목](COLLISION_TESTS.md#r13-실기-확인-항목)

1. `C3DMOVE_R13.zip`을 새 폴더에 전부 푼다. `OPEN`으로 `C3DEX12_MERGE.dxf`를 직접 열고 `VS → R`을 선택한다.
2. `APPLOAD`에서 `C3D_Load_1_86_2_L27_R13.lsp`를 선택한다. 같은 폴더의 메인 리습과 `native2022`의 기존 입력 DLL 23, 충돌 DLL 7을 사용한다. 로더가 `[C3D L27-R13] JOG=READY / COLLISION=READY`를 표시하면 준비된 것이다.
3. `C3DMERGETEST`로 가상 검사 24/24를 확인하고 원본 예제에서 `C3DMERGEPREP`를 한 번 실행한다. `CMOVE`로 하늘색 A를 오른쪽으로 민다.
4. B와 C가 동시에 D를 밀더라도 D의 이동은 한 번만 적용된다. D가 E를 위로 올리고 E가 정지판에 닿기 직전에 모든 부품이 멈춘다. Enter나 좌클릭으로 확정하고 `C3DRESULT`에서 `DRAG_COMMITTED`, `MERGE`, `MAX-FANIN 2`, `MAX-MOVING 5`, `COMMIT / PASS` 및 `PAIRS 15`를 확인한다.

예제 11은 사용자 실기에서 양쪽 부품의 동시 이동과 정지판 직전 확정을 확인했다. 예제 12의 사용자 실기 기록에서 두 경로 합류, 다섯 부품의 동시 이동, 최종 15쌍 검사와 자세 확정을 확인했다.

## AutoCAD 2022용 L27 R12A 분기 밀기

R12에서 `C3DBRANCHTEST`가 `consp nil`로 중단된 경우 두 방법 중 하나를 사용한다.

- **현재 도면만 수정** — R12가 준비된 도면에서 `APPLOAD`로 `C3D_BranchFix_R12A.lsp` 한 개를 불러오고 아래 3번부터 진행한다. 기존 제품 표시는 R12로 유지된다. 도면을 다시 열거나 R12 로더를 다시 실행하면 패치를 다시 불러와야 한다.
- **통합판 사용** — 아래 1번부터 진행한다. 통합판에는 패치가 포함되어 있다.

접촉 전이나 후퇴 중인 부품에 접촉 기록이 없어도 정지 부품으로 간섭 검사를 계속한다. 가상 검사에서 오류가 발생하면 명령창에 시험 항목과 계산 단계가 함께 표시된다.

[예제 11](samples/C3DEX11_BRANCH.dxf) · [계산 방법](MOTION_PLAN.md#r12-분기-접촉과-다중-방향-동시-밀기) · [실기 확인 항목](COLLISION_TESTS.md#r12-실기-확인-항목)

1. AutoCAD를 종료하고 `C3DMOVE_R12A.zip` 전체를 새 폴더에 푼다. AutoCAD 2022 x64에서 `OPEN`으로 `C3DEX11_BRANCH.dxf`를 직접 열고 평면도에서 `VS → R`을 고른다.
2. `APPLOAD`에서 `C3D_Load_1_86_2_L27_R12A.lsp`를 선택한다. 로더가 같은 폴더의 코어와 `native2022`의 입력 DLL 23, 충돌 DLL 7을 확인한다. 준비 결과는 `JOG=READY / COLLISION=READY`다.
3. `C3DBRANCHTEST`로 가상 검사 16/16을 확인한다. 예제 11에서 `C3DBRANCHPREP`를 한 번 실행한 후 `CMOVE`에서 하늘색 A를 선택하고 오른쪽으로 민다. A.X=10 mm부터 위아래로 두 부품이 벌어지고 X=16 mm 직전에 전부 멈춘다.
4. Enter 또는 좌클릭으로 확정하고 `C3DRESULT`에서 `DRAG_COMMITTED`, `TYPE=BRANCH`, `MAX-FANOUT=2`, `MAX-MOVING=3`과 `COMMIT / PASS`를 확인한다. Esc로 이번 이동을 취소할 수 있다.

접촉이 동시에 발생하거나 시간차가 있어도 개별 방향과 거리비를 계산한다. 하나의 부품에 여러 경로가 동시에 도달하는 경우와 분기 사이의 간섭을 배제할 수 없는 경우에는 이동을 보류한다. 예제 10은 AutoCAD 2022 실기에서 양쪽 경사면을 통한 순차 밀기와 정지판 직전 확정을 확인했다. 예제 11은 AutoCAD 2022에서 분기 밀기 22프레임과 최종 6쌍 검사 통과를 확인했다.

## AutoCAD 2022용 L27 R11 서로 다른 축의 연쇄 밀기

[예제 10](samples/C3DEX10_RELAY.dxf) · [설치와 시험](samples/JOG_2022_R11.txt) · [접촉 계산](MOTION_PLAN.md#r11-서로-다른-축을-잇는-연쇄-밀기) · [실기 확인 항목](COLLISION_TESTS.md#r11-실기-확인-항목)

1. AutoCAD를 종료하고 `C3DMOVE_R11.zip` 전체를 새 폴더에 푼다. AutoCAD 2022 x64에서 `OPEN`으로 `C3DEX10_RELAY.dxf`를 직접 열고 평면도에서 `VS → R`을 고른다.
2. `APPLOAD`에서 `C3D_Load_1_86_2_L27_R11.lsp` 하나를 선택한다. 같은 폴더의 코어와 `native2022`의 입력 DLL 22, 충돌 DLL 7을 불러온다. `JOG=READY / COLLISION=READY`를 확인한다.
3. `C3DRELAYTEST`로 가상 검사 16/16을 확인하고 `C3DRELAYPREP`로 세 부품을 등록한다. `CMOVE`에서 하늘색 쐐기를 오른쪽으로 밀면 X=10 mm부터 초록색 부품이 올라가고 X=16 mm부터 보라색 부품도 이동한다. X=22 mm 직전에 정지한다.
4. Enter나 좌클릭으로 확정한 뒤 `C3DRESULT`에서 `DRAG_COMMITTED`, `TYPE=RELAY`, `MAX-MOVING=3`, `COMMIT / PASS`를 확인한다. Esc는 이번 이동을 취소한다.

독립 WORLD 슬라이더 3~16개를 한 경로로 연결한다. `C3DPUSH On`, `C3DCOLLISION On`, 최소 간격 0에서 접촉을 전달한다. 회전과 분기 접촉은 지원하지 않는다. 모의 호스트와 예제 솔리드 형상을 오프라인으로 검증했다. AutoCAD 2022에서 실제 동작은 확인이 필요하다.

## AutoCAD 2022용 L27 R10A 미리보기 외곽선

[실행 안내](samples/JOG_2022_R10A.txt) · [경사면 예제](samples/C3DEX09_WEDGE.dxf) · [덮개 예제](samples/C3DEX06_COVER.dxf) · [실기 확인 항목](COLLISION_TESTS.md#r10a-실기-확인-항목)

`C3DMOVE_R10A.zip`을 새 폴더에 풀고 예제 09를 직접 연다. `APPLOAD`에서 `C3D_Load_1_86_2_L27_R10A.lsp`를 선택한다. 로더가 같은 폴더의 코어와 `native2022`의 입력 DLL 21, 충돌 DLL 7을 확인한다. `VS → R`, `C3DWEDGEPREP`, `CMOVE` 순서로 진행한다.

솔리드의 실제 모서리에 밝은 실선과 어두운 테두리를 표시한다. 빨간색 경고에서도 경사면을 따라 모서리를 그린다. 예제 06에서는 `C3DMOVEPREP`로 준비하고 덮개 아래에서의 가림을 확인한다. 지원 범위와 표시 한도는 [입력 DLL 설명](jog/README.md#r10a-미리보기-외곽선)에 정리했다.

## AutoCAD 2022용 L27 R10 경사면 밀기

[예제 09 쐐기와 슬라이더](samples/C3DEX09_WEDGE.dxf) · [설치와 조작](samples/JOG_2022_R10.txt) · [실기 확인 항목](COLLISION_TESTS.md#r10-실기-확인-항목) · [접촉 계산](MOTION_PLAN.md#r10-서로-다른-축과-경사면)

1. AutoCAD를 종료하고 `C3DMOVE_R10.zip` 전체를 새 폴더에 푼다. AutoCAD 2022 x64에서 `OPEN`으로 `C3DEX09_WEDGE.dxf`를 열고 평면도에서 `VS → R`을 고른다.
2. `APPLOAD`로 `C3D_Load_1_86_2_L27_R10.lsp`를 불러온다. 로더가 같은 폴더의 코어와 `native2022`의 입력 DLL 20, 충돌 DLL 7을 확인한다. `JOG=READY / COLLISION=READY`가 표시돼야 한다.
3. `C3DWEDGETEST`로 가상 검사 14/14를 확인하고 `C3DWEDGEPREP`로 예제의 실제 형상과 두 독립 WORLD 슬라이더를 준비한다.
4. `CMOVE`에서 하늘색 쐐기를 선택해 오른쪽으로 민다. X=10 mm에서 처음 접촉한다. 이후 2 mm 밀 때마다 초록색 부품이 1 mm 올라간다. 정지판 앞에서 두 부품의 삽입점은 각각 약 (20,0,0), (22,15,0)이다. Enter나 왼쪽 클릭으로 확정하고 Esc로 이번 이동을 취소한다.
5. 확정 직후 `C3DRESULT`에서 `DRAG_COMMITTED`, `PUSH`의 `TYPE=WEDGE`, `LAST-CHECK`의 `COMMIT / PASS`를 확인한다.

R10 경사면 운동은 서로 다른 축의 두 부품을 지원한다. 일반 도면에서 `C3DGREL → SetupAll`로 독립 WORLD 슬라이더 둘을 함께 준비하고 `C3DPUSH → ON`, `C3DCOLLISION → On → 0`을 선택한다. 평행축의 직육면체 밀기도 지원한다. R10의 AutoCAD 2022 실기 기록에서 경사면 밀기, 상단 정지, 후퇴와 취소 복구를 확인했다. 자세 확정은 추가 확인이 필요하다.

## AutoCAD 2022용 L27 R9 연쇄 밀기

[예제 08 연쇄 밀기](samples/C3DEX08_CHAIN.dxf) · [설치와 조작](samples/JOG_2022_R9.txt) · [실기 확인 항목](COLLISION_TESTS.md#r9-실기-확인-항목) · [접촉 순서 계산](MOTION_PLAN.md#r9-다중-부품-연쇄-밀기)

1. 새 폴더에 `C3DMOVE_R9.zip` 전체를 풀고 `OPEN`으로 `C3DEX08_CHAIN.dxf`를 직접 연다. 평면도에서 `VS → R`을 고른다.
2. `APPLOAD`로 `C3D_Load_1_86_2_L27_R9.lsp`를 불러온다. 같은 폴더의 코어와 `native2022`의 입력 DLL 19, 충돌 DLL 6을 사용한다. `JOG=READY / COLLISION=READY`를 확인한다.
3. `C3DCHAINTEST`의 가상 검사 16/16을 확인하고 `C3DCHAINPREP`를 한 번 실행한다. 예제의 독립 WORLD 슬라이더 세 개와 밀기 설정을 준비한다.
4. `CMOVE`에서 하늘색 A를 오른쪽으로 민다. X=10 mm부터 초록색 B가, X=20 mm부터 보라색 C가 합류한다. 주황색 벽 앞에서 세 삽입점 X가 약 30·40·50 mm가 된다. 후퇴하면 A만 돌아온다. Enter 또는 왼쪽 클릭은 표시 자세를 확정하고 Esc는 이번 이동을 취소한다.
5. 확정 직후 `C3DRESULT`에서 `DRAG_COMMITTED`와 `LAST-CHECK`의 `COMMIT / PASS`를 확인한다. 세 부품이 함께 이동했다면 `PUSH`의 `MAX-MOVING`이 3이며 `CHAIN-FRAMES`가 1 이상이다.

R9에서는 평행한 독립 WORLD 슬라이더 2~16개를 지원한다. 각 블록에는 WCS 축에 맞는 직육면체 솔리드 하나가 필요하다. 일반 도면에서 `C3DGREL → SetupAll`로 함께 준비한 다음 `C3DPUSH → ON`, `C3DCOLLISION → On → 0`을 선택한다. 양의 최소 간격, Frame과 Off에서는 밀기가 작동하지 않는다. 예제 07의 두 부품 구동은 `C3DPUSHPREP`로 시험한다.

AutoCAD 2022에서 예제 08의 마우스 연쇄 밀기와 벽 앞 정지, 세 부품의 자세 확정을 확인했다. [실기 기록과 남은 시험](COLLISION_TESTS.md#r9-실기-확인-항목)에 정지 좌표와 검사 결과를 기록했다.

## AutoCAD 2022용 L27 R8 시험판

[설치와 조작 안내](samples/JOG_2022_R8.txt) · [예제 07](samples/C3DEX07_PUSH.dxf) · [시험 항목](COLLISION_TESTS.md#r8-실기-확인-항목) · [계산 방식](MOTION_PLAN.md)

평행한 두 WORLD 슬라이더가 면으로 접촉하면 선택한 부품이 상대 부품을 민다. 후퇴할 때는 상대 부품이 그 위치에 남는다. 기본 설정에서 밀기는 꺼져 있다. 기존 조립체의 연동 관계는 바꾸지 않는다.

1. 새 폴더에 `C3DMOVE_R8.zip` 전체를 풀고 `C3DEX07_PUSH.dxf`를 직접 연다. 평면도에서 `VS → R`을 선택한다.
2. `APPLOAD`에서 `C3D_Load_1_86_2_L27_R8.lsp`만 선택한다. 같은 폴더의 코어와 입력 DLL 18, 충돌 DLL 6이 필요하다. `JOG=READY / COLLISION=READY`를 확인한다.
3. `C3DPUSHTEST`로 가상 사례 11개를 확인한다. 원본 예제 07에서 `C3DPUSHPREP`를 한 번 실행하면 두 슬라이더를 등록하고 `C3DCOLLISION On`, 최소 간격 0, `C3DPUSH ON`으로 설정한다.
4. `CMOVE`에서 하늘색 부품을 선택하고 오른쪽으로 이동한다. 시작점에서 10 mm 이동하면 초록색 부품과 접촉한다. 이후 함께 이동하다가 주황색 벽 앞에 멈춘다. Enter 또는 왼쪽 클릭으로 두 자세를 확정한다. Esc는 이번 이동을 취소한다.

현재 지원 범위는 독립적으로 등록된 평행 WORLD 슬라이더 두 개와 각각 WCS 축에 맞는 직육면체 솔리드 하나다. 양의 최소 간격이 있으면 밀지 않는다. 일반 조립체의 두 그룹을 함께 준비할 때는 `C3DGREL → SetupAll`을 사용한 다음 `C3DPUSH → ON`, `C3DCOLLISION → On → 0`을 선택한다. 다른 도면으로 설정을 옮기지 않는다. 회전 운동과 연쇄 밀기는 지원하지 않는다.

AutoCAD 2022에서 예제 07의 마우스 밀기, 고정 벽 앞 정지, 두 부품 자세 확정을 확인했다. [실기 기록과 남은 시험](COLLISION_TESTS.md#r8-실기-확인-항목)에서 마지막 단계의 이동량과 전체 밀기 횟수를 확인할 수 있다.

## AutoCAD 2022용 L27 R7 시험판

[설치와 조작 안내](samples/JOG_2022_R7.txt) · [실기 확인 항목](COLLISION_TESTS.md#r7-실기-확인-항목) · [정지 위치 계산](MOTION_PLAN.md) · `C3DMOVE-L27-Jog2022-R7.zip`

**R7은 단일 WORLD 슬라이더가 고정 장애물에 접근할 때 설정한 최소 간격 직전까지 이동 거리를 조절한다.** 예제 01의 시작 간격은 10 mm다. `On`에서 최소 간격을 2 mm로 두면 오른쪽 벽에 접근할 때 삽입점의 목표 범위는 **7.999 mm ≤ X < 8 mm**다.

1. AutoCAD를 종료하고 ZIP 전체를 새 폴더에 푼다. `native2022`의 `C3D_JogInput_17.dll`과 `C3D_Collision_5.dll`을 함께 사용한다.
2. `C3DEX01_SLIDER.dxf`를 열고 `VS → R`을 선택한다. `APPLOAD`에서 `C3D_Load_1_86_2_L27_R7.lsp`만 고르면 같은 폴더의 코어가 자동으로 로드된다. `[C3D L27-R7] JOG=READY / COLLISION=READY`를 확인한다.
3. `C3DBISECTTEST`로 도면을 편집하지 않고 가상 사례를 검사한다. 실제 이동은 `C3DMOVEPREP`로 준비한 뒤 `CMOVE`에서 마우스나 →로 벽에 접근해 확인한다.
4. 주황색 십자가가 보이면 방향키를 놓는다. Enter를 눌렀다 놓거나 왼쪽 버튼을 클릭하면 마지막 허용 자세를 재검사해 확정한다. ←로 후퇴할 수 있고 Ctrl은 미세 이동, Esc는 이번 이동 취소다.
5. `C3DRESULT`의 `COLLISION-HOLD`에서 `BISECTION`을 확인한다. `STATUS=CLIPPED`는 이동 거리를 줄여 허용 위치를 찾았다는 뜻이다. 도면 반영 여부는 최상위 `STATUS`와 블록 삽입점으로 확인한다.

최소 간격 0도 지원한다. 속도 제한을 적용한 한 단계가 막히면 마지막 허용 위치부터 각 후보까지 전체 이동 구간의 경계 상자를 검사해 허용 범위를 좁힌다. 탐색 허용오차는 0.001 도면 단위다. 복잡한 형상은 실제 표면이 닿기 전에 멈출 수 있다. 다른 기구와 `Frame`, `Off`의 동작은 유지한다. 밀기는 R8부터 지원한다.

사용자의 [AutoCAD 2022 시험 기록](COLLISION_TESTS.md#r7-실기-확인-항목)에서 가상 검사 9/9 통과와 예제 01의 마우스 이동을 확인했다. `On`에서 최소 간격 2 mm로 접근했을 때 이분법으로 이동량을 줄이고 최종 재검사를 통과해 자세를 확정했다. 최종 삽입점 X는 별도 측정이 필요하다.

## AutoCAD 2022용 L27 R6C 시험판

[설치와 조작 안내](samples/JOG_2022_R6C.txt) · [실기 확인 항목](COLLISION_TESTS.md#r6c-실기-확인-항목) · `C3DMOVE-L27-Jog2022-R6C.zip`

**부품을 선택해 미리보기가 시작되면 Enter를 눌렀다 놓거나 왼쪽 버튼을 클릭해 확정한다.** 일반 Enter와 숫자 키패드 Enter 모두 사용할 수 있다. 주황색 경고가 보일 때도 후퇴할 필요가 없다. 마지막으로 허용되어 화면에 표시된 자세를 다시 검사하고 통과한 경우에만 도면에 반영한다. 차단된 요청은 적용하지 않는다.

| CMOVE 중 조작 | 동작 |
|---|---|
| 부품 선택 전에 Enter | 선택을 취소한다. |
| 미리보기 중 Esc | 이번 이동을 취소하고 시작 위치로 돌아간다. |
| 미리보기 중 오른쪽 버튼 | 누르는 동안 잠시 멈춘다. 놓은 뒤 이동을 계속할 수 있다. |
| ← 또는 → | 해당 방향으로 이동한다. Shift는 저속, Ctrl은 미세 이동이다. |
| Shift와 휠 버튼을 함께 누르고 드래그 | 시점을 회전한다. 둘 다 놓으면 이동을 재개한다. |

1. AutoCAD를 종료한 뒤 ZIP 전체를 새 폴더에 푼다. 입력 모듈은 `native2022/C3D_JogInput_16.dll`이며 충돌 검사 모듈은 `native2022/C3D_Collision_5.dll`이다.
2. `C3DEX01_SLIDER.dxf`를 열고 `VS → R`로 실제 스타일을 선택한다. `APPLOAD`에서 `C3D_Load_1_86_2_L27_R6C.lsp` 하나만 고른다. 로더가 같은 폴더의 코어를 확인해 불러온다.
3. `[C3D L27-R6C] JOG=READY / COLLISION=READY`를 확인하고 `C3DMOVEPREP`를 실행한다. `CMOVE`로 하늘색 블록을 선택해 벽에 접근한다. 주황색 십자가가 보이면 방향키를 놓고 후퇴 없이 Enter를 눌렀다 놓는다.
4. 다음 이동 전에 `C3DRESULT`로 결과를 확인한다. 실제로 움직인 블록이 확정되면 `STATUS`는 `DRAG_COMMITTED`다. `COLLISION-HOLD`에는 앞서 거절된 요청의 `BOUND_HOLD`가 남을 수 있다. Enter와 왼쪽 클릭은 모두 `LAST-EVENT`에 `CLICK`으로 기록된다.

Alt만 누르면 확정을 보류하고, 다른 창으로 포커스가 넘어가면 안전을 위해 이동을 취소한다. 정지 시험 `C3DALERTDEMO`의 Enter는 그대로 화면 전환과 종료에 사용한다. 사용자가 실제 AutoCAD 2022에서 R6C의 Enter 확정과 Esc 취소를 확인했다.

## AutoCAD 2022용 L27 R6B 시험판

[설치와 시험 순서](samples/JOG_2022_R6B.txt) · `C3DMOVE-L27-Jog2022-R6B.zip`

**R6B부터 최종 배포 전까지 모든 시험판은 같은 폴더의 코어를 자동 로드한다.** 로더와 코어를 분리하고 사용자는 `APPLOAD`에서 로더 하나만 선택한다. `loader_location.py`가 버전별로 정확한 파일명과 로더 크기를 `src/loader_location.lsp`에 넣는다. 시험판 생성 시 `samples/package_jog.py`가 위치 탐색 코드의 포함 여부를 검사한다.

- 현재 프로필의 APPLOAD 폴더, 동봉한 예제 01·06의 도면 폴더, 정확한 로더 파일명의 검색 결과에서 해당 버전의 로더를 찾는다. 프로필은 읽기만 하며 AutoCAD 신뢰 설정을 변경하지 않는다. 단일 후보가 없으면 로더 파일만 지정받는다.
- 선택한 로더와 같은 폴더에 있는 코어의 이름, 크기, 버전, 줄 수 및 끝 표식을 기존과 같이 확인한다. 일치하지 않으면 중단한다. 코어 파일명만으로 다른 경로를 검색하지 않는다. 이 절차는 버전 혼용을 막는 용도다.
- 입력 DLL 15는 방향키를 누르고 있을 때 연속으로 포커스가 끊긴 경우와 키를 놓아 입력값이 0이 된 경우를 처리한다. `C3DRESULT`의 `PAUSE-COUNTS`로 원인별 횟수를 확인한다. 사용자가 실제 AutoCAD 2022에서 코어 자동 로드와 좌우 방향키 이동을 확인했다. R6B에서 주황색 경고 중 Enter로 이동이 취소된 것은 이 버전의 입력 설정에 따른 동작이다.

## AutoCAD 2022용 L27 R6A 시험판

[설치와 화살표 시험](samples/JOG_2022_R6A.txt) · `C3DMOVE-L27-Jog2022-R6A.zip`

R6 실기에서는 Frame의 노란 마름모와 십자가가 확인됐다. 화살표만 눌러도 이동이 즉시 취소됐으며 문자창에 `CANCEL FOCUS_LOST`가 두 번 기록됐다. 어느 입력 창이 포커스를 가져갔는지는 확인되지 않았다.

R6A는 입력 DLL 14로 도면 내부 포커스 변화를 처리한다. CMOVE 동안만 양수인 DYNMODE를 일시 중지하고 복원을 확인한다. 포커스가 돌아왔을 때 같은 방향키 상태를 다시 확인하고 기준점을 갱신한 뒤에만 이동한다. 이전의 충돌 DLL 5와 경고 표시 코드를 유지한다. 실기 두 차례에서 `FOCUS_LOST_CONTROL`이 기록됐다.

## AutoCAD 2022용 L27 R6 시험판

[설치와 시험 순서](samples/JOG_2022_R6.txt) · [R7 경계 탐색과 R8 접촉 처리](MOTION_PLAN.md) · `C3DMOVE-L27-Jog2022-R6.zip`

R5 실기에서 사용자는 정지 시험 2/2의 노란색을 확인했지만 실제 이동에서는 보지 못했다. 벽과 떨어진 상태에서 좌우 화살표 입력으로 명령이 끝났고 이번 종료 문구는 확인되지 않았다.

1. `C3DEX01_SLIDER.dxf`를 열고 `VS → R`, `APPLOAD → C3D_Load_1_86_2_L27_R6.lsp` 순으로 실행한다. 두 모듈이 READY이면 `C3DMOVEPREP`로 예제를 준비한다.
2. `CMOVE`로 블록을 선택한 뒤 마우스 버튼을 놓고 벽과 떨어진 상태에서 왼쪽, 오른쪽 화살표를 번갈아 시험한다. Esc로 복귀한다. 추가 키와 도면 내부 포커스 전환은 입력을 놓을 때까지 이동을 보류한다. 실제 포커스 이탈은 취소한다.
3. `C3DCOLLISION → Frame`에서 마우스로 벽 안쪽까지 약 1 mm 겹치는 위치를 요청한다. 한 단계의 이동이 접촉에 걸리더라도 단일 WORLD 슬라이더에서 요청 위치의 체적 간섭을 확인하면 그 예상 위치를 노란색 마름모로 표시한다. 이동과 확정은 마지막 허용 위치만 사용한다. 시험 뒤 `C3DCOLLISION → ON → 2`로 복원한다.

R6 실기에서 Frame의 노란 마름모와 십자가를 확인했다. 방향키 사용 중 `FOCUS_LOST`가 기록됐다. [검증 항목](COLLISION_TESTS.md#r6-실기-확인-항목)을 참고한다.

## AutoCAD 2022용 L27 R5 시험판

[설치 및 경고 표시 시험](samples/JOG_2022_R5.txt) · `C3DMOVE-L27-Jog2022-R5.zip`

원본 `C3DEX01_SLIDER.dxf`를 직접 열고 `VS` → `R`을 설정한다. `APPLOAD`로 `C3D_Load_1_86_2_L27_R5.lsp`를 불러온 뒤 같은 폴더의 R5 코어를 고른다. `[C3D L27-R5] JOG=READY / COLLISION=READY`가 나오면 아래 순서로 확인한다.

1. `C3DALERTDEMO`를 실행한다. 주황색 간격 경고와 노란색 겹침 구역을 Enter로 넘겨 볼 수 있다. 명령은 원본 예제 01에서만 동작하며 메이트 등록이나 도면 편집 없이 그래픽만 임시로 표시한다.
2. `C3DMOVEPREP` → `C3DCOLLISION` → `Frame` → `CMOVE`로 벽에 접근한다. 차단 뒤 후퇴와 클릭 확정 또는 Esc 취소를 확인한다. 시험 후 `C3DCOLLISION` → `ON` → `2`로 복원한다.

미리보기 전용 `C3D_CI22_PREVIEW_4`는 체적 하한으로 간섭이 증명되면 노란색 표시를 요청한다. 경계가 거의 닿거나 두 솔리드가 각 경계 상자를 거의 채우면서 체적 증명이 불충분하면 모델러 호출을 피하고 주황색으로 보류한다. 다른 형상은 복제본을 비교한다. 이때 `CheckInterference`에서 `GeneralModelingFailure`가 발생하면 복제본 정리와 읽기 트랜잭션 종료까지 성공한 경우에만 후보를 보류하고 이동 명령을 유지한다. 다음 허용 위치까지 동일한 쌍의 반복 실패를 막는다. 확정 전 검사와 정지 검사는 기존의 엄격한 `PAIR` 경로를 사용한다. [실기 확인 항목](COLLISION_TESTS.md#r5-실기-확인-항목)을 참고한다.

## AutoCAD 2022용 L27 R4 시험판

[설치 및 두 가지 경고 시험](samples/JOG_2022_R4.txt) · `C3DMOVE-L27-Jog2022-R4.zip`

`C3DEX01_SLIDER.dxf`를 직접 열고 `VS` → `R`로 설정한다. `APPLOAD`로 `C3D_Load_1_86_2_L27_R4.lsp`를 불러온다. 같은 폴더의 R4 코어를 선택하고 `[C3D L27-R4] JOG=READY / COLLISION=READY`가 나오면 `C3DMOVEPREP` → `CMOVE`를 실행한다.

| 임시 표시 | 의미 |
|---|---|
| 빨간색 솔리드와 외곽선 | 이동을 막은 첫 번째 쌍. 움직이는 부품은 마지막 허용 위치에서 강조한다. |
| 주황색 상자와 십자선 | `BOUND_HOLD`로 보류한 간격 또는 이동 구간. 체적 간섭은 미확정이다. |
| 노란색 상자와 십자선 | `INTERFERENCE`로 체적 간섭을 확인한 이동 후보의 추정 구역. |

위치 표시는 해당 솔리드의 세계 좌표 경계 상자로 계산한다. 실제 교차 체적과 접촉면을 측정하지 않는다. 강조용 복제본을 조금 키워 표면 깜빡임을 줄인다. 다음 허용 위치가 표시되거나 이동이 종료되면 강조가 사라진다. `C3DRESULT`의 `COLLISION-HOLD`에는 마지막 보류 사유, 두 경로, 표시 상태와 추정 범위가 남는다. 정지 검사 및 Off 모드의 동작은 그대로다.

R4는 입력 DLL 11을 사용한다. 로더는 12개 전용 함수와 빌드 식별자를 확인한다. 사용자가 AutoCAD 2022에서 On의 두 빨간색 부품과 주황색 경고를 확인했다. Frame에서 모델링 오류 18026이 발생해 R5에서 미리보기 판정을 분리했다.

## AutoCAD 2022용 L27 R3 시험판

[설치 및 예제 시험 순서](samples/JOG_2022_R3.txt) · `C3DMOVE-L27-Jog2022-R3.zip`

1. ZIP 전체를 새 폴더에 풀고 `OPEN`으로 `C3DEX06_COVER.dxf`를 연다. 실제 스타일(`VS` → `R`)로 바꾼다.
2. `APPLOAD`로 `C3D_Load_1_86_2_L27_R3.lsp`를 불러온다. 코어를 물으면 같은 폴더의 `C3D_Core_1_86_2_L27_R3.lsp`를 고른다. 예제 명령과 두 DLL이 포함돼 있다.
3. `[C3D L27-R3] JOG=READY / COLLISION=READY`를 확인한 뒤 `C3DMOVEPREP`를 실행한다. 열린 Undo 그룹이 있으면 원본 예제에서만 `End`로 그룹 하나를 닫을 수 있다. Enter 또는 `Cancel`은 기존 그룹을 그대로 두고 준비를 중단한다.
4. 준비 결과가 `READY`이면 `CMOVE`에서 하늘색 블록을 선택한다. 덮개 아래로 이동한 뒤 Shift와 가운데 버튼을 누른 채 드래그한다. 두 버튼을 모두 놓으면 시점과 마지막 표시 위치를 검증하고 이동을 재개한다. 이동 복제본은 모델과 같은 깊이 처리를 사용하며, 원본은 확정 전까지 시작 위치에 남는다.

R2 실기에서는 정지 검사만 통과했고 `C3D_JOG_ORBIT_R2` 등록과 열린 Undo 그룹에서 이동이 막혔다. R3는 이전 입력 DLL과 구분되는 `C3D_JogInput_10.dll`과 새 함수명 11개를 사용한다. 로더가 빌드 식별자와 모든 함수의 등록 여부를 확인한다.

**AutoCAD 2022 실기 결과** — 사용자가 R3에서 두 모듈의 `READY` 표시와 예제 06의 미리보기 가림, 시점 회전 중 이동 명령 유지, 이동 확정, 원위치 복귀를 확인했다. 이후 [예제 01 시험](COLLISION_TESTS.md#r3-실기-확인-항목)에서 충돌 차단, 후퇴, 이동 확정도 확인했다.

## 이전 R1·R2 시험 기록

사용자가 R1의 예제 01에서 실제 `CMOVE`가 최소 간격 2를 적용해 `BOUND_HOLD`를 반환한 기록을 제공했다. Shift와 가운데 버튼으로 회전하려고 할 때 명령이 종료됐다. 취소 시 한 차례 복구 검증이 중단됐고 이후 명령 진입 때 열린 Undo 묶음을 닫았다는 기록도 있다. 어느 동작이 묶음을 열었는지는 확인되지 않았다.

`C3DMOVE-L27-Jog2022-R2.zip`은 Shift와 가운데 버튼을 누른 채 드래그하는 동안 이동을 멈추고 시점을 회전한다. 두 버튼을 놓은 뒤 원본 도면, 시점과 마지막 표시 순번을 다시 확인한다. 복제본은 원래 색과 장면의 깊이 처리를 따른다. 원본은 확정 전까지 시작 위치에 표시된다. [설치 및 두 도면의 시험 순서](samples/JOG_2022_R2.txt)를 참고한다.

R2 ZIP에는 회전 함수가 포함됐다. R1과 입력 DLL의 파일명 및 열 개 함수명이 같아서 어느 파일이 실제로 등록됐는지는 문자창만으로 알 수 없다.

## 기본 배포판의 AutoCAD 2022 설치와 첫 실행

1. ZIP을 새 폴더에 푼다. 정지 검사는 입력 DLL 없이 실행할 수 있다. `CMOVE` 구동도 시험하려면 기존 배포본에서 **2022용** `C3D_JogInput_9.dll`만 복사해 `native2022` 폴더에 둔다. 새 검사 모듈 `C3D_Collision_3.dll`은 이미 들어 있다. 이전 코어와 로더는 그대로 보관한다.
2. 새 빈 도면에서 `APPLOAD`로 `C3D_Load_1_86_2_L27.lsp`를 연다. 파일을 물으면 같은 폴더의 `C3D_Core_1_86_2_L27.lsp`를 선택한다. 로더가 두 DLL을 불러온다. AutoCAD 보안 설정을 유지하고 신뢰할 수 있는 위치에서 실행한다.
3. `C3DLOADSTATUS`에서 `REVISION=27`, `CORE=READY`, `COLLISION-DLL=READY`를 확인한다. `CMOVE`에는 `JOG=READY`도 필요하다. 검사 DLL만 로드되지 않았다면 `NETLOAD`로 `native2022/C3D_Collision_3.dll`을 불러온 뒤 로더를 다시 실행한다.
4. `C3DCOLLISIONTEST`를 실행한다. 임시 상자 두 개가 떨어졌을 때와 겹쳤을 때의 판정을 확인한다. `PASS` 이후 [실제 도면 시험](COLLISION_TESTS.md)의 슬라이더와 벽으로 동작을 확인한다.
5. 모형 탭의 세계 좌표계에서 `C3DBOXDEMO`를 실행한다. 이 명령은 새 빈 도면에 한 변이 10인 3D 솔리드 상자 두 개를 만들고 자동으로 검사한다. **도면에 상자 두 개가 남는다.** 예상 결과는 `INTERFERENCE / VOLUME_BOUND`다.
6. 선택 사항으로, 두 상자를 원래 위치에 둔 채 `APPLOAD`로 별도 배포 파일 `C3D_DragTest_L27.lsp`를 불러오고 `C3DDRAGTEST`를 실행한다. Jog DLL 없이 [가상 이동 비교 절차](COLLISION_TESTS.md)에 따라 `On`과 `Frame`의 판정을 대화상자에서 비교할 수 있다. 도면은 변경되지 않는다.
7. 실제 이동은 [슬라이더와 벽 시험](COLLISION_TESTS.md)용 도면에서 메이트를 등록하고 `C3DCOLLISION` → `On` → 최소 간격 `0` → `CMOVE` 순서로 시작한다. 이동이 보류되면 반대로 움직이거나 Esc로 취소한다. 클릭하면 마지막으로 표시된 자세를 재검사하고 반영한다.

검사 DLL은 AutoCAD 2022 x64 전용이다. 구버전에서 2022 강제 종료 이력이 있는 경로 검사기를 계속 차단한다. 새 DLL은 AutoCAD .NET API로 모형 공간을 읽고 도면에 등록하지 않은 솔리드 복제본에만 변환과 `CheckInterference`를 수행한다. 2022에서는 검사 실패 시 이전 검사기로 전환하지 않는다.

AutoCAD 2027은 기존 `native/C3D_JogInput_9.dll`을 쓰며, 솔리드 계산에는 별도 임시 ObjectDBX 데이터베이스를 사용한다. 2022용 DLL은 로드하지 않는다.

## AutoCAD 2022의 모델링 오류 18026 대응

L26에서 `SingleAssembly.dxf`를 분해하고 두 부품을 선택하자 `GeneralModelingFailure`로 판정이 보류됐다. 해당 메시지만으로 DXF와 모델링 엔진 중 어느 쪽이 원인인지 확정할 수 없다.

L27에서는 두 솔리드의 측정 체적과 배치 변환을 이용한다. 두 경계 상자가 공유하는 공간에서 각 상자 속 빈 공간을 모두 빼도 양의 체적이 남으면 두 솔리드는 겹친다. 이때만 `VOLUME_BOUND`를 표시한다. 솔리드 체적은 변환 행렬의 행렬식으로 보정한다. 좌표 오차를 고려해 상자 체적은 늘리고 교집합은 줄이며, 두 상자 합산 체적의 0.1%를 추가 여유로 남긴다. 표시되는 값은 간섭 여부이며 겹친 체적의 측정값은 제공하지 않는다.

이 방법으로 결론이 나지 않으면 복제본에서 `CheckInterference`를 수행한다. 실행 실패는 `HOLD`로 처리하며, 두 객체 경로와 실패 단계(`RESOLVE`, `CLONE`, `TRANSFORM`, `CHECK_INTERFERENCE` 등)를 남긴다.

## 가져온 조립품 검사 · AutoCAD 2022

도면 구성에 맞게 아래 명령 중 하나를 사용한다. 검사 중 부품은 이동하지 않는다.

| 검사 범위 | 실행 | 결과 |
|---|---|---|
| 선택한 블록 내부 및 선택한 부품 사이 | `C3DLOCALCHECK` → 블록 또는 솔리드를 하나 이상 선택 → Enter | 간격 0으로 서로 다른 솔리드의 체적 간섭을 검사한다. `LOCAL_CLEAR`는 선택 범위 안에서만 간섭이 없다는 뜻이다. |
| 선택한 부품과 모형 공간의 나머지 장애물, 선택한 부품 상호 간 | `C3DSAFETYCHECK` → 검사할 부품 선택 → Enter → 요청 간격 | 하나의 최상위 블록은 하나의 부품으로 취급한다. 같은 블록 안의 솔리드끼리는 비교하지 않는다. 검사할 수 없는 장애물은 `HOLD`로 표시한다. |

- `INTERFERENCE`는 간섭을 발견한 두 솔리드의 경로를 표시한다. 첫 간섭을 찾으면 비교를 마친다. `NO_PAIRS`는 비교할 쌍이 없다는 뜻이다. 예를 들어 두 부품이 각각 다른 블록이면 `C3DLOCALCHECK`에서 양쪽을 모두 선택한다.
- 통합 패키지에서 `Examples/Imported/SingleAssembly.dxf`를 직접 열고 `C3DLOCALCHECK`로 블록 하나를 선택한다. 한 블록에 두 솔리드가 있어 `INTERFERENCE`가 예상된다. 별도 부품인 `Examples/C3DEX02_OVERLAP.dxf`에서는 `C3DSAFETYCHECK`로 하늘색 블록 하나만 선택하고 간격 0을 입력한다.
- L25의 `UNSUPPORTED_BLOCK_OR_XREF`는 여러 원인을 묶어서 표시했다. L27에서는 `XREF` 계열은 외부 참조, `DYNAMIC_BLOCK`은 동적 블록, `INSERT_ATTRIBUTES`는 부착 속성, `INSERT_EXTENSION`은 확장 사전을 뜻한다. 표시된 경로에서 맨 앞 핸들이 최상위 객체다. 해당 객체가 검사 대상이면 별도 도면에서 로컬 정적 3D 솔리드로 준비한다. 실제 작업 도면을 분해할 필요는 없다.
- L27은 `C3D_Collision_3.dll`에서 새 함수 4개를 확인한다. 이전 DLL이 로드된 상태에서도 기존 함수만으로 준비가 완료되지는 않는다.

## 검사 방식

| 옵션 | 이동을 보류하는 조건 | 유의 사항 |
|---|---|---|
| `On` | 솔리드 간섭이 있거나 한 프레임 동안의 이동 경계 사이 거리가 설정한 간격 이하일 때 | 간격은 도면 단위다. 상자 경계가 겹치면 실제 형상이 떨어져 있어도 정지할 수 있다. |
| `Frame` | 표시할 자세에서 솔리드 간섭이 있거나 판정을 확인하지 못했을 때 | 끼워진 핀과 구멍처럼 경계가 항상 겹치는 조립체에 유용하다. 면 접촉이나 두 자세 사이의 얇은 장애물을 놓칠 수 있다. |
| `Off` | 기존 메이트 조건에 따른 제한만 적용 | 초기값이다. 설정은 도면 세션에만 유지한다. |

- `C3DSAFETYINFO`는 현재 설정을 표시한다. `C3DSAFETYCHECK`는 선택한 부품의 **현재 자세**를 다른 부품 및 장애물과 비교한다. 이 두 명령과 자체 시험은 Jog DLL 없이도 사용한다.
- `C3DRESULT`의 `COLLISION`은 적용한 모드, `LAST-CHECK`는 마지막 검사, `COLLISION-HOLD`는 마지막으로 차단된 자세의 원인과 객체 핸들 경로다. `INTERFERENCE`는 솔리드 간섭, `BOUND_HOLD`는 경계 또는 간격 미확인, `SOLID_UNRESOLVED`는 체적 판정 미확인을 뜻한다.
- 메이트가 연결된 부품끼리도 검사한다. 한 블록 내부의 솔리드끼리와 두 정지 부품끼리는 이동 검사에서 제외한다. 명령 시작 때 모형 공간을 읽고 미리보기 직전에 후보를 검사한다. 확정 요청 후에는 이동 전 원본을 다시 읽고 마지막 표시 자세의 검사 결과와 일치해야 이동을 반영한다.
- `On`은 두 자세 사이의 최단 나선 운동을 가정해 이동 범위를 계산한다. 임의의 다관절 기구가 실제로 지나가는 모든 경로, 정확한 접촉점 및 최소거리는 보장하지 않는다. `PATH-CHECKED`는 계속 nil이다. `CMATE` 정렬에는 이 설정이 적용되지 않는다.

## 지원 범위와 검증

2022에서는 일반 3D 솔리드와 정적 블록 안의 솔리드를 지원한다. 로컬 정적 익명 블록도 내부 객체를 모두 확인한다. 두께가 없는 LINE, ARC, CIRCLE, LWPOLYLINE, POINT, TEXT, 상수 ATTDEF와 MTEXT는 참고 객체로 세고 제외한다. 외부 참조, 동적 블록, 부착 속성, 확장 사전이 있는 삽입, 비균일 축척과 미러 삽입 등은 검사를 보류한다. 최상위 객체와 솔리드는 각각 256개, 탐색 깊이는 24단계다. 비교 대상은 4,096쌍까지다. C3DLOCALCHECK는 경계 상자 비교를 최대 32,640쌍까지 수행하고 정밀 검사 후보가 4,096쌍을 넘으면 보류한다. 솔리드가 많은 도면에서 체적 검사로 입력 반응이 느려질 수 있다.

**사용자가 AutoCAD 2022에서 L27의 `C3DMOTIONTEST`를 실행해 8개 항목 모두 통과했다.** 자체 시험과 원본 BOX 두 개의 정지 간섭도 확인했다. 가상 이동 시험에서는 두 상자로 접근, 간격 제한, 후퇴, 체적 간섭, 장애물 건너뛰기와 확정 전 재검사 결과를 확인했다.

`C3DDRAGTEST` 실기 화면에서 이동량 32를 요청했을 때 **`On`은 `BOUND_HOLD`로 6.0을 유지했고 `Frame`은 `PASS`로 32.0까지 이동했다.** `On`은 이동 구간에 벽이 있으면 마지막으로 허용된 위치를 유지한다. 따라서 6.0에서 요청하면 6.0에 남고, 시작 위치 0으로 돌아간 뒤 32를 요청하면 0에 남는다. `Frame`은 벽을 지난 도착 위치만 검사한다.

대화상자의 다른 조작과 오류가 발생했던 DXF의 재검증은 남아 있다. R1의 실제 `CMOVE`에서 이동 보류는 기록됐다. R3의 예제 01에서 차단과 후퇴, 확정이 확인됐다. 정지 위치의 수치와 확정 후 Undo 및 Redo는 별도 확인 항목이다.

오프라인 검사는 실제 조립한 L27의 AutoLISP 계산, 차단·확정 절차, 로더 및 DLL과 주고받는 데이터 형식을 대상으로 한다. CAD 및 입력 함수는 필요한 사례에 한해 대체 함수로 재현한다. [L24 검증 기록](AUTOCAD.md)과 [L27 시험 절차](COLLISION_TESTS.md)를 구분해 관리한다.

## 소스 저장소에서 재빌드

`release/`는 원본 L24 파일을 바이트 그대로 보관한다. `build.py`가 SHA-256과 수정 위치를 검증하고 `src/`의 코드를 합쳐 L27 코어 및 로더를 만든다. 오프라인 검사는 Python 3.12 표준 라이브러리로 실행한다. 2022 DLL을 빌드하려면 .NET SDK와 NuGet의 AutoCAD.NET.Core 24.1.51000 및 .NET Framework 4.8 참조 패키지가 필요하다.

```sh
python3 -B verify.py
dotnet build native -c Release
python3 -B build.py
```

배포 파일은 `dist/C3DMOVE-1.86.2-L27.zip`에 생성된다. AutoCAD 참조 어셈블리와 기존 Jog DLL은 배포하지 않는다.


별도 R7 시험판은 아래 순서로 만든다. `native-tests`, `jog-tests`, `jog-input-tests`, `jog-visual-tests`는 AutoCAD와 Windows 입력을 대체한 .NET 8 시험 프로젝트다. 배포 DLL에는 이 대체 코드를 넣지 않는다. 이전 R5 소스의 충돌 DLL 4 빌드 옵션은 `-p:CollisionR5=true`다. R6과 R7은 충돌 DLL 5를 사용한다.

```sh
dotnet build native -c Release -p:CollisionR6=true
dotnet run --project native-tests
dotnet run --project jog-tests
dotnet run --project jog-input-tests
dotnet run --project jog-visual-tests
dotnet build jog -c Release
python3 -B samples/package_jog.py
```

R8용 DLL과 시험 패키지는 다음 순서로 빌드한다. 기존 R7 배포 파일은 덮어쓰지 않는다.

```sh
python3 -B verify.py
dotnet run --project native-tests -p:CollisionR8=true
dotnet run --project jog-tests -p:JogR8=true
dotnet run --project jog-input-tests
dotnet run --project jog-visual-tests -p:JogR8=true
dotnet build native -c Release -p:CollisionR8=true
dotnet build jog -c Release -p:JogR8=true
python3 -B samples/make_push.py --verify-only
python3 -B samples/package_push.py
```

예제 형상 검증에는 ezdxf와 CadQuery가 필요하다. DXF를 열어 시험하는 사용자에게는 두 패키지가 필요하지 않다.

R11은 아래 명령으로 생성한다. 시험용 DXF는 저장소의 파일을 검증해 ZIP에 포함한다.

```sh
dotnet build native -c Release -p:CollisionR10=true
dotnet build jog -c Release -p:JogR11=true
dotnet run --project jog-tests -p:JogR11=true
dotnet run --project jog-visual-tests -p:JogR11=true
python3 -B samples/make_relay.py --verify-only
python3 -B build_relay.py
python3 -B verify.py
```

R19는 아래 명령으로 검증하고 패키지를 생성한다.

```sh
dotnet build native -c Release -p:CollisionR19=true
dotnet run --project native-tests -p:CollisionR19=true
dotnet build jog -c Release -p:JogR19=true
dotnet run --project jog-tests -p:JogR19=true
dotnet run --project jog-visual-tests -p:JogR19=true
python3 -B samples/make_profile.py --verify-only
python3 -B build_profile.py
PYTHONPATH=headless:. python3 -B -m unittest discover -s headless -p 'test_profile*.py'
```

R18은 아래 명령으로 검증하고 패키지를 생성한다.

```sh
dotnet build native -c Release -p:CollisionR18=true
dotnet run --project native-tests -p:CollisionR18=true
dotnet build jog -c Release -p:JogR18=true
dotnet run --project jog-tests -p:JogR18=true
python3 -B samples/make_spring.py --verify-only
python3 -B build_spring.py
PYTHONPATH=headless:. python3 -B -m unittest discover -s headless -p 'test_spring*.py'
```

R17은 충돌 DLL 9와 입력 DLL 23을 사용한다.

```sh
dotnet build native -c Release -p:CollisionR17=true
dotnet run --project native-tests -p:CollisionR17=true
dotnet build jog -c Release -p:JogR12=true
python3 -B samples/make_cam.py --verify-only
python3 -B build_cam.py
PYTHONPATH=headless:. python3 -B -m unittest discover -s headless -p 'test_cam*.py'
```

R16은 아래 R14의 충돌 DLL 8과 입력 DLL 23을 사용한다. 네이티브 모듈 준비 후 다음 순서로 예제와 패키지를 검사한다.

```sh
python3 -B samples/make_lever.py --verify-only
python3 -B build_lever.py
PYTHONPATH=headless:. python3 -B -m unittest discover -s headless -p 'test_lever*.py'
```

R15는 R14의 충돌 DLL 8과 입력 DLL 23을 그대로 사용한다. 아래의 R14 네이티브 빌드로 이 두 파일을 준비한 뒤 실행한다.

```sh
python3 -B samples/make_mixed.py --verify-only
python3 -B build_mixed.py
PYTHONPATH=headless:. python3 -B -m unittest discover -s headless -p 'test_mixed*.py'
```

R14 통합판은 새 충돌 DLL 8과 기존 입력 DLL 23을 사용한다. 두 DXF는 별도 생성 없이 직렬화된 솔리드를 다시 읽어 검사할 수 있다.

```sh
dotnet build native -c Release -p:CollisionR14=true
dotnet run --project native-tests -p:CollisionR14=true
dotnet build jog -c Release -p:JogR12=true
python3 -B samples/make_rotary.py --verify-only
python3 -B samples/make_offset.py --verify-only
python3 -B build_rotary.py
python3 -B -m unittest discover -s headless -p 'test_rotary*.py'
```

R13 통합판은 아래 명령으로 다시 빌드한다. 기존 R12 입력 DLL과 충돌 DLL 7을 재사용한다.

```sh
python3 -B samples/make_merge.py --verify-only
python3 -B build_merge.py
python3 -B verify.py
```

R12A 통합판과 현재 도면용 패치는 다음 순서로 빌드하고 확인한다. 입력 DLL은 R12와 같다.

```sh
dotnet build native -c Release -p:CollisionR10=true
dotnet build jog -c Release -p:JogR12=true
dotnet run --project jog-tests -p:JogR12=true
dotnet run --project jog-visual-tests -p:JogR12=true
python3 -B samples/make_branch.py --verify-only
python3 -B build_branch_fix.py
python3 -B build_branch_hotfix.py
python3 -B verify.py
```
