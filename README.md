# IL LABS · Product Studio

[S0V1A 브랜드 기준](https://github.com/hibi89/IL-LABS-SOVIA/blob/main/docs/BRAND.md) · 소비아 제품은 `S0V1A`로 기록하고 로고에서 숫자 0과 1을 O와 I처럼 그린다. 기존 코드와 주소는 유지한다.

[AI 직접 사용 개발 기준](standards/agent-use.md) · AI가 호출할 업무, 사람에게 남길 결정, 중복·실패 복구와 검증 범위를 기록한다.

[프론트엔드 공통 디자인 기준](standards/frontend-design.md) · 신규·개선 화면은 편집 전 실제 조작으로 변화·이유·다음 행동을 검증한다.

[백엔드 제작·본부 검수 B2](standards/backend-review.md) · 평균 95점 이상과 각 파트 90점 이상을 모두 충족한다. 98점·95점은 상향 목표다. 상품 종합 92점과 기존 필수 검사는 별도 유지한다. 설계에서 책임·입출력·의존 관계·실패 복구와 필수 항목 ID를 먼저 고정한다.

**웹GPT 디자인 검수는 [여기서 시작](design-review/README.md)** · [001~010 화면 목록](design-review/manifest.json) · [FAST 기본 음성](standards/voice/README.md)

[009 MatchDesk 기획 기록](https://github.com/hibi89/IL-LABS-Product-Studio/blob/product/009/products/009-settlement/START.md) · [제작·독립 인수 기준](standards/README.md) · [기획 인계](templates/BRIEF.md) · [인수 기록](templates/REVIEW.md)

시작할 때 웹GPT와 Codex는 `main`의 최신 [공통 기준](standards/README.md)을 읽고, 해당 `product/NNN` 브랜치에서 아래 표의 제품 폴더를 연다. 기획은 `HANDOFF.md`, 현재 인수 요청과 판정은 `review/ACCEPTANCE.md`의 마지막 회차에서 확인한다.

**010부터 적용하는 분업**　웹GPT가 기획과 독립 인수, Codex Persistent가 기술 설계부터 납품 준비, 본부가 별도 재현과 가격 검산을 맡는다. 구현은 제품 브랜치에서 진행하며 기존 제품을 재개할 때도 기존 SHA와 판정을 보존한다.

- 인수 전에는 기획 인계와 실제 구현 범위를 확인한다. 인수 요청 이후에는 `review/ACCEPTANCE.md` 마지막 회차의 최신 항목만 인수 상태로 읽는다. `STATUS.md`는 범위와 링크를 안내한다.
- 통과하면 본부로 간다. 결함은 한 번에 모아 수정하고, 장비 증거만 부족하면 같은 구현에서 그 근거만 보완한다. 가격은 본부가 따로 검산한다.
- 각 담당자가 작업을 시작할 때 GitHub에서 직접 이어받는다. 일반 인계에는 ZIP 전달이 없다. GitHub에는 공유 가능한 판정과 공개 재현만 남긴다.

`main`은 관리 구조와 검수 완료본을 보관한다. 아래 제품 폴더는 등록부다. 기존 소스와 납품 파일은 이관하지 않았다. 검수와 승인 후 해당 제품 폴더만 병합하고 완성 버전에 태그를 붙인다. 작업 브랜치 정리는 별도 승인 범위에서 진행한다.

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
