# QE16-002 · 열 교환 대조 결과

계획과 동일한 버전의 사본, Windows 11 / Python 3.11.9. 5813215의 부모가 fff22bc임을 저장소 이력으로 확인했다. 수정판 review/ROUND2.md의 04가 등록된 열 의미의 교차 매핑 거절을 명시한다.

과거 버전은 두 열 매핑을 한꺼번에 교환하면 1행의 수량 2, 단가 100을 수량 100, 단가 2로 읽었다. 수량×단가만 대조하면 200으로 같아 놓친다. 원래 열·역순 헤더·정당한 별칭 매핑은 모두 2와 100 유지. 한쪽만 바꾸면 중복으로 거절했다. 따라서 정해진 표준 열 두 개의 매핑 선택지만 바꾼 4가지 조합 중 교차 선택 2개가 모두 필요하다. 수정판과 현행판은 같은 입력을 거절했다. 과거 동작과 이후 명시된 거절 규정의 차이다. 구판 명세 전체에 소급해 신규 결함으로 세지 않는다.

- mapping.jsonl은 각 프로세스의 직접 대조 7건과 reduce_case의 5·2·2건, 총 30호출이다. 내장 판정식은 사후 재현 전용이다. 세 소스 지문 모두 불변. 엔진의 계획 판단에는 넣지 않았다.
- 009 현행 test_public/test_reversed/test_change/test_new 모두 통과(4개 메서드). 010 현행 첫 결과 40건을 합성 채점기로 확인했다. 40/40 일치. 결과 지문 4ca76b907ffce5db5aa6f9f9daa6fcb2082099a6cb0f6f21eb5df42e0b18e567. 시각·세션에 따라 재실행 지문은 달라진다. 격리 작업 전후 각각 14·20개 파일 불변. 원본 전수 규칙·독립 인수 아님.

## 복원

PLAN의 과거 SHA 각각에서 products/009-settlement/src/engine.py와 존재하는 경우 columns.py를 SHA별 새 폴더에 보존한다. 고정 엔진을 PYTHONPATH에 두고 각 폴더와 현행 src에 대해 별도 프로세스로 python -B mapping.py <폴더> <SHA>를 실행한다.

QE15-001의 격리 루트에서 grader/009-settlement/public 및 grader/010-knowledge/public에 해당 현행 SHA의 tests/public/expected.csv를 둔다. 후자는 tests/score.py도 grader/010-knowledge/score.py로 준비한다. python -B <QE16-002>/check_existing.py로 별도 임시 사본에서 기존 고정 시험을 실행한다. 점수표는 실행기 학습과 격리한다. 공개 합성 자료만 사용하며 세션 자료 또는 원본 결과 파일은 커밋하지 않는다.
