import statistics as st,csv
from pathlib import Path as P
def pick(workers=(14,10,12)):
 scores={}
 for w in workers:
  path=P('results',f'scan{w}scale.csv')
  rows=list(csv.DictReader(l for l in path.open() if l.startswith(('engine,','sync,'))))
  assert len(rows)==(40 if w==14 else 56)
  for n in sorted({int(x['threads']) for x in rows}):
   hot=[x for x in rows if int(x['threads'])==n and int(x['rep'])>0]
   assert [x['rep'] for x in hot]==list('123') and all(int(x['workers'])==w and int(x['depth'])==1 and int(x['set_ops'])==0 and float(x['seconds'])>=3 for x in hot)
   scores[w,n]=st.median(float(x['ops_s']) for x in hot)
 return max(scores,key=scores.get)
if __name__=='__main__':
 import sys
 if len(sys.argv)==2: print(pick([int(sys.argv[1])])[1])
 else: print(*pick())
