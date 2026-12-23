# RuleLens 1.1.0 · 재현
제품 디렉터리에서 Python 3.11.9 x64의 빈 가상환경을 사용한다. 셸은 PowerShell이다. 검증은 합성 자료로만 수행한다. 운영 폴더를 지정하지 않는다.

```powershell
python -m pip install -r requirements.txt
python -m src.app --home .\run\new --open
```
Ctrl+C로 종료한다. 공개 검수는 실제 날짜가 2026-12-20 KST 이후일 때 수행한다. 실제 시스템 시각은 바꾸지 않는다. 모든 출력 경로는 새로 지정한다.

```powershell
python -m src.accept --input tests/public --output run/check
python tests/score.py tests/public run/check/results.json
python -m tests.selfcheck --out run/mutations.json
python -m tests.extra --out run/counterexamples.json
python -m tests.trial --out run/trials
python -m tests.trial --out run/trials --verify
```
src.accept는 actors의 개인 계정에 임시 암호를 발급하고 세 원장의 헤더를 이름으로 연결한다. queries의 actor로 로그인하고 mode, query, event, scope, d1, d2, known을 제품 API에 보낸다. results.json의 status, before_ids, after_ids, certainty, before 및 after 원문과 승인 근거를 비교한다. manifest.json에 지문을 남긴다. expected.csv는 사후 채점 전용이다. 실제 화면과 복구는 별도 확인한다. 변형의 M15, M28은 브라우저 결과까지 함께 판정한다.

## Windows 빌드
별도 검수용 Python에 playwright와 requirements.txt를 설치하고 python -m playwright install chromium을 실행한다. 검수용 Python으로 python release/icon.py C:/RL/RuleLens.ico 실행 후 **별도 빌드 전용** 가상환경을 사용한다. python -m venv --without-pip C:/RL/buildenv 후 python -m pip --python C:/RL/buildenv/Scripts/python.exe install -r release/build-windows.lock으로 준비한다. 깨끗한 영문 임시 경로 사용.

```powershell
C:/RL/buildenv/Scripts/python.exe release/build_windows.py payload --work C:/RL/work --icon C:/RL/RuleLens.ico
C:/RL/buildenv/Scripts/python.exe release/build_windows.py package --work C:/RL/work --out C:/RL/kit
Expand-Archive C:/RL/kit/Delivery.zip C:/RL/check
msiexec /a C:\RL\check\RuleLens-1.1.0-x64.msi /qn TARGETDIR=C:\RL\image
```
관리 이미지 추출 종료 코드 0 확인 후 installed.json의 설치 트리 상대경로와 파일 지문을 대조한다. MSI 패키지 ID와 빌드 시각은 달라질 수 있다. 실제 배포 전에는 새로운 제품 버전과 설치 ID를 발급하고 서명·업그레이드 및 제거 정책을 별도 검토한다.

```powershell
$exe='C:/RL/image/Programs/IL-LABS/RuleLens/RuleLens.exe'
python -m tests.delivery --exe $exe --example C:/RL/check/Example --out run/delivery
python -m tests.interaction --exe $exe --out run/ui
python -m tests.field --exe $exe --out run/field
python -m tests.bench --exe $exe --out run/seat
python -m tests.bench --exe $exe --out run/load --scale 1000
```
검수 도구는 격리 폴더에 --test-home으로 실행한다. 같은 UI와 서버를 사용하며 네이티브 창과 기본 브라우저 호출은 제외한다. 이 결과만으로 사용자 설치를 승인하지 않는다.

## 교차 실험
A조는 조달 A에서 기존 방식 후 제품, B조는 교육 B에서 제품 후 기존 방식을 쓴다. 각 묶음 20건을 방식별로 수행한다. 진행자만 oracle과 세 원장을 보관한다. 기존 방식에는 각 열람군별 register, links와 Word로 연 텍스트만 제공한다. 수신자가 다시 열거나 근거 없음 확인 후 종료한다. timing에 구간별 인초와 오류 여부(1/0), 재열기 여부를 입력한다. 최초 구축·교육과 월 유지시간은 별도 합산하며 미참여·분모 0은 공란으로 둔다. 가격 계산은 research/pricing.md P3를 따른다.

## R3 검토본의 추가 안내
MSI 안에는 기본 설명서가 있다. 검토한 합성 실행 화면만 사용해 별도 빈 경로에 `python release/field_guide.py SCREEN_DIR NEW_GUIDE.html`을 실행한다. 개인 식별자·키·실원장 화면은 사용 금지. R3은 R2a ZIP의 Guide.html만 이 파일로 대체하고 START.txt에 위치를 덧붙인 다음 SHA256.txt를 다시 계산했다. 앱과 예제는 동일하다. research/cost.html은 로컬 검토용이다. 납품물에는 포함하지 않는다.

## R4 재포장과 검증
Python 3.11 x64에서 기존 R3 납품의 신뢰된 MSI 관리 추출 경로와 동일 판본의 Example을 사용한다. 추출된 원래 1086개를 먼저 보관 명세와 대조한다. 새 디렉터리에서만 실행하고 이전 시험판과 함께 설치하지 않는다.

    python release/repack_r4.py R3_PROGRAM R3_KIT SYNTHETIC_SCREEN_DIR NEW_OUTPUT
    python -I tests/isolated_client.py INSTALLED_EXE NEW_OUTPUT/media/Example NEW_AUDIT_JSON

R3_PROGRAM은 RuleLens.exe가 있는 폴더다. SYNTHETIC_SCREEN_DIR에는 승인된 합성 화면만 둔다. 설치 전 VC v14 x64 런타임과 시스템 UCRT는 별도로 필요하다. 시험기는 Windows 11 Pro x64, VC 런타임 14.51.36247.0이었다. 앱 버전은 1.1.0으로 같아도 MSI ProductCode와 배포 지문은 다르다. 인수 기록의 R4 판본을 확인한다. 데모는 기존 한국어 화면 자막을 유지하고 음성·배경음을 제외했다.
