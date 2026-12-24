"""Independent summary verification and offline counterfactual lifecycle checks."""
from pathlib import Path
import csv
import sys
from quality_engine.experience import load, select, transition
from quality_engine.contracts import digest
from replay import load as dataset


def read(path):
    with path.open(encoding='utf8',newline='') as source:
        return list(csv.DictReader(source))


def check(cache, result):
    profiles = load(result/'frozen.json')
    assert len(profiles)==2 and all(r['version']==2 and not r['events'] for r in profiles)
    assert {x['family'] for x in profiles}==set(map(digest,['md','pilot']))
    cells = wins = losses = 0
    for path in sorted(result.glob('*-pairs.csv')):
        name = path.stem[:-6]
        family = name.split('-')[0]
        designs = dataset(cache/(name+'.json'))['designs']
        sources = select(profiles,family,1,designs)['sources']
        assert all(x['family']!=digest(family) for x in sources)
        selected = ['md','pilot'] if family=='bid' else ['pilot'] if family=='md' else ['md']
        assert [x['family'] for x in sources]==[digest(x) for x in selected]
        raw = read(path)
        assert len(raw)==1200
        idx = {(int(x['budget']),x['method'],int(x['rep'])):x for x in raw}
        assert len(idx)==len(raw)
        assert all(int(x['families'])==len(sources) for x in raw)
        summary = read(result/(name+'-summary.csv'))
        assert len(summary)==8
        for budget in [180,340,480,660]:
            def count(method):
                return sum(int(idx[budget,method,r]['found']) for r in range(300,450))
            delta = (count('18')-count('11'))/(150*len(designs))
            row, = (x for x in summary if int(x['budget'])==budget and x['method']=='18')
            assert int(row['found'])==count('18') and int(row['total'])==150*len(designs)
            assert abs(float(row['delta'])-100*delta)<0.00051
            assert abs(float(row['delta']))<=float(row['half95'])
            wins += int(delta>0)
            losses += int(delta<0)
            cells += 1
            if delta<0 and len(sources)==1:
                # Isolate the only contributing family on a copy. No changes to the frozen inputs.
                original, = (x for x in profiles if x['family']==sources[0]['family'])
                cold = transition(original,'compare',delta)
                assert not select([cold],family,1,designs)['sources']
                deleted = transition(cold,'discard',0)
                assert not select([deleted],family,1,designs)['bias']
                # Simulate an explicit operator recovery after the 660 equal control.
                assert sum(int(idx[660,'18',r]['found'])-int(idx[660,'11',r]['found'])
                           for r in range(300,450))==0
                restored = transition(deleted,'restore',0)
                assert select([restored],family,1,designs)['sources']==sources
                assert not select([restored],family,100,designs)['sources']
                print(name,budget,'quarantine/discard/restore/decay OK')
    assert cells==20 and load(result/'frozen.json')==profiles
    print('wins, ties, losses:',wins,cells-wins-losses,losses)


if __name__=='__main__':
    check(Path(sys.argv[1]),Path(sys.argv[2]))
