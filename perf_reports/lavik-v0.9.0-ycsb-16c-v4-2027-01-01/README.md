# YCSB · 16 vCPU · 2027-01-01 UTC

Standard_L16aos_v4 and Standard_D32as_v7. Each database loaded and recovered 100 million 10-field records independently for each of three repeats. Each repeat measured C, A, B and D in order at a 100,000 ops/s target and without a rate limit. Each of the 48 windows used 256 workers on client CPUs 0–15, a one-million-operation warmup and a 300-second measurement. [Load receipts](fills.csv) give initial and final record counts. All measured requests succeeded.

An initial Aerospike fill stopped on device overload before any timed window. The raw partition was cleared and the fill restarted with the same settings. All three full repeats are retained here. During the first repeat, four of six devices showed elevated mean read times in B (1.99–2.22 ms unlimited) and early D. In the other two repeats, all six were close to 0.07 ms. The unlimited B rates were 51,431, 448,919 and 448,870 ops/s. See diskstats in disk/rep-1/B-0-measured.before.json and the corresponding after snapshot.

The archive contains the original device symlink. Extract to an isolated directory and treat the archived scripts and device paths as records of this run.

The server and client shared an Azure East US proximity placement group in zone 3. [Network checks](network.json) give minimum, p50, p95, p99 and p99.9 round-trip times in µs, a short GET trial and bidirectional iperf3 rates in Gbit/s.

[Individual windows](windows.csv) and [arithmetic means](means.csv) use three measurements per point. Each reported percentile is the mean of the three run percentiles. [Raw archive](formal.tgz) includes acquisition scripts, commands, outputs and verification records. Run `sha256sum -c SHA256SUMS` here to verify the files.
