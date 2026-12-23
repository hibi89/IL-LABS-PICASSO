"""Add a local illustrated field guide for reviewed synthetic screenshots only."""
from pathlib import Path
import sys
screens, destination = map(Path,sys.argv[1:])
if destination.exists(): raise FileExistsError(destination)
c=screens
import base64
guide=Path(__file__).with_name('Guide.html').read_text(encoding='utf-8-sig')

def shot(k,label):
 raw=base64.b64encode((c/(k+'.png')).read_bytes()).decode()
 return f'<details><summary>{label}</summary><a href="data:image/png;base64,{raw}" download="{k}.png"><img alt="{label}" src="data:image/png;base64,{raw}"></a>화면을 누르면 원본 크기로 저장됩니다. 합성 자료 예시입니다.</details>'
guide=guide.replace('</style>','''summary{cursor:pointer;color:#164788;padding:12px 0;font-weight:bold}details{border-top:1px solid #ccdbea}img{width:100%;height:auto}nav a{padding:6px 0}label{display:block;padding:7px 0}input{width:19px;height:19px;vertical-align:middle;accent-color:#174ea6}.task{border:1px solid #aec4da;padding:18px;margin:22px 0}.task h2{border:0;padding:0;margin:0;font-size:22px}.task p{margin:6px 0}label:has(:checked){color:#106541}@media print{.task{break-inside:avoid}details{display:none}}</style>''').replace('<nav>','''<div class="task"><h2>11월 30일에 끝난 출장에도 새 기한이 적용될까요?</h2>
<p>연습 결과는 <strong>11월 30일은 14일, 12월 1일은 7일</strong>입니다. 두 날짜 모두 당시 유효한 기한입니다.</p>
<p>처음 설정한다면 <a href="#install">설치</a>부터 시작하세요. 운영 자료가 있는 PC에서 연습 조직을 만들지 마세요. 왼쪽 메뉴가 보이지 않으면 화면 위의 업무 메뉴 열기 또는 접기 버튼을 누르세요. 예제가 이미 게시됐다면 세 번째 단계부터 확인하세요.</p>
<label><input type="checkbox"> 작성자가 Example의 세 CSV를 함께 검증하고 심사를 요청했습니다. <a href="#go">등록 방법</a></label>
<label><input type="checkbox"> 운영자가 백업을 대조한 후 다른 승인자가 게시했습니다.</label>
<label><input type="checkbox"> 열람자가 두 날짜의 제4조와 제7조를 비교했습니다. <a href="#read">검색 조건</a></label>
<label><input type="checkbox"> 수신자가 본인 계정으로 기록 ID를 열고 원문을 확인했습니다.</label>
<small>체크 표시는 이 페이지에서만 유지됩니다. 실제 프로그램 상태를 읽지 않습니다.</small></div>
<nav><a href="#help">막힌 단계 찾기</a>''')
guide=guide.replace('<h2 id="safe">',shot('05-lookup','화면 1 · 조회 조건과 인용 위치')+shot('06-compare','화면 2 · 14일에서 7일로 변경된 근거')+shot('10-reopen','화면 3 · 수신자가 열어 본 기록')+'''<h2 id="help">어디에서 막혔나요?</h2>
<details><summary>검증은 끝났는데 검색되지 않아요</summary>심사 요청만으로는 게시되지 않습니다. 승인자에게 게시 여부를 확인하고, 출장 종료일과 자료 기준일이 뒤바뀌지 않았는지 살펴보세요. 제한 자료라면 담당자에게 열람 범위를 확인하세요.</details>
<details><summary>두 규정이 다른 답을 보여요</summary>둘 중 하나를 임의로 고르지 마세요. 적용일과 대상, 양쪽 원문 위치를 검토 메모로 남겨 규정 담당자에게 확인하세요.</details>'''+shot('08-conflict','상충을 보류한 화면')+shot('09-split','분할된 조항을 검토하는 화면')+'''<details><summary>기록 ID가 있는데 열리지 않아요</summary>수신자 계정과 현재 열람군을 확인하세요. 권한이 바뀌었다면 원문을 복사해 전달하지 말고 운영자에게 기록 ID로 문의하세요.</details>
<details><summary>복원 후 잠금이 풀리지 않아요</summary>원본과 백업을 보존하세요. 운영자가 해당 조직의 최신 권한 명부를 대조하기 전에는 열람을 재개하지 마세요. 복구키나 암호를 문의에 첨부하지 마세요. <a href="#safe">복원 순서</a></details><h2 id="safe">''')
destination.write_bytes(guide.encode('utf8'))
