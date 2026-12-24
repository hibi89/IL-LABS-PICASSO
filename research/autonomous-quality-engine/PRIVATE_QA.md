# 자율 검수 엔진 비공개 실행 지침

2026-12-25 KST · hibi89/IL-LABS-Product-Studio · qa/autonomous-quality-engine

이 브랜치는 qa/selective-transfer @ 761104ac9a02fc7fcf4061b53aaea6caf53ad33e에서 분기했다. 엔진은 hibi89/IL-LABS-Quality-Engine의 feature/autonomous-quality-engine에서 개발한다. 두 브랜치의 최신 SHA를 회차별로 기록한다. 첫 기준은 공개 엔진 c7e801339fbe63cc7a9e594cc471c5ba06cdc618이다.

## 복원 순서

1. hibi89/hackathon-command-center-2026의 kmong-productization HEAD를 다시 확인한다. docs/strategy/OWNER_DEV_EXECUTION_CANONICAL_20261116.md §0J, GPT6_HIGH_STANDARD_WORK_UNIT_20261117.md §0E와 제품별 최신 지침을 적용한다. 이번 문서 작성 시 중앙 기준은 abefa31a40c191b6f5665a7d9c314126f55947e9다.
2. [9단계 결과](../selective-transfer/STAGE9.md)와 [8단계 복원 절차](../worknova-transfer/README.md)를 읽는다. 기존 보고서·코드·관측을 덮어쓰지 않는다. research/autonomous-quality-engine/ 아래 새 실험 ID별로 어댑터와 증거를 보관한다.
3. 최신 원격 HEAD와 고정 기준 SHA를 둘 다 기록한다. 기준 재현과 최신판 평가를 분리한다. 제품 코드는 읽기 전용이다. 원본 파일은 격리된 로컬 작업 디렉터리에만 준비한다.

|대상|저장소와 브랜치|기준 SHA 및 역할|
|---|---|---|
|009 MatchDesk|IL-LABS-Product-Studio / qa/009-adaptive-budget|d8b4c0341c5da35860e7be34db9120b53e4ac46a · products/009-settlement, 학습 기록|
|010 RuleLens|IL-LABS-Product-Studio / qa/010-adaptive-budget|3eb49144a637caff080dc8c715eca1f1555cb15a · products/010-knowledge, 학습 기록|
|WORKNOVA Desk|Freelancer / product/worknova-desk-local|af07f3d6b410d4d162006a95687e6f9c0e80a588 · worknova_desk/core.py|
|BID AX|Freelancer / product/bid-ax-public-procurement|9987bb37ed64a570d27d2b4c6e91cdcc8a005a5a · bidax/core.py|

모든 저장소 소유자는 hibi89다. 009·010 현행 원본은 product/009 및 product/010이다. 재평가 시 대상 자신의 모든 이력과 같은 제품의 파생 버전을 전이 학습에서 제외하고 결과에 학습 목록을 기록한다.

## 첫 실행

격리한 엔진 루트에 research/selective-transfer 사본을 wd로 놓고 위 두 core.py를 각각 wd 아래 해당 상대경로에 준비한다. 기존 bench9.py는 실행 위치에 결과를 기록하므로 반드시 사본에서 실행한다. 운영 호출과 실데이터 사용은 금지한다.

    PYTHONPATH=. python3 wd/bench9.py desk
    PYTHONPATH=. python3 wd/bench9.py bid
    PYTHONPATH=. python3 wd/bench9.py desk --valid
    PYTHONPATH=. python3 wd/bench9.py bid --valid

Linux 재현 명령이다. Windows에서는 자식 프로세스가 최상위 코드를 재실행하지 않도록 별도 러너의 진입점을 보호하고 직렬 경로를 검증한다. 기존 9단계의 기본 480회 모의 예외는 제품 순서대로 7/8/9가 2578·2567·2572 및 2572·2588·2586건이다. 분모는 각 3000건이다. 180회 9단계는 1763·1741건이다. 일치하지 않으면 환경·축 순서·시드·코드를 확인하고 다른 실험으로 기록한다. 정상 입력 한정 결과는 별도로 비교한다.

10단계부터는 각 예산을 처음부터 전달해 독립 실행한다. 큰 예산의 앞부분을 잘라 작은 예산으로 간주하면 예산 의존 정책을 잘못 평가할 수 있다. 캐시 재생은 호출 선택 검증용이며 실제 비용은 실제 콜백으로 별도 계측한다. 정답표, 전수 출력, 주입 조건과 사후 판정은 평가기에서만 접근한다.

## 확대 및 인계

사용자 소유의 다른 크몽 프로젝트에서 실행 가능한 서로 다른 업무 제품을 최소 2개 더 확보하는 것을 목표로 한다. 소스 접근 전에 후보와 역할을 정하고, 최소 1개는 최종 평가까지 내용과 결과를 튜닝에 쓰지 않는다. 네 기존 제품은 이미 개발 과정에 사용했다. 독립 평가용으로 재분류하지 않는다. 후보가 부족하면 부족한 수와 이유를 남긴다.

과거 결함은 수정 전 실패와 수정 후 통과를 같은 시험으로 재현한다. 실제 원본 결함, 과거 결함, 코드 변형, 합성 오류, 미확인 경고, 실행 불가를 구분한다. 비공개 저장소에도 고객 원본·토큰·실제 장부를 커밋하지 않는다. 회차별 환경, SHA, 실행 명령, 예산, 시드, 익명화된 관측과 차이, 남은 위험을 남긴다. 독립 검수와 배포는 별도다.
