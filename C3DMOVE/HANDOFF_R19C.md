# C3DMOVE 개발 인수인계 · L27 R19B → R19C

**다음 작업은 비원형 캠의 자세 확정 시간을 줄이는 것이다.** AutoCAD 2022 x64에서 360면 평판 캠은 이동 중 평균 40.79 ms가 걸렸고 확정에는 16.343초가 걸렸다. 먼저 확정 과정에서 반복되는 도면 반영과 기록 저장을 줄인다. 같은 형상과 각도에서 결과가 유지되는지 확인한 뒤 미리보기를 최적화한다.

| 구분 | 인계 시점 상태 |
|---|---|
| 기준 제품 | `1.86.2-COLLISION-R19B` · [실행용 ZIP](reference/C3DMOVE_R19B.zip) · [사용 안내](samples/JOG_2022_R19B.txt) |
| 다음 제품 | `1.86.2-COLLISION-R19C` · 초안 5개 · **아직 빌드 불가** |
| 재현 확인 | Linux, Python 3.12.14에서 인계용 사본의 L24 원본 검증 완료. R19B ZIP 53개 항목 및 전체 SHA-256 일치. [선별 자동 테스트 74건 통과](reference/R19B_test_results.txt) |
| 남은 검증 | R19C 코드 작성, 실패 복구 검사, 회귀 시험, AutoCAD 2022 실기 비교. 이번 인계 작업에서 전체 `verify.py`, DLL 재컴파일 및 AutoCAD 실행은 하지 않았다. |

## 0. R19C 진행 상태 (인계 이후)

아래 1~6절은 인계 시점의 기록이다. 그 뒤 진행한 내용은 이 절에 적는다.

| 항목 | 상태 |
|---|---|
| 단일 확정 구현 | 완료. [profile_fast_patch.py](profile_fast_patch.py), [src/profile_fast.lsp](src/profile_fast.lsp). 초안의 `fast_io`는 그대로 연결했다. |
| 배포 후보 | `python -B build_profile_fast.py` → `dist/C3DMOVE_R19C.zip`, 54개 항목. 기존 DXF 23개에 90면 롤러 [19D](samples/C3DEX19D_ROLLER_LIGHT.dxf)를 추가했다. DLL 두 개는 R19B와 같은 파일이다. |
| 자동 검사 | `python3 -B verify.py` 1,143건 통과(기존 1,046건, R19C 97건). Linux, 모의 도면 기준이다. |
| 도면 전체 판독 횟수 | 확정 클릭 이후 R19B 28회 → R19C 15회. 모의 도면에서 센 횟수이며 시간이 아니다. |
| AutoCAD 2022 실기 | 사용자 기록 2건([CSV](reference/R19C_measurements.csv)). 360면 평판에서 정상 확정 5,813 ms와 8,328 ms, 평균 시도 38.9 ms와 39.7 ms. Undo·Redo, 재개방, Esc, 롤러, 저장 실패 복구는 **미확인**이다. |
| 미리보기 속도 | 계산 방식은 R19B와 같다. 단계별 실기 값으로 최적화 대상을 정해 R19D에서 처리했다. |

설계안과 달라지거나 구체화된 점은 다음과 같다. 상세 순서는 [MOTION_PLAN.md](MOTION_PLAN.md#r19c-비원형-캠의-단일-확정)에 있다.

- 열린 Undo 안의 결과 대조는 동기화가 마지막에 읽은 전체 도면 자료를 그대로 쓴다. 추가 판독이 없다.
- 그룹이 열리기 전에 실패했고 원본이 그대로이면 아무것도 쓰지 않는다. 그룹을 닫으려고 시도한 뒤에는 롤백도 차단 표식도 쓰지 않는다.
- 차단 표식은 이번 확정이 연 그룹이 아직 열려 있을 때만 도면에 저장한다. 그 밖에는 메모리에만 남긴다.
- 남은 `PROFILE_COMMIT` 프레임은 다음 `CMOVE`나 `CMATE`에 들어갈 때 기존 복구 절차가 처리한다.
- `MOTION_PLAN.md`는 배포 ZIP에 포함된다. 이 문서를 고쳤으므로 3절의 R19B ZIP 대조는 이 파일 하나만 다르게 나온다. 원본은 기준 ZIP 안에 있다.

### R19D 진행 상태

R19C 실기 값에서 확정의 88~92%가 도면 반영 구간이었다. 이 구간과 미리보기의 LISP 연산 수를 줄인 것이 R19D다.

| 항목 | 상태 |
|---|---|
| 구현 | 완료. [quick_patch.py](quick_patch.py)가 R19C 코어의 함수를 제자리에서 바꾼다. 원본은 [quick_math.lsp](src/quick_math.lsp)(계산), [quick_ledger.lsp](src/quick_ledger.lsp)(저장 기록과 솔리드 행), [quick_proofs.lsp](src/quick_proofs.lsp)(형식 검사 통과 기록)다. |
| 배포 후보 | `python -B build_profile_quick.py` → `dist/C3DMOVE_R19D.zip`, 54개 항목. DLL과 DXF는 R19C와 같은 파일이다. |
| 자동 검사 | `verify.py`의 전체 1,270건 통과(기존 1,143건, R19D 127건). 모듈별로 나눠 병렬로 실행했다. 다른 기구의 기존 검사 58개 모듈 506건도 R19D 코어에서 통과했다(`python3 -B headless/check_mechanisms.py`). Linux, 모의 도면 기준이다. |
| 연산 수(모의 도면) | 이동 1회 183,443 → 74,597. 확정 2,668,619 + 2,463 × SAT 행 → 864,085 + 384 × SAT 행. `python3 -B headless/measure_quick.py preview`와 `commit`으로 다시 셀 수 있다. 시간이 아니다. |
| AutoCAD 2022 실기 | 사용자 기록 1건([CSV](reference/R19D_measurements.csv)). 360면 평판, 마우스, +796.2°에서 정상 확정 4,860 ms, 평균 시도 27.5 ms. [시험 안내](samples/JOG_2022_R19D.txt)의 Undo·Redo, 재개방, Esc, 롤러, 다른 기구는 **미확인**이다. |

- 확정 중 도면을 읽는 시점과 순서는 R19C와 같다. 모의 도면에서 판독 순서 전체를 비교하는 검사를 두었다. 차이는 저장 기록을 찾을 때 `DICTSEARCH` 대신 사전 객체를 읽는 것 하나다. 이름을 찾지 못하면 기존 방식으로 돌아간다.
- `*r19d-proofs*`에는 메모리 자료의 형식 검사 통과 기록만 둔다. 같은 객체(`eq`)이고 허용 오차가 같을 때만 쓴다. 실패, 도면 상태, 자세, 소유권은 넣지 않는다. 이 원칙을 바꾸지 않는다.
- `headless/cells.py`는 `CDR`과 `CONS`가 같은 객체를 돌려주는 AutoLISP 동작을 흉내 낸다. `eq`에 의존하는 코드는 이 환경에서 검사한다.
- 저장 기록을 더 작게 만드는 방법은 기존 도면의 형식을 바꾸므로 사용자와 먼저 정한다. 화면 표시(`MEAN-SHOW-MS`, 약 10~12 ms)는 DLL 작업이라 LISP로 줄일 수 없다.

### R19I 진행 상태

사용자가 확정 클릭 직후에 남은 약 0.4초도 줄이기로 정했다("클릭 직후도 줄이기"). 읽기와 형식 확인은 줄이지 않고 비교 방식만 바꿨다.

| 항목 | 상태 |
|---|---|
| 구현 | 완료. [click_patch.py](click_patch.py)가 R19H 코어의 정해진 위치만 바꾼다. 새 함수 3개는 [src/click_check.lsp](src/click_check.lsp)에 있다. |
| 배포 후보 | `python -B build_profile_click.py` → `dist/C3DMOVE_R19I.zip`, 54개 항목. DLL과 DXF는 R19H와 같은 파일이다. |
| 자동 검사 | `verify.py`의 전체 1,858건 통과(R19I 144건 포함). 모듈별로 나눠 병렬로 실행했다. 다른 기구의 기존 검사 58개 모듈 506건도 R19I 코어에서 통과했다. 외부 변경 조합은 클릭 전후 56건과 확정 56건을 모두 실행했다. 일부러 넣은 오류 24종도 검사가 모두 찾아냈다. Linux, 모의 도면 기준이다. |
| 횟수(모의 도면) | 클릭 직후의 재확인에서 저장 기록 1회, 솔리드 1회를 읽는다. R19H와 같다. 확정의 횟수도 모두 R19H와 같다. 저장 기록의 형식 표는 확정에서 2 → 1회, 솔리드 형식 표는 확정에서 4 → 0회 만든다. |
| 호출 깊이(모의 도면, 솔리드 400행) | 클릭 직후 433 → 32, 시점 회전 뒤 434 → 33. 더는 솔리드 행 수에 비례하지 않는다. |
| 예상 | 클릭부터 확정이 끝날 때까지 약 1.6초 → 1.2~1.3초. **추정이며 실기 기록이 아니다.** |
| AutoCAD 2022 실기 | 아직 없다. [시험 안내](samples/JOG_2022_R19I.txt)의 4장대로 잰다. R19H를 포함하므로 이 판만 시험하면 된다. |

- `c3d-r19i-check`는 `c3d-g6u-verify`를 빠른 비교로 감싼다. 클릭 직후(`c3d-jm-events-run`의 끝)와 시점 회전 뒤(`c3d-orbit-resume`)에서만 부른다. `*r19e-still*`을 `OFF`로 두므로 재확인 생략 7곳과 형식 확인 예외는 여기에 적용되지 않는다.
- `*r19c-io-cache*`(형식 표)와 `*r19d-live*`(솔리드 행)는 R19H부터 `c3d-ik-core`의 지역 변수다. R19I의 확정은 이 둘을 새로 만들지 않고 이어 쓴다. 표는 최대 8개이며, 32행이 넘는 솔리드가 많은 도면에서는 저장 기록의 표가 밀려나 다시 만들어질 수 있다. 시간만 더 들고 결과는 같다.
- `c3d-r19i-first`는 `CMOVE`의 첫 비교가 형식 표를 새로 읽은 기록 쪽에 만들게 한다. 기존 순서로 비교하면 버려질 앞 기록 쪽에 만들어진다.
- 클릭 직후의 재확인을 아예 생략하는 방법도 있다. 확정의 첫 재확인이 같은 내용을 다시 보기 때문이다. 약 0.11초를 더 줄이지만 재확인을 생략하는 여덟 번째 자리가 된다. **사용자 결정이 필요하다.**
- **남은 후보: Esc와 시작 실패 뒤의 확인 1회** · `c3d-g6u-observe-unwritten`이 이전 방식으로 비교한다. 약 0.4초로 계산된다. 이 판독은 "쓰지 않고 끝났다"는 보고의 근거이고 Esc는 실기로 확인된 적이 없어 바꾸지 않았다. 모의 도면의 정상 구동, 확정, 취소 가운데 솔리드 행 수만큼 깊게 재귀하는 비교가 남은 곳도 이 확인뿐이다.

### R19H 진행 상태

R19G 실기로 확정이 1.2초가 된 뒤, 사용자가 `CMOVE` 시작 시간을 줄이기로 정했다("시작 시간 줄이기"). 시작 구간의 형식 확인을 `CMOVE`마다 한 번으로 줄이는 것도 승인했다("시작도 한 번만").

| 항목 | 상태 |
|---|---|
| 구현 | 완료. [start_patch.py](start_patch.py)가 R19G 코어의 정해진 위치만 바꾼다. 새 함수는 [src/start_drive.lsp](src/start_drive.lsp)에 있다. |
| 배포 후보 | `python -B build_profile_start.py` → `dist/C3DMOVE_R19H.zip`, 54개 항목. DLL과 DXF는 R19G와 같은 파일이다. |
| 자동 검사 | `verify.py`의 전체 1,714건 통과(R19H 149건 포함). 모듈별로 나눠 병렬로 실행했다. 다른 기구의 기존 검사 58개 모듈 506건도 R19H 코어에서 통과했다. 외부 변경 조합은 시작 88건과 확정 56건을 모두 실행했다. 일부러 넣은 오류 24종도 검사가 모두 찾아냈다. Linux, 모의 도면 기준이다. |
| 횟수(모의 도면, 시작 1회) | 저장 기록 읽기 11회, 솔리드 읽기 5회, 전체 재확인 4회로 R19G와 같다. 저장 기록의 형식 확인은 1회다. 부호화는 첫 시작 2 → 1회, 다시 시작 1 → 0회다. |
| 연산 수(모의 도면) | 캠 솔리드의 SAT 1행당 첫 시작 7,125 → 216, 다시 시작 6,943 → 34. `python3 -B headless/measure_start.py`로 다시 셀 수 있다. 시간이 아니다. |
| 예상 | 시작 전체 4~5초 → 약 0.6초, `DRIVE-START` 1.28초 → 0.2~0.3초. **추정이며 실기 기록이 아니다.** |
| AutoCAD 2022 실기 | 아직 없다. [시험 안내](samples/JOG_2022_R19H.txt)의 4장대로 잰다. |

- `DRIVE-START-MS`는 `c3d-ik-events` 안만 잰다. 그 앞의 `c3d-g6u-source`와 `c3d-g6u-start`에서 저장 기록을 8회 읽고 비교하지만 R19G까지는 시간이 기록되지 않았다. R19H의 `START-TOTAL-MS`가 전체다.
- `*r19h-record*`는 이번 `CMOVE`에서 형식을 확인한 저장 기록이다. 시작 중의 다른 읽기는 이 기록과 값까지 전부 같을 때 이 객체로 바꿔 돌려준다. 확정도 이 객체를 기준으로 시작하므로 형식만 바뀐 기록이 확정까지 가면 첫 읽기에서 멈춘다.
- `*r19h-exact*`는 다시 부호화해 원본과 같음을 확인한 해독 값이다. 저장 기록 해독 표(`*c3d-g6b-unpack-cache*`)의 원본과 값이 둘 다 같은 객체일 때만 쓴다.
- 스위치는 `c3d-r19h-part`의 지역 변수다. 오류로 빠져나와도 꺼진다. 첫 이동 전에 `*r19h-scope*`를 끄므로 구동과 확정에는 영향을 주지 않는다.
- 다른 기구의 `CMOVE`도 같은 시작 경로를 쓴다. 솔리드 정의를 읽는 빠른 방식(`*r19b-io*`)이 비원형 캠 밖에서 쓰이는 것은 이번이 처음이다. 이전 방식과 결과가 같은지는 자동 검사로 확인했고 실기는 미확인이다.
- 남는 시작 시간은 대부분 도면 읽기다. `C3DTIMING` 단가로 계산하면 저장 기록 11회가 약 150 ms, 솔리드 5회가 약 180 ms다. 더 줄이려면 읽는 횟수를 줄여야 한다. **사용자 결정이 필요하다.**
- 확정 클릭 직후의 재확인 1회는 이전 방식으로 비교한다. `COMMIT-TOTAL-MS`가 시작되기 전이라 `C3DRESULT`에 나오지 않는다. 같은 재확인 3회가 든 R19G의 `DRIVE-START`가 1,282 ms이므로 1회 약 0.4초로 계산된다. R19I에서 처리했다.
- 이전 방식의 정의 비교(`c3d-au1-same-p`)는 솔리드 행 수만큼 깊게 재귀한다. 모의 도면 400행에서 시작 구간의 호출 깊이는 R19G 432, R19H 55다. 클릭 직후의 재확인은 R19I에서 바뀌었고 Esc 뒤의 확인에는 남아 있다. 실제 도면의 약 7,200행에서는 문제가 없었지만, 솔리드가 훨씬 커지면 AutoLISP의 호출 깊이 한도에 걸릴 수 있다.

### R19G 진행 상태

R19F 실기와 C3DTIMING 두 차례의 측정으로 확정 시간의 내역을 확인한 뒤 만든 판이다. 사용자가 저장 기록의 형식 확인을 "새 기록마다 한 번"으로 줄이는 것을 승인했다. 값과 코드는 매번 전부 비교한다.

| 항목 | 상태 |
|---|---|
| 구현 | 완료. [once_patch.py](once_patch.py)가 R19F 코어의 정해진 위치만 바꾼다. 원본은 [src/once_commit.lsp](src/once_commit.lsp)다. |
| 배포 후보 | `python -B build_profile_once.py` → `dist/C3DMOVE_R19G.zip`, 54개 항목. DLL과 DXF는 R19F와 같은 파일이다. |
| 자동 검사 | `verify.py`의 전체 1,565건 통과(R19G 137건 포함). 모듈별로 나눠 병렬로 실행했다. 다른 기구의 기존 검사 58개 모듈 506건도 R19G 코어에서 통과했다. 외부 변경 조합은 56건을 모두 실행했다. Linux, 모의 도면 기준이다. |
| 횟수(모의 도면, 정상 확정 1회) | 저장 기록의 형식 확인 15 → 2, 정의 부호화 2 → 0. 전체 재확인 10회, 판독 14회, 대조 38회는 R19F와 같다. |
| AutoCAD 2022 실기 | 정상 확정 1건([CSV](reference/R19G_measurements.csv)), 확정 1,203 ms. C3DTIMING 값으로 미리 계산한 약 1.2초와 맞는다. 호출 횟수도 모의 도면과 같다. [R19F와의 비교](COLLISION_TESTS.md#r19g-확정-가속) |

- 형식을 확인한 기록은 `*r19g-proved*`에 그 객체 자체로 둔다. 비교할 두 기록 가운데 하나가 이 객체(`eq`)일 때만 형식 확인을 건너뛴다. 새 기록은 `c3d-g6b-guard`의 전체 비교나 `c3d-r19e-stored`의 읽기 확인을 통과한 뒤에만 여기에 들어간다.
- 값은 같고 형식만 다른 변경은 R19F보다 늦게 발견된다. 새 기록을 저장하기 전에 생겼다면 저장 직후의 확인에서 멈춘다. Undo를 닫은 뒤에 생겼다면 발견하지 못한다. 외부 변경 56가지 조합 가운데 이 12가지만 R19F와 다르고, 검사에 그대로 고정했다. 나머지 44가지는 같은 단계에서 같은 사유로 거부한다.
- 정의의 재사용 표 `*r19g-defs*`는 `(정의, 정규형, 부호화 결과)`다. 부호화 중에는 정규형 객체가 같을 때(`eq`)만 결과를 이어 붙인다. 이 표를 다른 자료에 쓰려면 먼저 그 자료가 도면 상태와 무관한지 확인한다.

남은 확정 1,203 ms 가운데 약 560 ms가 도면 읽기다(솔리드 389 ms, 저장 기록 172 ms). 재확인 횟수를 유지하는 한 크게 줄이기 어렵다. 남은 후보다.

| 후보 | 확인할 점 |
|---|---|
| `CMOVE` 시작(`DRIVE-START` 1,250~1,282 ms) | R19H에서 처리했다. 실기로 확인해야 한다. |
| 새 기록의 형식 확인 2회 | 1회 약 0.12초로 계산된다. 값 형식 확인을 줄일 방법은 2차 측정에서 찾지 못했다. `eq`는 정수 1과 실수 1.0을 구별하지 못해 쓸 수 없다. |
| 부품과 솔리드 읽기(36 ms, 10회) | 그중 26 ms가 AutoCAD의 `entget`이다. 횟수를 줄이려면 재확인 자리를 바꿔야 한다. **사용자 결정이 필요하다.** |
| 저장 배열 채우기(약 100 ms) | 코드 배열과 값 배열을 새로 만든다. 정의 부분을 다시 쓰는 방법은 측정하지 않았다. |
| 저장 기록을 더 작게 만들기 | 지금 75,672행이고 한도는 100,000행이다. 그중 71,971행이 솔리드 정의다. 기존 도면의 형식이 바뀐다. **사용자 결정이 필요하다.** |
| 읽기만 있던 재확인 3회 | 외부 호출이 있으므로 승인 범위가 아니다. **사용자 결정이 필요하다.** |

### R19E와 R19F 진행 상태

사용자가 아래 "도면 확인 횟수" 후보를 승인했다("재확인 7회 생략"). 이 생략과 저장 기록의 중복 계산 제거를 합친 것이 R19E다. R19E는 실기에서 느려져 폐기했고, 원인 하나를 뺀 것이 R19F다.

**R19E가 느려진 원인** · 확정이 4,860 ms에서 10,985 ms로 늘었다. 재확인 횟수는 설계대로 줄었지만 저장 기록 1회 대조가 약 0.5초씩 길어졌다. R19E만 그룹 코드의 형식을 `vl-list->string` 한 번으로 검사했다. 저장 기록은 75,672행이고, 이 길이에서 `vl-list->string`은 594 ms가 든다. 1,000개일 때는 0.17 ms여서 길이에 비례하지 않는다([1차 측정](COLLISION_TESTS.md#1차-측정-결과)). 증가분도 모든 구간에서 대조 횟수와 맞는다.

| 구간 | R19D → R19E (ms) | 저장 기록 대조 (모의 도면) | 1회당 증가 (ms) |
|---|---:|---:|---:|
| `COMMIT-VERIFY` | 266 → 797 | 1 | 531 |
| `COMMIT-COLLISION` | 203 → 750 | 1 | 547 |
| `PACK` | 718 → 1,625 | 2 | 454 |
| `LEDGER-WRITE` | 657 → 2,140 | 3 | 494 |
| `GUARD` 1회(해독 제외) | 148 → 703 | 1 | 555 |

R19F는 이 검사를 R19D의 함수로 되돌렸다. 실기에서 확정은 [2,813 ms](reference/R19F_measurements.csv)였다. 모의 도면은 내장 함수의 실제 비용을 재지 못한다. 이런 변경은 AutoCAD 2022에서 먼저 잰다.

| 항목 | 상태 |
|---|---|
| 구현 | 완료. [steady_patch.py](steady_patch.py)가 R19D 코어의 정해진 위치만 바꾼다. 원본은 [src/steady_commit.lsp](src/steady_commit.lsp)다. |
| 배포 후보 | `python -B build_profile_steady.py` → `dist/C3DMOVE_R19F.zip`, 54개 항목. DLL과 DXF는 R19D와 같은 파일이다. |
| 자동 검사 | `verify.py`에서 1,395건 통과(기존 1,270건, R19F 125건). 모듈별로 나눠 병렬로 실행했다. 이때 `test_profile_quick_drawing`의 준비 명령 시험 12건이 분할 실행에서 빠졌다. R19G 검사 때 실행해 통과했다. 다른 기구의 기존 검사 58개 모듈 506건도 R19F 코어에서 통과했다. Linux, 모의 도면 기준이다. |
| 횟수(모의 도면, 정상 확정 1회) | 전체 재확인 17 → 10, 저장 기록 판독 21 → 14, 대조 60 → 38, 저장 기록 부호화 2 → 1. 횟수이며 시간이 아니다. |
| AutoCAD 2022 실기 | R19F는 정상 확정 1건([CSV](reference/R19F_measurements.csv)), 확정 2,813 ms. R19E는 정상 확정 1건([CSV](reference/R19E_measurements.csv))과 `U`·`REDO`의 정상 동작을 사용자가 확인했다. [시험 안내](samples/JOG_2022_R19F.txt)의 4장대로 잰다. |

- 생략은 두 조건이 함께 맞을 때만 한다. 승인된 7곳에서 `c3d-r19e-keep`으로 부른 재확인이고, 직전 전체 재확인의 결과(`*r19e-still*`)가 살아 있어야 한다. 이 결과는 입력 DLL과 충돌 DLL 호출, Undo 명령, 엔티티 쓰기, 기록 쓰기의 입구에서 지워진다. 새 외부 호출을 확정 경로에 넣으면 그 입구에도 `c3d-r19e-moved`를 넣는다.
- 생략하는 자리에서도 차단 상태, 문서와 등록 자료, Undo 소유 여부는 확인한다.
- 롤백이나 차단 처리에 들어가면 `*r19e-still*`이 `OFF`가 되고 그 확정이 끝날 때까지 생략하지 않는다.
- 전체 재확인 안에도 DLL 호출이 하나 있다(블록 종류 조회). 저장 기록을 읽은 뒤 그 호출 도중에 기록이 바뀌면 R19D는 바로 다음 재확인에서, R19F는 한 단계 뒤에 발견할 수 있다. 다음 엔티티 쓰기나 기록 쓰기 전에는 반드시 멈춘다. 검사로 고정했다.
- 방금 저장한 기록은 `해독한 값 = 부호화한 값`을 직접 대조한다. 저장한 바로 그 객체(`eq`)일 때만 쓰고, 다르면 기존의 재부호화 대조로 돌아간다.

이때 남긴 후보 가운데 저장 기록 대조와 정의 부호화는 R19G에서 처리했다. 나머지는 위의 R19G 후보 표에 있다.

### R19D 실기 결과와 다음 후보

이동 1회는 약 39 ms에서 27.5 ms로 줄었다. 확정은 4,860 ms로, 연산 수로 짐작한 것보다 훨씬 덜 줄었다. **`measure_quick.py`의 연산 수로 시간을 예측하지 않는다.** `mapcar`와 `equal`처럼 내장 함수가 긴 목록을 훑는 비용은 연산 1회로만 세기 때문이다.

`COMPARE` 60회는 모의 도면의 내역과 횟수가 같다. 저장 기록 전체를 대조한 것이 26회, 솔리드 행을 대조한 것이 34회다. 저장 기록 1회 대조는 약 90 ms로 추정한다. 같은 기록을 읽는 `LEDGER-READ`는 1회 9.7 ms다. 도면 확인(`GUARD`)은 17회이고 그 사이의 도면 변경은 Undo 시작, 엔티티 2회, 저장 기록 1회, Undo 종료다.

| 후보 | 내용 | 확인할 점 |
|---|---|---|
| 저장 직후 해독 | `DECODE` 797 ms. 방금 저장한 값과 해독한 값을 직접 대조하면 다시 부호화하지 않아도 같은 사실이 증명된다. | 판독·해독은 유지한다. 동등성 검사를 추가한다. |
| 같은 자료의 반복 대조 | 저장 기록 대조 26회 중 판독 21회를 넘는 몫. 이미 같다고 증명한 객체를 넘겨받으면 된다. | 새로 읽은 자료는 매번 전체를 대조한다. |
| 저장 기록 작성 | `PACK` 718 ms, `LEDGER-WRITE` 657 ms. 변하지 않은 솔리드 정의의 부호화 결과를 재사용한다. | 정의 전체를 형식까지 대조한 뒤에만 쓴다. |
| 도면 확인 횟수 | 17회 중 7회는 직전 확인 이후 도면이나 DLL 호출이 전혀 없고, 3회는 읽기만 있다(모의 도면에서 센 값). 해독을 빼면 1회 약 150 ms다. | **"매번 다시 읽는다"는 현재 원칙을 바꾼다. 사용자 결정이 필요하다.** |

R19C의 두 기록도 같은 도면에서 5,813 ms와 8,328 ms로 달랐다. 이동 시도가 많은 쪽이 느렸으므로 긴 구동 뒤 AutoLISP 메모리 정리 비용이 늘었을 가능성이 있다. 확인된 원인은 아니다. 짧은 구동과 긴 구동 뒤의 확정 시간을 비교해 판단한다.

## 1. Claude Code에서 시작하기

인계용 ZIP을 **새 폴더**에 모두 푼다. `CLAUDE.md`와 `build_profile_perf.py`가 함께 있는 `C3DMOVE` 폴더를 프로젝트로 연다. ZIP 안의 `reference/C3DMOVE_R19B.zip`은 실기 비교용이다. 개발은 바깥의 소스 폴더에서 한다.

```powershell
cd .\C3DMOVE
claude
```

**첫 작업 요청 예시**

> CLAUDE.md와 HANDOFF_R19C.md를 읽고 R19C 개발을 이어가 줘. R19B의 기준 패키지와 테스트를 확인한 뒤, 기존 R19C 초안 5개를 검토해 비원형 캠의 단일 확정 처리를 구현해 줘. 기존 조작과 형상 정밀도, 확정 직전 재검사, Undo·복구를 유지해 줘. 정상·실패 경로와 기존 예제 회귀 검사를 실행하고, 검증한 범위와 AutoCAD 2022 실기에서 확인할 항목을 구분해서 알려 줘. 배포 ZIP과 한국어 시험 안내도 만들어 줘.

원래 저장소의 마지막 Git 커밋 `2039960`은 L24다. 인계본은 그 뒤의 미등록 소스·테스트를 포함한 파일 사본이다. `.git`, SDK·캐시, 과거 배포물 모음은 제외했다. `.build/out/`에는 현재 필요한 DLL 2개만 포함했다. 이 폴더는 Git에서 무시되므로 소스만 다시 옮길 때는 3절의 DLL 복원 절차를 쓴다.

## 2. 실기 기록과 병목

사용자의 AutoCAD 2022 `C3DRESULT`에서 중복 롤러 로그 1건을 제외했다. 아래는 각 조건당 **1회** 기록이다. 제품은 세 건 모두 R19B다. R19B 로그에 파일명이 없어 사용자 설명과 `KIND`, `FACETS`로 예제를 대응시켰다. [원본에서 추출한 측정치 CSV](reference/R19B_measurements.csv)에는 입력 세션 식별자와 도면 객체 주소를 담지 않았다.

| 예제 | 형상 | 누적각 | 팔로워 Y (mm) | 평균 시도 (ms) | STEP (ms) | FINISH (ms) | 전체 확정 (ms) |
|---|---|---:|---:|---:|---:|---:|---:|
| [19 FLAT](samples/C3DEX19_FLAT.dxf) | 360면 평판 | +449.993° | 12.8675 | 40.7927 | 9,875 | 6,468 | **16,343** |
| [19B ROLLER](samples/C3DEX19B_ROLLER.dxf) | 360면 롤러 | −269.976° | 15.6826 | 42.2944 | 9,875 | 6,562 | **16,437** |
| [19C LIGHT](samples/C3DEX19C_LIGHT.dxf) | 90면 평판 | −169.625° | 13.9417 | 39.3007 | 3,157 | 2,125 | **5,282** |

- 모두 `INPUT-MODE=JOG`, `COLLISION=On`, `DRAG_COMMITTED`, `LAST-CHECK=COMMIT / PASS / PROFILE_SUPPORT`, `GAP=0`이었다. 미리보기 엔티티·기록 쓰기는 모두 0회였다. `PATH-CHECKED=nil`이므로 이 결과만으로 전체 이동 경로 검증을 주장할 수 없다.
- 평판 360면에서 검증 562 ms + 충돌 563 ms + 도면 반영 8,750 ms = STEP 9,875 ms다. FINISH 6,468 ms를 더하면 총 16,343 ms다. **도면 반영과 FINISH가 총시간의 약 93%**다. 세 사례 모두 `PACK`과 `LEDGER-WRITE`가 각각 2회, `ALL-BODIES`가 32회였다. 실제 캠 형상 확인 `COMMIT-PROFILE-MS`는 16~47 ms였다.
- 비교 기준은 `COMMIT-TOTAL-MS`다. `COMMIT-IO`는 중첩 측정이며 `COMMIT-PROFILE-MS`는 충돌 검사에 포함된다. 더해서 총시간을 만들면 중복된다. `MEAN-FRAME-MS`는 이동 시도당 처리 시간이다. R19A의 12,204 ms는 STEP만 기록했다.
- **19C_LIGHT는 도면 이름이다.** 90면 모델은 360면 모델과 윤곽이 조금 다르다. 모델을 단순화해 얻은 시간 차이를 소프트웨어 개선으로 해석하지 않는다.

## 3. 빌드와 테스트

프로젝트 루트에서 Python 3.12 기준으로 실행한다. Windows에서 `python` 대신 `py -3.12`, Linux에서는 `python3`를 쓸 수 있다. 아래 선별 테스트와 기준 ZIP 대조는 Python 표준 라이브러리로 실행했다.

### 기준 파일을 덮어쓰지 않는 확인

```powershell
python -B -c "from verify import verify_release; verify_release(); print('L24 OK')"
python -B -c "from build_profile_perf import package_files; from zipfile import ZipFile; z=ZipFile('reference/C3DMOVE_R19B.zip'); f=package_files(); assert z.testzip() is None and len(z.namelist())==len(f) and all(z.read(k)==v for k,v in f.items()); print('OK',len(f))"
python -B -m unittest discover -s headless -p "test_profile_perf*.py" -v
python -B -m unittest discover -s headless -p "test_perf_io.py" -v
```

기대값은 `L24 OK`, `OK 53`, 68건과 6건 통과다. ZIP 대조는 인계 시점의 원본 소스와 DLL에 적용한다. 문서·DLL·샘플을 바꾸면 포함 파일이 달라질 수 있다. 기준 ZIP SHA-256은 다음과 같다.

```text
3286c1c6ac3bbfb3e3562761a7c9d931d07500ce6616c1b75ec67aaa0a7eb791
```

### 필요할 때만 실행할 명령

- **기준 DLL이 누락된 경우** 기준 ZIP의 `native2022/C3D_JogInput_25.dll`, `native2022/C3D_Collision_13.dll`을 프로젝트의 `.build/out/`에 복사한다. 개발 중 새로 빌드한 DLL이 있으면 별도 사본에서 복원한다.
- **C# 수정 시** .NET 8 SDK 환경에서 아래 명령을 사용한다. 제품 대상은 .NET Framework 4.8 x64이며 `AutoCAD.NET.Core 24.1.51000`과 `Microsoft.NETFramework.ReferenceAssemblies.net48 1.0.3` 복원이 필요하다. DLL을 그대로 쓰는 R19C 설계에서는 아래의 기존 빌드 플래그를 유지한다.

```powershell
dotnet build native -c Release -p:CollisionR19B=true
dotnet build jog -c Release -p:JogR19=true
dotnet run --project native-tests -c Release -p:CollisionR19B=true
```

- **기준 패키지 재생성**은 `python -B build_profile_perf.py`다. `dist/C3DMOVE_R19B.zip`을 만들며 프로젝트 **상위 폴더에도** 같은 ZIP과 안내 파일, 예제 DXF 3개를 쓴다. 작업 도면이 있으면 빈 부모 폴더 아래에서 빌드한다. `build.py`는 초기 L27용이다.
- **형상 파일 자체 검사**는 CadQuery와 ezdxf 환경에서 `python -B samples/make_benchmark.py --verify-only`로 한다. 소스 수정 없이 동봉 예제를 사용할 때는 생성 과정을 생략한다.
- **R19C 관련 명령**은 다음과 같다. 인계 시점에는 첫 명령이 `ModuleNotFoundError: No module named 'profile_fast_patch'`로 중단되는 것을 재현했다. 5절의 구현을 마친 뒤 나머지를 수행한다.

```powershell
python -B -c "from build_profile_fast import render_profile_fast; print(list(render_profile_fast()))"
python -B -m unittest discover -s headless -p "test_profile_fast*.py" -v
python -B verify.py
python -B build_profile_fast.py
```

`verify.py`는 현재 R19B까지의 명시적 목록을 사용한다. R19C 테스트를 추가하고 새 모듈도 직접 실행한다. 전체 검사에는 과거 릴리스별 조건이 있을 수 있으므로 누락된 의존성과 실제 실패를 구분해서 기록한다. R19C 빌드 스크립트는 `dist/` 외에 부모 폴더에도 R19C ZIP과 안내 파일을 쓴다.

## 4. 소스 지도

| 작업 | 먼저 읽을 파일과 함수 |
|---|---|
| 제품 전체 | [README](README.md), [기구 원리](MOTION_PLAN.md), [실기 시험 내역](COLLISION_TESTS.md)의 해당 버전 절. R19B 실기 수치는 이 인계 문서에 추가했다. |
| 조립 | `release/*.lsp`의 L24 원본 → `build.py`의 L27 → 버전별 조립 → `build_profile.py` → `build_profile_fix.py` → `build_profile_perf.py` → `build_profile_fast.py` 초안. 이전 버전부터 순차 실행할 필요가 없다. |
| 형상·구동 | `src/profile_layout.lsp`, `src/profile.lsp`, `src/profile_demo.lsp`, `samples/C3D_ProfilePrep_L27.lsp`. `native/Prism2022.cs`, `Track2022.cs`, `ProfileBuilder2022.cs`에서 형상 판독·접촉 계산·생성을 담당한다. |
| 입력과 화면 | `jog/Bridge.cs`, `ArrowFilter.cs`, `FocusRecovery.cs`, `Preview.cs`, `OutlinePreview.cs`, `ProfilePreview.cs`. AutoLISP에서 `c3d-ik-events` → `c3d-jm-events-run` → `c3d-pv-frame`을 따라간다. |
| R19B 최적화 | `profile_perf_patch.py`와 `src/profile_perf.lsp`에서 PRIME·SAMPLEAT·TRACK과 확정 계측을 연결한다. `perf_io_patch.py`와 `src/perf_io.lsp`에서 블록 정의와 저장 기록을 처리한다. |
| 도면 반영과 복구 | 조립된 코어의 `c3d-pv-commit`, `c3d-ci-commit`, `c3d-g6-motion-transact`, `c3d-g6b-publish`, `c3d-g6b-rollback`, `c3d-g6u-end`, `c3d-brr-capsule`. 소스 패치도 함께 확인한다. |
| 테스트 | `headless/lisp.py`는 AutoLISP 일부를 해석하고 호스트를 모의 처리한다. `headless/profile_mock.py`가 수치 비교를 돕는다. C# 검사는 `native-tests/`와 `jog*-tests/`에 있다. |

**작업 요령** · `release/` 파일은 체크섬이 고정돼 있다. R19B의 조립 결과는 기준 ZIP의 `C3D_Core_1_86_2_L27_R19B.lsp`에서 함수명으로 검색한다. 수정은 조립 전 소스와 Python 패치에 적용한다. `replace_one`은 해당 위치가 딱 하나일 때 적용된다. 패치 입력은 LF, 배포 LSP는 UTF-8 BOM과 CRLF다. 로더가 코어 크기·줄 수·제품 표식·함수 목록과 자신의 크기를 검사한다. 생성된 코어를 직접 고치면 로더가 거부할 수 있다.

**기존 동작 범위** · R7은 이분법 정지, R8~R13은 접촉 밀기·연쇄·경사면·분기·합류, R14~R16은 회전·직선 및 레버 연쇄, R17은 편심 캠, R18은 연속 회전과 스프링 복귀다. R19는 비원형 캠, R19A는 생성 전 점검, R19B는 구동 계산 재사용과 확정 시간 계측을 추가했다. 각 기구는 지원하는 축·형상·배치 조건이 있다. R19의 스프링은 접촉 유지 가정이며 힘·관성·감쇠를 해석하지 않는다.

## 5. R19C 작업 순서

### 현재 남아 있는 초안 5개

| 파일 | 실제 상태 |
|---|---|
| [build_profile_fast.py](build_profile_fast.py) | R19B 조립 결과를 받아 제품명과 로더 검사를 갱신한다. `_scripts()`가 아직 없는 `profile_fast_patch.wire_profile_fast(text)`를 호출한다. |
| [fast_io_patch.py](fast_io_patch.py) | `wire_fast_io(text)`가 긴 DXF 행과 블록 정의 비교 함수를 삽입한다. 상위 패치 연결이 남아 있다. |
| [src/fast_io.lsp](src/fast_io.lsp) | 값·타입·중첩 구조를 비교하는 초안이다. 동일한 참조의 타입 정보를 한 번의 확정 범위에서 최대 8개 재사용하도록 작성됐다. 검증 전이다. |
| [headless/test_profile_fast.py](headless/test_profile_fast.py) | 단일 반영, +449.993° 회전, 원본 변경, 두 번째 부품 쓰기 실패, Esc, 일련번호 한계와 시간 계측에 대한 기대 동작이다. |
| [headless/test_profile_fast_package.py](headless/test_profile_fast_package.py) | 새 제품 표식, 로더·DLL 호환, 기존 23개 예제 자동 탐색, 파일 훼손과 패키지 구성 검사 초안이다. |

### 제안된 구현과 검증 기준

아래는 초안 테스트에 맞춘 **설계안**이다. 구현 전에 실제 조립 코어와 실패 경로를 대조한다.

1. **연결부터 복구한다.** `profile_fast_patch.py`에 `wire_profile_fast(text)`를 만들고 `src/profile_fast.lsp`에 `c3d-r19c-commit`을 구현한다. `wire_fast_io`를 연결한다. 로더가 `c3d-r19c-*` 함수를 자동 수집한다. `samples/JOG_2022_R19C.txt`는 기존 R19B 안내를 바탕으로 작성한다. 빈 함수로 로더 검사를 통과시키지 않는다.
2. **적용 범위를 한정한다.** R19B의 `c3d-r19b-publish`는 `c3d-pv-commit`으로 STEP을 반영하고 `c3d-g6u-end nil`로 FINISH를 처리한다. 비원형 PROFILE에서 캠을 직접 구동하고 실제 자세나 누적 좌표가 달라진 경우에만 단일 반영을 시도한다. 일반 기구와 취소 경로는 유지한다. 무변경 확정은 원본 재확인 후 쓰기 없이 종료한다.
3. **확정 증거를 유지한다.** 입력과 그래픽 종료, 승인 순번과 실제 표시 자세, 원본 재판독, 메이트·정적 장애물·실제 캠 윤곽 재검사를 거친다. `c3d-ci-commit`의 전후 재스캔과 `c3d-g6u-verify`를 유지한다. 미리보기의 계산값을 확정 근거로 재사용하지 않는다. `TRACK_STALE`이면 같은 요청에서 전체 윤곽 계산으로 복귀한다.
4. **한 번의 반영으로 묶는다.** 초안은 `PROFILE_COMMIT`을 새 내부 연산으로 가정한다. 닫힌 `START=LAST`에서 시작하고, 승인된 자세와 누적 좌표를 가진 닫힌 `NEXT`에 기존 두 단계와 같은 `SERIAL + 2`를 부여한다. 시작 일련번호가 2,147,483,645 이상이면 쓰기 전에 중단한다. `CHECK → BEGIN → APPLY → VERIFY → PUBLISH`를 유지한다. `c3d-fio-frame-capture`의 현재 규칙은 기존 세 연산 및 +1만 허용하므로 승인된 전용 프레임에만 예외를 둔다. `c3d-g6-motion-frame-backend`의 STEP 쓰기 직전 입력 검사도 적용한다.
5. **저장과 Undo를 검증한다.** 정상 확정에서는 기록 생성과 쓰기를 각 1회로 줄이는 것이 목표다. 쓰기 직전 원본 대조와 쓰기 후 판독을 모두 유지한다. `c3d-g6b-sync-publish` 뒤 Undo가 열린 동안 실제 자세·좌표·메이트·일련번호를 확인하고 닫은 뒤에도 재확인한다. 성공 시 `CLOSED`, `*sm-g6-ended*`, `*sm-g6-written*` 및 `MOVE-END`를 일치시켜 추가 FINISH를 방지한다.
6. **부분 실패를 먼저 시험한다.** 두 번째 부품 쓰기나 저장이 실패하면 소유가 확인된 열린 그룹 안에서만 원본을 복구하고 재판독한다. 복구가 입증되면 중복 CANCEL을 막는다. 종료가 불확실하거나 Undo 소유권을 잃으면 그룹 밖에서 롤백·차단 표식을 추가로 쓰지 않고 `RECOVERY_BLOCKED`로 알린다. `UNDOCTL`의 8 비트는 열린 상태만 보여 준다. `*c3d-owned-undo*`는 일시적인 리액터 억제 변수다. 두 값만으로 소유자를 판단할 수 없다. `c3d-brr-capsule`의 기존 STEP 전용 복구 규칙은 별도 검토한다.
7. **I/O 최적화를 분리해서 측정한다.** `*r19c-io*`와 초기값 nil인 `*r19c-io-cache*`의 동적 범위를 한 번의 PROFILE 확정으로 제한한다. 매번 실제 도면을 읽고 DXF 코드·값의 INT/REAL 구별, XDATA, 중첩 정의, 객체 ID·핸들 변경을 시험한다. 변경 여부, 실패 결과나 소유권 판단을 캐시하지 않는다. 미리보기 최적화는 이 검증 이후 별도로 비교한다.
8. **결과와 배포를 정리한다.** 제안한 결과 필드는 `COMMIT-PATH=PROFILE_SINGLE_PUBLISH`, `COMMIT-FINISH-MS=0`이다. 전체 시간에는 실제 종료 작업까지 포함한다. `C3DRESULT`에 도면 파일명·KIND·FACETS를 함께 남기면 향후 모델 구분이 쉽다. R19C의 테스트를 `verify.py`에 등록하고 README·운동 원리·검사 문서·한국어 시작 안내를 갱신한다.

## 6. AutoCAD 2022 실기 인수 절차

1. 작업 도면을 저장하고 버전 전환 시 AutoCAD를 재시작한다. 비교할 버전의 실행 ZIP을 별도 폴더에 모두 풀고 `native2022` 구조를 유지한다. `OPEN`으로 원본 예제의 사본을 직접 연다. 블록을 분해하지 않는다.
2. `APPLOAD`에서 기준판은 `C3D_Load_1_86_2_L27_R19B.lsp`, R19C 생성 후에는 `C3D_Load_1_86_2_L27_R19C.lsp`를 선택한다. 같은 폴더의 코어 자동 로드와 버전별 `JOG=READY / COLLISION=READY`를 확인한다. 입력 DLL 응답은 `C3D_JOG_25 / ACAD2022 / L27-R19`를 유지한다.
3. WCS 평면도에서 `VS → R`로 실제 스타일을 지정한다. `C3DPROFILETEST` **24/24** 확인 후 새 예제마다 `C3DPROFILEPREP`을 한 번 실행한다. 검사 On, 최소 간격 0 mm, PUSH ON이다. 완성된 예제에는 `C3DPROFILEBUILD`가 필요 없다.
4. `CMOVE`에서 **하늘색 캠의 오른쪽 가장자리**를 잡는다. 초록색 팔로워를 직접 선택하면 `PROFILE_DRIVE_CAM_ONLY`로 보류되는 것이 정상이다. 좌우 화살표 또는 마우스로 정·역회전, 360° 통과, Shift+휠 드래그 시점 회전, 모서리와 가려짐을 확인한다.
5. 한 번은 Enter, 다른 시도는 좌클릭으로 확정한다. 즉시 `C3DRESULT`를 기록한다. `PRODUCT`, `DRAG_COMMITTED`, `COMMIT / PASS / PROFILE_SUPPORT`, `GAP≈0`, `STOP-GAP>0`, 입력 정리와 닫힌 Undo를 확인한다. 롤러는 `SPIN-DEG`와 역회전도 확인한다.
6. 별도 시도에서 Esc 복귀, 무이동 확정, 확정 후 Undo 한 번과 Redo, 저장한 사본 재개방 후 재구동을 시험한다. 캠과 팔로워가 함께 복원되고 메이트·누적각·도면 기록이 일치해야 한다. 실패 시 도면을 덮어쓰지 말고 로그를 보존한다.
7. 각 모델을 같은 시작 자세·뷰·조작으로 버전마다 3회 이상 반복해 중앙값을 비교한다. 정확한 누적각을 기록한다. 총시간과 미리보기 평균·최댓값, `COMMIT-IO` 호출 횟수, 최종 위치, 취소·복구 결과를 함께 보고한다. 실기 전에는 속도 향상 수치를 확정하지 않는다.

**참조 좌표** · 회전 0° → 70° → 140°에서 Y는 360면 평판 10 → 12 → 14 mm, 360면 롤러 13 → 약 14.779 → 17 mm, 90면 평판 10 → 약 11.993 → 14 mm다. 각도를 정확히 맞추기 어려울 때는 같은 누적각의 계산 결과와 대조한다.

**인계 완료 기준** · R19B 재현과 R19C 시험을 구분해 보고한다. R19C 배포 후보에는 로더·코어·호환 DLL 2개·기존 DXF 23개·한국어 시작 안내가 있어야 한다. 빌드 스크립트에서 ZIP 재검사까지 수행하고 실기에서 확인하지 못한 항목을 명시한다.
