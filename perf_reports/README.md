# Raw performance results

Original benchmark outputs are organized by the matching report directory in [eloqdata/lavik](https://github.com/eloqdata/lavik/tree/471f4864357f4a5034c64e7d4972ec0e55b82d94/perf_reports).

| Report | Scope |
|---|---|
| [v0.7.0 Lavik Pin · 128 B · 2026-12-22](lavik-v0.7.0-pin-128b-2026-12-22) · [中文](lavik-v0.7.0-pin-128b-2026-12-22/README.zh-CN.md) | GET and SET on 16 cores with 10M keys. Kernel TCP and DPDK alongside Redis, Valkey, Dragonfly and Garnet across 12 connection counts. Includes 432 measured windows, charts and verification scripts. |
| [v0.6.0 Embedded · 1 TiB · 2026-12-18](lavik-v0.6.0-embedded-1tib-2026-12-18) | Lavik sync and async, RocksDB, LevelDB, LMDB and WiredTiger. Random reads, 95/5 reads and updates, random overwrites, CPU, memory, code and raw logs. |
| [v0.3.2 Azure ZSET · 2026-12-01](lavik-v0.3.2-zset-2vcpu-2026-12-01) | Five engines, three leaderboard layouts, 5M–50M members; Chinese reproduction guide, client sources, RSS, QPS and latency evidence. |
| [v0.3.1 4-vCPU Hash YCSB · 2026-11-19](lavik-v0.3.1-hash-4vcpu-2026-11-19) | Same L4aos_v5 allocation: Lavik SPDK, Redis, Kvrocks, Dragonfly; 10M/100M, 8×128B, 128 connections, unlimited, 3×60s. Full raw records, actual parameters, fio qualification procedure and resource-release receipt; Dragonfly100M A warmup OOM is explicitly retained. |
| [v0.3.0 Aerospike YCSB · io_uring](lavik-v0.3.0-aerospike-ycsb-2026-11-16) | November 16, 2026: 100M records; A/B/C/D at 100K and unlimited; 16 formal windows, raw logs, recovery receipts, metadata and chart generator. |
| [v0.3.0 vs-memory-databases](lavik-v0.3.0-vs-memory-databases-2026-11-15) | November 15, 2026: 2 / 16 vCPUs, 1M through 1B keys; 272 raw windows, same-host v0.2.0 baseline, Redis/Valkey sweeps and follow-ups. |
| [Latest main Gaming workloads · 2026-11-11](lavik-main-gaming-2026-11-11) · [中文](lavik-main-gaming-2026-11-11/README.zh-CN.md) | English (default) and Chinese reports and experimental procedures; white-background HTML, workload/client sources, 320-connection A/B/C and 200 GB C results, memory comparisons, selected peer controls, raw Lavik logs and checksums. |
| [v0.2.0 aerospike-ycsb](lavik-v0.2.0-aerospike-ycsb-2026-10-21) | Raw files and metadata for the October 21–22, 2026 measurements. |
| [v0.2.0 storage-peers-1tb](lavik-v0.2.0-storage-peers-1tb-2026-10-21) | Raw files and metadata for the October 21–22, 2026 measurements. |
| [v0.2.0 vs-memory-databases](lavik-v0.2.0-vs-memory-databases-2026-10-21) | Raw files and metadata for the October 21–22, 2026 measurements. |
| [v0.2.0 complete acquisition captures](lavik-v0.2.0-experiment-2026-10-21) | Full stage captures, scripts and superseded/excluded measurements. |
| [2 vCPU Redis/Valkey comparison](lavik-v0.1.0-2vcpu-latest-capacity-2026-10-13) | 1 million keys for the memory comparison and 100 million keys for Lavik capacity measurements, with 1 KiB values. |
| [16 vCPU Redis/Valkey comparison](lavik-v0.1.0-spdk-vs-latest-2026-10-13) | 10 million keys for the memory comparison and 1 billion keys for Lavik storage measurements, with 1 KiB values. |
| [1TB storage-system comparison](lavik-v0.1.0-storage-peers-1tb-2026-10-14) | Dragonfly, Garnet, Apache Kvrocks, Pika and Tendis: 1 billion keys with 1 KiB values. The Lavik measurements are shared with the 16 vCPU report. |
| [Aerospike YCSB comparison](lavik-v0.1.0-aerospike-ycsb-2026-10-13) | Lavik and Aerospike: 100 million records with 10 × 128 B fields; workloads A/B/C/D at a 100K target and unlimited rate. |
| [Large-object comparison](lavik-v0.1.0-large-objects-2026-10-14) | 8,192 keys × approximately 1 MiB payload; Lavik, Redis, Valkey and Kvrocks; seven workloads, five connection counts and three rounds. |
| [Main large-object reads and writes](lavik-main-large-objects-2026-10-16) | 1 MiB results retain main `9c68079`, six full-read commands at 80 and 1 connections, and eight write workloads at 80 connections. The 8 KiB supplement compares main `684894d`, Redis, Valkey and Kvrocks across all 14 read/write workloads at 80 connections; 8,192 keys in both groups. |

Follow-up main measurements are archived separately from release measurements. Each directory includes a source reference, raw output, metadata and SHA-256 checksums.
