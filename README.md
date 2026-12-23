# IL LABS · Product Studio

[009 MatchDesk 기획 기록](https://github.com/hibi89/IL-LABS-Product-Studio/blob/product/009/products/009-settlement/START.md) · [제작·독립 인수 기준](standards/README.md) · [기획 인계](templates/BRIEF.md) · [인수 기록](templates/REVIEW.md)

시작할 때 웹GPT와 Codex는 `main`의 최신 [공통 기준](standards/README.md)을 읽고, 해당 `product/NNN` 브랜치에서 아래 표의 제품 폴더를 연다. 기획은 `HANDOFF.md`, 현재 인수 요청과 판정은 `review/ACCEPTANCE.md`의 마지막 회차에서 확인한다.

웹GPT가 고정된 구현 커밋을 직접 실행한다. 일상적인 ZIP 전달은 생략한다. GitHub에는 공유 가능한 판정과 공개 재현만 남긴다.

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
