# Lavik v0.9.0 String measurements · 16 vCPU · Standard_L16aos_v5

Standard_D32as_v7 client. Four connection counts × GET and overwrite SET × five datasets × three 60-second runs gave 120 windows. The 10M-key sweeps used a ten-second GET warmup. The one-billion-key Lavik run began after load and validation. Each value was 1 KiB. The 1B sweep used distinct client seeds.

[Fill receipts](fills.csv) give three consecutive process RSS samples one second apart. Lavik reserved an additional 8 GiB of explicit huge pages. The OS exposed one local 11.52 TB NVMe namespace. The archive includes preflight fio measurements in driveprobe and one-second INFO samples for Lavik. [Per-window samples](pressure.csv) give the count of snapshots with active defrag and observed maxima. The age of an outstanding write does not measure completed I/O latency.

The server and client shared an Azure East US proximity placement group in zone 3. [Network checks](network.json) give minimum, p50, p95, p99 and p99.9 round-trip times in µs, a short GET trial and bidirectional iperf3 rates in Gbit/s.

[Individual windows](windows.csv) and [arithmetic means](means.csv) use three measurements per point. Each reported percentile is the mean of the three run percentiles. [Raw archive](formal.tgz) includes acquisition scripts, commands, outputs and verification records. Run `sha256sum -c SHA256SUMS` here to verify the files.
