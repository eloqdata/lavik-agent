# Lavik v0.9.0 PIN · 2 vCPU · 2027-01-01 UTC

This additional experiment uses a new Standard_L2aos_v5 and Standard_D16as_v7 pair for all five configurations. It is separate from the main String benchmark. Each run used 1 million 1 KiB values. Seven connection counts × two operations × five configurations × three 60-second runs gave 210 windows. The initial network trial had a long outlier. The repeated trial in network.json passed before measurement.

The PIN pass changed all 1,000,000 keys in 71.48 seconds after the fill. Its duration is excluded from fill throughput. All 84 snapshots at the start and end of the PIN windows show 1,000,000 pinned keys and 1,280,000,000 pinned bytes, including after overwrite SET. See `refresh/results/small/memory/pinned-v0.9.0-1000000/` for the three pre-PIN RSS samples, PIN output, post-PIN samples and INFO snapshots.

[Fill receipts](fills.csv) give three consecutive process RSS samples one second apart after fill or after PIN. The two Lavik configurations each used another 2 GiB of explicit SPDK huge pages outside VmRSS. [PIN differences](pin-deltas.csv) give PIN minus reference in MiB and 100 × (PIN / reference − 1) for each percentage. Negative latency differences mean lower latency with PIN.

The server and client shared an Azure East US proximity placement group in zone 3. [Network checks](network.json) give minimum, p50, p95, p99 and p99.9 round-trip times in µs, a short GET trial and bidirectional iperf3 rates in Gbit/s.

[Individual windows](windows.csv) and [arithmetic means](means.csv) use three measurements per point. Each reported percentile is the mean of the three run percentiles. [Raw archive](formal.tgz) includes acquisition scripts, commands, outputs and verification records. Run `sha256sum -c SHA256SUMS` here to verify the files.
