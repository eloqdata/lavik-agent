# Disk-backed String peers · Standard_L16aos_v4 · 2027-01-01–02 UTC

The [first sweep](https://github.com/eloqdata/lavik-agent/tree/1f1c347749faef0214f5124974aa06486bc2aaa0/perf_reports/lavik-v0.9.0-storage-16c-v4-2027-01-01) showed asymmetric I/O latency on four of six NVMe devices. We reran all 24 windows of each affected product on the same VM pair after a new XFS format of the benchmark scratch partition and a fresh one-billion-key load. The summaries include the complete reruns of Dragonfly, Garnet and Kvrocks plus the original PikiwiDB and Tendis runs. The original means and all previous windows remain available in the first sweep. [Lavik's SPDK results](https://github.com/eloqdata/lavik-agent/tree/9a75d542c9c3f53019a471d8ae1afd514ed0d4a8/perf_reports/lavik-v0.9.0-memory-16c-v4-2027-01-01) were collected separately.

Standard_D32as_v7 ran 32 memtier threads. Each of the 120 timed windows lasted 60 seconds and followed a 10-second warmup at the same connection count. Dragonfly and Garnet also had a 180-second GET warmup after load validation. [Fill receipts](fills.csv) include three consecutive RSS samples. The raw archive contains the measured client commands for both days.

The raw archive includes nvme-samples.csv with five-second cumulative Linux device counters starting at about 02:10 UTC on January 2. Read and write times include queueing. For a full measurement window, use its before and after diskstats snapshots.

[Per-device measurements](devices.csv) give operation counts and mean Linux block I/O times from each timed window. Among the 72 repeated windows, none showed the previous split with four devices above 1 ms and over five times the mean latency of either of the other two, counting directions with at least 5,000 operations per device. The complete reruns are retained regardless of which throughput and latency figures improved.

The server and client shared an Azure East US proximity placement group in zone 3. [Network checks](network.json) give minimum, p50, p95, p99 and p99.9 round-trip times in µs, a short GET trial and bidirectional iperf3 rates in Gbit/s.

[Individual windows](windows.csv) and [arithmetic means](means.csv) use three measurements per point. Each reported percentile is the mean of the three run percentiles. [Raw archive](formal.tgz) includes acquisition scripts, commands, outputs and verification records. Run `sha256sum -c SHA256SUMS` here to verify the files.
