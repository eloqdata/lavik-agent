from pathlib import Path
import hashlib,json,csv,tarfile,statistics
root=Path('perf_reports/lavik-v0.4.0-memory-2026-12-07');out=Path('evidence/technical/network-spdk');sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
sums={line.split(maxsplit=1)[1].lstrip('*').strip():line.split()[0] for line in (root/'SHA256SUMS').read_text().splitlines() if line.strip()}
for name in ['formal-large.tgz','windows.csv','validation-large.json']:
 assert sums[name]==sha(root/name),name
rows=list(csv.DictReader((root/'windows.csv').open(encoding='utf-8-sig')))
points=[];selected=[]
with tarfile.open(root/'formal-large.tgz')as t:
 prefix='results/large/storage/lavik-v0.4.0-1000000000/'
 def get(name):
  data=t.extractfile(prefix+name).read();return json.loads(data),hashlib.sha256(data).hexdigest()
 server,serverSha=get('server-command.json');eal,ealSha=get('eal-environment.json');validation,valSha=get('validation-before.json');after,afterSha=get('validation-after.json')
 assert '--storage=spdk' in server and not any(a.startswith('--network=dpdk')for a in server)
 assert validation['dbsize']==after['dbsize']=='1000000000'
 for c in [160,320,640,1280]:
  matched=next(r for r in rows if r['服务端vCPU']=='16' and r['系统/测试组']=='lavik-v0.4.0-1000000000' and r['命令']=='GET' and int(r['总连接数'])==c)
  windows=[]
  for run in [1,2,3]:
   name=f'get-c{c}-r{run}';raw,rsha=get(name+'.json');result,resSha=get(name+'.result.json');command,cmdSha=get(name+'.command.json');timing,timingSha=get(name+'.timing.json');before,beforeSha=get(name+'.before.json')
   cfg=raw['configuration'];stats=raw['ALL STATS']['Gets']
   assert cfg['threads']==32 and cfg['threads']*cfg['clients']==c and cfg['pipeline']==1 and cfg['test_time']==60 and cfg['data_size']==1024
   assert result['keys']==1000000000 and result['qps']==stats['Ops/sec'] and result['p999_ms']==stats['Percentile Latencies']['p99.90']
   assert stats['Connection Errors']==0 and stats['Misses/sec']==0
   assert float(matched[f'ops/s 第{run}轮'])==result['qps'] and float(matched[f'P99.9 ms 第{run}轮'])==result['p999_ms']
   assert 'worker_threads:16' in before['info'] and 'connected_slaves:0' in before['info']
   windows.append({'run':run,'qps':result['qps'],'p999Ms':result['p999_ms']})
   selected.append({'member':prefix+name+'.json','sha256':rsha,'selection':'Complete-window configuration and aggregate GET statistics; Time-Serie omitted. Percentiles are original complete-window values.','configuration':cfg,'runInformation':raw['run information'],'aggregateGet':{k:v for k,v in stats.items() if k!='Time-Serie'},'command':command,'commandSha256':cmdSha,'timing':timing,'timingSha256':timingSha,'result':result,'resultSha256':resSha,'beforeSha256':beforeSha,'beforeInfo':before['info']})
  mean=statistics.mean(w['qps']for w in windows)
  assert abs(float(matched['ops/s 算术均值'])-mean)<.0001
  points.append({'connections':c,'windows':windows,'meanQps':mean,'p999MinMs':min(w['p999Ms']for w in windows),'p999MaxMs':max(w['p999Ms']for w in windows)})
 info={'release':'v0.4.0','sourceRevision':'2e801173430688d4298748d502c193f413556569','scope':'Archived measurements, not new execution. One server, 16 Lavik workers, kernel TCP default, SPDK storage, 1B keys, 1024-byte values, 32 memtier threads, pipeline1, randomGET, 3x60-second windows per connection count, no replicas. QPS is an arithmetic mean; tail values are the range of the three complete-window p99.9 observations, not a pooled percentile. Not an SPDK-vs-io_uring or DPDK-vs-kernel A/B test.','inputFiles':{str(root/n):sha(root/n) for n in ['formal-large.tgz','windows.csv','validation-large.json','SHA256SUMS']},'serverCommand':server,'serverCommandSha256':serverSha,'ealEnvironment':eal,'ealEnvironmentSha256':ealSha,'validationBefore':validation,'validationBeforeSha256':valSha,'validationAfter':after,'validationAfterSha256':afterSha,'points':points}
 (out/'measurements.json').write_text(json.dumps(info,indent=2)+'\n');(out/'selected-windows.json').write_text(json.dumps(selected,indent=2)+'\n')
 print(json.dumps(points,indent=2))
# Code-native architecture illustration. It is not a benchmark chart.
from html import escape
asset=Path('apps/web/public/blog-assets/network-spdk');asset.mkdir(parents=True,exist_ok=True)
def text(x,y,s,size=19,weight=400,color='#243936'):
 return f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}">{escape(s)}</text>'
def box(x,y,w,h,title,lines,fill='#fffaf2'):
 s=f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="#a5ad9b"/>'+text(x+18,y+34,title,21,700)
 for i,line in enumerate(lines):s+=text(x+18,y+67+i*27,line,17)
 return s
def arrow(x1,y1,x2,y2,color='#a55834',dash=False):
 return f'<path d="M{x1} {y1}L{x2} {y2}" fill="none" stroke="{color}" stroke-width="3"'+(' stroke-dasharray="7 6"' if dash else '')+' marker-end="url(#arrow)"/>'
body=text(50,58,'Inside Lavik: one request path, independent I/O backends',30,700)
body+=text(50,96,'Solid arrows: kernel TCP + SPDK. Dashed arrows: alternative backend selections.',18)
body+=text(50,148,'NETWORK',17,700)+text(445,148,'WORKER-AFFINE RUNTIME',17,700)+text(875,148,'STORAGE',17,700)
body+=box(50,177,290,120,'Linux TCP',['io_uring receive / send','Default network backend'])
body+=box(50,333,290,147,'DPDK + FreeBSD TCP',['Userspace IPv4 TCP','Experimental network profile','Separate from SPDK storage'],'#e8eadd')
body+=box(430,210,340,240,'Bycorf + Lavik',['TcpStream and RESP parser','Coroutine scheduling','Key-owner routing as needed','Connection stays on its worker','One shared io_uring per worker'],'#e6e9d9')
body+=box(860,177,290,147,'SPDK NVMe',['DMA buffers','Worker-owned queue pairs','Polled completion callbacks'],'#eddfc9')
body+=box(860,360,290,120,'Kernel storage',['io_uring file / block I/O','Default storage backend'])
body+=arrow(340,238,430,278)+arrow(770,278,860,250)
body+=arrow(340,406,430,370,'#7a8577',True)+arrow(770,370,860,418,'#7a8577',True)
body+='<rect x="50" y="524" width="1100" height="76" rx="10" fill="#eee8dc"/>'
body+=text(70,555,'The worker interleaves network progress, runnable coroutines and storage completions.',19,700)
body+=text(70,581,'Pending SPDK work prevents parking; bounded work and fair polling keep other requests moving.',17)
body+=text(50,632,'Architecture schematic · backend choices freeze at startup · RESP clients keep the same byte-stream interface',16)
svg='<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="660" viewBox="0 0 1200 660" role="img"><title>Lavik networking and SPDK storage share a worker runtime</title><desc>The measured path uses Linux TCP through io_uring, the Bycorf and Lavik worker runtime, and SPDK NVMe storage. DPDK plus FreeBSD TCP is a separate experimental network option; kernel io_uring storage is another independent storage option.</desc><defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto" markerUnits="strokeWidth"><path d="M0,0 L6,3 L0,6" fill="none" stroke="#7d735f" stroke-width="1.2"/></marker></defs><rect width="1200" height="660" rx="16" fill="#f5f1e7"/><g font-family="Arial,sans-serif">'+body+'</g></svg>'
(asset/'request-path.svg').write_text(svg+'\n')
