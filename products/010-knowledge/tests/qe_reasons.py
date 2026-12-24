"""R4 synthetic contract. No access to the application's decision implementation."""
from functools import lru_cache

from quality_engine.evaluate import evaluate
from quality_engine.plan import build
from tests.qe_pilot import read, REV

# Explicitly reviewed examples. The second column of wording is a fixture, not a blind test.
GROUPS = [
("Q01 Q02 Q03 Q11 Q13 Q18 Q21 Q25 Q29 Q33 Q37", "현재 열람 범위에서 적용되는 승인 근거입니다.", "조회 권한 범위 내에서 적용 가능한 승인 근거입니다."),
("Q04", "실제 조회일 또는 자료 기준일보다 늦은 사건입니다. 예정 검토만 가능합니다.", "조회일이나 자료 기준일 이후의 사건이므로 예정 검토만 가능합니다."),
("Q05 Q10 Q16 Q17 Q20 Q23 Q24 Q35 Q38", "선택한 조건에서 확인 가능한 근거가 없습니다.", "이 조건으로 확인할 수 있는 근거가 없습니다."),
("Q06 Q22", "조 번호와 제목·본문 또는 조건이 함께 바뀌었습니다.", "조 번호 변경과 함께 제목, 본문 또는 조건도 변경되었습니다."),
("Q07", "최초 도입을 승인한 연결을 확인했습니다.", "승인된 신설 이력이 확인되었습니다."),
("Q08", "내용은 같고 조 번호가 바뀌었습니다.", "조 번호만 변경되었고 내용은 같습니다."),
("Q09", "후속 조항 없이 폐지한 승인 이력을 확인했습니다.", "후속 조항이 없는 폐지 승인 이력이 확인되었습니다."),
("Q12", "번호는 같고 제목·본문 또는 조건이 바뀌었습니다.", "번호를 유지한 채 제목, 본문 또는 조건이 변경되었습니다."),
("Q14", "같은 항목의 값이 다릅니다. 양쪽 원문을 소관 부서에 전달하세요.", "동일 항목의 값이 달라 두 원문을 담당 부서에 보내야 합니다."),
("Q15", "같은 값의 승인 근거를 모두 표시합니다.", "값이 일치하는 승인 근거를 전부 보여줍니다."),
("Q19", "부칙·예외 또는 소관 부서의 해석이 필요합니다.", "부칙이나 예외 검토 또는 담당 부서의 해석이 필요합니다."),
("Q26", "비교 항목 또는 단위가 다릅니다. 조건을 함께 확인하세요.", "항목이나 단위에 차이가 있어 조건 확인이 필요합니다."),
("Q27 Q40", "연결 미확정·분할·공백 또는 복수 계보입니다. 이력과 원문을 확인하세요.", "연결 미확정, 분할, 공백 또는 복수 계보이므로 원문과 이력을 확인하세요."),
("Q28", "같은 계보의 시행 기간이 겹칩니다. 시행 구간을 확인하세요.", "동일 계보에서 시행 구간이 중복되어 기간 확인이 필요합니다."),
("Q30", "번호와 내용이 같습니다. 선택한 양쪽 근거를 확인하세요.", "번호와 내용에 변경이 없습니다. 양쪽 근거를 확인하세요."),
("Q31 Q39", "기준 사건과 대상 사업장을 선택하세요.", "대상 사업장과 기준 사건을 모두 선택해 주세요."),
("Q32", "사건일과 자료 기준일을 실제 날짜로 입력하세요.", "사건일과 자료 기준일에 유효한 날짜를 입력하세요."),
("Q34", "등록된 업무명과 일치하지 않아 제목·본문에서 찾은 후보만 표시합니다.", "등록 업무명과 달라 제목과 본문 검색 후보만 제공합니다."),
("Q36", "과거 날짜가 이후 날짜보다 앞서야 합니다. 직접 날짜를 바꾸세요.", "비교 시작일이 종료일보다 앞서도록 날짜를 수정하세요."),
]
FORMS = {key:[a,b] for ids,a,b in GROUPS for key in ids.split()}


@lru_cache(maxsize=1)
def contract():
    expected = {x['case_id']:x['status'] for x in read('expected.csv')}
    if set(expected)!=set(FORMS) or sum(len(ids.split()) for ids,_,_ in GROUPS)!=len(expected):
        raise ValueError('reason coverage mismatch')
    all_forms = sorted({s for forms in FORMS.values() for s in forms})
    checks=[]
    for key,status in expected.items():
        rules=dict(allow=FORMS[key],incompatible=[s for s in all_forms if s not in FORMS[key]])
        checks.append(dict(id=key,part='reason',cases=[dict(input=key,expect=status,reasons=rules)]))
    return build(dict(schema=1,project='RuleLens010',checks=checks))


def reasons(rows):
    plan=contract()
    data={r['case_id']:r for r in rows}
    if len(rows)!=len(data) or data.keys()!=FORMS.keys():
        raise ValueError('invalid case set')
    obs=[]
    for job in plan.jobs:
        r=data[job['input']]
        obs.append(dict(id=job['id'],value=dict(decision=r['status'],reason=r.get('reason'))))
    return evaluate(plan,dict(schema=1,project=plan.project,plan_id=plan.fingerprint,source='synthetic',
        runs=[dict(revision=REV,observations=obs)]),REV)
