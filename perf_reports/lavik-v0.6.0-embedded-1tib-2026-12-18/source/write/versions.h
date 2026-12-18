#pragma once
#include <string_view>
#include <string>
#include <cstring>
#include <cstdint>

// Globally unique within one run, including warmup.
inline uint64_t version(int rep,int thread,uint64_t seq) {
  return (uint64_t(rep+1)<<60)|(uint64_t(thread)<<48)|seq;
}
inline std::string updated(std::string v, uint64_t stamp) {
  uint64_t inverse=~stamp;
  std::memcpy(v.data()+4,&stamp,8);
  std::memcpy(v.data()+12,&inverse,8);
  return v;
}
// Concurrent readers can see either the original or any complete updated value.
inline bool valid(std::string_view v,const std::string& original,uint64_t& changed) {
  if(v.size()!=1024)return false;
  if(v==original)return true;
  uint64_t stamp,inverse;
  std::memcpy(&stamp,v.data()+4,8);
  std::memcpy(&inverse,v.data()+12,8);
  if(stamp!=~inverse || (stamp>>60)<1 || (stamp>>60)>4)return false;
  ++changed;
  return !std::memcmp(v.data(),original.data(),4)&&!std::memcmp(v.data()+20,original.data()+20,1004);
}
