#include "common.h"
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
  if(s.me)lm(mdb_txn_begin(s.me,nullptr,MDB_RDONLY,&t));
  if(s.wc){wt(s.wc->open_session(s.wc,nullptr,nullptr,&ws));wt(ws->open_cursor(ws,tbl,nullptr,nullptr,&c));}
 }
 void read(int i,const Values& values){
  auto k=key(i),expected=values.value(i);string got;
  if(t){MDB_val a{k.size(),k.data()},b{};lm(mdb_get(t,s.dbi,&a,&b));if(b.mv_size!=1024||memcmp(b.mv_data,expected.data(),1024))fail("lmdb mismatch");}
  if(c){WT_ITEM a{},v{};a.data=k.data();a.size=k.size();c->set_key(c,&a);wt(c->search(c));wt(c->get_value(c,&v));if(v.size!=1024||memcmp(v.data,expected.data(),1024))fail("wt mismatch");wt(c->reset(c));}
  if(s.le){ck(s.le->Get({},k,&got));if(got!=expected)fail("leveldb mismatch");}
  if(s.ro){ck(s.ro->Get({},k,&got));if(got!=expected)fail("rocksdb mismatch");}
 }
 void verify(){
  size_t n=0;
  if(t){MDB_stat st{};lm(mdb_stat(t,s.dbi,&st));n=st.ms_entries;}
  else if(c){int rc;while((rc=c->next(c))==0){WT_ITEM a{},v{};wt(c->get_key(c,&a));wt(c->get_value(c,&v));if(a.size!=16||v.size!=1024)fail("wt size");++n;}if(rc!=WT_NOTFOUND)wt(rc);wt(c->reset(c));}
  else if(s.le){
   constexpr int shards=16;
   vector<thread> jobs;vector<size_t> seen(shards);
   for(int z=0;z<shards;z++)jobs.emplace_back([&,z]{
    leveldb::ReadOptions o;o.fill_cache=false;
    unique_ptr<leveldb::Iterator> it(s.le->NewIterator(o));
    auto from=key((N/shards)*z),to=key((N/shards)*(z+1));
    if(z==0)it->SeekToFirst();else it->Seek(from);
    size_t rows=0;
    while(it->Valid()&&(z==shards-1||it->key().compare(to)<0)){
     if(it->key().size()!=16||it->value().size()!=1024)fail("leveldb size");
     ++rows;it->Next();
    }
    ck(it->status());if(rows!=N/shards)fail("leveldb shard count");seen[z]=rows;
   });
   for(auto& job:jobs)job.join();for(auto rows:seen)n+=rows;
  }
  else{rocksdb::ReadOptions o;o.fill_cache=false;unique_ptr<rocksdb::Iterator> it(s.ro->NewIterator(o));for(it->SeekToFirst();it->Valid();it->Next()){if(it->key().size()!=16||it->value().size()!=1024)fail("rocks size");++n;}ck(it->status());}
  if(n!=N)fail("count wrong");cerr<<"verified_keys="<<n<<endl;
 }
 ~Reader(){if(t)mdb_txn_abort(t);if(ws)wt(ws->close(ws,nullptr));}
};
struct Disk{uint64_t reads,sectors,writes;};
Disk stats(string d){
 Disk v{};uint64_t tmp;
 if(!(ifstream("/sys/block/"+d+"/stat")>>v.reads>>tmp>>v.sectors>>tmp>>v.writes))fail("diskstat");return v;
}
struct alignas(128) Samples{uint64_t ops=0;vector<uint64_t>lat;};
int main(int argc,char**argv){
 if(argc<3)return 2;
 Values values;Store s(argv[1],false);bool check=string(argv[2])=="verify";
 {Reader r(s);if(check)r.verify();mt19937_64 v(123);for(int i=0;i<4096;i++)r.read(v()%N,values);cerr<<"verified_samples=4096"<<endl;}
 if(check)return 0;
 if(argc<6)return 2;
 cout<<setprecision(12)<<"engine,threads,rep,ops_s,p50_us,p99_us,p999_us,cpu,ops,reads,bytes,writes,seconds,device1,device2,major_faults"<<endl;
 for(int j=5;j<argc;j++){
  int n=stoi(argv[j]);
  for(int rep=0;rep<=stoi(argv[3]);++rep){
   int seconds=rep?stoi(argv[2]):stoi(argv[4]);
   vector<Samples> samples(n);vector<thread> workers;
   Disk md0{},a{},b{};Clock::time_point start,end,finish;rusage ru{},after{};
   barrier gate(n,[&]()noexcept{
    a=stats("nvme1n1");b=stats("nvme2n1");md0=stats("md0");getrusage(RUSAGE_SELF,&ru);
    start=Clock::now();end=start+chrono::seconds(seconds);
   });
   barrier stop(n,[&]()noexcept{finish=Clock::now();getrusage(RUSAGE_SELF,&after);});
   for(int z=0;z<n;z++)workers.emplace_back([&,z]{
    cpu_set_t mask;CPU_ZERO(&mask);CPU_SET((z%16)*2+(z/16)%2,&mask);if(sched_setaffinity(0,sizeof(mask),&mask))fail("pin");
    Reader reader(s);auto& x=samples[z];x.lat.reserve(1+seconds*100000/n);
    // Give each multi-concurrency calibration a disjoint set of seeds.
    mt19937_64 gen(40000ULL+rep*512+z+(argc>6?4096ULL*n:0ULL));
    gate.arrive_and_wait();
    while(Clock::now()<end){
     int i=gen()%N;gen();bool sample=(x.ops++%32==0);auto at=sample?Clock::now():Clock::time_point{};
     reader.read(i,values);
     if(sample)x.lat.push_back(chrono::duration_cast<chrono::nanoseconds>(Clock::now()-at).count());
    }
    stop.arrive_and_wait();
   });
   for(auto& w:workers)w.join();
   double elapsed=chrono::duration<double>(finish-start).count();
   auto md=stats("md0");auto d1=stats("nvme1n1").reads-a.reads,d2=stats("nvme2n1").reads-b.reads;
   auto cpus=[](const rusage& r){return r.ru_utime.tv_sec+r.ru_stime.tv_sec+(r.ru_utime.tv_usec+r.ru_stime.tv_usec)*1e-6;};
   double cpu=(cpus(after)-cpus(ru))/elapsed;
   uint64_t count=0;vector<uint64_t> lat;for(auto& sample:samples){count+=sample.ops;lat.insert(lat.end(),sample.lat.begin(),sample.lat.end());}
   sort(lat.begin(),lat.end());if(lat.empty())fail("no measurements");auto q=[&](int p){return lat[(p*lat.size()-1)/1000]/1e3;};
   cout<<s.id<<','<<n<<','<<rep<<','<<count/elapsed<<','<<q(500)<<','<<q(990)<<','<<q(999)<<','<<cpu<<','<<count<<','<<md.reads-md0.reads<<','<<(md.sectors-md0.sectors)*512<<','<<md.writes-md0.writes<<','<<elapsed<<','<<d1<<','<<d2<<','<<after.ru_majflt-ru.ru_majflt<<endl;
  }
 }
}
