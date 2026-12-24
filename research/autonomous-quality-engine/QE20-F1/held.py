"""Only synthetic report formatting. No source assessment, browser or network operation."""
from hashlib import sha256
import sys
from pathlib import Path

ROOT = Path('source/proof').resolve()
sys.path.insert(0,str(ROOT))
from proofqa_p85 import canonical_lines

FIELDS = ('first_id','second_id','first_ref','second_ref','first_extra','second_extra')
ROWS = [dict.fromkeys(FIELDS,False) for _ in range(20)]


def render(fn, i, x):
    report = dict(subject_sha256=sha256(f'demo{i}'.encode()).hexdigest(),
                  coverage=dict(planned=14,completed=8,not_covered=6),
                  counts=dict(total=2,confirmed=0,needs_validation=2,rejected=0,not_covered=0))
    findings = []
    for t,prefix in enumerate(('first','second')):
        refs = [f'sample-{i}-{t}-'+('B' if x[prefix+'_ref'] else 'A')]
        if x[prefix+'_extra']:
            refs.append(f'extra-{i}-{t}')
        findings.append(dict(id=f'F{t}'+('X' if x[prefix+'_id'] else 'Y'),
                             status='NEEDS_VALIDATION',evidence_refs=refs))
    return dict(lines=fn(report,findings))


def run(i,x):
    return render(canonical_lines,i,x)
