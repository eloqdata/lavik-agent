# Lavik Pin 与四款内存数据库的 128 B 读写性能

[English](README.md) · [简体中文](README.zh-CN.md)　|　2026-12-22 UTC　·　Azure East US　·　Lavik v0.7.0

[离线交互报告](lavik-0.7.0.html) · [原始数据与核验方法](evidence/) · [校验值](SHA256SUMS)

## 主要结果

在 16 核服务器、1,000 万个键上，**Lavik Pin DPDK 的 128 B GET 达到 5,373,116 QPS**。峰值出现在 768 连接，P99.9 为 0.207 ms。按各自测得的峰值比较，吞吐是 Kernel 的 4.00×，是四款对照数据库中最快的 Dragonfly 的 4.92×。

704 连接能保留峰值的 99.6%，P99.9 为 0.199 ms。加到 2,048 连接后，吞吐降到 4,872,510 QPS，P99.9 升至 0.743 ms。峰值处 memtier 的 32 个线程用掉约 31.7 核，客户端可能限制了吞吐。

**DPDK 的 128 B SET 达到 2,937,933 QPS**，对应 2,048 连接，P99.9 为 2.079 ms。若更关注长尾，704 连接下仍有 2,587,727 QPS，P99.9 降到 0.479 ms。Lavik Pin 让值常驻内存，写入仍经过存储路径。其余四款按内存模式运行，持久性保证不同。

## 读图方法

每种负载下，每个数据库或网络模式各占一图。横轴按连接数等距排列，间隔代表一档。上图是吞吐量（百万 QPS），下图是 P99 和 P99.9（毫秒，对数刻度）。同一负载的六张图共用刻度。绿色阴影标出吞吐峰值。Kernel 使用标准发布包，DPDK 使用同一提交补编 Azure 网卡驱动。

每个点按指标分别取三轮 10 秒窗口的中位数。延迟分位数来自各轮的客户端测量，未合并直方图。表中峰值为 12 档中吞吐中位数最高的一档，延迟取自同一档。右侧给出预扫后选定的 704 连接对照。若最高值出现在 2,048 连接，仍可能在更高并发下继续上升。

数据见 [144 个配置点及三轮范围](results.csv) 和 [432 个独立窗口](windows.csv)。

## 128 B GET

DPDK 在 768 连接的三轮吞吐为 5,353,525 至 5,389,405 QPS，P99.9 为 0.207 至 0.215 ms。其峰值吞吐是 Kernel 的 4.00×，是 Dragonfly 的 4.92×。

![128 B GET · QPS, P99, P99.9](get-128.svg)

| 系统 | 峰值连接数 | 峰值 QPS | P99 ms | P99.9 ms | 704 连接 QPS | 704 连接 P99.9 ms |
|---|---:|---:|---:|---:|---:|---:|
| Lavik Pin · DPDK | 768 | 5,373,116 | 0.191 | 0.207 | 5,350,700 | 0.199 |
| Lavik Pin · Kernel | 384 | 1,344,788 | 0.567 | 0.775 | 1,334,043 | 1.319 |
| Redis | 2,048 | 984,995 | 3.903 | 5.375 | 923,906 | 3.359 |
| Valkey | 768 | 724,464 | 1.519 | 1.727 | 687,899 | 1.655 |
| Dragonfly | 1,280 | 1,093,042 | 1.767 | 2.191 | 1,083,961 | 1.431 |
| Garnet | 384 | 1,021,320 | 0.935 | 1.735 | 780,895 | 3.215 |

## 128 B SET

DPDK 在 2,048 连接的三轮吞吐为 2,913,169 至 2,964,708 QPS，P99.9 为 1.351 至 2.431 ms。其峰值吞吐是 Kernel 的 2.56×，是 Dragonfly 的 2.71×。

![128 B SET · QPS, P99, P99.9](set-128.svg)

| 系统 | 峰值连接数 | 峰值 QPS | P99 ms | P99.9 ms | 704 连接 QPS | 704 连接 P99.9 ms |
|---|---:|---:|---:|---:|---:|---:|
| Lavik Pin · DPDK | 2,048 | 2,937,933 | 0.943 | 2.079 | 2,587,727 | 0.479 |
| Lavik Pin · Kernel | 1,280 | 1,149,686 | 1.831 | 2.175 | 1,132,398 | 1.423 |
| Redis | 2,048 | 915,842 | 3.679 | 4.991 | 879,175 | 2.287 |
| Valkey | 384 | 660,846 | 0.999 | 1.159 | 645,033 | 1.631 |
| Dragonfly | 1,280 | 1,083,717 | 1.759 | 2.271 | 1,074,693 | 1.407 |
| Garnet | 512 | 1,027,618 | 1.271 | 2.287 | 785,412 | 3.215 |

## 测试环境与版本

服务端为 Azure Standard_F16as_v7，AMD EPYC 9V45，16 核，每核一个硬件线程。客户端为 Standard_D64ps_v7，64 核 Cobalt 200，memtier 绑定 CPU 32–63。两台 Ubuntu 24.04 虚机位于 East US 可用区 3 的同一邻近放置组。服务端管理和数据网络分开，六种配置依次使用同一块启用加速网络的数据网卡。服务端关闭透明大页，设定 `vm.overcommit_memory=1`，预留 6,144 个 2 MiB 大页。

Lavik 使用 [v0.7.0](https://github.com/eloqdata/lavik/releases/tag/v0.7.0)（`f6c2db4b13f65896734168205890c47458aa90bb`，Bycorf `b2013ab92066854f34b18fd56f523392bb569bf0`）。Kernel 使用标准 Linux x86_64 发布包。标准包缺少 Azure MANA 和 NetVSC 驱动，DPDK 使用同一提交重新构建，沿用 x86-64-v2 发布选项，并将下列驱动列表传给 CMake。两者的构建环境也可能影响差距。

```text
-DBYCORF_DPDK_DRIVERS=bus/auxiliary,bus/vmbus,common/mlx5,net/mlx5,net/mana,net/netvsc,net/tap,net/ring,net/virtio
```

两种网络模式均使用 16 个工作线程，数据文件分布在两块 64 GiB Premium SSD v2 上，每盘配置 32,000 IOPS 和 1,000 MB/s，各预分配 48 GiB 文件。测量期间关闭 Tomb Raider。DPDK 使用 NetVSC、MANA VF、RSS 和 16 对收发队列。

其余数据库为 Redis 8.12.1、Valkey 9.2.1、Dragonfly 2.1 和 Garnet 2.2.15（.NET 10.0.16）。下列为各进程的非默认参数，路径和网卡标识用变量表示。每次只启动一个服务，使用独立空目录和隔离的测试网络。

```bash
redis-server --bind "$SERVER" --protected-mode no --dir "$DIR" --save '' --io-threads 16
valkey-server --bind "$SERVER" --protected-mode no --dir "$DIR" --save '' --io-threads 16
dragonfly-x86_64 --bind="$SERVER" --proactor_threads=16 --dbfilename= --dir="$DIR"
GarnetServer --bind "$SERVER" --memory 32g --index 256m

lavik_opts=(--bind="$SERVER" --tomb-raider-interval-ms=0 --log-dir="$LOG_DIR"
            --data-file="$FILE0" --data-file="$FILE1")
lavik-release "${lavik_opts[@]}"

BYCORF_EAL_ARGS="-a $VMBUS_UUID -a $VF_PCI,mac=$DATA_MAC" \
BYCORF_DPDK_MEMORY_MB=8192 BYCORF_DPDK_IP="$SERVER" BYCORF_DPDK_RX_STEERING=rss \
  lavik-azure "${lavik_opts[@]}" --network=dpdk
```

## 测量与核验

先对 DPDK 做 15 档 128 B GET 预扫，再对前三档各复测 20 秒，确定正式连接数。预扫数据不计入正式结果。每种配置都从空库开始，装载 1,000 万个十进制数字键。Lavik 在装载时逐键执行 `LAVIK.PIN`。用 640 个连接预热 GET 10 秒，之后先做纯 GET，再做纯 SET。SET 使用固定内容的同长度值随机覆盖已有键。每条连接收到回复后再发下一次请求。

使用原版 memtier_benchmark 2.6.1，每个客户端使用独立种子。三轮分别按升序、降序、从 512 开始并回绕的升序运行。以下为装载和单个窗口的复现命令。

```bash
connections=(32 96 160 256 384 512 640 704 768 1024 1280 2048)
mt=(taskset -c 32-63 memtier_benchmark --server="$SERVER" --threads=32
    --key-minimum=1 --key-prefix= --data-size=128
    --hide-histogram --print-percentiles=50,99,99.9,99.99 --show-config)
load=(--clients=20 --command='SET __key__ __data__' --command-key-pattern=P)
if [[ "$MODE" == *-pin ]]; then
  "${mt[@]}" "${load[@]}" --command='LAVIK.PIN __key__' --command-key-pattern=P --requests=31250
else
  "${mt[@]}" "${load[@]}" --requests=15625
fi

window=(--clients="$((CONNECTIONS / 32))" --distinct-client-seed
        --test-time=10 --json-out-file="$RESULT")
if [[ "$OP" == GET ]]; then
  "${mt[@]}" "${window[@]}" --command='GET __key__' --command-is-read
else
  "${mt[@]}" "${window[@]}" --command='SET __key__ __data__'
fi
```

正式窗口合计 5,302,479,717 次请求。客户端连接错误和 GET 未命中均为零。各轮按客户端原始 JSON 核对请求数、吞吐和分位数。除 Garnet 外，所有窗口都与服务端命令计数增量一致。Garnet 的命令计数全为零，使用客户端命中记录、装载后及结束时的键数和抽样值长度核验。Lavik 所有窗口前后均为 1,000 万个 Pin 键，GET 期间 `storage_read_flight_leaders` 增量为零。

三轮范围描述本次短窗口内的波动。结果仅覆盖这对机器上的单节点、固定长度、均匀随机访问。多小时稳态、混合读写、变化的写入内容和故障恢复需要单独测量。
