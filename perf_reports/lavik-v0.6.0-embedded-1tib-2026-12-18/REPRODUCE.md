# 构建与复现实验

先在报告目录运行 `python3 verify.py` 即可核验发布的结果。重新跑完整实验需要 Linux x86-64、两块可独占的 NVMe 和测试机级别的内存。测试程序会写入设备或数据库。请使用专门的空白测试介质，勿将生产设备传给加载器。

## 构建

实验使用 Clang 18、GCC 13、CMake、Ninja 及 [Lavik 的构建依赖](https://github.com/eloqdata/lavik/tree/48ea695e59e8febf36d11f95eb4a30ae50798a7a)。对照库使用 Ubuntu 的 librocksdb-dev 8.9.1、libleveldb-dev 1.23、liblmdb-dev 0.9.31，以及 WiredTiger 11.3.0 的共享库和生成的头文件。见[版本](raw/peers/peerversions)、[编译选项](raw/flags)和[依赖提交](raw/deps)，后者依次为 Bycorf、DPDK 和 SPDK。

以下命令从本报告目录执行。将 WT_BUILD 指向包含 include/wiredtiger.h 与 libwiredtiger.so 的构建目录。

```bash
git clone https://github.com/eloqdata/lavik.git cppr
git -C cppr checkout --detach 48ea695e59e8febf36d11f95eb4a30ae50798a7a
git -C cppr submodule update --init --recursive
cmake -S source -B build -G Ninja -DLAVIK_SOURCE_DIR="$PWD/cppr" \
  -DCMAKE_BUILD_TYPE=Release -DLAVIK_VERSION_SUFFIX= -DLAVIK_ENABLE_OPT=OFF \
  -DLAVIK_KERNEL_BYPASS=ON -DBUILD_TESTING=OFF -DLAVIK_ENABLE_TEST_FAULTS=OFF \
  -DBYCORF_SPDK_C_COMPILER=/usr/bin/gcc-13 -DBYCORF_SPDK_CXX_COMPILER=/usr/bin/g++-13 \
  -DCMAKE_C_COMPILER=clang-18 -DCMAKE_CXX_COMPILER=clang++-18
cmake --build build --target loadtib paramtest syncbench write_async write_sync -j 16
WT_BUILD=/path/to/wiredtiger/build bash source/build-peers.sh
```

[归档的 CMake 入口](source/CMakeLists.txt)把测量时单独编译的程序合并到一个构建中。[最初的 CMake 文件](raw/CMakeLists.original.txt)保留作参考。建库程序见 [loadsp.cpp](source/loadsp.cpp) 和 [load.cc](source/peers/load.cc)。原实验的 Lavik 建库时使用[较早的源码](raw/load/versions)，正式数据均取自 0.6.0 代码树。复现实验可以用 0.6.0 从空库开始，数据布局与原实验会有差异。

## Lavik

先按测试环境配置 SPDK、8 GiB 大页及足够的锁页额度。下表中的 CPU 编号假定偶数与相邻奇数是一对 SMT 线程，先核对[拓扑](raw/peers/topology)。每个工作线程独占物理核，其同核的另一个逻辑 CPU 在测量期间离线。程序启动时限制在工作线程 CPU 集合中，数据库打开后程序自行给工作线程和请求线程绑核。不同机器需要调整程序中的固定编号。切换工作线程数会触发数据扫描，打开和关库时间均不计入窗口。

| 接口 | worker | worker CPU | 请求 CPU | 轮询 | 读和混合的 CASES | 覆盖写的 CASES |
|---|---:|---|---|---|---|---|
| 同步 | 12 | 8,10,…,30 | 0–7 | BUSY_LOOP=1 | 512 1 | 128 1 |
| 异步 | 14 | 4,6,…,30 | 0–3 | 不设置 BUSY_LOOP | 4 80 | 4 32 |

CASES 依次为请求线程数和每线程在途请求上限。下例假定已经将 BDF1 和 BDF2 设为两个测试控制器的 PCI 地址。仅在新建专用测试库时运行 loadtib。

```bash
export BYCORF_EAL_ARGS="-a ${BDF1:?} -a ${BDF2:?}"
export BYCORF_DPDK_MEMORY_MB=8192 SECOND_SPDK="spdk://$BDF2/1"
first="spdk://$BDF1/1"
unset BUSY_LOOP CHECK_AUDIT
async_cpus=4,6,8,10,12,14,16,18,20,22,24,26,28,30
sync_cpus=8,10,12,14,16,18,20,22,24,26,28,30
taskset -c "$async_cpus" build/loadtib lavik "$first" 14 full
export WARM=90 DURATION=60
CASES="4 80" RATES="0 0 0 0" STAMP=3338 AUDIT="$PWD/read.audit" \
  taskset -c "$async_cpus" build/paramtest lavik "$first" 14 steady
```

读与混合的单次刷盘写入上限已在程序中设为 2 KiB。每次启动使用独立的 AUDIT 文件。四个 RATES 数字对应预热和三个正式窗口的更新百分比。

| 负载 | 程序 | STAMP | RATES | FLUSH_BYTES |
|---|---|---:|---|---:|
| 同步读 | syncbench | 3701 | 0 0 0 0 | 内置 |
| 同步混合 | syncbench | 3702 | 5 5 5 5 | 内置 |
| 异步读、混合 | paramtest | 3338 | 0 0 0 0 或 5 5 5 5 | 内置 |
| 同步覆盖写 | write_sync | 3817 | 100 100 100 100 | 1048576 |
| 异步覆盖写 | write_async | 3827 | 100 100 100 100 | 8192 |

同步覆盖写和写后校验示例。验证时保持相同工作线程数，复用本次写入生成的 AUDIT 文件，在下一轮更新之前重开检查。

```bash
BUSY_LOOP=1 CASES="128 1" RATES="100 100 100 100" STAMP=3817 \
  AUDIT="$PWD/sync.audit" FLUSH_BYTES=1048576 \
  taskset -c "$sync_cpus" build/write_sync lavik "$first" 12 steady
CHECK_AUDIT=1 AUDIT="$PWD/sync.audit" \
  taskset -c "$sync_cpus" build/paramtest lavik "$first" 12 steady
```

## 对照引擎

对照库位于另一阶段的 ext4 文件系统，挂载点为 /mnt/bench，使用双盘 RAID 0、512 KiB 条带块和 noatime，阵列预读为 0。测量程序读取 /sys/block 下 md0、nvme1n1 和 nvme2n1 的统计信息。将这些名称、绑核规则和路径调整到目标机器。库名为 rocks、leveldb、lmdb 和 wt4。direct 使用 rocks 库并开启 direct reads。每个引擎单独测量，各次正式覆盖写和混合测试使用独立初始库。复制 RocksDB 或 LevelDB 的已关闭库时只对不可变表文件使用硬链接，其余元数据独立复制。

| 标识 | 读及混合线程 | 纯写线程 | 纯写程序 |
|---|---:|---:|---|
| rocks | 128 | 8 | tuned |
| direct | 256 | 8 | tuned |
| leveldb | 256 | 4 | overwrite |
| lmdb | 384 | 4 | overwrite |
| wt4 | 512 | 32 | overwrite |

以 RocksDB 为例。加载器拒绝覆盖现有目录。混合测试要求未更新的初始库，示例将纯写与混合分别安排在两个库上。传入的根目录须保留末尾斜线。

```bash
build-peers/load rocks
build-peers/measure rocks verify
build-peers/measure rocks 60 3 90 128
python3 source/write/copydb.py rocks /mnt/bench/overwrite-example/
build-peers/mix rocks 60 3 90 128 /mnt/bench/
build-peers/tuned rocks /mnt/bench/overwrite-example/ 90 60 8 3400 "$PWD/rocks.audit"
build-peers/tuned rocks /mnt/bench/overwrite-example/ 0 0 8 3400 "$PWD/rocks.audit"
```

原实验用独立的 systemd 服务和 cgroup v2 记录每次长测。采样程序依赖对应的服务名前缀，见 [内存样本](memory-samples.csv) 的 unit 列。切换组前将文件系统写回，按库调用 [clean.py](source/peers/clean.py) 释放可回收页缓存。没有设置额外的 memory.max 限额。详情见[方法说明](METHODOLOGY.md)及[按窗口记录](windows.csv)。
