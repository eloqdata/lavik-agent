# Lavik v0.9.0 String measurements

## 2 vCPU · 2027-01-01 UTC

The Azure East US server and client shared a proximity placement group. [Network checks](network-small.json) record the preflight PING and 1 KiB GET minimum, p50, p95, p99 and p99.9 in microseconds and the iperf3 rates in Gbit/s. The short GET trial used a separate Redis 7.0.15 instance.

[Individual windows](windows.csv) and [arithmetic means](means.csv) cover 70 points with three 60-second memtier measurements each. [Fill receipts](fills.csv) give throughput and three consecutive process RSS samples in MiB per dataset, one second apart. Account for Lavik’s 2 GiB SPDK hugepage reservation separately.

[formal-small.tgz](formal-small.tgz) contains original client output, JSON metrics, per-window commands, host snapshots, validation, server commands and environment, and the acquisition scripts. The results are under `refresh/results/small/memory/`. [Validation](validation-small.json) includes binary digests, record counts and the observed window durations.

The Redis GET sweep at 640 connections overlapped package maintenance on the client. We restored the same verified RDB, warmed up and repeated all three runs at that point. The archive’s progress log retains the superseded entries. The per-window files and CSVs contain only the replacement measurements for this point.

Run `sha256sum -c SHA256SUMS` in this directory to verify the archive and tables.
