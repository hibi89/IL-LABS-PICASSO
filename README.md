# IL LABS · PICASSO

피카소가 전담하는 제품 개발과 외주 운영 저장소입니다. 고객이 맡기려는 일을 찾고, 실제 샘플로 해결 방법을 검증한 다음, 납품 범위와 가격을 정합니다.

[제품·채널 관리](channels/README.md) · [판매 상품과 샘플](channels/freelancer/catalog.md) · [입찰 문구](channels/freelancer/proposals.md) · [수요 조사](research/README.md) · [기존 실험 복구](archive/README.md)

## 해커톤 · 다음 대회 시작

[제작과 수상작 비교 절차](hackathons/README.md) · [홈즈 검토와 영상 인계](hackathons/PRODUCTION.md) · [결과 분석](hackathons/REVIEW.md)

새 대회는 `python hackathons/round.py new 2027-example`에서 대회 ID를 바꿔 시작합니다. 직전 대회의 개선안을 확인하고 아이디어 선정 전과 영상 편집 전에 각각 검토합니다. 제출 전 예상을 보존하고 발표 후 같은 트랙의 수상작과 비교합니다.

## 구매팀의 하루 · 1차 개발 후보

| 설계도 | 맡길 업무 | 검토자가 받을 결과 |
|---|---|---|
| [014 · PRICEFLOW](products/014-priceflow/design/BLUEPRINT.md) | 공급사 가격표를 쇼핑몰 양식에 맞추기 | 단위 환산 근거, 변경 품목, 등록 전 검토본 |
| [015 · BUYWISE](products/015-buywise/design/BLUEPRINT.md) | 중복 재고와 배송비까지 반영해 구매처 고르기 | 가능한 수량 조합, 차선안, 납기·예산 제약 |
| [016 · FREIGHT CHECK](products/016-freight-check/design/BLUEPRINT.md) | 계약과 실제 운임 청구를 대조하기 | 전표별 계산 근거, 정정 이력, 확인할 금액 |

[공통 설계와 자료 연결](shared/purchasing-v1/README.md) · [합성 예시와 검산 범위](shared/purchasing-v1/CHECKS.md)

[제품 후보 17개와 CIMA 연구 1건](research/2026-12-29-picasso-portfolio.md) · [발주 시뮬레이터 실행법과 예상 결과](research/README.md#buywise)

현재 공개한 시연은 합성 견적으로 구매 조합을 비교합니다. 실제 발주·송금은 하지 않으며, 세 제품의 출시와 L4 등급 검증은 아직 진행 전입니다.

## 지금 할 일

[첫 고객을 찾는 14일 전략과 상품별 검증 기준](channels/freelancer/strategy-2027-01/README.md)

| 순서 | 작업 | 판단 기준 |
|---|---|---|
| 1 | [Freelancer](channels/freelancer/)의 네 상품에 맞는 최근 의뢰 확인 | 예산, 납기, 사용 언어, 필요한 자료와 수수료 확인 |
| 2 | 엑셀 대조를 먼저 검증하고 한국어 UI 검수를 비교 | 의뢰문에서 확인한 문제를 합성 자료로 재현 |
| 3 | 기존 제품과 공개 기술 비교 | 결과 정확성, 작업 시간, 비용과 상업 이용 조건 확인 |
| 4 | [영업 기록 양식](channels/freelancer/activity.csv)을 로컬 전용 폴더에 복사해 갱신 | 문의, 제안, 수주, 정산, 실입금을 구분. 미확인은 빈칸 |

[프로필](https://www.freelancer.com/u/hibi89) · [IL LABS 구매 화면](https://il-labs.pages.dev/#fixed) · [영문 구매 화면](https://il-labs.pages.dev/en/#fixed)

## 브랜치와 담당

[Walt Poorman · 내부 연구 노트(접근 권한 필요)](https://github.com/hibi89/Walt-Poorman)

- **main** — 최신 운영 문서, 판매 목록, 제품 등록부와 공통 검수 기준. 기존 제품 폴더는 각 제품의 개발 상태를 안내합니다.
- **[product/009](https://github.com/hibi89/IL-LABS-PICASSO/tree/product/009)** — MatchDesk 정산 대조 구현과 인수 기록.
- **[product/010](https://github.com/hibi89/IL-LABS-PICASSO/tree/product/010)** — RuleLens 규정 검색 구현과 인수 기록.
- 신규 변경은 필요할 때만 main에서 짧은 작업 브랜치를 만듭니다. 제품별 실험은 해당 제품 브랜치에서 시작하고, 검증 결과와 복구 지점을 남긴 뒤 정리합니다.

피카소가 수요 조사부터 구현·테스트·문서 관리까지 맡습니다. 독립 검수는 실제로 별도 재현한 경우에만 기록합니다. 공개 게시·유료 작업·계약 수락은 월트형이 허용한 범위에서 진행합니다.

## 개발과 검수

[기획 양식](templates/BRIEF.md) · [인수 기록](templates/REVIEW.md) · [검수 기준](standards/README.md) · [화면 검수](design-review/README.md) · [프론트엔드](standards/frontend-design.md) · [백엔드](standards/backend-review.md) · [AI 호출](standards/agent-use.md) · [음성](standards/voice/README.md)

기존 구현은 제품 브랜치의 해당 폴더에서 확인합니다. 범위는 HANDOFF.md와 STATUS.md, 판정은 review/ACCEPTANCE.md의 마지막 회차를 우선 확인합니다. 과거 판정은 덮어쓰지 않습니다.

## 기존 제품 등록부

번호 | 제품 | 아카이브 ID
---|---|---
|001|[사양 변경 영향 추적](products/001-spec/)|ax300-spec|
|002|[견적 누락 비용 탐지](products/002-quote/)|ax300-quote|
|003|[도면 변경과 자재 차이](products/003-dxf/)|ax300-dxf|
|004|[권리 조건을 반영한 영상 장면 검색](products/004-media/)|ax300-media|
|005|[개인 업무 앱의 다지점 전환](products/005-team/)|ax300-team|
|006|[보고서 수치와 원자료 대조](products/006-report/)|ax300-report|
|007|[바뀐 교육 장면만 재제작](products/007-guide/)|ax300-guide|
|008|[조립 제약을 반영한 3D 견적](products/008-options/)|ax300-options|
|009|[MatchDesk · 구매·입고·정산 대조](products/009-settlement/)|il-matchdesk|
|010|[RuleLens · 사내 규정 검색·개정 비교](products/010-knowledge/)|il-rulelens|
|011|[ActionGate · 승인·장애 복구 시뮬레이션](products/011-agent-control/)|il-actiongate|
|012|[DeltaBrief · 월간 매출·환불 변동 분석](products/012-decision/)|il-deltabrief|
|013|[FieldQueue · 현장 작업 접수·진행 관리](products/013-voice/)|il-fieldqueue|
|014|[PRICEFLOW · 공급사 가격표 변환 설계](products/014-priceflow/)|il-priceflow|
|015|[BUYWISE · 구매 조합 최적화 설계](products/015-buywise/)|il-buywise|
|016|[FREIGHT CHECK · 계약 운임 대조 설계](products/016-freight-check/)|il-freight-check|
