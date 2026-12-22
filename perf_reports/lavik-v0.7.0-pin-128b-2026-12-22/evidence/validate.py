"""Recompute every window from the raw memtier and server records, using only Python 3."""
import json, re, sys
from pathlib import Path

def verify(root):
    rows=[json.loads(s) for s in (root/'rows').read_text().splitlines()]
    seen=set()
    for row in rows:
        size,mode,op,c,rep=[row[k] for k in ('size','mode','op','c','rep')]
        p=root/'out'/str(size)/mode
        name=f'{op}-c{c}-r{rep}'
        assert (p,name) not in seen
        seen.add((p,name))
        j=json.loads((p/(name+'.json')).read_text())
        cfg=j['configuration']
        assert cfg['pipeline']==1 and cfg['clients']*cfg['threads']==c and cfg['threads']==32
        assert (cfg['key_minimum'],cfg['key_maximum'],cfg['key_prefix'],cfg['data_size'])==(1,10000000,'',size)
        assert cfg['test_time']==row['sec']
        stats=j['ALL STATS']
        assert stats['Runtime']['Total duration']>=row['sec']*1000-100
        t=stats['Totals']
        assert t['Connection Errors']==t['Misses/sec']==row['errors']==row['misses']==0
        assert t['Count']==row['requests']>0 and t['Ops/sec']==row['qps']
        assert t['Average Latency']==row['avg']
        for col,label in [('p50','p50.00'),('p99','p99.00'),('p999','p99.90'),('p9999','p99.99')]:
            assert row[col]==t['Percentile Latencies'][label]
        if op=='get':
            assert stats['Per-Key Misses']['GET']['Total Hits']==t['Count']
        snaps=[]
        for when in ['before','after']:
            text=(p/(name+'.'+when)).read_text()
            if mode!='garnet':assert 'DBSIZE 10000000\n' in text
            snaps.append(dict(x.split(':',1) for x in text.splitlines() if ':' in x))
        if row['calls'] is not None:
            before,after=[int(re.search(r'calls=(\d+)',s.get('cmdstat_'+op,'calls=0'))[1]) for s in snaps]
            assert after-before==row['calls']==row['requests']
        if mode.endswith('pin'):
            assert all(int(s['pinned_keys'])==10000000 for s in snaps)
            if op=='get': assert snaps[0]['storage_read_flight_leaders']==snaps[1]['storage_read_flight_leaders']
        if mode.endswith('main'):
            assert all(int(s['pinned_keys'])==0 for s in snaps)
    print(root,len(rows),'windows,',sum(x['requests'] for x in rows),'requests matched')
if __name__=='__main__':
    for path in sys.argv[1:] or ['.']:verify(Path(path))
