# 010 R4 사유 검수 · 2026-12-24 KST

RuleLens product/010 14f0d8e3108778757bf044edd59227829dbd37f9 · 이전 검수 9e8d43a4a23c1f27e10685132c7bfc23dba33aef · Quality Engine feature/decision-reasons 9722a8697aa9cee59cd48a5dfd7ab98eddfc906c

기존 공개 40건과 API 변형 72건은 새로 실행해 모두 통과했다. 사유 계약은 공개 40건에 적용했다. 별도의 72건은 기존 출장 비교 불변량만 재확인한다. 제품 소스와 판매 점수 변경 없음. 독립 검수나 Windows 설치본 시험은 수행하지 않았다.

|원본 응답에 주입한 오류|이전 결합|사유 검사 추가|
|---|---:|---:|
|사유가 무관한 동일 문장으로 교체됨|0/40|40/40 보류|
|나머지 오류|131/131|131/131|
|정상 응답 순서 대조에서 오경보|0/42|0/42|

[213건별 비교](reason-pairs.csv) · [추가 대조군](controls.json). before, after의 1은 자동 통과 차단이다. 전체 171개 주입 오류에 대한 차이는 76.6%에서 100%다. 기존 40건은 같은 오답을 반복한 시험이므로 서로 다른 의미 오류 40종으로 해석할 수 없다.

사례별 19개 사유 유형에 정상 R4 문구와 명시적 대체 문구를 고정했다. 미등록 문구는 잘못된 사유로 확정하지 않고 unverified_reason으로 보류한다. 원문 기준을 본 작성자가 직접 정의한 합성 회귀 시험이다. 미등록 정상 표현도 검토 대상이 된다. 실제 사유의 사실성·문맥을 자유롭게 추론하지 않는다.

추가 대조에서는 타 판정 사유 교환 40건 및 같은 판정의 다른 사유 교환 23건을 모두 incompatible_reason으로 차단했다. 빈 사유 40건과 반대 문장 덧붙이기 40건도 차단했다. 등록한 대체 표현 40건과 공백·한글 분해 표기 40건은 통과했다.

## 재현

엔진 위 커밋의 루트를 PYTHONPATH에 포함하고 제품 폴더에서 새 출력 폴더를 사용한다.

    python -m src.accept --input tests/public --output run/reason-accept
    python -m tests.qe_review run/reason-accept/results.json
    python -m tests.qe_pilot run/reason-pilot
    python -m tests.qe_reason_checks run/reason-pilot run/reason-accept/results.json

마지막 명령은 종전 paired.csv와 213행의 이름·원래 판정·결함 여부를 대조하고 사유 검사 결과를 추가 확인한다. 다음 버전의 정상 사유 변경은 별도 검토 후 계약을 갱신한다.
