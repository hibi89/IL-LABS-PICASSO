# MatchDesk 009 · 이용자 설명서

합성 원장 인수 후보 · 한 회사, KRW, 한국 영업일, 로컬 Windows PC. 고객 파일과 실계정은 사용하지 마세요. 지급·전표 확정·외부 연동 기능은 없습니다.

## 처음 시작

이 문서의 상위 제품 폴더에서 PowerShell을 엽니다. Python 3.11과 패키지 설치 환경이 필요합니다. 설치 시에만 패키지 저장소에 접속합니다.

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.\DEMO.cmd
```

현재 개발 PC에서는 DEMO.cmd를 바로 열 수 있습니다. 브라우저가 열리면 터미널에 표시된 이번 실행용 비밀번호와 구매 ID buy를 입력합니다. 회계 fin, 창고 stock, 다른 구매 buyer2, 관리자 admin을 같은 임시 암호로 전환해 볼 수 있습니다. 실제 계정에 재사용하지 마세요. 데모는 임시 DB를 쓰고 종료 후 초기화합니다. 종료는 터미널에서 Ctrl+C.

## 구매팀에서 회계팀까지

1. RT1 검색 → 정밀 베어링 → RT1 전표. 60개와 40개가 들어온 뒤 5개가 반품됐습니다. 청구 240만 원에서 입고 기준 228만 원을 빼면 12만 원입니다. 반품이 청구에 반영됐는지 확인합니다.
2. R13 검색 → 동일 전표 두 행의 근거를 확인합니다. 근거가 중복되면 금액을 비웁니다. 순차액과 초과·부족 금액은 별도로 읽으세요. 공급사별 합계 버튼에서 마감 후 제외 행을 확인합니다.
3. 구매가 배정에서 창고 담당 stock, 기한, 사유를 남깁니다. 로그아웃 후 stock으로 회신합니다. 구매가 증빙 번호로 검토 요청을 올리고 회계가 반려하거나 근거를 남겨 종결합니다. 종결해도 차액은 유지합니다. 보류·세액 오류는 정정 후 재수입합니다.
4. 새 대조에서 기준일과 발주·입고·청구 CSV를 지정하세요. tests/public의 3개 원장을 기준일 2026-12-20에 사용합니다. expected는 시험용 정답이므로 입력하지 않습니다. 열 이름이 다르면 매핑을 지정하고 파일별 첫 5행과 합계를 살핍니다. 추가분만 올리면 안 됩니다. 연속된 전체 이력을 확인한 뒤 실행합니다.
5. 기준일 21일로 재실행하면 순차액 105,601원입니다. 배치 선택으로 이전 결과를 열 수 있습니다. 새 배치는 이전 승인 상태를 자동으로 이어받지 않습니다. 동일 입력을 재실행하면 기존 배치로 돌아갑니다.
6. 회계에서 전체 엑셀을 눌러 건수와 미결 표시를 확인합니다. 검색 조건과 관계없이 전체를 받습니다. 파일 생성 기록은 다운로드 성공이나 발송을 의미하지 않습니다.

## 저장형 로컬 시험

`.venv/Scripts/python src/app.py` 실행 후 최초 admin 비밀번호를 12~128자로 지정합니다. 브라우저에서 http://127.0.0.1:8791 을 열고 계정별 역할과 별도 비밀번호를 설정하세요. 한 브라우저 프로필은 세션을 공유합니다. 같은 프로필의 다른 탭에서 계정을 바꾸지 마세요. 관리자의 V03 PACK 환산계수 초안은 회계 검토 후 새 실행부터 적용합니다. 계수 외 규칙은 MD-1로 고정됩니다.

관리자에서 백업 생성 후 이름과 SHA256을 별도 보관합니다. 복원 시 서버를 완전히 종료하고 private 폴더에 백업본을 둔 뒤 아래처럼 실행합니다. 기존 DB와 관리자 인증이 필요합니다. 백업이 생성된 시점의 계정으로 복원됩니다.

```powershell
.venv/Scripts/python src/app.py restore BACKUP.bak SHA256
```

복원은 지문, SQLite 무결성, 테이블별 건수와 지문, 원장·합계를 확인하고 기존 파일을 백업한 뒤 교체합니다. 물리 디스크 유실과 운영 암호화는 별도 대책이 필요합니다. private 폴더는 평문이므로 접근 통제된 시험 PC에서만 사용합니다. 동일 PC의 OS 관리자는 파일을 열 수 있습니다. 사내망에 개방하지 마세요.

## 시험 재현

```powershell
.venv/Scripts/python -m pip install openpyxl==3.1.5 psutil==7.2.2 playwright==1.64.0
.venv/Scripts/python -m playwright install chromium
.venv/Scripts/python -m unittest discover tests -v
.venv/Scripts/python tests/browser_check.py
.venv/Scripts/python tests/scale.py
```

독립 평가자는 고정한 코드의 src/accept.py만으로도 판정 결과를 받을 수 있습니다. Python 표준 라이브러리만 사용합니다. 별도 입력 폴더 안에 orders.csv, receipts.csv, invoices.csv를 넣고 기준일과 새 출력 경로를 지정합니다. 기존 파일에 덮어쓰지 않습니다. 출력 JSON의 근거 ID 집합으로 대응시키고 첫 결과 SHA256을 기록하세요. 미공개 자료와 결과는 저장소 밖에 둡니다.

```powershell
python -B src/accept.py tests/public 2026-12-20 private/result-01.json
```

## 범위

요청당 24MB 미만, 원장당 최대 50,000행, 필드 300자, 금액 15자리까지. 세부 규칙은 design/rules.md 참조. 시험 결과와 남은 조건은 review/IMPLEMENTATION.md에 있습니다.
