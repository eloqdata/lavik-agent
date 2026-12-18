"""Cross-check the published windows, summary and resource samples against the run logs."""
import csv
import hashlib
import math
import re
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def rows(path, prefixes=None):
    with (ROOT / path).open(encoding="utf-8") as f:
        lines = (line for line in f if prefixes is None or line.startswith(prefixes))
        return list(csv.DictReader(lines))


def check(actual, expected, where):
    if not math.isclose(float(actual), float(expected), rel_tol=1e-8, abs_tol=1e-6):
        raise ValueError(f"{where}: reported {actual}, calculated {expected}")


def locate(stage, engine):
    if engine in ("lavik", "lavik_sync"):
        if stage == "write":
            tag = "finalasyncpure" if engine == "lavik" else "finalsyncpure"
            return "raw/write/lav", tag, "tib"
        if engine == "lavik":
            return "raw", stage + "opt", "tib"
        return "raw/sync", stage + "scale", "tib"
    if stage != "write":
        return "raw/peers", stage + engine, "tib"
    if engine in ("direct", "rocks"):
        return "raw/write/tuned", stage + engine, "tw"
    return "raw/write/peers", stage + engine, "ow"


def main():
    manifest = ROOT / "SHA256SUMS"
    if manifest.exists():
        for line in manifest.read_text().splitlines():
            digest, name = line.split("  ", 1)
            if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
                raise ValueError(f"SHA-256 mismatch in {name}")
    summary = rows("summary.csv")
    windows = rows("windows.csv")
    memory = rows("memory-samples.csv")
    audits = {x["engine"]: x for x in rows("write-checks.csv")}
    configs = set()
    for result in summary:
        stage, engine = result["stage"], result["engine"]
        configs.add((stage, engine))
        folder, tag, prefix = locate(stage, engine)
        raw = rows(f"{folder}/{tag}.csv", ("engine,", "wait,", "sync,") if engine.startswith("lavik") else ("engine,", engine + ","))
        ws = [w for w in windows if (w["stage"], w["engine"]) == (stage, engine)]
        if len(ws) != 4 or len(raw) != 4:
            raise ValueError(f"{tag}: expected four windows")
        for i, (r, w) in enumerate(zip(raw, ws)):
            if int(w["rep"]) != i or int(r["rep"]) != i:
                raise ValueError(f"{tag}: window ordering")
            fields = {
                "ops": r["ops"], "seconds": r["seconds"], "threads": r["threads"],
                "depth": r.get("depth", 1), "ops_s": int(r["ops"]) / float(r["seconds"]),
                "cpu": r.get("cpu_cores", r.get("cpu")),
                "get_ops": r.get("get_ops", r["ops"]), "update_ops": r.get("set_ops", 0),
            }
            for k in ("get", "update"):
                fields[k + "_s"] = int(fields[k + "_ops"]) / float(r["seconds"])
            if stage != "write":
                fields["read_p99_us"] = r.get("read_p99_us", r.get("p99_us"))
            if stage != "read":
                fields["write_p99_us"] = r["write_p99_us"]
            check(r["ops_s"], fields["ops_s"], tag)
            check(r["ops"], int(fields["get_ops"]) + int(fields["update_ops"]), tag)
            for k, expected in fields.items():
                check(w[k], expected, f"{tag}/{i}/{k}")
        for k in ("threads", "depth", "ops_s", "get_s", "update_s", "read_p99_us",
                  "write_p99_us", "cpu", "worker_cpu", "request_cpu"):
            if result[k]:
                source = raw if k in ("worker_cpu", "request_cpu") else ws
                check(result[k], statistics.median(float(w[k]) for w in source[1:]), f"{tag}/{k}")
        measured = ws[1:]
        ops = sum(int(w["ops"]) for w in measured)
        cpu_seconds = sum(float(w["cpu"]) * float(w["seconds"]) for w in measured)
        check(result["ops_per_cpu_second"], ops / cpu_seconds, f"{tag}/ops_per_cpu_second")
        check(result["cpu_seconds_per_million_ops"], cpu_seconds * 1e6 / ops,
              f"{tag}/cpu_seconds_per_million_ops")
        ms = [m for m in memory if m["unit"] == prefix + tag + ".service"]
        check(result["memory_sample_count"], len(ms), tag)
        peak = max(int(m["mem_peak"]) + (int(m["huge_mib"]) << 20) for m in ms)
        check(result["peak_memory_gib"], peak / 2**30, tag)
        if stage == "write":
            name = "check" + (tag if engine.startswith("lavik") else engine)
            log = (ROOT / folder / (name + ".log")).read_text()
            count = re.search(r"^exact_updates=(\d+)$", log, re.MULTILINE)
            if not count:
                raise ValueError(f"{name}: no audit count")
            check(audits[engine]["exact_updates"], count[1], name)
    if len(configs) != 21 or len(summary) != 21 or len(windows) != 84:
        raise ValueError("incomplete benchmark matrix")
    print("OK: 21 configurations, 84 windows, 7 overwrite audits")


if __name__ == "__main__":
    main()
