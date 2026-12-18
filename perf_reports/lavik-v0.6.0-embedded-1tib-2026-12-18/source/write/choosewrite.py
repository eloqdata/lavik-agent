import csv,sys,statistics as st
from pathlib import Path as P
def rows(tag):
 f=P('results/'+tag+'.csv')
 data=list(csv.DictReader(x for x in f.open() if x.startswith(('engine,','sync,','wait,'))))
 assert len(data) and len(data)%4==0
 for i in range(0,len(data),4):
  r=data[i:i+4]
  assert [x['rep'] for x in r]==list('0123') and all(int(x['get_ops'])==0 and int(x['ops'])==int(x['set_ops'])>0 and float(x['seconds'])>=4 for x in r)
  hot=r[1:]
  yield [int(r[0]['threads']),int(r[0]['depth']),*[st.median(float(x[k]) for x in hot) for k in ('ops_s','write_p99_us','cpu_cores')]]
def choose(xs):
 top=max(x[2] for x in xs)
 return min((x for x in xs if x[2]>=.98*top),key=lambda x:x[3])
if __name__=='__main__':
 k,phase=sys.argv[1:3]
 if phase=='flush':
  opts=[]
  for kb in (2,8,32,128,1024):
   stat,=rows(f'scan{k}{kb}pure')
   opts.append([kb]+stat[1:])
  print(choose(opts)[0])
 else:
  n,d,*_=choose(list(rows(f'grid{k}pure')))
  print(n,d)
