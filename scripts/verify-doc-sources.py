"""Fetch only for CI and release reviews. Ordinary site builds stay offline."""
import hashlib
import json
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path


def prepare(version):
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("Expected a release version")
    docs = Path("content/docs") / version
    commit = json.loads((docs / "release.json").read_bytes())["commit"]
    manifest = (Path("evidence/docs") / version / "source-inventory.json").read_bytes()
    inventory = json.loads(manifest)
    if not re.fullmatch("[0-9a-f]{40}", commit) or inventory["commit"] != commit:
        raise ValueError("Unexpected upstream commit")
    expected = {r["path"]: r["sha256"] for r in inventory["sources"]}
    if len(expected) != len(inventory["sources"]) or "src/redis/command_table.cpp" not in expected:
        raise ValueError("Incomplete or duplicate source inventory")

    # Never unpack upstream paths or follow links. The cache is keyed by
    # checked content so a changed file cannot masquerade as an older input.
    cache = Path(".cache/doc-sources") / hashlib.sha256(manifest).hexdigest()
    cache.mkdir(parents=True, exist_ok=True)
    missing = set()
    for name, digest in expected.items():
        if not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError(f"Invalid checksum for {name}")
        file = cache / digest
        if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest() != digest:
            missing.add(name)
    if missing:
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            archive = Path(tmp) / "source.tar.gz"
            subprocess.run(["curl", "-fsSL", "--retry", "3", "--max-time", "90",
                            f"https://codeload.github.com/eloqdata/lavik/tar.gz/{commit}",
                            "-o", archive], check=True)
            with tarfile.open(archive) as tar:
                for name in sorted(missing):
                    item = tar.getmember(f"lavik-{commit}/{name}")
                    if not item.isfile():
                        raise ValueError(f"Invalid source type for {name}")
                    data = tar.extractfile(item).read()
                    digest = expected[name]
                    if hashlib.sha256(data).hexdigest() != digest:
                        raise ValueError(f"Source checksum mismatch for {name}")
                    target = Path(tmp) / digest
                    target.write_bytes(data)
                    target.replace(cache / digest)
    table = (cache / expected["src/redis/command_table.cpp"]).read_text()
    names = sorted(n.upper() for n in re.findall(r'\{"([^"]+)", CommandKind::', table))
    catalog = json.loads((docs / "catalog.json").read_bytes())
    if not names or names != sorted(c["name"] for c in catalog["commands"]):
        raise ValueError("Command catalog differs from upstream registration")
    print(f"Verified {len(expected)} upstream files and {len(names)} command names at {commit}")


if __name__ == "__main__":
    prepare(sys.argv[1])
