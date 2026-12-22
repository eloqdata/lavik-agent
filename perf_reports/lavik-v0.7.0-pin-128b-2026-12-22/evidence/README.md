# Lavik Pin v0.7.0 benchmark evidence

[English report](../README.md) · [中文报告](../README.zh-CN.md) · [Offline reader](../lavik-0.7.0.html)

Download the HTML file and open it locally to switch operations, connection counts and languages. Latencies are in milliseconds.

The public archives use example addresses in 192.0.2.0/24 and substitute NIC MAC addresses and related VMBus instance IDs. The host scripts document the original deployment and include the broader test plan. Published measurements cover only 128 B values.

* `raw.tgz` contains the 432 measured 128 B windows, preloads, warm-ups, client output, server counters, progress records, host details and the automation used on this specific private test deployment. `pilot.tgz` holds the separate 18-window DPDK pilot. Only 128 B measurements are included. The embedded host scripts are provenance records specific to the test hardware. Use the commands in the report for a new test.
* `../results.csv` has the three-run medians and observed QPS and P99.9 ranges. `../windows.csv` retains the 432 unaggregated windows. Blank command counts indicate missing server statistics. `client_tcp_retrans` is a host-wide counter delta.
* `disk.csv` estimates guest block-device traffic around each Lavik SET run from Linux diskstats. It counts 512-byte sectors for nvme0n3 (LUN 0) and nvme0n1 (LUN 1). Snapshot intervals include setup and teardown and are approximated by the change in CPU ticks over 16 cores. Bytes per SET include background writes. Guest counters do not measure SSD internal NAND writes.
* `release.json`, `pmd.txt`, `raw/out/release` and `raw/out/versions` record binary provenance. The DPDK build extended the driver list at the same source revision. `diskconfig.tsv` lists name, size in GiB, IOPS, MB/s and SKU.

## Reproduce the tables and figures

Run these commands from the versioned report directory with Python 3.10+ and Bash. The extracted data and rebuilt files stay in a temporary directory.

```bash
set -eu
sha256sum -c SHA256SUMS
report=$PWD
work=$(mktemp -d)
cd "$work"
mkdir raw pilot
tar xzf "$report/evidence/raw.tgz" -C raw
tar xzf "$report/evidence/pilot.tgz" -C pilot
python3 "$report/evidence/audit.py"
python3 "$report/evidence/aggregate.py"
python3 "$report/evidence/disk.py"
python3 "$report/evidence/plot.py" .
cmp disk.csv "$report/evidence/disk.csv"
for file in results.csv windows.csv get-128.svg set-128.svg; do
  cmp "$file" "$report/$file"
done
```
