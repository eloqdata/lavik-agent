# Lavik 0.3.2 排行榜实测与复现步骤
2026-12-01 · Azure East US · 2 vCPU 服务端 · 4 vCPU 独立客户端

10 个各含 500 万成员的 ZSET 上，Lavik 与 Redis 的空闲进程 RSS 分别为 **328.88 和 5,476.40 MiB**，混合吞吐分别为 **15,874 和 28,438 QPS**。按 Redis 为基线，Lavik 的 RSS 降低 **94.0%**，保留 **55.8%** 的混合吞吐。RSS 排除了 Lavik 为 SPDK 固定预留的 **2 GiB HugePages**，也排除了文件系统页缓存。写入确认语义随引擎配置而异。

## 测试结果

| 引擎 | 榜数 × 每榜成员 | 空闲 RSS (MiB) | 混合 RSS (MiB) | 混合 QPS | 混合 p99 (ms) |
|---|---:|---:|---:|---:|---:|
| lavik | 1 × 5,000,000 | 132.54 | 136.55 | 16,905 | 3.585 |
| lavik | 10 × 5,000,000 | 328.88 | 324.31 | 15,874 | 4.005 |
| lavik | 1000 × 5,000 | 147.39 | 148.36 | 18,278 | 3.411 |
| redis | 1 × 5,000,000 | 572.78 | 540.61 | 28,547 | 0.838 |
| redis | 10 × 5,000,000 | 5476.4 | 5476.26 | 28,438 | 0.838 |
| redis | 1000 × 5,000 | 571.22 | 539.96 | 27,995 | 0.84 |
| valkey | 1 × 5,000,000 | 313.97 | 316.5 | 28,051 | 0.846 |
| valkey | 10 × 5,000,000 | 2962.33 | 2967.07 | 28,637 | 0.837 |
| valkey | 1000 × 5,000 | 308.28 | 311.64 | 28,767 | 0.827 |
| dragonfly | 1 × 5,000,000 | 320.12 | 315.27 | 28,212 | 0.848 |
| dragonfly | 10 × 5,000,000 | 2871.29 | 2870.98 | 28,749 | 0.82 |
| dragonfly | 1000 × 5,000 | 317.45 | 312.67 | 28,324 | 0.848 |
| kvrocks | 1 × 5,000,000 | 333.42 | 382.3 | 23 | 5507.871 |
| kvrocks | 10 × 5,000,000 | 2973.36 | 4827.79 | 19 | 5927.295 |
| kvrocks | 1000 × 5,000 | 114.48 | 455.89 | 12,443 | 4.713 |

从 1 个增加到 10 个大榜，Lavik 空闲 RSS 从 132.54 增至 328.88 MiB，平均每增加一个 500 万成员大榜增加 21.82 MiB。相同的 500 万成员拆为 1,000 个小榜时，RSS 为 147.39 MiB。十个大榜上 Lavik 榜首读取为 24,722 QPS，大幅改分为 4,927 QPS；Redis 分别为 24,127 和 26,733 QPS。

- [15 组汇总](results/three-layouts-summary.tsv) · [逐命令请求数、QPS、p50、p99](results/three-layouts-commands.tsv) · [0 到 10 个大榜的 RSS](results/lavik-zset-scale.tsv)
- [性能与内存原始采样](raw/layout) · [逐榜装载采样](raw/scale) · [单大榜 p99 复测](results/lavik-p99-retest.tsv) · [诊断客户端与服务端慢请求追踪](diagnostics)

## 复现步骤

### 1. 准备两台机器

同一可用区、同一 VNet，Ubuntu 24.04，客户端通过私网访问服务端。服务端为 Standard_L2aos_v5（AMD EPYC 9V45，2 个逻辑 CPU / 1 个物理核，16 GiB，约 1.44 TB 专用本地 NVMe）；客户端为 Standard_D4s_v7（4 vCPU，仅系统盘）。服务端安装 redis-cli、Docker 和所测引擎；客户端安装 Go 1.21 或更高版本及 redis-cli。只允许测试客户端访问数据库端口。

### 2. 启动单个引擎

每次只运行一个引擎，使用空实例。以下为服务端 Bash 命令，先将 SERVER_IP 设置为服务端私网 IP。容器使用实测镜像摘要。

**Lavik 0.3.2** 使用 [x86_64 完整发布包](https://github.com/eloqdata/lavik/releases/tag/v0.3.2)，commit 为 `6d54e26adb9f6724edfd35e989971b8236272032`。按[对应版本的 SPDK 配置说明](https://github.com/eloqdata/lavik/blob/v0.3.2/docs/operations/spdk-storage.md)将专用空 NVMe 交给 VFIO，设 HUGEMEM=2048；本次 namespace ID 为 1。以下 BDF 由所在机器决定。切换到 Kvrocks 前先停止 Lavik、恢复 NVMe 内核驱动并释放专用 hugepages。

```bash
: "${SERVER_IP:?set server private IP}" "${NVME_BDF:?set dedicated NVMe PCI address}"
sudo env BYCORF_EAL_ARGS="-a $NVME_BDF" BYCORF_DPDK_MEMORY_MB=2048 \
  ./lavik --storage=spdk --bind="$SERVER_IP" --tomb-raider-interval-ms=0 \
  --spdk-max-completions-per-poll=16 --data-file="spdk://$NVME_BDF/1"
```

**Redis 8.4.8 / Valkey 9.2.1 / Dragonfly 2.1 / Kvrocks 2.17.0** 各轮选用下列一条启动命令。Kvrocks 的 KV_DIR 指向同一块本地 NVMe 上独立的空 XFS 数据目录，需允许容器中的服务进程写入。Dragonfly 使用内存模式。

```bash
sudo docker run --network host redis@sha256:b9e537e7a39419c7cc2da1b359932a69de48a891c91f3fb605e19021148bc0fb redis-server --bind "$SERVER_IP" --protected-mode no --save '' --appendonly no
sudo docker run --network host valkey/valkey@sha256:169567d6288e5f08aa141847c0c3e0864a32e727682ca6f052a20567c7103ef8 valkey-server --bind "$SERVER_IP" --protected-mode no --save '' --appendonly no
sudo docker run --network host --security-opt seccomp=unconfined --ulimit memlock=-1 ghcr.io/dragonflydb/dragonfly@sha256:94891bb22ce2fb0f7a5a3ff1bb3b2fbbc5830e2523293e47723d87fa3e5b1184 --bind="$SERVER_IP" --proactor_threads=2 --snapshot_cron=''
sudo docker run --network host -v "${KV_DIR:?set empty XFS directory}:/benchdata" apache/kvrocks@sha256:a1e99b3653fb900d5a17b80a9487f74079edc6d5e9b70e3103c01cbfc0d5146a --bind "$SERVER_IP" --port 6379 --dir /benchdata --rocksdb.write_options.disable_wal yes
```

### 3. 编译客户端，装载三种布局

在本报告目录运行以下命令。设置 ENGINE 为 lavik、redis、valkey、dragonfly 或 kvrocks。每种布局的数据量与 key 名由客户端固定；每次增加一个大榜后可按第 5 步记录空闲 RSS。

```bash
set -euo pipefail
: "${SERVER_IP:?set server private IP}" "${ENGINE:?set engine name}"
ADDR="$SERVER_IP:6379"
export GOMAXPROCS=4
for tool in memloader small-loader layout-bench; do go build -o "$tool" "client/$tool.go"; done
refresh_count() {
  if [[ "$ENGINE" == kvrocks ]]; then
    redis-cli -h "$SERVER_IP" DBSIZE SCAN >/dev/null
    for i in {1..60}; do
      [[ "$(redis-cli -h "$SERVER_IP" DBSIZE)" == "$1" ]] && return 0
      sleep 1
    done
    return 1
  fi
}
load_big() {
  ./memloader -addr "$ADDR" -key "board:scale:$1" -load -mode score -requests 16
}

# 空实例，先按第 5 步记录空库 RSS，然后逐档装载
load_big 1
refresh_count 1
# 此处运行第 4、5 步，shape=one
for i in {2..10}; do load_big "$i"; done
refresh_count 10
# 此处运行第 4、5 步，shape=ten
```

小榜组使用全新的空实例及空数据目录。启动后，在同一客户端 shell 执行 `./small-loader -addr "$ADDR"`，然后运行第 4、5 步，shape=small。该程序核对 1,000 个 key 各有 5,000 个成员。大榜组每个 key 都有 500 万成员；多榜测试会校验全部 key 的 ZCARD。

### 4. 测吞吐与延迟

在上述各装载点分别运行。成员为 16 字节字符串，随机插入，初始 score 唯一。改分在两个分值间切换，间隔约为半个榜的分值范围。客户端用 ZADD XX CH 验证每次确实改分，每轮结束后在计时窗口外恢复原分数。

```bash
shape=one  # ten 或 small 同理
mkdir -p "runs/$ENGINE/$shape"
for op in score rank revrank top deep update mixed; do
  ./layout-bench -addr "$ADDR" -shape "$shape" -mode "$op" -clients 16 -window 15s \
    | tee "runs/$ENGINE/$shape/$op.txt"
done
if [[ "$ENGINE" != kvrocks || "$shape" == small ]]; then
  ./layout-bench -addr "$ADDR" -shape "$shape" -mode mixed -clients 16 \
    -rate 1000 -requests 15000 | tee "runs/$ENGINE/$shape/fixed-rate.txt"
fi
```

16 个连接，pipeline 1，每项一个 15 秒闭环发压窗口，结束时等待在途请求返回。单测依次为 ZSCORE、ZRANK、ZREVRANK、榜首 100 名、随机深页 100 名、改分。两种翻页都返回分数；深页起点均匀分布于榜长的 20% 到榜长减 100。混合比为查分 50%、两种排名各 10%、榜首 10%、改分 20%。闭环 p99 从客户端开始执行命令到收到完整响应；1,000 QPS 另测，从计划发送时刻算起，包含客户端调度等待。Kvrocks 两个大榜布局的混合吞吐只达到 19–23 QPS，固定 1,000 QPS 留空。

### 5. 记录 RSS，核对结果

在服务端选择实际数据库进程 PID（容器内的 tini PID 会给出错误结果）。从空库起记录；每个装载点停止写入，等待 30 秒，按秒采 31 次，取 VmRSS 中位数并除以 1024 得到 MiB。混合负载期间另开终端持续采样，将纳秒时间戳对齐客户端输出的 start_ns、end_ns，计算窗口内的中位数。保持两台机器的时钟同步。

```bash
: "${PID:?set database process PID}"
sample_rss() {
  for ((i=0; i<$1; i++)); do
    awk -v t="$(date +%s%N)" '/^VmRSS:/{r=$2} /^HugetlbPages:/{print t,r,$2}' "/proc/$PID/status"
    sleep 1
  done
}
sleep 30; sample_rss 31 > idle.samples
# 混合测试开始前运行，并确保采样覆盖整个窗口
sample_rss 60 > mixed.samples
```

原始主表中 Lavik 单大榜的速度与负载 RSS 沿用首轮同机测试（[原客户端](client/first-pilot.go)，key 为 bench:board:5m）；单榜和十榜空闲 RSS 来自同一进程的连续装载，中间逐榜停写采样。其他引擎的一榜与十榜依次在同一进程中测量，小榜均重新启动。各轮读写发压次数随速度变化。报告为单窗口观测，没有跨轮置信区间；固定 HugePages、不同写入语义和 Kvrocks 的额外文件缓存均应在解释结果时保留。
