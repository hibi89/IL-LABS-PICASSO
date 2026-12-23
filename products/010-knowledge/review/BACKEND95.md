# RuleLens 010 · 백엔드 95 파일럿
R4 ffc192e 기준. 앱과 납품 원본을 유지한다. 이 판은 채점 설계와 시험만 추가한다. 설계 근거는 design/architecture.md, rules.md, safety.md, review/plan.md다.

## 기준
- review/parts95.txt에서 소유 모듈과 책임, 항목별 근거 ID를 지정한다. 앱과 서비스는 공통 진입·조정 계층이다. 테스트 수가 많은 파트가 점수를 독점하지 않게 각 파트 안에서 항목을 균등 배분하고 파트 점수의 산술평균을 쓴다. 이번 파일럿은 5개 파트 각각 10항목이다.
- 평균 95 이상, 파트마다 90 이상. 평균은 사용자 기준이고 하한 90은 파일럿 운영안이다. 실패가 있으면 차단한다. DEVICE 외 누락 및 허용 목록 밖 정적 의존성은 차단한다. 다른 물리 장비 복구는 별도 환경 검증이며 미확인 0점으로 유지한다. 연결검사는 형식적 모듈 검사와 실제 교대·복원·비교에 한정한다. 동적 호출·모든 데이터 흐름을 입증하지 않는다.
- Q는 공개 시험, M은 변형, E는 extra95.json에 잠근 순서, X는 신규 시험이다. 전부 충족한 항목만 가점한다. 권한·무결성·복구·오확정 관련 결함이 발견되면 점수에 관계없이 출하 금지다. 92점 상품 심사, 보안·권리 및 독립 검증은 별개다.
- 새 기능은 먼저 기존 파트의 책임 안인지 검토한다. 별도 수명 주기·권한 주체가 있으면 파트를 추가한다. 허용 연결, 입력·출력, 실패 시 보존 조건, 반례와 증거를 먼저 고정하고 파트 구성·기준이 달라지면 다른 버전으로 비교한다. 쉬운 시험을 반복해 중복 가점하지 않는다.

## 재실행
제품 경로에서 release/BUILD.md의 검증 환경을 사용한다. 아래 OUT은 존재하지 않는 새 경로, EXE와 EXAMPLE은 지문을 확인한 R4 시험 전용 실행본과 합성 예제 경로다. 실제 원장과 시험 폴더를 분리한다. 로컬 결과 폴더와 원본 출력은 커밋하지 않는다.

    python -m tests.board95 --start OUT
    python -m src.accept --input tests/public --output OUT/public
    python -m tests.selfcheck --out OUT/mutations.json
    python -m tests.extra --out OUT/extra.json
    python -m tests.parts95 OUT/parts.json
    python -m tests.bench --exe EXE --out OUT/bench
    python -m tests.interaction --exe EXE --out OUT/interaction
    python -m tests.delivery --exe EXE --example EXAMPLE --out OUT/delivery
    python -m tests.board95 OUT

각 명령이 실패하면 중단한다. 이번 최초 도입판은 시험 뒤 git diff로 기준 커밋과의 기존 구현·시험 일치를 확인하고 지문을 생성했다. 다음부터 --start로 먼저 고정한다. 독립 서명이나 위변조 방지 수단은 아니다. 기존 HTML은 해당 시점의 스냅샷이다.

## 변경 영향
예를 들어 python -m tests.board95 --impact src/evidence.py 로 기록 파트와 연결검사를 우선한다. python -m tests.selfcheck --cases 13,27,28,30 --out FOCUS.json 으로 빠르게 재확인할 수 있다. 판정 모듈은 권한, 등록, 인계, 복구에 간접 연결되므로 모두 재시험한다. 개발 중 선별 검증과 최종 전수 실행을 구분한다.

## 이번 회차
기존 시험을 새 기준으로 환산하면 44/50이다. X1 열 순서 3개, X2 일자 560개, X3 권한 128개, X4 의존 경로 20개, X5 백업과 명부 4개로 49/50이 됐다. 총 98, 각 100/100/100/100/90. 회귀 시험의 커버리지 증가이며 제품 품질의 절대치가 아니다. 300행 처리 및 조회·비교·재열기 목표 충족. 동일 PC 재시작 2.72초, 빈 폴더 복원 4.25초. 타 장비 60분 복원·운영 24시간·실망 분리·실사용자·독립 검토는 미확인이다. 외부 배포 보류.
