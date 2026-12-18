#include <wiredtiger.h>
#include <lmdb.h>
#include <leveldb/db.h>
#include <leveldb/filter_policy.h>
#include <leveldb/cache.h>
#include <leveldb/write_batch.h>
#include <rocksdb/db.h>
#include <rocksdb/cache.h>
#include <rocksdb/table.h>
#include <rocksdb/filter_policy.h>
#include <rocksdb/write_batch.h>
#include <filesystem>
#include <iostream>
#include <random>
#include <cstring>
#include <chrono>
#include <string>
#include <vector>
using namespace std;
using Clock=chrono::steady_clock;
const int N=1024*1024*1024;
const char* tbl="table:kv";
[[noreturn]] void fail(string msg){cerr<<msg<<endl; exit(2);}
void wt(int r){if(r)fail(wiredtiger_strerror(r));}
void lm(int r){if(r)fail(mdb_strerror(r));}
template<class T> void ck(T r){if(!r.ok())fail(r.ToString());}
string key(int i){char b[17];snprintf(b,sizeof(b),"%016d",i);return b;}
struct Values{
 vector<string> a;
 Values():a(1024,string(1024,'\0')){
  mt19937_64 gen(20261210);
  for(auto &v:a) for(auto &c:v)c=static_cast<char>(gen());
 }
 string value(int i)const{auto v=a[i%1024];memcpy(v.data(),&i,4);return v;}
};
struct Store{
 string id,path;
 MDB_env *me=nullptr;
 MDB_dbi dbi{};
 WT_CONNECTION *wc=nullptr;
 unique_ptr<const leveldb::FilterPolicy> filter;
 unique_ptr<leveldb::Cache> cache;
 leveldb::DB *le=nullptr;
 rocksdb::DB *ro=nullptr;
 Store(string engine,bool load,string base):id(engine),path(base+(engine=="direct"?string("rocks"):engine)){
  if(load&&!filesystem::create_directory(path))fail("refuse existing directory");
  if(id=="lmdb"){
   lm(mdb_env_create(&me));lm(mdb_env_set_maxreaders(me,1024));lm(mdb_env_set_mapsize(me,4ULL<<40));
   lm(mdb_env_open(me,path.c_str(),MDB_NOSYNC|MDB_NORDAHEAD,0640));
   MDB_txn *t;lm(mdb_txn_begin(me,nullptr,MDB_RDONLY,&t));lm(mdb_dbi_open(t,nullptr,0,&dbi));lm(mdb_txn_commit(t));
  }else if(id=="leveldb"){
   leveldb::Options o;o.create_if_missing=load;o.compression=leveldb::kNoCompression;
   o.max_open_files=32768;o.max_file_size=64<<20;o.write_buffer_size=32<<20;
   filter.reset(leveldb::NewBloomFilterPolicy(10));o.filter_policy=filter.get();
   cache.reset(leveldb::NewLRUCache(188ULL<<30));o.block_cache=cache.get();
   ck(leveldb::DB::Open(o,path,&le));
  }else if(id=="wiredtiger"||id=="wt4"){
   string opts=string(load?"create,":"")+"cache_size=150GB,session_max=1024,statistics=(fast)";
   opts+=",log=(enabled=true),transaction_sync=(enabled=false),checkpoint=(wait=60)";
   wt(wiredtiger_open(path.c_str(),nullptr,opts.c_str(),&wc));
  }else if(id=="rocks"||id=="direct"){
   rocksdb::Options o;o.create_if_missing=load;o.compression=rocksdb::kNoCompression;o.use_direct_reads=id=="direct";
   rocksdb::BlockBasedTableOptions table;
   table.block_cache=rocksdb::NewLRUCache(188ULL<<30,8);
   table.filter_policy.reset(rocksdb::NewBloomFilterPolicy(10));
   o.table_factory.reset(rocksdb::NewBlockBasedTableFactory(table));
   // Keep WAL, compression and stall thresholds identical to the baseline.
   o.write_buffer_size=256ULL<<20;
   o.max_write_buffer_number=4;
   o.min_write_buffer_number_to_merge=2;
   o.max_background_jobs=16;
   o.max_subcompactions=4;
   o.max_open_files=-1;
   ck(rocksdb::DB::Open(o,path,&ro));
  }else fail("unknown engine");
 }
 ~Store(){if(me)mdb_env_close(me);if(wc)wt(wc->close(wc,nullptr));delete le;delete ro;}
};
