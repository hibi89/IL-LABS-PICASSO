# QE15-001 · 실제 입력 설계와 모의 오류의 짝 비교

공개 f647c583bee558011ffd77debc550ef7dec6e94a, 설계 시작 비공개 3ab4383a2d3a6683c3978ab478c1195f142d231a, 조합 검산 시 비공개 50b5f43ab3085c2b16ce2155fbb0224a20b72de8. Windows 11 Pro, CPython 3.11.9. 원본 소스·실사용 자료·일회용 세션·채점표·전체 응답은 업로드하지 않는다. 이번 시험은 기능 연구용 자체 평가다.

## 기준과 표본

고정판의 저장소, 브랜치, SHA는 ../PRIVATE_QA.md의 4건이다. Desk/BID는 기준과 당시 HEAD가 같다. 009 현행 product/009 ac0aecdd36ca4eca0e8e14a9cb30cdb4ff164e45와 010 현행 product/010 14f0d8e3108778757bf044edd59227829dbd37f9를 따로 실행했다. 추가 개발 대상 OntoInsight의 안내는 Freelancer product/ontoinsight-ax-data-analytics acc216a57d90b9ab85009fb702e83f64e2d9c988, 실제는 AI_AutoML_Analyst feature/ontoinsight-ax-p85-20261113 d027481b886bd86b75f5e44b73250e4e3c0948b3, 동일 backend/app 구현판 8d1bdc80ed345485591f739aace632e91112a604를 사용했다. 동결 최종군은 ../QE20-F1에서 분리한다.

|평가 표본|전수 기준 호출|조합 ok / 거절 / 경고|480회 모의 혼합 검출률 7→15|정상 입력 한정 7→15|
|---|---:|---:|---:|---:|
|009 발주|791|768 / 0 / 0|90.111→100|중복|
|009 입고|796|768 / 0 / 0|89.222→100|중복|
|009 청구|796|768 / 0 / 0|88.944→100|중복|
|010 검색|1320|1280 / 0 / 5|85.033→100|중복|
|WORKNOVA Desk 가격|1300|864 / 416 / 0|85.933→100|82.267→99.833|
|BID AX 공고 적합|1300|1184 / 96 / 0|85.733→100|84.833→100|
|OntoInsight KPI|1300|1120 / 160 / 0|85.333→100|83.033→100|

009와 010은 각각의 두 판본이 동일한 축과 정규화된 상태·신호·범주 출력을 냈다. 010 전체 응답의 지문은 판본별로 달라 원본 바이트가 같다고 판단하지 않는다. 두 판본을 독립 제품으로 세지 않는다. 전체 기준 11개 설계에서 기본 학습 포함 11,306회, 조합 11,008회 중 정상 10,336·거절 672. 010의 다섯 경고는 두 판본에서 반복됐다. 현행의 최소 2건 오탐과 다른 3건 개별 보류는 ../QE16-001을 따른다. 위 수치는 실제 전체 결함 검출률이 아니다. 실제 원본 결함의 분모는 모른다.

## 재현

1. 격리 디렉터리에서 엔진 루트와 이 폴더를 PYTHONPATH에 넣고 PYTHONDONTWRITEBYTECODE=1과 PYTHONUTF8=1을 사용한다. 기존 wd/shapes.json은 9단계 보관 연구의 research/selective-transfer/shapes.json이다. wd/worknova_desk/core.py, wd/bidax/core.py는 지정된 Freelancer SHA에서 수정 없이 준비한다.
2. source/md, source/md-now 아래에 products/009-settlement/src의 Python 파일과 tests/public의 합성 CSV를 보존한다. source/pilot, source/pilot-now는 products/010-knowledge의 같은 구조다. expected.csv는 채점기에만 둔다. 010은 독립 가상 환경에서 Flask 3.1.3, waitress 3.0.2, cryptography 50.0.1의 기존 테스트 클라이언트로 임시 저장소를 초기화한다. 실제 서버를 띄우지 않는다. source/onto-src에는 해당 backend/app Python을 원 위치에 준비하고 기존 프로젝트 요구 환경을 사용한다. 열 의미·정답·주입 분기 노출 없이 변환·관측·명시적 거절만 담당하는 fixtures.py를 검토한다.
3. 비어 있는 cache1을 만든다. desk, bid, md, md-now, onto, pilot, pilot-now 각각 새 Python 프로세스로 python -B <여기>/collect_cases.py <이름> cache1을 실행한다. 표준 출력의 통계만 reference.jsonl로 연결한다. 경로를 공유하는 원본 캐시는 덮어쓰지 않는다. 009/010 설계 시드 612, 나머지 812. 입력 순서와 필드 선택은 바꾸지 않는다.
4. python -B <여기>/replay.py cache1 paired1 2. 두 워커, Windows 진입점 보호. 각 예산을 독립 실행하고 고정된 10방법을 비교한다. r=0..149, 선택 812+20r, 오류 807001+r. 6축 64조합, 009는 12블록×150회=1800개, 나머지는 20블록×150회=3000개가 각 셀의 분모다. 학습 입력은 009에서 23/28/28, 010에서 40, 나머지 20회로 각 예산에 포함한다. 009·010은 서로의 과거 이력만 쓰고 나머지는 두 과거 이력만 쓴다. 각 방식이 실제로 이를 적용하는지는 use와 pilot에서 확인한다.
5. mixed는 거절 전 모의 예외, valid는 거절되지 않는 조합이 존재하도록 조건을 다시 뽑고 정상 경로에서만 신호를 낸다. 거절이 없는 경우 중복 집계하지 않는다. paired의 pairs.csv.gz는 무손실 압축 CSV다. 84,000회분의 검출·소요·도달 기록과 summary의 560개 셀, 7 대비 짝 평균 차이와 1.96 SE 반폭을 보관한다. 동일 제품 입력의 시드 반복이고 다중비교는 미보정이다. at80/at95는 도달한 반복에서만 평균을 내며 reached가 해당 수다. replay_ms와 cpu_ms는 전수 관측 재생 시간이다.
6. 제품 실행을 직접 재려면 비어 있는 live1에서 위 이름마다 python -B <여기>/live.py <이름> cache1 live1/<이름>.csv를 별도 프로세스로 실행한다. 고정 기준 설계의 승인된 합성 요청만 쓰고 오류를 주입하지 않는다. 각 예산·정책당 1회다. 이 시각은 캐시 재생과 분리한다. 호출별 전환 효과는 ../QE11-003에서 따로 대조한다.
7. python -B check_evidence.py는 제품 코드 없이 보관된 짝과 자료 분모를 검산한다. 직접 계측이 모두 저장된 후 --direct를 사용한다. 임시 저장소의 서버 상태, 실제 사용자, 운영 DB, 네트워크 호출은 필요하지 않다.
