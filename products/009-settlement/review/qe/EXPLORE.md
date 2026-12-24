# 009 자동 실험

제품 ac0aecdd36ca4eca0e8e14a9cb30cdb4ff164e45 · 검수 기준 a96a696eb002e4acc5ad16480947ff20347a8a63

엔진 feature/auto-experiments @ 33da574d176ff99fb9762e22a3df702eb03dc2c1. 제품 폴더에서 엔진 루트를 PYTHONPATH에 포함한다. 합성 입력의 업무 열 전체를 전달하고 실험할 행, 열, 대체 값, 후속 구간을 엔진이 선택했다. 제품별 판정 규칙은 추가하지 않았다. 각 시작 행을 한 번 실행하고 변형마다 원본, 변경, 변경, 원본 순으로 반복했다. 호출 합계는 경계 재실행과 별도 검수 실행을 제외한다.

[전체 입력과 출력 연결 횟수](dependencies.csv) · [경계 양쪽 재실행](explore_boundaries.json)

표는 오류 수가 아닌 입력 변경에 따라 각 최상위 출력이 달라진 횟수다. 정상 응답은 호출이 안정적으로 완료된 경우이며 업무상 보류나 입력 오류 판정도 포함한다. 한 실험이 여러 출력에 영향을 줄 수 있고 원본 사본과 메타데이터도 출력에 들어간다. 실험이 집중된 구간은 전체 사용 빈도와 다르다. 경계는 표본별로 센다. 모든 입력의 보편적 임계값을 의미하지 않는다. 단일 변수 실험이고 정상 원본에도 공통으로 존재하는 오류나 다중 변수 관계는 놓칠 수 있다. 자체 합성 시험이며 독립 검수와 배포는 하지 않았다.

원장별 240회씩 총 720회 실험과 2,959회 호출을 수행했다. 원본 79행, 원장별 입력 열 합계 36개에 대해 616개의 입력과 출력 연결을 관찰했다. 164건은 실험 결과로 고른 후속 입력이다. 안정적 응답 689건 중 535건에서 출력 변화가 있었다. 나머지 31건은 날짜나 숫자 등 입력 검증으로 거절됐다. 예외, 반복 불일치와 새 검토 경고는 0건이다. 품목명 유니코드 분해 4건은 입력 표기 차이만 남았다.

18건의 인접 경계를 원장에 다시 입력해 18건 모두 변화를 재현했다. I1003의 공급가액 27,500원에서 27,499원으로 바꾸면 MATCH에서 HOLD로, 세액 2,750원에서 2,749원으로 바꾸면 MATCH에서 REVIEW로 전환됐다. R1003의 날짜를 마감일 다음 날로 변경하면 REVIEW에서 MATCH로 바뀌었다. 모두 규칙에 부합하는 변화다.

출력은 원장 종류와 고정된 행 ID로 찾은 거래 및 전체 합계다. 다른 거래의 변화가 요약 합계에 반영되지 않을 수 있다. 기존 4단계 변형 시험도 재실행했다. 엔진 단독 109/208건, 기본 검사 포함 208/208건 그대로다.

    python tests/explore_probe.py
    python tests/explore_confirm.py

[발주](explore_orders.json) · [입고](explore_receipts.json) · [청구](explore_invoices.json)

|입력|정상 응답|decision|reasons|delta|remaining|total|
|---|---:|---:|---:|---:|---:|---:|
|orders.cut|12|3|3|3|3|9|
|orders.date|34|19|19|19|19|19|
|orders.item|17|4|4|4|4|4|
|orders.line|17|10|9|10|10|11|
|orders.po|16|9|10|9|9|10|
|orders.price|40|33|34|36|4|36|
|orders.qty|29|18|10|4|24|4|
|orders.sku|16|9|10|9|9|10|
|orders.tax_code|16|6|10|4|4|4|
|orders.uom|16|7|8|7|7|7|
|orders.vendor|16|9|8|9|9|10|
|receipts.cut|12|3|3|3|1|9|
|receipts.date|42|19|19|19|19|19|
|receipts.doc|18|10|12|10|10|10|
|receipts.line|18|8|12|8|8|12|
|receipts.po|18|8|12|8|8|12|
|receipts.qty|34|20|23|28|28|28|
|receipts.ref|18|13|15|13|13|13|
|receipts.seq|18|7|9|7|7|7|
|receipts.sku|18|8|12|8|8|12|
|receipts.uom|17|7|11|7|7|7|
|receipts.vendor|17|7|11|7|7|11|
|invoices.cut|9|2|2|2|2|7|
|invoices.date|17|8|8|8|0|8|
|invoices.doc|13|7|8|7|7|7|
|invoices.line|13|6|8|7|6|8|
|invoices.net|27|24|26|24|24|24|
|invoices.po|13|7|8|7|7|8|
|invoices.price|27|24|26|24|24|24|
|invoices.qty|26|23|25|23|23|23|
|invoices.ref|13|10|11|10|10|10|
|invoices.seq|13|4|5|4|4|4|
|invoices.sku|13|7|8|7|7|8|
|invoices.uom|13|5|6|5|5|5|
|invoices.vat|21|16|20|2|2|2|
|invoices.vendor|12|7|8|7|7|8|
