#!/usr/bin/env python3
"""Isolated small-data PSYNC correctness check, not a throughput benchmark.
Run inside a network-disabled Linux container; binaries and output paths are explicit.
"""
import argparse,binascii,json,os,platform,socket,subprocess,time,tempfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--lavik',required=True);p.add_argument('--valkey',required=True);p.add_argument('--output',required=True);args=p.parse_args()
root=Path(tempfile.mkdtemp(prefix='lavik-valkey-read-replica-'))
ports=list(range(7300,7310));target=7400;processes=[];logs=[];checks=[]
class ReplyError(Exception):pass
def command(port,*parts):
 with socket.create_connection(('127.0.0.1',port),timeout=5) as sock:
  sock.sendall(('*%d\r\n'%len(parts)).encode()+b''.join(b'$'+str(len(b)).encode()+b'\r\n'+b+b'\r\n' for b in [str(x).encode() for x in parts]))
  f=sock.makefile('rb')
  def read():
   line=f.readline();kind=line[:1];value=line[1:-2]
   if kind==b'-':raise ReplyError(value.decode())
   if kind==b'+':return value.decode()
   if kind==b':':return int(value)
   if kind==b'$':
    n=int(value)
    if n<0:return None
    result=f.read(n);assert f.read(2)==b'\r\n';return result.decode()
   if kind==b'*':return [read() for _ in range(int(value))]
   raise RuntimeError('Invalid reply '+repr(line))
  return read()
def wait(fn,seconds=120):
 end=time.monotonic()+seconds;last=None
 while time.monotonic()<end:
  try:
   result=fn()
   if result:return result
  except (OSError,ReplyError) as e:last=str(e)
  if any(proc.poll() is not None for proc in processes):raise RuntimeError('A fixture process exited')
  time.sleep(.1)
 raise TimeoutError('Condition did not pass: '+str(last))
def start(argv,name):
 log=open(root/(name+'.log'),'w');logs.append(log)
 proc=subprocess.Popen(argv,stdout=log,stderr=subprocess.STDOUT);processes.append(proc)
 return proc
def cluster_command(key,*parts):
 port=ports[min((binascii.crc_hqx(key.encode(),0)%16384)*10//16384,9)]
 try:return command(port,*parts)
 except ReplyError as e:
  if not str(e).startswith('MOVED '):raise
  return command(int(str(e).split()[-1].rsplit(':',1)[1]),*parts)
result={'status':'failed','startedAt':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'scope':'Protocol/data correctness only; 10 Valkey primaries, no Valkey replicas, one standalone Lavik process, small local data, no TLS. Not a capacity, throughput, HA or failover benchmark.','platform':platform.platform(),'fixtureDirectory':str(root),'checks':checks}
try:
 result['lavikVersion']=subprocess.check_output([args.lavik,'--version'],text=True,stderr=subprocess.STDOUT).strip()
 result['valkeyVersion']=subprocess.check_output([args.valkey,'--version'],text=True).strip()
 for i,port in enumerate(ports):
  d=root/str(port);d.mkdir()
  start([args.valkey,'--port',str(port),'--bind','127.0.0.1','--protected-mode','no','--cluster-enabled','yes','--cluster-config-file','nodes.conf','--cluster-node-timeout','3000','--appendonly','no','--save','','--dir',str(d),'--repl-diskless-sync','no'],str(port))
  wait(lambda:command(port,'PING')=='PONG',20)
 for port in ports[1:]:assert command(port,'CLUSTER','MEET','127.0.0.1',ports[0])=='OK'
 for port in ports:wait(lambda:len(command(port,'CLUSTER','NODES').strip().splitlines())==10,30)
 for i,port in enumerate(ports):
  lo=i*16384//10;hi=(i+1)*16384//10-1
  assert command(port,'CLUSTER','ADDSLOTSRANGE',lo,hi)=='OK'
 for port in ports:wait(lambda:'cluster_state:ok' in command(port,'CLUSTER','INFO'),30)
 checks.append({'name':'ten-primary-cluster','status':'passed','clusterInfo':command(ports[0],'CLUSTER','INFO'),'slots':command(ports[0],'CLUSTER','SLOTS')})
 keys={}
 for n in range(10000):
  key='replica-check-'+str(n);slot=binascii.crc_hqx(key.encode(),0)%16384
  owner=next(i for i in range(10) if i*16384//10<=slot<(i+1)*16384//10)
  keys.setdefault(owner,key)
  if len(keys)==10:break
 for owner,key in keys.items():assert command(ports[owner],'SET',key,'baseline-'+str(owner))=='OK'
 data=root/'lavik.data'
 with data.open('wb') as f:f.truncate(256*1024*1024)
 start([args.lavik,'--logtostderr','--port',str(target),'--threads','2','--no-pin-workers','--recv-buffers-per-worker','0','--max-memory','1073741824','--flush-max-ms','20','--data-file',str(data)],'lavik')
 wait(lambda:command(target,'PING')=='PONG',60)
 assert command(target,'REPLICAOF','127.0.0.1',ports[0])=='OK'
 incomplete=command(target,'INFO','replication')
 try:command(target,'GET',keys[0]);raise AssertionError('Partial population served reads')
 except ReplyError as e:assert str(e).startswith('LOADING'),str(e)
 for port in ports[1:]:assert command(target,'ADDREPLICAOF','127.0.0.1',port)=='OK'
 wait(lambda:all(command(target,'GET',key)=='baseline-'+str(owner) for owner,key in keys.items()),180)
 checks.append({'name':'full-sync-every-primary','status':'passed','keys':keys,'keyCount':command(target,'DBSIZE')})
 for owner,key in keys.items():assert command(ports[owner],'SET',key,'updated-'+str(owner))=='OK'
 wait(lambda:all(command(target,'GET',key)=='updated-'+str(owner) for owner,key in keys.items()),60)
 checks.append({'name':'incremental-updates-every-primary','status':'passed'})
 for owner,key in keys.items():assert command(ports[owner],'HSET','{'+key+'}-hash','field','hash-'+str(owner))==1
 wait(lambda:all(command(target,'HGET','{'+key+'}-hash','field')=='hash-'+str(owner) for owner,key in keys.items()),60)
 checks.append({'name':'hash-updates-every-primary','status':'passed'})
 for owner,key in keys.items():assert command(ports[owner],'DEL',key)==1
 wait(lambda:all(command(target,'GET',key) is None for key in keys.values()),60)
 checks.append({'name':'deletes-every-primary','status':'passed'})
 for owner,key in keys.items():assert command(ports[owner],'SET','{'+key+'}-ttl','expires','PX','2000')=='OK'
 wait(lambda:all(command(target,'GET','{'+key+'}-ttl')=='expires' for key in keys.values()),10)
 wait(lambda:all(command(target,'GET','{'+key+'}-ttl') is None for key in keys.values()),15)
 checks.append({'name':'ttl-every-primary','status':'passed'})
 try:command(target,'SET','must-not-write','no');raise AssertionError('Replica accepted client write')
 except ReplyError as e:assert 'READONLY' in str(e)
 checks.append({'name':'read-only-policy','status':'passed'})
 result.update(status='passed',replicationInfo=command(target,'INFO','replication'))
except Exception as e:
 result['error']=repr(e);raise
finally:
 result['completedAt']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
 Path(args.output).write_text(json.dumps(result,indent=2)+'\n')
 for proc in processes:proc.terminate()
 for proc in processes:
  try:proc.wait(timeout=5)
  except subprocess.TimeoutExpired:proc.kill();proc.wait()
 for log in logs:log.close()
 print(json.dumps(result,indent=2))
