import sys,statistics,csv
e=sys.argv[1]
d={}
p='results/scan'+e+'.csv'
with open(p) as f:
 for r in csv.DictReader(line for line in f if line.startswith(('engine,','wait,' if e=='lavik' else ('leveldb' if e=='level0' else e)+','))):
  if int(r['rep'])==0:continue
  k=(int(r['threads']),int(r.get('depth',0)))
  d.setdefault(k,[]).append(float(r['ops_s']))
assert len(d)>2 and all(len(v)==3 for v in d.values())
n,q=max(d,key=lambda k:statistics.median(d[k]))
print(n,q) if q else print(n)
