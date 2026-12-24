# 010 자동 관계 발견 실험

제품 14f0d8e3108778757bf044edd59227829dbd37f9 · 기준 검수 eda0017ca5bdb9bd0647b25e2fcc7ad43f21301d

|171건 중 표시|건수|
|---|---:|
|old 기존 공개 채점기|48|
|paired 기존 사유 계약 도입 전 결합|131|
|manual 사유 계약 포함|171|
|auto 자동 발견만|95|
|hybrid 기존 공개 채점기 + 자동 발견|113|
|사유 계약 도입 전 결합 + 자동 발견|141|

자동 발견은 중복 25/26, 확실성 30/41, 라벨 30/45, 무관한 동일 사유로 교체 10/40을 표시했다. 다른 오류 19개는 놓쳤다. 구조 경고 10건, 약한 목록 경고 15건, 문자열 관계 경고 70건이다. 정상 원문 1/40과 허용된 대체 표현 11/40에 오경고가 났다. 모두 문자열 관계였다. Q15는 같은 FOUND라도 사유가 달라 잘못 표시됐다. 분할 변경 시 단독 95~100건, 정상 1건 및 대체 표현 10~15건에 경고가 났다. 원문 의미와 편집 내역까지 확인하려면 기존 검사가 필요하다. 기존 HTTP 변형 72건은 전부 통과했고 주입 오류 통계와 분리했다.

재현 시 새 출력 경로를 사용한다. alternative의 이전 검사 열은 비교 대상에서 제외한다.

    python -m src.accept --input tests/public --output auto-base
    python -m tests.qe_pilot auto-run
    python -m tests.qe_reason_checks auto-run auto-base/results.json
    python -m tests.auto_probe auto-base/results.json auto-run/comparison.json

## 방법과 한계

엔진 feature/auto-relations @ fdfebb39d269d585a40497165963f6a23c39b886. 제품 루트에서 엔진 루트를 PYTHONPATH에 추가하고 기존 제품 의존성을 사용한다. Python 3.12.16에서 실행했다. 정렬한 사례 ID 순번을 5로 나눈 나머지로 평가 묶음을 정했다. 모델별로 나머지 네 묶음의 정상 출력만 전달했다. 정답표, 사례별 사유와 변형 이름은 학습에 사용하지 않는다. 같은 사례의 변형은 학습에서 제외했다. 이미 알고 있던 시험 유형으로 목록 중복 후보 기준을 수정한 뒤 재측정한 수치다. 완전히 새로운 제품을 대상으로 한 독립 시험은 아니다.

[auto.csv](auto.csv)의 fault=1은 주입 오류다. alerts는 [models.json](models.json)의 해당 fold 안에서 0부터 시작하는 후보 번호다. auto는 원본 대비 새 경고가 있을 때만 1로 센다. 정상 대조군에는 경고 자체를 센다. hybrid는 old 또는 auto다. structural은 산술과 복수 원소 목록 관측 3건 이상인 중복 검사, weak는 그보다 적은 목록 경고, mapping은 문자열 조건부 일치 경고다. [sensitivity.csv](sensitivity.csv)는 같은 사례를 무작위로 섞어 5분할한 10회 결과다. 열별 경고는 자동 판정이나 배포 승인에 연결되지 않는다. 제품 구현과 원본 브랜치는 변경하지 않았다.

