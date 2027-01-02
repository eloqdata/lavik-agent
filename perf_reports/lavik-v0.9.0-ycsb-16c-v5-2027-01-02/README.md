# YCSB · 16 vCPU · 2027-01-02 UTC

Standard_L16aos_v5 and Standard_D32as_v7. Each database loaded and recovered 100 million 10-field records independently for each of three repeats. Each repeat measured C, A, B and D in order. Each workload ran first at a 100,000 ops/s target and then without a rate limit. Each of the 48 windows used 256 workers on client CPUs 0–15, a one-million-operation warmup and a 300-second measurement. [Load receipts](fills.csv) give initial and final record counts. All measured requests succeeded.


The archive contains the original device symlink. Extract to an isolated directory and treat the archived scripts and device paths as records of this run.

The raw archive includes nvme-samples.csv with five-second cumulative Linux device counters starting at about 02:10 UTC on January 2. Read and write times include queueing. For a full measurement window, use its before and after diskstats snapshots.

[Device measurements](devices.csv) report the Linux I/O counts and mean times on the single NVMe device for each window. Both products used the same raw partition. Lavik used io_uring with 12 workers and CPUs 12–15 for system tasks and NIC interrupts. During unlimited B the mean NVMe read times in the three Lavik windows were 0.657, 0.662 and 0.652 ms. This pattern repeated in all three runs. The counters alone cannot isolate the cause.

The server and client shared an Azure East US proximity placement group in zone 3. [Network checks](network.json) give minimum, p50, p95, p99 and p99.9 round-trip times in µs, a short GET trial and bidirectional iperf3 rates in Gbit/s.

[Individual windows](windows.csv) and [arithmetic means](means.csv) use three measurements per point. Each reported percentile is the mean of the three run percentiles. [Raw archive](formal.tgz) includes acquisition scripts, commands, outputs and verification records. Run `sha256sum -c SHA256SUMS` here to verify the files.
