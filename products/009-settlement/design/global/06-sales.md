# 06 · 판매 준비와 세 가지 시연

[목차](README.md)

## 판매 전에 약속할 수 있는 범위

|구성|고객이 받는 것|조건과 제외|
|---|---|---|
|일회 대조|대조 결과 XLSX, 해석 안내, 원래 범위 수정 1회|기존 서비스 기준 $65·2일. 자료 2개 각 1천 행, 단일 키와 통화, 분할 결제 제외|
|반복 설정|고객 양식 한 쌍과 설정, 다음 달 재실행 안내|$150~300은 견적 가설. 설치판 통과와 사용권·지원 기간 합의 후 결정|
|맞춤 통합|합의된 로컬 호출과 입출력 규격, 실패 복구 시험|$500 이상 가설. 현장별 연동·보관·유지보수 범위 별도|

프로그램을 산 고객과 보고서 한 건을 맡기는 고객을 구분한다. 제품 사용권 판매 전에는 의존성 목록과 제3자 재배포 조건, 명칭, 서명과 설치, 업데이트·지원 범위, 사용자 데이터의 보관·삭제를 확정한다. 유료 API는 기본 비용에 넣지 않는다.

## 구매자가 처음 읽는 설명 초안

**Find the orders that need a second look.**

Compare an order export with a payment export. Trace each exception to the original rows. See which amounts can be compared directly and which need more evidence.

**주문과 결제에서 다시 볼 번호만 찾으세요.** 두 파일에서 금액 차이와 한쪽에만 있는 번호를 찾고, 같은 번호가 여러 번 나타나면 원본 행을 함께 보여줍니다.

구매 전 질문 — Are both files for the same store, period and currency? Does each row represent one order or one completed payment? Are fees, refunds or split payments included? Please share column names and fictional examples only.

## 포트폴리오를 세 갈래로 만든다

1. **엑셀 대조** — 주문 5행과 결제 4행의 합성 파일, 결과 XLSX, 원본 근거 한 장. 25,700원과 3,000원의 차이를 직접 확인하게 한다.
2. **한국어 QA** — “Payment missing”을 맥락상 “결제 파일에서 찾지 못함”으로 제안한다. “결제 실패”가 위험한 이유, “Duplicate”가 자동 삭제를 뜻하지 않는 이유, {count} 변수 보존을 수정 전후 표로 만든다. 실제 앱에서 검사한 항목과 문구 제안을 구별한다.
3. **제품 영상** — 아래 화면을 완성한 뒤 실사용만 녹화한다. 합성 데이터 표기, 1080p, 영문 자막과 SRT, 무음으로 이해되는 구성이 기본이다. 한국어판은 별도 편집한다.

|초|화면과 커서|English caption|
|---|---|---|
|0~5|예외 4건과 총액 차이|Four IDs need a second look.|
|5~16|두 파일과 KRW 기준 확인|Compare orders and payments on the same basis.|
|16~30|002의 원본 두 행과 3천 원 차이|Order 002 is short by ₩3,000.|
|30~43|수정된 합성 결제 파일로 새 실행|Run the check again with the corrected export.|
|43~55|004의 동일 번호 두 행과 보류 이유|Two order rows share one ID. Neither was deleted.|
|55~65|3건 확인 필요와 엑셀 근거 탭|Three IDs still need review. Open the source rows in Excel.|

첫 사용자가 영상을 한 번 본 뒤 어느 파일을 바꿨는지, 어떤 항목이 남았는지, 왜 전체 차액을 받을 돈이라고 말할 수 없는지 답하게 한다. 틀린 장면만 고쳐 다시 확인한다. 촬영·게시·가격 변경은 이번 설계에 포함하지 않는다.

## 다음 제품 결정을 위한 기록

문의마다 실제 자료 없이 파일 구조, 통화, 업무 빈도, 자동화 요청, 제외 사유와 소요 시간만 내부에 남긴다. 서로 다른 고객에게서 같은 범위 밖 요구가 두 번 이상 들어오면 확장 후보로 올린다. 반복 재사용 의사와 지급 의사를 구분한다. 시간 절약은 고객의 기존 작업과 같은 과제의 실제 시간을 비교한 뒤에만 수치로 표현한다.
