"""Build per-window and per-connection tables and verify completeness."""
from pathlib import Path
from itertools import product
from statistics import median
import collections,csv,json,sys

modes={'dpdk-pin':'Lavik Pin · DPDK','kernel-pin':'Lavik Pin · Kernel','redis':'Redis','valkey':'Valkey','dragonfly':'Dragonfly','garnet':'Garnet'}
cs=[32,96,160,256,384,512,640,704,768,1024,1280,2048]
tests=[('get',128),('set',128)]
def readrows(src):
    return [json.loads(line) for line in Path(src).read_text().splitlines()]

def writecsv(path,rows):
    with open(path,'w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def calc(rows,full=True):
    groups=collections.defaultdict(list)
    for r in rows:
        key=(r['op'],r['size'],r['mode'],r['c'])
        groups[key].append(r)
        assert r['sec']==10 and not r['errors'] and not r['misses']
        assert 0 < r['p50'] <= r['p99'] <= r['p999'] <= r['p9999']
        if key[2].endswith('pin'):
            assert r['pinned_keys']==10000000
            if r['op']=='get':assert r['read_leaders']==0
        if r['calls'] is not None:assert r['calls']==r['requests']
    if full:
        assert set(groups)=={(op,b,m,n) for (op,b),m,n in product(tests,modes,cs)}
    out={}
    for key,g in groups.items():
        if not full and len(g)!=3:continue
        assert sorted(r['rep'] for r in g)==[1,2,3]
        op,size,m,n=key
        v=dict(command=op.upper(),value_bytes=size,mode=m,connections=n)
        for col in ('qps','avg','p50','p99','p999','p9999','client_cpu'):
            k={'avg':'mean_ms','p50':'p50_ms','p99':'p99_ms','p999':'p99_9_ms','p9999':'p99_99_ms','client_cpu':'client_cores'}.get(col,col)
            v[k]=median(x[col] for x in g)
        for col,k in [('qps','qps'),('p999','p99_9_ms')]:
            v[k+'_min']=min(r[col] for r in g)
            v[k+'_max']=max(r[col] for r in g)
        out[key]=v
    return out
def peaks(data):
    result={}
    for (op,b),m in product(tests,modes):
        g=[data[op,b,m,c] for c in cs if (op,b,m,c) in data]
        if len(g)==len(cs):
            result[op,b,m]=max(g,key=lambda x:x['qps'])
    return result
if __name__=='__main__':
    strict=len(sys.argv)==1
    rows=readrows('raw/rows' if strict else sys.argv[1])
    data=calc(rows,strict)
    peaks_by_mode=peaks(data)
    for (op,b,m),v in peaks_by_mode.items():
        print(f"{op} {b:4} {m:10} {v['connections']:4} {v['qps']:10,.0f} {v['p99_ms']:7.3f} {v['p99_9_ms']:7.3f} {v['client_cores']:5.2f}")
    if strict:
        writecsv('results.csv',[data[op,b,m,c] for (op,b),m,c in product(tests,modes,cs)])
        writecsv('peak.csv',list(peaks_by_mode.values()))
        writecsv('windows.csv',[dict(command=r['op'].upper(),value_bytes=r['size'],mode=r['mode'],connections=r['c'],repeat=r['rep'],duration_s=r['sec'],requests=r['requests'],qps=r['qps'],mean_ms=r['avg'],p50_ms=r['p50'],p99_ms=r['p99'],p99_9_ms=r['p999'],p99_99_ms=r['p9999'],client_cores=r['client_cpu'],connection_errors=r['errors'],misses_per_s=r['misses'],server_calls=r['calls'],pinned_keys=r['pinned_keys'] if r['mode'].endswith('pin') else None,client_tcp_retrans=r['client_retrans_segs']) for r in rows])
