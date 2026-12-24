# 해커톤 세 작품 심사 리허설 · 2026-12-24

[최종 촬영 대본 3편](final-stories-2026-12-24.md) · [공통 영상 제작 기준](https://github.com/hibi89/IL-Reel-Studio/blob/main/docs/STORY.md) · 아래는 초기 실험 제안이며 촬영은 최종 대본을 우선한다.
**심사위원이 직접 입력을 바꿔도 잘못된 업무 실행을 막을 수 있을까?**

세 작품은 독립적으로 시연한다. Count Once는 근거, Second Count는 사용자의 의도, Order Gate는 실행 권한을 검증한다. 장기적으로 소비아(SOVIA)에 남길 자산은 실패 사례와 재현 가능한 검증 방법이다.

제안 단계. 기존 출품본 유지. 로컬 시험 수는 합격률이 아니다. 로컬 근거는 lab/cycle19/STATUS.md 및 outputs/cycle19/binder19b 참조.

## 1 Count Once | 구매 검수자
첫 질문은 "37번 상자를 누가 두 번 셌나?" A 60 + B 40에서 공통 번호 24개를 빼면 고유 번호는 76개다. 실물 입고를 증명하지 않는다.
실험: 심사자가 중복 번호 하나를 미사용 번호로 교체하면 77개, 다른 중복 번호로 교체하면 76개다. 전자는 양쪽에 있던 번호 하나를 한쪽에서만 교체한다. 원본 서명은 유지하고 가정 결과를 분리한다. 서명 파손은 집계 확정 금지. 번호별 두 출처와 보류 이유를 보여준다.
공개 URL에서 별도 브라우저 클라이언트가 명세 JSON을 발견하고 런타임과 상호작용하도록 재검증. 실패하면 영상보다 먼저 고친다. AI 내레이션과 참가자 설명 권고 충족 여부 별도 확인.
https://cognizant-agenticweb.devpost.com/rules

## 2 Second Count | 현장 통화 담당자
실험: 음성 재생 도중 40을 14로 정정. 확인 전 끊기면 확정 0건, 확인 후 저장 응답만 유실되면 재연결해 14 한 건만 복원. 신원과 요청을 확인하지 못하면 이전 내역 노출 금지. 발언 중단 시점, 복창, 최종 저장 건수 기록.
모의 통화와 실통화 증거 분리. 실제 번호 또는 발신 트리거와 심사 기간 가용성 확인 전 제출 보류.
https://twilio.devpost.com/rules

## 3 Order Gate | 공동 지급 승인자
실험: 예시로 100만 원 중 A 76만 원은 고정하고 B에게 갈 24만 원을 C로 변경한다. 동일 총액에서 수취인만 바꾼 수정본으로 구승인 실행 시도. 변경 전후 잔액 차이 0, 재승인 뒤 새 배분만 1회, 재전송 0회 추가. 앱을 거치지 않고 동일한 검증을 컨트랙트에서 확인. 응답 유실은 영수증 대조 전까지 미확인.
입고 조건은 로컬 가스 증가가 확인되어 별도 후보로 유지. 대회 기간 실질 개발 및 허용 체인 배포 증거를 확보한다.
https://openhouse.arbitrum.io/sao_paulo_version_open_house_buildathon_terms_and_conditions.pdf

## 다음 검수에 남길 기록

실험마다 구현 커밋, 환경, 변경한 입력 하나, 기대 결과, 실제 결과, 증거 위치, 판정을 기록한다. 아직 실행하지 않은 실험은 미확인으로 남긴다.

- 채택 전에는 같은 입력을 기존판과 개선판에 넣고 정상 업무가 그대로 되는지도 대조한다.
- 발견한 오류는 최소 재현 사례로 줄여 해당 제품의 회귀시험에 추가한다. 다른 작품에는 같은 실패 원리가 재현될 때만 적용한다.
- 핵심 시연이 짧고 명확해지는지 확인한다. 추가 기능이 심사 장면을 가리면 별도 실험으로 남긴다.

## 비교 근거
https://cloud.google.com/blog/products/ai-machine-learning/adk-hackathon-results-winners-and-highlights
https://cloud.google.com/blog/topics/developers-practitioners/winners-and-highlights-of-the-gemini-live-agent-challenge
https://blog.arbitrum.foundation/open-house-nyc-buildathon-concludes-meet-the-winning-teams/