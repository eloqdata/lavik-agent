# Disk-backed String peers · 16 vCPU · 2027-01-01 UTC

Standard_L16aos_v4 and Standard_D32as_v7. The five databases each used one billion 1 KiB values. Four connection counts × two operations × five databases × three 60-second runs gave 120 windows. [Fill receipts](fills.csv) include three consecutive RSS samples. Lavik’s one-billion-key comparison is collected in the separate SPDK run on the same pair.

An interrupted PikiwiDB fill during host maintenance was discarded. Measurements used a fresh fill. Kvrocks passed its final data check and reclamation snapshot, then exceeded the 300-second shutdown timeout. The progress log includes this failure. All 24 Kvrocks windows were complete before shutdown, and the process exited before the next suite.

The server and client shared an Azure East US proximity placement group in zone 3. [Network checks](network.json) give minimum, p50, p95, p99 and p99.9 round-trip times in µs, a short GET trial and bidirectional iperf3 rates in Gbit/s.

[Individual windows](windows.csv) and [arithmetic means](means.csv) use three measurements per point. Each reported percentile is the mean of the three run percentiles. [Raw archive](formal.tgz) includes acquisition scripts, commands, outputs and verification records. Run `sha256sum -c SHA256SUMS` here to verify the files.
