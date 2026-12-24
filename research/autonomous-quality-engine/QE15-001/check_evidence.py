"""Verify stored paired records and direct execution costs, without product code."""
from collections import Counter
from pathlib import Path
from statistics import mean,stdev
from math import sqrt
import csv
import gzip
import json
import sys

METHODS = ('random','pairwise','rotation','7','8','9','10','11','projection','15')
CAPS = (180,340,480,660)


def table(path):
    with (gzip.open if path.suffix=='.gz' else open)(path,'rt',encoding='utf8',newline='') as f:
        return list(csv.DictReader(f))


def validate(folder,live):
    reference = [json.loads(x) for x in (folder/'reference.jsonl').read_text(encoding='utf8').splitlines()]
    assert len(reference)==11
    counts = Counter()
    for meta in reference:
        name,group = meta['name'],meta['group']
        family = name.split('-')[0]
        allowed = '+'.join(x for x in ('md','pilot') if x!=family)
        key = name+'-'+group
        n = meta['blocks']
        assert len(meta['axes'])==n and all(len(set(a))==6 for a in meta['axes'])
        assert sum(meta['outcomes'].values())==64*n
        train = meta['calls']-64*n
        assert train>0
        counts.update(calls=meta['calls'],flagged=meta['flagged'])
        counts.update(meta['outcomes'])
        pairs = table(folder/'paired'/(key+'-pairs.csv.gz'))
        summary = table(folder/'paired'/(key+'-summary.csv'))
        modes = ('mixed','valid') if 'rejected' in meta['outcomes'] else ('mixed',)
        assert len(pairs)==len(modes)*6000 and len(summary)==len(modes)*40
        index = {(x['mode'],int(x['budget']),x['method'],int(x['rep'])):x for x in pairs}
        assert len(index)==len(pairs)
        assert all(x['dataset']==key and x['train']==allowed for x in pairs)
        assert len({(x['mode'],x['budget'],x['method']) for x in summary})==len(summary)
        for row in summary:
            budget = int(row['budget'])
            mode,k = row['mode'],row['method']
            assert budget in CAPS and k in METHODS and mode in modes
            raw = [index[mode,budget,k,r] for r in range(150)]
            assert all(int(x['total'])==n and int(x['feasible'])==n for x in raw)
            totals = [int(x['found']) for x in raw]
            diff = [(z-int(index[mode,budget,'7',r]['found']))*100/n for r,z in enumerate(totals)]
            assert int(row['found'])==sum(totals) and int(row['total'])==150*n
            assert abs(float(row['pct'])-100*mean(totals)/n)<=.000501
            assert abs(float(row['delta'])-mean(diff))<=.000501
            assert abs(float(row['half95'])-1.96*stdev(diff)/sqrt(150))<=.000501
            assert int(row['reached95'])==sum(bool(x['at95']) for x in raw)
            assert all(not x['at95'] or train<int(x['at95'])<=budget for x in raw)
        counts.update(replays=len(pairs),cells=len(summary))
        if live:
            rows = [x for x in table(folder/'live'/(name+'.csv')) if x['group']==group]
            assert len(rows)==40
            assert {(x['method'],int(x['budget'])) for x in rows}=={(k,b) for k in METHODS for b in CAPS}
            assert all(x['name']==name and x['history']==allowed and int(x['train'])==train
                       and x['budget']==x['calls'] and x['matched']=='1' and x['errors']=='0'
                       and float(x['peak_bytes'])>0 and float(x['wall_ms'])>=float(x['callback_ms'])
                       for x in rows)
            counts.update(live=len(rows),direct=sum(int(x['calls']) for x in rows))
    print(dict(counts))


if __name__=='__main__':
    validate(Path(__file__).parent,'--direct' in sys.argv)
