from aggregate import *
def snap(p):
    lines=p.read_text().splitlines()
    seconds=sum(map(int,lines[0].split()[1:9]))/1600
    return seconds,{line.split()[2]:list(map(int,line.split()[3:])) for line in lines if any(name in line for name in [' nvme0n1 ',' nvme0n3 '])}

def measure(rows):
    for r in rows:
        m,b,c,rep=(r[s] for s in ('mode','size','c','rep'))
        if not m.endswith('pin') or r['op']!='set':continue
        path=Path(f'raw/out/{b}/{m}/set-c{c}-r{rep}')
        t0,a=snap(path.with_suffix('.before'))
        t1,z=snap(path.with_suffix('.after'))
        dt=t1-t0
        assert len(a)==len(z)==2
        diffs=[[u-v for u,v in zip(z[d],a[d])] for d in sorted(a)]
        v=[sum(x) for x in zip(*diffs)]
        def mb(k):return round(v[k]*512/1e6/dt,2)
        yield dict(mode=m,value_bytes=b,connections=c,rep=rep,qps=r['qps'],p99_9_ms=r['p999'],snapshot_s=round(dt,3),read_MBps=mb(2),write_MBps=mb(6),total_MBps=round(mb(2)+mb(6),2),nvme0n1_MBps=round((diffs[0][2]+diffs[0][6])*512/dt/1e6,2),nvme0n3_MBps=round((diffs[1][2]+diffs[1][6])*512/dt/1e6,2),read_iops=round(v[0]/dt),write_iops=round(v[4]/dt),write_bytes_per_set=round(v[6]*512/r['requests']),write_await_ms=round(v[7]/v[4],3))
if __name__=='__main__':
    d=list(measure(readrows('raw/rows')))
    writecsv('disk.csv',d)
    print('snapshot interval range',min(r['snapshot_s'] for r in d),max(r['snapshot_s'] for r in d))
    for m in ['kernel-pin','dpdk-pin']:
        for c in cs:
            g=[r for r in d if r['mode']==m and r['value_bytes']==128 and r['connections']==c]
            if not g:continue
            print(m,c,*[median(r[k] for r in g) for k in ('qps','read_MBps','write_MBps','total_MBps','nvme0n1_MBps','nvme0n3_MBps','read_iops','write_iops','write_bytes_per_set','write_await_ms')])
