"""Recompute the secondary budget comparison with the same paired unit."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'QE15-014'))
from cross_cost import costs

if __name__=='__main__':
    if not __debug__:
        raise SystemExit('enable assertions')
    rows = list(costs(HERE/'results','admission'))
    assert [r[2:] for r in rows]==[(-10.0,3.816),(7.315,2.072),(-12.944,4.3),(5.861,2.554)]
    print(rows)
