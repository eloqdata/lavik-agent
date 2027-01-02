# YCSB · Standard_L16aos_v4 · repeat verification

Aerospike's first run on January 1 had an asymmetric storage stall. During unlimited B, four of six local NVMe devices had mean read times of 1.99–2.22 ms, compared with 0.07 ms on the others. This affected both B windows and early D. A complete additional run on January 2 on the same VMs used a fresh 1,099,494,850,560-byte raw partition, an independent 100M-record load and recovery, and the original workload order and parameters. All six devices showed 0.071–0.074 ms mean read time in the new unlimited B window.

The report uses all eight windows of Aerospike runs 2, 3 and 4 and all three Lavik runs. [Load receipts](fills.csv) and the summary tables use those same runs. The archive contains all four Aerospike runs, including the excluded first run. See the [initial archive](https://github.com/eloqdata/lavik-agent/tree/43f0cc8d51e31da05df5721ac304bc2e8f512f22/perf_reports/lavik-v0.9.0-ycsb-16c-v4-2027-01-01) for the original three-run means, the Lavik raw measurements under releasehash and the original client samples.

The client used Standard_D32as_v7. The four workloads ran first with a 100,000 ops/s target and then without a limit. Each 300-second measurement followed one million warmup operations.

The server and client shared an Azure East US proximity placement group in zone 3. [Network checks](network.json) give minimum, p50, p95, p99 and p99.9 round-trip times in µs, a short GET trial and bidirectional iperf3 rates in Gbit/s.

[Individual windows](windows.csv) and [arithmetic means](means.csv) use three measurements per point. Each reported percentile is the mean of the three run percentiles. [Raw archive](formal.tgz) includes acquisition scripts, commands, outputs and verification records. Run `sha256sum -c SHA256SUMS` here to verify the files.
