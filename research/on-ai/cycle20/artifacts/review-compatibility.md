# 20J 과거 원장 독립 재검수

**조회 전용 용도는 재현됐다. Second Count 20F의 과거 호환은 0/20으로 유지한다.** 기준표에서 나머지 네 열을 인정하더라도 80/100이며 목표 95점에 미달한다. 이전 작업을 현재 세션으로 인정하지 않는 보호 동작을 유지해야 한다.

## 검수 범위와 재현

- History-only-20J.zip SHA-256 aa0de1a9031843d85744749b5c1e7bdcac2c32b97bf3e4ecbc2f25638718fd8e 확인. 임시 해제본 README.md, history.py, check.py를 Python 3.11.9와 SQLite 3.45.1에서 검사했다.
- lab/extension/criteria.md와 lab/cycle20/expand/PLAN.md를 분리해 적용했다. 05→06 기록은 현행판 점수에 넣지 않았다. 20F ZIP 세 개와 05 원본, 시험 자원은 run.json의 해시로 구분했다. 사용자 자료, 실제 통화, 외부 서비스 없이 임시 복제본과 로컬 캐시, 루프백 Chromium 및 Anvil 31337만 사용했다.
- 독립 임시 트리에서 lab/cycle20/expand/run.py의 6단계를 실제 재실행했다. 모두 종료값 0이며 run.json, history.json, linked.json의 파싱 결과가 각각 원본과 일치했다. 종료값 0에는 예상된 20F의 05판 거부도 들어 있다.

## 원장 기능과 개인정보

05 Second-Count.zip의 기록기로 검토된 SAME 한 건과 대기 NEW 한 건을 생성하고 닫았다. 합성 DB의 SHA-256은 99f1f916b7947857c59d2abf50161376b939c085428345029108949feb7d40de로 reader.json의 예와 같았다. check.py 기본 22건에 실제 05 기록기로 만든 사본 관련 6건을 더한 28건이 reader.json과 일치했다. 정상 응답 15건과 예상 거부 13건이다. 별도 원장 28개를 확인한 수치는 아니다.

| 추가 수동 입력 | 관찰 |
|---|---|
| 기존 두 ID에 각각 동일 사유 | ALREADY_LISTED 두 번 |
| 같은 두 ID에 반대 사유 | REASON_CONFLICT 두 번. 기존 검토 표시는 그대로 유지 |
| 목록에 없는 합성 ID | NOT_IN_SNAPSHOT, 과거 표시는 null |

5개 응답 모두 allowWrite=false이며 작업 ID가 표준 출력에 없었다. 합계 2건, SAME·NEW 각 1건, 과거 검토 1건, liveSessionEvidence=UNVERIFIED, currentActions=0이었다. 조회 및 20F 거부 전후 DB 해시는 동일했다. 형식 오류, 스키마 차이, 잔여 WAL, 용량 초과 등의 거부를 빈 목록으로 표시하지 않았다. 메모리 역직렬화와 읽기 전용 질의는 닫힌 합성 사본을 전제로 한다. 원장의 출처·완전성 또는 다른 프로세스의 부재까지 증명하지 않는다.

05는 세대 0의 tasks만 보유한다. 20F는 세대 1902와 sessions, retry_window 등 현재 증빙 구조를 요구한다. 20F openQueue와 inspect로 반복 접근했을 때 Unknown journal generation이 재현됐다. history.json의 oldReopened는 05 기록기의 재열기다. 20F에서 과거 작업 조회, 중복·사유 충돌 거부, 검토 완료 전환, 재시작까지 이어지지 않는다. 20J의 목록 대조는 해당 절차를 대신할 수 없다.

**표현 개선** — README에서 --example은 메모리 전용이고 example.sqlite는 사용자가 따로 준비한 닫힌 합성 사본의 예시 경로라고 명시하면 첫 실행 혼선을 줄일 수 있다. “모든 결과”는 “각 조회 응답”으로 좁혀야 한다. 요약에는 allowWrite 필드가 없다. 충돌 때도 oldReviewFlag는 기존 행의 표시이며 입력 사유의 승인으로 해석할 수 없다. 표준 출력에서 ID를 생략해도 터미널 입력 표시, 존재 여부, 사유 일치, 검토 상태와 집계는 남을 수 있다. 실제 자료의 익명화를 보증하지 않는다.

## 정식 제품과 시험용 코드 구분

| 20F 대상 | 재현된 근거 | 해석 제한 |
|---|---|---|
| Count Once | 웹만 푼 폴더에서 Chromium으로 Box 37 질의에 A·B 충돌, 76개, HELD 확인. 같은 페이지에서 audit.js의 verifySeries에 좌석 자료 두 판을 직접 넣어 고유·중복·누락이 76·24·24에서 100·0·0으로 바뀜을 확인. null 직접 입력은 Invalid document. 05 수출물 4개는 20F totals.js와 compare.js로 재검증. 1~3판 보류, 4판 사람 검토 대기, 변경본 4개 거절 | 좌석은 별도 서명 자료와 범위를 주입한 엔진 시험이다. linked.mjs의 snapshot(null,1)은 검증기 전에 로더 호출에서 실패하므로 이 단언만으로 원본 누락 처리를 입증할 수 없다. 05 입력은 보존된 web-r1~4.json이며 이번에 05 웹에서 새로 생성하지 않았다. |
| Second Count | 20F session과 seating으로 신규·중복, 업무 교차, 끼어들기와 뒤늦은 확인, 모델·저장기 부재를 합성 시험했다. 연결 시험에서 동일 사건 및 사유가 배열과 메모리 SQLite tickets에 일치했다. 단독 회귀는 별도 c20f/voice-solo.json 및 review-voice.md의 동일 ZIP 근거로 구분했다. | run.json의 seat gateway 문구는 실제 통화 검증으로 읽으면 안 된다. 임시 tickets는 20F 세션 원장의 교체나 05 마이그레이션을 입증하지 않는다. |
| Order Gate | 20F 계약에서 다른 업무의 승인·검수 혼용, 검수 누락과 재사용을 거부했다. 웹 역할 보류가 가능했다. 05 ABI 일치, 순열 24개에서 처리 296개의 동작·성패 및 종료 상태를 대조했다. | 320은 개시 24개를 포함한 수다. 같은 번호는 hallA-08과 lot-08의 접미 08이며 계약 키는 다르다. 동일 원시 키의 자동 분리를 입증하지 않는다. 두 경로는 파일·메모리로 읽어 시험 코드가 만든 동일 승인 대상이며 두 실제 지갑 경로가 아니다. |

경로 점검에서 기존 scratch 제품을 정식 20F로 잘못 사용한 근거는 발견하지 못했다. run.py가 linked.mjs의 제품 참조를 각 ZIP 해제본으로 바꾼다. 다만 lab/verify-receipt.mjs, lab/coverage.mjs, src/allocation.ts 및 범위·서명 자료는 별도 시험 자원이다. 웹 과거 호환은 history.mjs의 제품 직접 대조를 근거로 삼아야 한다. lab/extension의 06판 Seat-Lab 결과를 현행 단독 시연으로 인용하면 안 된다.

연결 시험은 웹 결과와 음성 영수증의 사건 ID를 계약 키로 변환했다. 서명 누락 때 제출 수와 판본은 유지됐고 14단계 중 사용 성공은 한 번이었다. 전화 역할의 실행 권한 거절은 14단계와 별개인 20F role-check.mjs 및 c20f/order-test.txt에서 확인하는 항목이다. 별도 어댑터를 통한 설계 확장성까지가 입증 범위다. 제품 자체의 자동 연동, 운영 배포, 실통화 및 실제 권리 처리는 미검증이다.
