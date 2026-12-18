#include "versions.h"
#include "lavik/db.h"
#include <rocksdb/db.h>
#include <rocksdb/write_batch.h>
#include <fstream>
#include <iomanip>
#include <filesystem>
#include <syncstream>
#include <sstream>
#include <cstdlib>
#include <unistd.h>
#include <sched.h>
#include <sys/resource.h>
#include <cstring>
#include <mutex>
#include <iterator>
#include <pthread.h>
#include <algorithm>
#include <array>
#include <atomic>
#include <barrier>
#include <chrono>
#include <cstdio>
#include <ctime>
#include <cstdlib>
#include <iostream>
#include <memory>
#include <random>
#include <string>
#include <thread>
#include <vector>
using Clock = std::chrono::steady_clock;
using namespace std::chrono_literals;
constexpr int key_count = 1024 * 1024 * 1024;
std::string make_key(int id) {
  char buf[17];
  std::snprintf(buf, sizeof(buf), "%016d", id);
  return buf;
}
struct Device {
  uint64_t reads, read_sectors, writes, write_sectors;
};
struct Disk {
  Device md, a, b;
};
// Kernel disk statistics are unavailable for SPDK. The raw zero fields are N/A.
Disk disk(){return {};}
int cpu_budget = 16;
struct Samples {
  uint64_t ops = 0;
  std::vector<int64_t> lat;
};
[[noreturn]] void fail(const std::string& error) {
  std::cerr << error << std::endl;
  std::exit(1);
}
void pin(pid_t tid, int cpu, const char* role) {
  cpu_set_t mask, actual;
  CPU_ZERO(&mask);
  CPU_SET(cpu, &mask);
  if (sched_setaffinity(tid, sizeof(mask), &mask) ||
      sched_getaffinity(tid, sizeof(actual), &actual) ||
      !CPU_EQUAL(&actual, &mask)) fail("affinity check failed");
  std::osyncstream(std::cerr) << role << " tid=" << tid << " cpu=" << cpu << '\n';
}

void pin_request(int index) {
  // Use one SMT thread per physical core first.
  pin(gettid(), (index % cpu_budget)*2 + ((index/cpu_budget)%2), "request");
}

std::vector<pid_t> pin_workers(int expected) {
  // Open() has finished. No client threads have been started yet.
  std::vector<pid_t> tids;
  for (auto& entry : std::filesystem::directory_iterator("/proc/self/task")) {
    pid_t tid = std::stoi(entry.path().filename().string());
    if (tid == gettid()) continue;
    std::string name;
    std::ifstream(entry.path() / "comm") >> name;
    std::cerr<<"candidate-thread "<<tid<<" "<<name<<std::endl;
    if (name!="lavik-bench") continue;
    std::cerr << "worker candidate " << tid << " " << name << std::endl;
    tids.push_back(tid);
  }
  if (tids.size() != static_cast<size_t>(expected)) fail("unexpected worker count");
  std::sort(tids.begin(), tids.end());
  for (int i = 0; i < expected; ++i) pin(tids[i], 2*(16-expected+i), "worker");
  return tids;
}

double thread_seconds() {
  timespec ts{};
  if (clock_gettime(CLOCK_THREAD_CPUTIME_ID, &ts)) fail("thread clock failed");
  return ts.tv_sec + ts.tv_nsec * 1e-9;
}

double worker_seconds(pid_t tid) {
  std::ifstream stat("/proc/self/task/" + std::to_string(tid) + "/schedstat");
  uint64_t runtime_ns;
  if (!(stat >> runtime_ns)) fail("worker schedstat unavailable");
  return runtime_ns * 1e-9;
}

int main(int argc, char** argv) {
  if (argc != 5 || std::string(argv[1])!="lavik" || std::string(argv[4])!="steady") return 2;
  std::string engine = argv[1], path = argv[2];
  int workers = std::stoi(argv[3]);
  std::string mode = argv[4];
  cpu_budget=16-workers;
  if(cpu_budget<=0 || workers<0) fail("invalid worker count");
  std::unique_ptr<lavik::DB> lav;
  std::unique_ptr<rocksdb::DB> rocks;
  const auto opened_at = Clock::now();
  if (engine == "lavik") {
    pthread_setname_np(pthread_self(),"lavik-bench");
    if(!std::getenv("SECOND_SPDK") || !path.starts_with("spdk://"))return 2;
    auto db = lavik::DB::Open({.data_files={path,std::getenv("SECOND_SPDK")}, .workers=static_cast<unsigned>(workers), .busy_loop=bool(std::getenv("BUSY_LOOP")), .shutdown_checkpoint=true, .max_flush_write_bytes=std::stoul(std::getenv("FLUSH_BYTES"))});
    if (!db.ok()) fail(db.status().ToString());
    lav = std::move(*db);
  } else if (engine == "rocksdb" || engine=="direct" || engine=="multi" || engine=="multicache") {
    rocksdb::DB* db = nullptr;
    rocksdb::Options opts;
    opts.create_if_missing = mode == "full";
    opts.compression = rocksdb::kNoCompression;
    opts.use_direct_reads=engine=="direct" || engine=="multi";
    auto status = rocksdb::DB::Open(opts, path, &db);
    if (!status.ok()) fail(status.ToString());
    rocks.reset(db);
  } else return 2;
  rusage usage{};
  getrusage(RUSAGE_SELF, &usage);
  std::cerr << "open_seconds=" << std::chrono::duration<double>(Clock::now()-opened_at).count()
            << " open_peak_kib=" << usage.ru_maxrss << std::endl;
  std::vector<pid_t> worker_ids;
  if (lav) worker_ids = pin_workers(workers);
  pin(gettid(), 2*(cpu_budget-1), "coordinator");
  std::mt19937_64 data_rng(20261210);
  std::vector<std::string> values(1024, std::string(1024, '\0'));
  for (auto& value : values) for (char& c : value) c = static_cast<char>(data_rng());
  auto make_value = [&](int id) {
    auto value = values[id % values.size()];
    std::memcpy(value.data(), &id, sizeof(id));
    return value;
  };
  auto access = [&](int i, bool write) {
    auto key = make_key(i);
    auto value = make_value(i);
    if (lav) {
      thread_local lavik::DBReply get_reply, set_reply;
      auto& reply = write ? set_reply : get_reply;
      auto status = write ? lav->Execute({"SET", key, value}, reply)
                          : lav->Execute({"GET", key}, reply);
      if (!status.ok()) fail(status.ToString());
      if (write) {
        auto s = std::get_if<lavik::DBReply::SimpleString>(&reply.value);
        if (!s || s->text != "OK") fail("SET failed");
      } else {
        auto s = std::get_if<std::string>(&reply.value);
        uint64_t seen=0; if (!s || !valid(*s,value,seen)) fail("GET failed verification");
      }
    } else {
      thread_local std::string got;
      auto status = write ? rocks->Put({}, key, value) : rocks->Get({}, key, &got);
      if (!status.ok()) fail(status.ToString());
      if (!write && got != value) fail("Get failed verification");
    }
  };
  if (mode == "full") {
    constexpr int batch_size = 64;
    std::atomic<int> next{0}, done{0};
    std::vector<std::thread> loaders;
    for (int t = 0; t < std::min(4,cpu_budget); ++t) loaders.emplace_back([&, t] {
      pin_request(t);
      while (true) {
        int start = next.fetch_add(batch_size);
        if (start >= key_count) break;
        if (lav) {
          std::vector<std::string> args{"MSET"};
          args.reserve(1+2*batch_size);
          for (int i = start; i < start+batch_size; ++i) {
            args.push_back(make_key(i));
            args.push_back(make_value(i));
          }
          auto reply = lav->Execute(std::move(args));
          if (!reply.ok()) fail(reply.status().ToString());
          if (auto e = std::get_if<lavik::DBReply::Error>(&reply->value)) fail(e->text);
          auto ok = std::get_if<lavik::DBReply::SimpleString>(&reply->value);
          if (!ok || ok->text != "OK") fail("MSET failed");
        } else {
          rocksdb::WriteBatch batch;
          for (int i = start; i < start+batch_size; ++i) batch.Put(make_key(i), make_value(i));
          auto status = rocks->Write({}, &batch);
          if (!status.ok()) fail(status.ToString());
        }
        int completed = done.fetch_add(batch_size)+batch_size;
        if (completed % (1024*1024) == 0)
          std::cerr << "loaded_GiB=" << completed/(1024*1024) << std::endl;
      }
    });
    for (auto& t : loaders) t.join();
    if (done != key_count) fail("incomplete load");
    if (rocks) {
      auto st = rocks->Flush(rocksdb::FlushOptions());
      if (!st.ok()) fail(st.ToString());
    }
    std::cerr << "load_finished_epoch=" << std::time(nullptr) << std::endl;
  } else if (mode != "steady" && mode!="short" && mode!="peak") return 2;
  uint64_t count = 0;
  if (lav) {
    auto reply = lav->Execute({"DBSIZE"});
    if (!reply.ok()) fail(reply.status().ToString());
    auto n = std::get_if<int64_t>(&reply->value);
    if (!n) fail("DBSIZE failed");
    count = *n;
  } else if(mode!="full") {
    // Loader already counted every key with an iterator on this immutable data set.
    uint64_t estimate=0;
    if(!rocks->GetIntProperty("rocksdb.estimate-num-keys",&estimate)) fail("count unavailable");
    std::cerr << "estimate_keys=" << estimate << std::endl;
    count=estimate;
  } else {
    rocksdb::ReadOptions ro;
    ro.fill_cache = false;
    std::unique_ptr<rocksdb::Iterator> it(rocks->NewIterator(ro));
    for (it->SeekToFirst(); it->Valid(); it->Next()) {
      if (it->key().size() != 16 || it->value().size() != 1024) fail("record size mismatch");
      ++count;
    }
    if (!it->status().ok()) fail(it->status().ToString());
  }
  if (count != key_count) fail("record count mismatch: "+std::to_string(count));
  std::cerr << (lav||mode=="full"?"verified_keys=":"reopened_keys=") << count << " value_bytes=" << count*1024 << std::endl;
  std::mt19937_64 verify_rng(123);
  for (int i=0; i<4096; ++i) access(verify_rng()%key_count,false);
  std::cerr << "verified_samples=4096" << std::endl;
  if(std::getenv("CHECK_AUDIT")){
    std::ifstream in(std::getenv("AUDIT"));
    int key; uint64_t stamp; size_t n=0;
    while(in>>key>>stamp){
      lavik::DBReply reply;
      auto st=lav->Execute({"GET",make_key(key)},reply);
      if(!st.ok() || !reply.IsString() || reply.AsString()!=updated(make_value(key),stamp))fail("update audit failed");
      ++n;
    }
    if(n<4096 || !in.eof())fail("short audit");
    std::cerr<<"exact_updates="<<n<<std::endl;
    auto st=lav->Close();if(!st.ok())fail(st.ToString());
    return 0;
  }
  if (mode == "full") {
    if (lav) {
      auto status = lav->Close();
      if (!status.ok()) fail(status.ToString());
    }
    return 0;
  }
  {
    std::vector<double> initial;
    for(auto tid:worker_ids)initial.push_back(worker_seconds(tid));
    auto before=Clock::now();
    std::this_thread::sleep_for(2s);
    double used=0;
    for(int i=0;i<workers;++i)used+=worker_seconds(worker_ids[i])-initial[i];
    std::cerr<<"busy_loop="<<bool(std::getenv("BUSY_LOOP"))<<" idle_cores="<<used/std::chrono::duration<double>(Clock::now()-before).count()<<std::endl;
  }
  std::cout << std::setprecision(12);
  std::cout << "engine,workers,threads,depth,rep,ops_s,cpu_cores,read_p99_us,write_p99_us,ops,device_reads,device_read_bytes,device_writes,device_write_bytes,request_cpu,worker_cpu,disk1,disk2,disk1_bytes,disk2_bytes,seconds";
  for (int i = 0; i < 16; ++i) std::cout << ",worker_" << i << "_cpu";
  std::cout << ",get_ops,set_ops,updated_reads" << std::endl;
  std::vector<std::tuple<std::string,int,int>> cases;
  if(lav) {
    if(mode=="peak") cases={{"wait",4,128},{"wait",4,160}};
    else if(workers==8) cases={{"wait",2,160},{"wait",4,128},{"wait",4,192}};
    else if(workers==14) cases={{"wait",2,256},{"wait",4,128},{"wait",4,192}};
    else if(workers==13) cases={{"wait",3,160},{"wait",3,256},{"wait",4,128},{"wait",6,96}};
    else cases={{"wait",3,160},{"wait",4,96},{"wait",4,128},{"wait",4,160},{"poll",4,160}};
  } else if(engine=="multi" || engine=="multicache") {
    for(int n: {8,16,32,64,128}) cases.emplace_back(engine,n,32);
  } else {
    for(int n: {32,64,96,128,192,256,384,512})cases.emplace_back(engine,n,1);
  }
  if (std::getenv("CASES")) {
    cases.clear();
    std::istringstream list(std::getenv("CASES"));
    int n,d; while(list>>n>>d)cases.emplace_back(lav?"wait":engine,n,d);
    if(cases.empty())fail("empty cases");
  }
  const int duration=std::getenv("DURATION")?std::atoi(std::getenv("DURATION")):4;
  std::array<std::vector<std::pair<int,uint64_t>>,4> audit;
  for(auto& a:audit)a.reserve(52000);
  int batch=0;
  for (auto [kind,n,depth]:cases){
   std::istringstream rates(std::getenv("RATES"));
   for(int pct;rates>>pct;) {
    int rep=(batch++%4);
    uint64_t salt=uint64_t(atoi(getenv("STAMP")))<<36;
    std::cerr<<"PHASE "<<batch<<" "<<pct<<" "<<std::time(nullptr)<<std::endl;
    std::cerr << "CASE " << kind << " " << n << " " << depth << " " << rep << std::endl;
    std::vector<std::thread> threads;
    std::vector<std::array<Samples,2>> all(n);
    Clock::time_point begin, end;
    clock_t start_cpu;
    Disk before;
    std::vector<double> request_times(n);
    std::vector<uint64_t> changed(n);
    std::vector<double> worker_times(workers);
    std::barrier gate(n, [&]() noexcept {
      before = disk();
      for (int i = 0; i < workers; ++i)
        worker_times[i] = worker_seconds(worker_ids[i]);
      start_cpu = std::clock();
      begin = Clock::now();
      end = begin + std::chrono::seconds(rep==0?std::atoi(getenv("WARM")):duration);
    });
    for (int t = 0; t < n; t++) threads.emplace_back([&, t] {
      pin_request(t);
      pthread_setname_np(pthread_self(), "bench-request");
      std::mt19937_64 rng(7810000ULL + 65536ULL*std::atoi(getenv("STAMP")) + 8192ULL*((batch-1)/4) + 512 * rep + t);

      std::vector<lavik::Completion> out(64);
      std::vector<Clock::time_point> started(depth);
      std::vector<int> keys(depth,-1);
      std::vector<bool> sample(depth), writes(depth);
      std::unique_ptr<lavik::AsyncContext> context;
      if(lav){
        auto handle=lav->CreateAsyncContext({.queue_depth=static_cast<size_t>(depth)});
        if (!handle.ok()) fail(handle.status().ToString());
        context=std::move(*handle);
      }
      gate.arrive_and_wait();
      double request_start = thread_seconds();
      {
        auto& ctx=*context;
        int inflight=0;
        auto submit=[&](int id) {
          int key = keys[id] = rng()%key_count;
          bool write = writes[id] = (int)(rng()%100)<pct;
          auto& s = all[t][write];
          sample[id] = (s.ops++ % 32 == 0);
          if (sample[id]) started[id]=Clock::now();
          if(write && (key&511)==0)audit[t].emplace_back(key,version(rep,t,s.ops+salt));
          auto status=write ? ctx.Submit({"SET",make_key(key),updated(make_value(key),version(rep,t,s.ops+salt))},id) : ctx.Submit({"GET",make_key(key)},id);
          if(!status.ok())fail(status.ToString());
          ++inflight;
        };
        for(int j=0;j<depth;++j) submit(j);
        while(inflight) {
          auto count=kind=="poll" ? ctx.Poll(out) : ctx.Wait(out);
          if (!count) continue;
          for(size_t j=0;j<count;++j) {
            auto& c=out[j];
            auto id=c.user_data;
            if (!c.status.ok()) fail(c.status.ToString());
            if(id>=keys.size() || keys[id]<0)fail("bad id");
            if(writes[id]) {
              auto ok=std::get_if<lavik::DBReply::SimpleString>(&c.reply.value);
              if(!ok || ok->text!="OK")fail("SET failed");
            } else if(!c.reply.IsString() || !valid(c.reply.AsString(),make_value(keys[id]),changed[t]))fail("GET mismatch");
            if(sample[id]) all[t][writes[id]].lat.push_back(std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-started[id]).count());
            keys[id]=-1;
            --inflight;
            if(Clock::now()<end)submit(id);
          }
        }
      }
      request_times[t] = thread_seconds() - request_start;
    });
    for (auto& t : threads) t.join();
    double secs = std::chrono::duration<double>(Clock::now()-begin).count();
    double cores = double(std::clock()-start_cpu) / CLOCKS_PER_SEC / secs;
    double worker_cpu = 0, request_cpu = 0;
    for (int i = 0; i < workers; ++i) {
      worker_times[i] = (worker_seconds(worker_ids[i]) - worker_times[i]) / secs;
      worker_cpu += worker_times[i];
    }
    for (double value : request_times) request_cpu += value / secs;
    auto after = disk();
    uint64_t total = 0, counts[2]{}, seen=0;
    for(auto n:changed)seen+=n;
    std::array<double,2> p99{};
    for (int w : {0,1}) {
      std::vector<int64_t> lat;
      for (auto& pair : all) {
        total += pair[w].ops;counts[w]+=pair[w].ops;
        lat.insert(lat.end(), pair[w].lat.begin(), pair[w].lat.end());
      }
      std::sort(lat.begin(), lat.end());
      if (!lat.empty()) p99[w] = lat[(99*lat.size()-1)/100] / 1000.;
    }
    std::cout << kind << ',' << workers << ',' << n << ',' << depth << ',' << rep << ',' << total/secs << ',' << cores << ',' << p99[0] << ',' << p99[1] << ',' << total << ',' << after.md.reads-before.md.reads << ',' << (after.md.read_sectors-before.md.read_sectors)*512 << ',' << after.md.writes-before.md.writes << ',' << (after.md.write_sectors-before.md.write_sectors)*512
              << ',' << request_cpu << ',' << worker_cpu
              << ',' << after.a.reads-before.a.reads << ',' << after.b.reads-before.b.reads
              << ',' << (after.a.read_sectors-before.a.read_sectors)*512 << ',' << (after.b.read_sectors-before.b.read_sectors)*512 << ',' << secs;
    for (int i = 0; i < 16; ++i) {
      std::cout << ',';
      if (i < workers) std::cout << worker_times[i];
    }
    std::cout << "," << counts[0] << "," << counts[1] << "," << seen << std::endl;
  }}
  if (lav) {
    std::vector<std::pair<int,uint64_t>> all;
    for(auto& a:audit) all.insert(all.end(),a.begin(),a.end());
    std::sort(all.begin(),all.end());
    std::ofstream out(std::getenv("AUDIT"));
    for(size_t i=0;i<all.size();i++){
      if((i && all[i-1].first==all[i].first)||(i+1<all.size() && all[i+1].first==all[i].first))continue;
      out<<all[i].first<<" "<<all[i].second<<"\n";
    }
    out.close(); if(!out) fail("audit file write failed");
    auto then=Clock::now();
    auto s = lav->Close();
    std::cerr<<"close_seconds="<<std::chrono::duration<double>(Clock::now()-then).count()<<std::endl;
    if (!s.ok()) fail(s.ToString());
  }
}
