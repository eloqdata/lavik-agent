# 128 B GET and SET with Lavik Pin and four in-memory databases

[English](README.md) · [简体中文](README.zh-CN.md)　|　2026-12-22 UTC　·　Azure East US　·　Lavik v0.7.0

[Offline HTML](lavik-0.7.0.html) · [Raw data and verification](evidence/) · [Checksums](SHA256SUMS)

## Key findings

On a 16-core server with 10 million keys, **Lavik Pin DPDK reached 5,373,116 QPS on 128 B GET** at 768 connections with a P99.9 of 0.207 ms. Comparing each system at its own measured peak, throughput was 4.00× that of Kernel and 4.92× that of Dragonfly, the fastest of the four peers.

At 704 connections DPDK retained 99.6% of peak throughput at 0.199 ms P99.9. At 2,048 connections throughput fell to 4,872,510 QPS and P99.9 rose to 0.743 ms. At the peak, 32 memtier threads consumed 31.7 cores, so the client may have limited throughput.

**DPDK delivered 2,937,933 QPS on 128 B SET** at 2,048 connections with a P99.9 of 2.079 ms. At 704 connections it sustained 2,587,727 QPS with a lower P99.9 of 0.479 ms. Pin keeps values resident while Lavik still writes through its storage path. The four peers ran in memory with different durability policies.

## Reading the charts

Each panel covers one database or network mode. The horizontal axis spaces the tested connection counts equally. Throughput in millions of QPS sits above P99 and P99.9 in milliseconds on a logarithmic scale. All six panels share scales within each workload. The shaded column marks peak throughput. Kernel used the packaged release and DPDK used the same commit rebuilt with Azure NIC drivers.

Each metric is the median of three 10-second windows. Latency percentiles come from individual client runs without merging histograms. Tables show the highest median QPS across the 12 settings and latencies at that setting. The right columns compare all systems at 704 connections, selected after the pilot. A peak at 2,048 could rise beyond the tested range.

See [144 points with observed ranges](results.csv) and [432 individual windows](windows.csv).

## 128 B GET

At 768 connections DPDK ranged from 5,353,525 to 5,389,405 QPS and from 0.207 to 0.215 ms P99.9 across three runs. Its peak was 4.00× that of Kernel and 4.92× that of Dragonfly.

![128 B GET · QPS, P99, P99.9](get-128.svg)

| System | Peak connections | Peak QPS | P99 ms | P99.9 ms | QPS at 704 | P99.9 ms at 704 |
|---|---:|---:|---:|---:|---:|---:|
| Lavik Pin · DPDK | 768 | 5,373,116 | 0.191 | 0.207 | 5,350,700 | 0.199 |
| Lavik Pin · Kernel | 384 | 1,344,788 | 0.567 | 0.775 | 1,334,043 | 1.319 |
| Redis | 2,048 | 984,995 | 3.903 | 5.375 | 923,906 | 3.359 |
| Valkey | 768 | 724,464 | 1.519 | 1.727 | 687,899 | 1.655 |
| Dragonfly | 1,280 | 1,093,042 | 1.767 | 2.191 | 1,083,961 | 1.431 |
| Garnet | 384 | 1,021,320 | 0.935 | 1.735 | 780,895 | 3.215 |

## 128 B SET

At 2,048 connections DPDK ranged from 2,913,169 to 2,964,708 QPS and from 1.351 to 2.431 ms P99.9 across three runs. Its peak was 2.56× that of Kernel and 2.71× that of Dragonfly.

![128 B SET · QPS, P99, P99.9](set-128.svg)

| System | Peak connections | Peak QPS | P99 ms | P99.9 ms | QPS at 704 | P99.9 ms at 704 |
|---|---:|---:|---:|---:|---:|---:|
| Lavik Pin · DPDK | 2,048 | 2,937,933 | 0.943 | 2.079 | 2,587,727 | 0.479 |
| Lavik Pin · Kernel | 1,280 | 1,149,686 | 1.831 | 2.175 | 1,132,398 | 1.423 |
| Redis | 2,048 | 915,842 | 3.679 | 4.991 | 879,175 | 2.287 |
| Valkey | 384 | 660,846 | 0.999 | 1.159 | 645,033 | 1.631 |
| Dragonfly | 1,280 | 1,083,717 | 1.759 | 2.271 | 1,074,693 | 1.407 |
| Garnet | 512 | 1,027,618 | 1.271 | 2.287 | 785,412 | 3.215 |

## Systems and versions

An Azure Standard_F16as_v7 server exposed 16 AMD EPYC 9V45 cores with one hardware thread per core. The 64-core Cobalt 200 Standard_D64ps_v7 client ran memtier on CPUs 32–63. Both Ubuntu 24.04 VMs shared a proximity placement group in East US zone 3. All six configurations ran sequentially on the same accelerated data NIC, separate from management traffic. The server disabled transparent huge pages, set `vm.overcommit_memory=1` and reserved 6,144 huge pages of 2 MiB each.

Lavik [v0.7.0](https://github.com/eloqdata/lavik/releases/tag/v0.7.0) used commit `f6c2db4b13f65896734168205890c47458aa90bb` with Bycorf `b2013ab92066854f34b18fd56f523392bb569bf0`. Kernel used the standard Linux x86_64 release archive. It lacks the Azure MANA and NetVSC drivers, so DPDK used the same commit rebuilt with the x86-64-v2 release options and this CMake driver list. Build environment differences can contribute to the gap.

```text
-DBYCORF_DPDK_DRIVERS=bus/auxiliary,bus/vmbus,common/mlx5,net/mlx5,net/mana,net/netvsc,net/tap,net/ring,net/virtio
```

Both modes used 16 workers and two 64 GiB Premium SSD v2 disks provisioned at 32,000 IOPS and 1,000 MB/s each. Each disk held one preallocated 48 GiB file. Tomb Raider was disabled during measurements. DPDK used NetVSC with a MANA VF, RSS and 16 RX/TX queue pairs.

Peers were Redis 8.12.1, Valkey 9.2.1, Dragonfly 2.1 and Garnet 2.2.15 (.NET 10.0.16). The following non-default options use placeholders for paths and NIC identifiers. Run one server at a time with a fresh working directory on an isolated benchmark network.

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

## Measurement and checks

A 15-point 128 B GET pilot on DPDK and 20-second retests at the three highest-throughput settings informed the connection grid. Pilot windows are excluded. Each configuration started empty and loaded 10 million decimal keys. Lavik pinned each key at load time with `LAVIK.PIN`. A 10-second GET warm-up at 640 connections preceded pure GET and then pure SET. SET randomly overwrote existing keys with fixed, equal-length values. Each connection waited for a reply before sending the next request.

Stock memtier_benchmark 2.6.1 used distinct client seeds. The three passes ran in ascending, descending and rotated ascending order starting at 512. The commands below reproduce loading and one measurement window.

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

The formal windows covered 5,302,479,717 requests with zero client connection errors and zero GET misses. Counts, throughput and percentiles were checked against the original client JSON. Every window matched the server command delta where available. Garnet exposed no usable command counts, so checks used client hits, key counts after loading and at the end, and sampled value lengths. Lavik reported 10 million pinned keys before and after every window. Its `storage_read_flight_leaders` counter did not increase during GET.

The three-run ranges describe short-window variation on this VM pair with one server, fixed lengths and uniformly random keys. Sustained performance, mixed traffic, changing payloads and recovery require separate measurements.
