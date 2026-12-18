#include "writeopts.h"
#include "versions.h"
#include <algorithm>
#include <barrier>
#include <fstream>
#include <iomanip>
#include <thread>
#include <sys/resource.h>
#include <sched.h>
#include <ctime>
struct Reader{
 Store& s;MDB_txn*t=nullptr;WT_SESSION*ws=nullptr;WT_CURSOR*c=nullptr;
 explicit Reader(Store& x):s(x){
  if(s.me){lm(mdb_txn_begin(s.me,nullptr,MDB_RDONLY,&t));mdb_txn_reset(t);}
  if(s.wc){wt(s.wc->open_session(s.wc,nullptr,nullptr,&ws));wt(ws->open_cursor(ws,tbl,nullptr,"overwrite=true",&c));}
 }
 void read(int i,const Values& values,uint64_t& changed, uint64_t exact=0){
  auto k=key(i),expected=values.value(i);string got;
  auto check=[&](const void* p,size_t n){if(exact && string_view(static_cast<const char*>(p),n)!=updated(expected,exact))fail("exact mismatch");if(!valid({static_cast<const char*>(p),n},expected,changed))fail("read mismatch");};
  if(t){
   MDB_val a{k.size(),k.data()},b{};lm(mdb_txn_renew(t));lm(mdb_get(t,s.dbi,&a,&b));check(b.mv_data,b.mv_size);mdb_txn_reset(t);
  }else if(c){
   WT_ITEM a{},v{};a.data=k.data();a.size=k.size();
   for(;;){c->set_key(c,&a);int rc=c->search(c);if(rc==WT_ROLLBACK){wt(c->reset(c));continue;}wt(rc);break;}
   wt(c->get_value(c,&v));check(v.data,v.size);wt(c->reset(c));
  }else{
   if(s.le)ck(s.le->Get({},k,&got));else ck(s.ro->Get({},k,&got));check(got.data(),got.size());
  }
 }
 void put(int i,const Values& values,uint64_t stamp){
  auto k=key(i),v=updated(values.value(i),stamp);
  if(t){
   MDB_txn* tx;MDB_val a{k.size(),k.data()},b{v.size(),v.data()};
   lm(mdb_txn_begin(s.me,nullptr,0,&tx));lm(mdb_put(tx,s.dbi,&a,&b,0));lm(mdb_txn_commit(tx));
  }else if(c){
   WT_ITEM a{},b{};a.data=k.data();a.size=k.size();b.data=v.data();b.size=v.size();
   for(;;){
    c->set_key(c,&a);c->set_value(c,&b);
    int rc=c->update(c);wt(c->reset(c));if(rc==WT_ROLLBACK)continue;wt(rc);break;
   }
  }else if(s.le)ck(s.le->Put({},k,v));else ck(s.ro->Put({},k,v));
 }
 ~Reader(){if(t)mdb_txn_abort(t);if(ws)wt(ws->close(ws,nullptr));}
};
struct Disk{uint64_t reads,sectors,writes,wsectors;};
Disk stats(string d){
 Disk v{};uint64_t tmp;
 if(!(ifstream("/sys/block/"+d+"/stat")>>v.reads>>tmp>>v.sectors>>tmp>>v.writes>>tmp>>v.wsectors))fail("diskstat");return v;
}
struct alignas(128) Samples{uint64_t ops=0,changed=0;vector<uint64_t>lat;};
int main(int argc,char** argv){
 if(argc!=8)return 2;
 // ENGINE BASE WARM SECS THREADS RUN_ID AUDIT_FILE
 Values values; Store s(argv[1],false,argv[2]);
 int warm=stoi(argv[3]),seconds=stoi(argv[4]),n=stoi(argv[5]),run=stoi(argv[6]);
 if(n<1||n>512||run<1||run>4095)return 2;
 const string path=argv[7];
 {
  Reader r(s);mt19937_64 v(123);uint64_t changed=0;
  for(int i=0;i<4096;i++)r.read(v()%N,values,changed);
  cerr<<"verified_samples=4096 updated="<<changed<<endl;
  if(warm==0){
   ifstream audit(path);int key;uint64_t stamp;size_t cnt=0;
   while(audit>>key>>stamp){r.read(key,values,changed,stamp);++cnt;}
   if(!audit.eof()||!cnt)fail("empty or corrupt audit");
   cerr<<"exact_updates="<<cnt<<endl;return 0;
  }
 }
 vector<vector<pair<int,uint64_t>>> audits(n);
 for(auto& a:audits)a.reserve(1000000/n+1);
 cout<<setprecision(12)<<"engine,threads,rep,ops_s,read_p99_us,write_p99_us,cpu_cores,ops,device_reads,device_read_bytes,device_writes,device_write_bytes,seconds,disk1,disk2,get_ops,set_ops,updated_reads"<<endl;
 for(int rep=0;rep<4;++rep){
  int duration=rep?seconds:warm;
  vector<Samples> samples(n);vector<thread> workers;
  Disk md0{},a{},b{};Clock::time_point start,end,finish;rusage ru{},after{};
  barrier gate(n,[&]()noexcept{
   a=stats("nvme1n1");b=stats("nvme2n1");md0=stats("md0");getrusage(RUSAGE_SELF,&ru);
   start=Clock::now();end=start+chrono::seconds(duration);
  });
  barrier stop(n,[&]()noexcept{finish=Clock::now();getrusage(RUSAGE_SELF,&after);});
  for(int z=0;z<n;z++)workers.emplace_back([&,z]{
   cpu_set_t mask;CPU_ZERO(&mask);CPU_SET((z%16)*2+(z/16)%2,&mask);if(sched_setaffinity(0,sizeof(mask),&mask))fail("pin");
   Reader reader(s);auto& x=samples[z];x.lat.reserve(1+duration*100000/n);
   mt19937_64 gen(40000ULL+rep*512+z+65536ULL*run);
   gate.arrive_and_wait();
   do{
    int i=gen()%N;
    bool sample=(x.ops++%32==0);auto at=sample?Clock::now():Clock::time_point{};
    auto stamp=version(rep,z,(uint64_t(run)<<36)+x.ops);
    if((i&255)==0)audits[z].emplace_back(i,stamp);
    reader.put(i,values,stamp);
    if(sample)x.lat.push_back(chrono::duration_cast<chrono::nanoseconds>(Clock::now()-at).count());
   }while(Clock::now()<end);
   stop.arrive_and_wait();
  });
  for(auto& w:workers)w.join();
  double elapsed=chrono::duration<double>(finish-start).count();
  auto md=stats("md0");auto d1=stats("nvme1n1").reads-a.reads,d2=stats("nvme2n1").reads-b.reads;
  auto cpus=[](const rusage& r){return r.ru_utime.tv_sec+r.ru_stime.tv_sec+(r.ru_utime.tv_usec+r.ru_stime.tv_usec)*1e-6;};
  double cpu=(cpus(after)-cpus(ru))/elapsed;
  uint64_t count=0;
  vector<uint64_t>lat;
  for(auto& x:samples){count+=x.ops;lat.insert(lat.end(),x.lat.begin(),x.lat.end());}
  sort(lat.begin(),lat.end());if(lat.empty())fail("no measurements");double p99=lat[(99*lat.size()-1)/100]/1e3;
  cout<<s.id<<','<<n<<','<<rep<<','<<count/elapsed<<",0,"<<p99<<','<<cpu<<','<<count<<','<<md.reads-md0.reads<<','<<(md.sectors-md0.sectors)*512<<','<<md.writes-md0.writes<<','<<(md.wsectors-md0.wsectors)*512<<','<<elapsed<<','<<d1<<','<<d2<<",0,"<<count<<",0"<<endl;
  if(s.ro){
   uint64_t pending=0,l0=0;
   s.ro->GetIntProperty("rocksdb.estimate-pending-compaction-bytes",&pending);
   s.ro->GetIntProperty("rocksdb.num-files-at-level0",&l0);
   string files;s.ro->GetProperty("rocksdb.num-files-at-level0",&files);
   cerr<<"window="<<rep<<" pending_bytes="<<pending<<" L0="<<files<<endl;
  }
 }
 vector<pair<int,uint64_t>> all;
 for(auto& a:audits)all.insert(all.end(),a.begin(),a.end());
 sort(all.begin(),all.end());
 ofstream audit(path);
 for(size_t i=0;i<all.size();++i){
  if((i&&all[i-1].first==all[i].first)||(i+1<all.size()&&all[i+1].first==all[i].first))continue;
  audit<<all[i].first<<" "<<all[i].second<<"\n";
 }
 audit.close();if(!audit)fail("audit write");
 if(s.me)lm(mdb_env_sync(s.me,1));
 if(s.ro){string out;s.ro->GetProperty("rocksdb.stats",&out);cerr<<out<<endl;}
 if(s.le){string out;s.le->GetProperty("leveldb.stats",&out);cerr<<out<<endl;}
}
