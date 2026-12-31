# 합성 대조 자료 · 구현 전 정답

[목차](../README.md) · 모두 UTF-8 CSV, 첫 행 헤더, order_id는 텍스트다. Excel에서 열 때 텍스트 가져오기로 ID 열 형식을 고정한다. 원본 파일은 더블클릭 후 재저장하지 않는다. 기준은 KRW, 한 주문당 한 행, 수수료 차감 전 금액, 필터링된 결제 완료 기록이다.

|실행|주문|결제|기대값|
|---|---|---|---|
|R1|[주문](orders.csv)|[최초](payments.csv)|[정답](expected.csv)|
|R2|[주문](orders.csv)|[수정](payments-v2.csv)|[정답](expected-v2.csv)|
|R3|[추가 주문](edge-orders.csv)|[추가 결제](edge-payments.csv)|[정답](edge-expected.csv)|

R3은 01과 001 구분, 0원, 양쪽 중복, 부족과 초과의 상계, 양방향 누락을 묶었다. 각 7행, 고유 키 7개, MATCH 2, SHORT 1, OVER 1, DUPLICATE 1, 단독 키 각 1이다. 중복과 단독 키는 차액이 비어 있어야 한다. 숫자 0과 빈 값을 구분한다.

[JSON 요청](request.json) · [목표 응답](result.json). 등록한 파일 참조와 승인된 양식이 있다는 가정의 계약 예시다. 실행 증거가 아니다.
