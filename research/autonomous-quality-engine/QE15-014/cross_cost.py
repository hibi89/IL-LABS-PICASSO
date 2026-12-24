"""Post-hoc comparison of 336 vs 480 calls with equal weight per seed."""
import csv
import gzip
from pathlib import Path
from statistics import mean,stdev

HERE = Path(__file__).resolve().parent


def costs(path,method):
    d = {}
    for name in ('desk','bid','onto'):
        with gzip.open(path/(name+'.csv.gz'),'rt',encoding='utf8') as stream:
            for r in csv.DictReader(stream):
                if (r['budget'],r['method']) in (('336',method),('480','7')):
                    key = (name,r['scope'],r['mode'],r['method'],int(r['rep']))
                    assert key not in d
                    d[key] = int(r['found'])*100/int(r['total'])
    ids = sorted({key[-1] for key in d})
    assert len(ids)==150 and len(d)==3*2*4*2*150
    for scope in ('accepted','before'):
        for modes in (['one'],['opposite','adjacent','any']):
            vals = [mean(d[k,scope,m,method,i]-d[k,scope,m,'7',i]
                         for k in ('desk','bid','onto') for m in modes) for i in ids]
            yield scope,modes[0],round(mean(vals),3),round(1.96*stdev(vals)/len(vals)**.5,3)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('enable assertions')
    rows = list(costs(HERE/'results','eligible'))
    assert [r[2:] for r in rows]==[(-15.778,4.05),(4.852,2.317),(-16.556,4.674),(5.722,2.866)]
    print(rows)
