# ON-AI · 세 개의 독립 시연과 소비아 검증 기록

2026년 12월 24일 한국 시간 기준 내부 연구본이다. **세 작품의 화면 검수를 통과했다. 대회 제출과 실제 운영은 보류한다.** 원본 ORBIT과 SOVIA, 운영 설정, 기존 공개 주소는 이번 실험에서 바꾸지 않았다. 비공개 자료를 공개 저장소에 통째로 복사하지 않는다.

### 바로 보기

1. [가벼운 체험판](artifacts/Triptych-20.zip)을 내려받아 전체를 풀고 Start.html을 연다. 주문 배분 변경, 이중 청구 37번, 취소된 질문에 대한 답변을 차례로 시도한다. 로컬 합성 자료이며 구성별 인터넷 연결이 필요 없다.
2. Recovery.html에서 수신함 끝의 두 기록을 복구한다. 다시 실행된 업무는 없다. 원래 거절은 거절로, 저장되지 않은 예약은 미해결로 남는다. [복구 원리와 한계](MISSING.md) · [실행 가능한 자료](artifacts/SOVIA-Recovery-20L.zip)
3. Lab.html에서 91개 판정과 모바일 화면을 확인한다. [독립 검수](artifacts/review-final159.md)는 PC에 별도 보관한 영상판 159개 파일에 관한 것이다. 영상판과 개인 녹화용 폴더는 GitHub 공유 대상에서 제외했다.

### 무엇이 적용됐나

|작품|직접 확인할 기능|확인 범위|
|---|---|---|
|[Count Once](artifacts/Count-Once-c20f.zip)|공급사 서류 60건과 40건에서 일련번호가 겹치는 24건을 찾아낸다. 정정해도 실물은 따로 확인한다.|[원본과 9개 변경 파일 비교](PREVIEW.md) · [모의 설치 자료](artifacts/Count-Once-Preview-20.zip)|
|[Second Count](artifacts/Second-Count-c20f.zip)|끼어들기 뒤의 답변은 저장하지 않는다. 확인된 정정은 해당 통화에 한 건만 기록한다.|[로컬 두 통화 교차 실험](FIELD.md) · [32개 순서와 재계산 도구](artifacts/Field-20.zip)|
|[Order Gate](artifacts/Order-Gate-c20f.zip)|같은 총액이어도 수취인 변경 뒤에는 재승인이 필요하다. 재사용을 거절한다.|[로컬 Nitro](NITRO.md) · [근거 자료](artifacts/Order-Gate-Nitro-20.zip) · [요청 순서](artifacts/review-overlap.md)|

소비아는 관측 결과와 업무 완료를 구분한다. ORBIT은 별도 임시 로컬 프로젝트에서 실제 수집 API로 관찰했다. 한 회차에 Count Once 4개, Order Gate 8개, Second Count 0개를 수집했다. 재생과 재시작 후에도 12개였다. 승인과 실행 권한은 원래 서비스에 남겼다. 전화 내용과 번호를 관제에 연결하지 않았다. 운영 플랫폼을 실제 구축했다는 뜻은 아니다.

- [동결 내역](FROZEN.md) · [데스크](artifacts/SOVIA-Desk-v2.zip) · [공통 판정 개선](LOCAL-EVIDENCE.md) · [20H](artifacts/SOVIA-Replay-c20h.zip) · [기록 호환](artifacts/History-only-20J.zip)
- [검증 원본과 화면](artifacts/Evidence-20.zip) · [항목](quality/parts.csv) · [경계](quality/boundaries.csv) · [점수 근거](quality/evidence.json) · [화면](quality/display.json)
- [재계산 방법](CAPSULE.md) · [연구 코드와 기록](artifacts/Research-20.zip) · [구성 요소 조사](COMPONENTS.md) · [권리 근거](artifacts/Components-20.zip)

### 최종 판정

화면 60개 조건에서 작품별 최저점은 Count Once 98, Second Count 99, Order Gate 98이다. 평가한 로컬 장면에 한정된다. 파츠와 필수 경계 91개 중 통과 71개, 미확인 20개다. 미확인은 0점으로 반영했다. 파츠 평균은 공통 93.75, Count Once 91.67, Second Count 75, Order Gate 75다. 목표 평균 98 및 파츠별 95와 필수 조건을 유지한다. 추가 실험 건수를 점수에 더하지 않았다.

### 출품 전 남은 일

- [Cognizant 안내](https://cognizant-agenticweb.devpost.com/)에 참가자 설명 조건이 있다. [세부 규정](https://cognizant-agenticweb.devpost.com/rules)과 함께 확인한 뒤 본인이 직접 쓴 자막과 시연이 허용되는지 확인한다. 합성 음성은 내부 시안이다. 실제 공개 버전과 일치하는 브라우저 영상, 스크린숏, 영어 설명, 공개 YouTube 링크가 필요하다.
- [Twilio 규정](https://twilio.devpost.com/rules)상 체험 계정의 ConversationRelay 제한이 있다. 코드 적용 조건과 추가 비용 유무를 먼저 확인한다. 심사용 실통화 번호, HTTPS 연결, 실제 발화와 중단, 공개 소스와 라이선스, 작동 영상이 남아 있다.
- [Arbitrum 대회 규정 3.1](https://openhouse.arbitrum.io/sao_paulo_version_open_house_buildathon_terms_and_conditions.pdf)에 따라 2027년 2월 8~28일 행사 기간에 실질적인 개발을 하고 지정 체인에 배포해 확인한다. 여기에서 말하는 Orbit 체인은 IL LABS 관제와 별개다.

권리와 개인정보, 실물 확인, 실제 서비스와 대상 체인에 관한 미확인 항목은 원본 표에 그대로 남겼다. 이 기록은 게시나 제출 승인으로 쓰지 않는다.
