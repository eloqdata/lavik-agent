#include "common.h"
int main(int argc,char**argv){
 if(argc!=2)return 2;
 Store s(argv[1],true);Values values;
 WT_SESSION *ws=nullptr;WT_CURSOR *c=nullptr;
 if(s.wc){
  wt(s.wc->open_session(s.wc,nullptr,nullptr,&ws));
  string config="key_format=u,value_format=u,block_compressor=none";
  if(s.id=="wt4")config+=",leaf_page_max=4KB,leaf_value_max=2KB";
  wt(ws->create(ws,tbl,config.c_str()));wt(ws->open_cursor(ws,tbl,nullptr,"bulk=true",&c));
 }
 for(int b=0;b<N;b+=4096){
  MDB_txn *t=nullptr;if(s.me)lm(mdb_txn_begin(s.me,nullptr,0,&t));
  leveldb::WriteBatch l;rocksdb::WriteBatch r;
  for(int i=b;i<b+4096;i++){
   auto k=key(i),v=values.value(i);
   if(t){MDB_val a{k.size(),k.data()},d{v.size(),v.data()};lm(mdb_put(t,s.dbi,&a,&d,MDB_APPEND));}
   if(c){WT_ITEM a{},d{};a.data=k.data();a.size=k.size();d.data=v.data();d.size=v.size();c->set_key(c,&a);c->set_value(c,&d);wt(c->insert(c));}
   if(s.le)l.Put(k,v);
   if(s.ro)ck(r.Put(k,v));
  }
  if(t)lm(mdb_txn_commit(t));
  if(s.le)ck(s.le->Write({},&l));if(s.ro)ck(s.ro->Write({},&r));
  if((b+4096)%(1<<20)==0){int g=(b+4096)>>20;cerr<<s.id<<" GiB="<<g<<endl;if(s.me&&g%4==0)lm(mdb_env_sync(s.me,1));}
 }
 if(c){wt(c->close(c));wt(ws->checkpoint(ws,nullptr));wt(ws->close(ws,nullptr));}
 if(s.me)lm(mdb_env_sync(s.me,1));
 if(s.ro)ck(s.ro->Flush(rocksdb::FlushOptions()));
 if(s.le){s.le->CompactRange(nullptr,nullptr);}
 cerr<<"loaded="<<N<<endl;
}
