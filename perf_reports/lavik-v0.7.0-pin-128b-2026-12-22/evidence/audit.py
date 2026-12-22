"""Verify measurement windows and cross-check derived fields from the evidence archive."""
from aggregate import *
from validate import verify
import re,hashlib
for name in ('raw','pilot'):
    verify(Path(name))
rows=readrows('raw/rows')
assert len(rows)==432
data=calc(rows)
for b,m in product((128,),modes):
    base=Path(f'raw/out/{b}/{m}')
    for phase in ('start','end'):
        s=(base/phase).read_text()
        assert 'DBSIZE 10000000\n' in s
        if m.endswith('pin'):
            assert 'lavik_version:0.7.0\n' in s and 'worker_threads:16\n' in s and 'pinned_keys:10000000\n' in s
    if m=='dpdk-pin':
        s=(base/'startup.log').read_text()
        assert 'found matching VF' in s and 'DPDK net_netvsc: 16 workers, 16 RX/TX pairs' in s and 'steering rss' in s
    assert (base/'stop.log').is_file()
    args=json.loads((base/'fill.args').read_text())
    assert ('--command=LAVIK.PIN __key__' in args)==m.endswith('pin')
    fill=json.loads((base/'fill.json').read_text())
    assert fill['ALL STATS']['Totals']['Count']==(20000000 if m.endswith('pin') else 10000000)
    assert not fill['ALL STATS']['Totals']['Connection Errors']
for r in rows:
    b,m,op,n,rep=[r[k] for k in ('size','mode','op','c','rep')]
    f=Path(f'raw/out/{b}/{m}/{op}-c{n}-r{rep}')
    args=json.loads(f.with_suffix('.args').read_text())
    assert '--distinct-client-seed' in args and '--command-key-pattern=R' in args
    assert ('--command=GET __key__' if op=='get' else '--command=SET __key__ __data__') in args
    assert (r['calls'] is None)==(m=='garnet')
    assert json.loads(f.with_suffix('.json').read_text())['ALL STATS']['CPU']['cpu_cores_used']==r['client_cpu']
    assert not re.search('server error|error response|error from|error:|failed to|MOVED |OOM |WRONGTYPE',f.with_suffix('.log').read_text(),re.I)
    if m in ('redis','valkey','dpdk-pin','kernel-pin'):
        info=f.with_suffix('.after').read_text()
        calls=[x for x in info.splitlines() if x.startswith('cmdstat_'+op+':')]
        assert len(calls)==1 and 'failed_calls=0' in calls[0] and 'rejected_calls=0' in calls[0]
for m in modes:
    for op,b in tests:
        g=[x for x in rows if (x['op'],x['size'],x['mode'])==(op,b,m)]
        for i in range(3):
            assert [x['c'] for x in g if x['rep']==i+1]==[cs,cs[::-1],cs[5:]+cs[:5]][i]
pilot=readrows('pilot/rows')
assert len(pilot)==18 and sum(r['sec']==20 for r in pilot)==3
assert 'f6c2db4b13f65896734168205890c47458aa90bb' in Path('raw/out/release').read_text()
print('Checked 144 groups, 12 panels, 12 connection counts. Measured GETs:',sum(r['requests'] for r in rows if r['op']=='get'))
