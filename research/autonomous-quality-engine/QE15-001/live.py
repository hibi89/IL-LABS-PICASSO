"""Measure actual callback and planner costs separately, with a fixed fixture design."""
import ctypes
import json
import sys
from pathlib import Path
from time import perf_counter, process_time
from collections import Counter
from fixtures import fixture
from replay import training, load
from examples.paired import CORE, CAPS, policy, save
from quality_engine.adaptive import adaptive
from quality_engine.contracts import digest


def peak():
    # Process high-water mark (includes imports, setup and previous trials).
    class Memory(ctypes.Structure):
        _fields_ = [('size',ctypes.c_uint32),('faults',ctypes.c_uint32)] + [
            ('v'+str(i),ctypes.c_size_t) for i in range(8)]
    counters = Memory()
    counters.size = ctypes.sizeof(counters)
    if not ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),
                                                    ctypes.byref(counters),counters.size):
        raise OSError('process memory unavailable')
    return counters.v0


def run(name, cache):
    with fixture(name,'.') as groups:
        for group, fn, rows in groups:
            data = load(Path(cache)/(name+'-'+group+'.json'))
            products = [p for k,p in training(name)]
            for i,budget in enumerate(CAPS):
                for method in CORE[i:]+CORE[:i]:
                    calls = []
                    times = {}
                    def measured(j,x):
                        start = perf_counter()
                        try:
                            return fn(j,x)
                        finally:
                            calls.append(perf_counter()-start)
                    def planner(observe,designs,d,limit,key):
                        assert [list(b['changes'].items()) for b in designs] == [
                            list(b['changes'].items()) for b in data['designs']]
                        times['init'] = perf_counter()-start
                        return policy(method,observe,designs,d,limit,812,products)
                    start,cpu = perf_counter(),process_time()
                    result = adaptive(measured,rows,len(data['designs']),6,
                                      data['design_seed'],budget,_policy=planner)
                    wall,used = perf_counter()-start,process_time()-cpu
                    mem = peak()
                    assert budget == len(calls) == result['calls']
                    def real(j,m):
                        return data['observed'][j][m]
                    replay = policy(method,real,data['designs'],6,budget-len(rows),812,products)
                    matched = replay['trace']==result['trace']
                    count = result.get('decision',{}).get('pilot_calls',0)
                    trace = result['trace']
                    yield dict(name=name,group=group,method=method,budget=budget,
                               history='+'.join(k for k,p in training(name)),
                               matched=int(matched),trace=digest(trace),
                               calls=len(calls),train=len(rows),pilot=count,
                               rejects=sum(x[3]=='rejected' for x in trace),
                               errors=sum(x[3].startswith('error:') for x in trace),
                               flagged=sum(bool(t[4]) for t in trace),
                               wall_ms=round(wall*1000,3),cpu_ms=round(used*1000,3),
                               peak_bytes=mem,init_ms=round(times['init']*1000,3),
                               callback_ms=round(sum(calls)*1000,3),
                               pilot_callback_ms=round(sum(calls[len(rows):len(rows)+count])*1000,3))


if __name__=='__main__':
    save(sys.argv[3],run(sys.argv[1],sys.argv[2]))
