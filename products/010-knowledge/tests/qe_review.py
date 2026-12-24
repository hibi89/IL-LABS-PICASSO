"""Run the original public grader and additional R4 checks, without injecting faults."""
import json
import sys
from pathlib import Path

from quality_engine.contracts import pretty
from tests.qe_pilot import FIX, consistency, extract, general, grade, judge, target
from tests.qe_reasons import reasons


def review(file):
    grade(FIX,file)
    rows=json.loads(file.read_bytes())
    reports=[judge(target(),extract(rows)),general(rows),consistency(rows),reasons(rows)]
    return {str(r['axes'][0])+'-'+str(n):r['next_cases'] for n,r in enumerate(reports)}


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        sys.exit('python -m tests.qe_review FRESH_RESULTS_JSON (assertions required)')
    findings=review(Path(sys.argv[1]))
    print(pretty(findings))
    sys.exit(1 if any(findings.values()) else 0)
