# 예약과 결제 화면의 한국어 검수 예제

아래 다섯 줄은 가상의 제품 문구다. 마지막 열은 앞으로 수행할 검사이며 앱에서 통과한 기록은 없다.

| Synthetic ID | Context | Source | Current Korean | Suggested Korean | Priority | English rationale | Acceptance check |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B01 | Cancel reservation dialog / secondary | Keep booking | 취소 | 예약 유지 | High | Both choices say Cancel. Name the outcome of leaving the booking active. | Confirm the reservation stays active in the test account. |
| B02 | Cancel reservation dialog / destructive | Cancel booking | 취소 | 예약 취소 | High | State what gets cancelled so the actions are distinct. | Confirm only the selected test reservation is cancelled. |
| B03 | Confirmation | Booking {id} cancelled | 예약이 취소되었습니다 | 예약이 취소되었습니다. 예약 번호 {id} | High | Restore the missing identifier without changing its token. | Render with a test ID and verify it appears exactly once. |
| B04 | Payment timeout | Status unknown | 결제 실패 | 결제 상태를 확인할 수 없습니다. | High | Unknown does not confirm failure. A retry prompt could lead to another payment. | Simulate a delayed response and check the status before enabling retry. |
| B05 | Settings | Remove | 삭제 |  | Hold | Does this detach a saved method or delete the account? Ask before changing the label. | Get the target object and action from the product owner. |

## 고객에게 돌려줄 때

1. 화면 번호, 버튼 위치와 실제 동작을 먼저 확인한다. 화면만 보고 두 버튼의 역할을 바꾸지 않는다.
2. 문자열 ID별로 원문과 수정안의 변수 이름과 개수를 대조한다. 같은 단어는 용어집과 맞춘다.
3. B05처럼 대상이 불분명하면 수정안을 비우고 담당자에게 확인 질문을 남긴다. 승인 전까지 해결로 집계하지 않는다.
4. 화면 검수와 동작 시험을 구별한다. 테스트 계정이나 기기 접근이 없으면 눌러서 검증했다는 표현을 쓰지 않는다.
5. 영문 사유, 우선순위, 보류 사유를 포함한 표를 전달한다. 합의한 한 흐름에서 화면 8장 또는 문구 60개 중 먼저 도달하는 한도로 검토한다.

[판매 전략](README.md)
