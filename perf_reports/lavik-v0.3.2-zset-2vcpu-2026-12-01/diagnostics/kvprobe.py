import os,socket,time,random,csv,sys
s=socket.create_connection((os.environ['SERVER_IP'],6379),30);f=s.makefile('rb')
def cmd(*args):
 b=[str(a).encode() for a in args]
 data=b'*%d\r\n'%len(b)+b''.join(b'$%d\r\n'%len(a)+a+b'\r\n' for a in b);t=time.perf_counter_ns();s.sendall(data);r=f.readline();dt=(time.perf_counter_ns()-t)/1e6
 if r[:1]!=b':':raise RuntimeError(r)
 return int(r[1:]),dt
n=5000000;key='board:scale:1';assert cmd('ZCARD',key)[0]==n
tasks=[(op,pos) for op in ['ZRANK','ZREVRANK'] for pos in [0,5000,500000,2500000,4999999] for _ in range(7)]
random.Random(20261201).shuffle(tasks);w=csv.writer(sys.stdout);w.writerow(['command','expected_rank','latency_ms'])
for op,pos in tasks:
 r=pos if op=='ZRANK' else n-1-pos
 id=(r-9173)*pow(15485863,-1,n)%n
 actual,dt=cmd(op,key,f'u{id:015d}');assert actual==pos,(actual,pos)
 w.writerow([op,pos,round(dt,4)])
