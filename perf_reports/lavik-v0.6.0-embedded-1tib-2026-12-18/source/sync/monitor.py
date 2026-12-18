import csv,time
from pathlib import Path as P
p=P('results/usagescale.csv')
with p.open('a',buffering=1) as f:
 w=csv.writer(f)
 if f.tell()==0:w.writerow(['unix','unit','memory_max','mem_peak','mem_current','anon','file','swap','oom','avail_kib','huge_mib'])
 while not P('watchscaledone').exists():
  for unit in P('/sys/fs/cgroup/system.slice').glob('tib*scale.service'):
   try:
    def read(name):return (unit/name).read_text().strip()
    def pairs(name):return dict(s.split() for s in read(name).splitlines())
    a=pairs('memory.stat');m={s.split()[0][:-1]:int(s.split()[1]) for s in P('/proc/meminfo').read_text().splitlines()}
    w.writerow([time.time(),unit.name,read('memory.max'),read('memory.peak'),read('memory.current'),a['anon'],a['file'],read('memory.swap.current'),pairs('memory.events')['oom_kill'],m['MemAvailable'],2*(m['HugePages_Total']-m['HugePages_Free'])])
   except (OSError,KeyError):pass
  time.sleep(1)
