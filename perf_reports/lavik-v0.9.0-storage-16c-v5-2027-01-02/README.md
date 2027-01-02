# Disk-backed String peers · Standard_L16aos_v5 · 2027-01-02 UTC

Each of the five peers loaded one billion 1 KiB values on a fresh XFS filesystem on a single local NVMe drive. [Lavik's SPDK results](https://github.com/eloqdata/lavik-agent/tree/a29c61451933ed65a88148fda9473ce36ecd17ec/perf_reports/lavik-v0.9.0-memory-16c-v5-2027-01-02) were collected separately on the same machine pair. Standard_D32as_v7 ran 32 memtier threads. Each of the 120 timed windows lasted 60 seconds and followed a 10-second warmup at the same connection count. Dragonfly and Garnet also had a 180-second GET warmup after load validation. [Fill receipts](fills.csv) include three consecutive RSS samples.

The raw archive includes nvme-samples.csv with five-second cumulative Linux device counters starting at about 02:10 UTC on January 2. Read and write times include queueing. For a full measurement window, use its before and after diskstats snapshots.

[Device measurements](devices.csv) contain the single NVMe drive's operation counts and mean read and write times from each window. All 60 GET windows had mean device read times below 0.2 ms. This is a device average across the timed window and cannot rule out short stalls.

The server and client shared an Azure East US proximity placement group in zone 3. [Network checks](network.json) give minimum, p50, p95, p99 and p99.9 round-trip times in µs, a short GET trial and bidirectional iperf3 rates in Gbit/s.

[Individual windows](windows.csv) and [arithmetic means](means.csv) use three measurements per point. Each reported percentile is the mean of the three run percentiles. [Raw archive](formal.tgz) includes acquisition scripts, commands, outputs and verification records. Run `sha256sum -c SHA256SUMS` here to verify the files.
