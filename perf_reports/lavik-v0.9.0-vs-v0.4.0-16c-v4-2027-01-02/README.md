# Matched 10M-key SPDK comparison · Standard_L16aos_v4 · 2027-01-01 to 2027-01-02 UTC

This diagnostic repeats the 10M-key String sweep for Lavik v0.4.0 and v0.9.0 in that order on the same Standard_L16aos_v4 and Standard_D32as_v7. Each release used its verified binary, the same six data devices, a fresh fill, ten seconds of GET warmup and four connection counts for GET and overwrite SET. Each point used three 60-second measurements.

The server sampled INFO once per second during these additional runs. [Pressure samples](pressure.csv) count snapshots including the small amount of client startup and teardown time. Empty fields indicate metrics unavailable in that version. The oldest pending write age is a snapshot of an outstanding request, not a completed I/O latency. Neither run records individual NVMe latency through Linux diskstats because of SPDK. Both versions show a tail spike in the first 1,280-connection SET measurement. These measurements are for diagnosis only and remain separate from the primary v0.9.0 results.

The server and client shared an Azure East US proximity placement group in zone 3. [Network checks](network.json) give minimum, p50, p95, p99 and p99.9 round-trip times in µs, a short GET trial and bidirectional iperf3 rates in Gbit/s.

[Individual windows](windows.csv) and [arithmetic means](means.csv) use three measurements per point. Each reported percentile is the mean of the three run percentiles. [Raw archive](formal.tgz) includes acquisition scripts, commands, outputs and verification records. Run `sha256sum -c SHA256SUMS` here to verify the files.
