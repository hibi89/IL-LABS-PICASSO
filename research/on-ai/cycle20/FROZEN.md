# 세 작품의 고정본과 운영 실험실

2026-12-24 · 연구용 내부 보관 · 세 출품작은 독립 실행한다. 공개·배포·대회 접수는 하지 않았다.

[소비아 실험실 V2](artifacts/SOVIA-Desk-v2.zip)를 내려받아 압축을 풀고 SOVIA-Desk-v2.html을 연다. 브라우저에서 한국어로 15개 장면과 별도 예약 실험을 볼 수 있다. 이 화면은 합성 데이터로 실행한 기록의 재생이다. 저장, 승인, 송금, 전화, 운영 관제 명령은 보내지 않는다.

|파일|SHA-256|
|---|---|
|[Count-Once-c20f.zip](artifacts/Count-Once-c20f.zip)|`de61b0d393559bfd670eb2fcf1d61cc80b49435aa08b919efdbe9953a86c0343`|
|[Order-Gate-c20f.zip](artifacts/Order-Gate-c20f.zip)|`c3304d06b09ecc55e634ea2dfbc7451036c469bf8edab13cfebdfcabfbd73ac3`|
|[Second-Count-c20f.zip](artifacts/Second-Count-c20f.zip)|`bbd606fedfb1f35983662247c26c6817f464fc34e852e7cc0db15ed83ba04cb8`|
|[SOVIA-Replay-c20f.zip](artifacts/SOVIA-Replay-c20f.zip)|`50c6b9edaf0bd8da48af2d04f7ff06a42669f8a4af83c8a9b8db715f23311b23`|
|[SOVIA-Desk-v2.zip](artifacts/SOVIA-Desk-v2.zip)|`6c5128675e167ef8171511437479638adff8adaa6614d86b90bcd2ef355c1d98`|

- Count Once는 서명이 유효한 두 명세서의 중복을 발견하고 정정 후에도 실물 확인을 남긴다.
- Second Count는 발언 취소, 지연된 응답, 재확인, 저장 응답 유실을 분리한다. 로컬 수신과 브라우저 리허설을 실행했다. 실제 통화는 미검증이다.
- Order Gate는 금액이 같아도 수취인이 달라지면 이전 승인을 거절한다. 로컬 체인과 합성 주문만 사용했다. 대상 체인 배포나 이체는 없었다.
- SOVIA-Replay-c20f는 비교용 내부 원본이다. 보류 이유가 섞일 수 있다. 담당자 대기 2건은 승인 사용을 요청하지 않아 거절 횟수에 포함하지 않는다. 수령번호 불일치에 따른 보류는 사람의 별도 보류와 구분한다.
- 소비아 설계 규격을 참고해 읽기 전용으로 실험했다. ORBIT 로컬 수집기에는 입고 4건과 승인 8건만 전달했다. 통화는 연결 범위에서 제외했다. 두 참조 제품의 저장소와 출품 공개판은 변경하지 않았다.

각 실행 ZIP의 안내와 범위를 먼저 읽는다. 실제 주문, 신분 정보, 녹취, 개인 지갑을 넣지 않는다. 검수 결과는 합성 자료와 로컬 환경에 한정된다.
