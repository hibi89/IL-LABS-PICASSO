# 04 · 실행 구조와 자동화 계약

[목차](README.md) · 기술 제안이며 아직 실행 명령은 제공하지 않는다.

## 작업 경계

    로컬 화면 ─┐
    CLI 어댑터 ─┴─ 권한·입력 등록 → 작업 저장소 → 검증 → 대조 → 검산
                      ↑                               ↓
                   상태 조회 ← 검토 이력 ← 결과 스냅샷 → 출력 검증 → 발행

기본 배포는 Windows 11 x64 사용자 단위 설치, 로컬 전용 화면, Python 실행기와 SQLite다. 개발 환경이 없는 PC에서 실행하는 설치판을 목표로 한다. 화면과 CLI는 같은 응용 서비스를 호출한다. 기본적으로 네트워크와 외부 AI를 필요로 하지 않는다. 브라우저는 로컬 전용 주소로 제한하고 요청 출처와 세션을 확인한다. 임의 사이트가 실행·다운로드를 유발하지 않도록 상태 변경은 사용자 세션과 요청 검증을 요구한다.

|구성|입력과 출력|하지 않을 일|
|---|---|---|
|입력 어댑터|승인한 파일 핸들 → 제한을 둔 원본 사본과 행 출처|외부 주소 접근, 수식 실행, 원본 덮어쓰기|
|정규화|승인된 양식과 행 → 키·최소 단위·오류 목록|고객 이름으로 유사 매칭|
|판정 엔진|정규화된 두 목록과 규칙판 → 키별 결과와 근거|시간·화면 언어·사용자 메모에 따라 금액 변경|
|검산기|원본 집계와 결과 → 불변식별 통과 또는 차단|엔진이 만든 총액을 그대로 정답으로 사용|
|검토 서비스|키·기대 버전·메모 → 검토 사건|계산 결과를 수동으로 일치 처리|
|출력기|고정 결과와 검토판 → 파일, 검증 기록과 파일 지문|필터 때문에 행 누락, 일부만 성공으로 반환|

## 저장 모델

모든 테이블의 첫 경계는 workspace_id다. 실행 조회와 결과 다운로드마다 작업공간 접근 권한을 재검사한다.

|기록|식별자와 핵심 필드|제약|
|---|---|---|
|profile_version|profile_id, revision, store, roles, headers, columns, formats, allowed_statuses, basis, approved_at|불변 판본. 기간·파일은 실행마다 새로 지정|
|source|source_id, role, digest, byte_count, sheet, header_row, sealed_at|작업공간 밖 경로를 요청으로 받지 않음|
|run|run_id, request_key, request_digest, rules_version, period, currency, status, attempt, previous_run_id|공간과 요청키 조합 유일. 이전 실행 삭제·갱신 금지|
|input_row|run_id, role, record_no, physical_range, raw_id, key, raw_amount, minor, flags|한 행당 한 기록. 금액 미상은 null|
|finding|run_id, key, primary_code, reasons, delta_minor, review_revision|키마다 한 건. 근거 연결은 별도 행 참조|
|review_event|event_id, run_id, key, prior_version, next_version, actor, note, time|기대 버전 일치 시에만 추가|
|artifact|artifact_id, run_id, review_version, lang, digest, state, relative_ref|발행 식별자 유일. 기존 파일을 수정하지 않음|
|audit|event_id, run_id, action, role, timestamp, reason_code|원문·절대경로·고객명·식별자 값을 일반 로그에 남기지 않음|

두 파일 역할 순서, 원본 지문, 매핑판, 규칙판, 기간, 매장, 통화와 해석 옵션을 정렬된 형식으로 묶어 요청 지문을 만든다. 언어와 검토 메모는 계산 지문에서 제외한다. 보고서에는 별도 언어와 검토판을 붙인다. 같은 파일명에 내용이 바뀌면 새 실행이다. 같은 내용에 이름만 다르면 기존 결과를 안내한다. 서로 다른 고객 공간의 중복 여부는 외부에 알리지 않는다.

## CLI와 HAELA·L4 연결 제안

manifest에는 program_id, version, actions, input_schema, result_schema, permissions, side_effects, timeout, retry_policy를 명시한다. UTF-8 JSON 요청 1개와 결과 1개를 사용한다. stdout에는 계약 결과만, 진단에는 실행 ID와 오류 코드만 기록한다. 파일은 사전에 등록한 로컬 참조로만 지정한다. [요청 예시](fixtures/request.json)와 [응답 예시](fixtures/result.json)는 합성 목표값이다.

|행동|필요 권한|부작용과 한계|
|---|---|---|
|inspect|source.read|열 후보와 예외만 반환. 실제 열 확정 불가|
|compare|source.read, run.create|승인된 설정판으로 내부 실행 생성|
|status|run.read|실행 ID 또는 요청키로 조회. 새 실행 없음|
|explain|run.read|사유와 허용한 출처만 반환. 원본 전체 반환 금지|
|review|review.write|사람이 기대 버전을 넣어 메모·상태 변경|
|export|report.create|승인된 목적지와 고정 판본에서만 생성. 외부 전송 불가|

자동화 측은 등록·권한·호출 순서와 결과 검산을 담당하고 제품은 판정·저장·중복 방지·복구를 책임진다. 외부 시스템이 없어도 단독 실행되어야 한다. 통합 시험 전에는 연동 완료나 L4 인증을 표시하지 않는다.

## 실패와 복구

- 실행 상태는 RECEIVED → VALIDATING → COMPARING → CHECKING → COMMITTED다. 검토 필요 여부는 별도 decision 값 CLEAR, REVIEW_REQUIRED, INCOMPLETE로 반환한다. CLEAR도 지급 승인이 아니다. 차단은 BLOCKED, 안전한 취소는 CANCELLED다.
- 저장 전에 요청키를 원자적으로 점유한다. 같은 키와 내용이면 같은 실행 ID를 주고, 내용이 다르면 KEY_CONFLICT로 거절한다. 동시에 서로 다른 키로 같은 자료가 오면 실행 지문으로 기존 실행을 안내하고 강제 재계산은 사람의 명시적 선택만 허용한다.
- 작업자가 바뀌면 세대와 작업자 식별자를 함께 갱신한다. 최종 저장은 현재 세대와 소유자를 확인하는 한 트랜잭션에서만 허용한다. 늦은 작업자는 결과를 덮지 못한다.
- COMMITTED와 파일 발행은 분리한다. 목적지와 같은 볼륨에 임시 작성 → 다시 읽어 검산 → PREPARED 기록 → 충돌 없는 최종 이름으로 이동 → PUBLISHED 기록 순서다. 이동 직후 중단되면 기존 파일 지문과 준비 기록을 대조한다. 일치하면 기록만 복구하고 다르면 격리한다.
- 응답을 잃었거나 발행 여부를 모르면 호출자에게 UNKNOWN, retry_allowed=false를 준다. status 조회 후에도 불명확하면 사람이 확인한다. 취소 직전에 저장이 완료되면 취소 성공으로 꾸미지 않는다.
- 폴더 자동화는 승인된 파일 두 개와 완료 표식이 한 묶음일 때만 시작한다. 복사 중 파일·역할 누락·새 열·새 상태 코드·외부 경로 참조가 있으면 멈춘다. 첫 버전 수동 업로드에는 자동 수집 문구를 쓰지 않는다.

## 자료 수명과 회복

기본은 예제와 고객별 작업공간 분리, 운영 계정·전체 카드번호·불필요한 개인 열 수집 금지다. 등록 전 최소 열만 남긴 사본을 안내한다. 일회 모드는 종료 전 결과 저장을 확인하고 임시 사본과 세션을 정리한다. 재실행 이력은 사용자가 보존 기간과 저장 위치를 선택한 프로젝트 모드에서만 유지한다. 양식만 저장하면 실제 값과 파일 경로를 제외한다.

보관본은 접근 제한과 검증된 보호 수단을 갖춘 경로만 사용한다. 백업에는 규칙판, DB 일관 사본, 필요한 원본 사본, 결과 지문과 복원 목록을 포함한다. 비밀번호·세션·장치 자격증명은 제외한다. 복원은 빈 대상에 먼저 수행하며 버전·행 수·합계·권한·검토 이력·출력물을 대조하고 재로그인 후 전환한다. 실패 시 기존 대상은 그대로 둔다. 백업 만료와 고객이 이미 내려받은 사본의 삭제 책임은 별도로 안내한다. 보호·삭제·타 장비 시험 전에는 보안 보증이나 복구 보장을 판매하지 않는다.
