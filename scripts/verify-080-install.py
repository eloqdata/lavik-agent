"""Run one native architecture per runner. Merge only matching, complete inputs."""
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import tarfile
import uuid

root = Path(__file__).resolve().parent.parent
lock = json.loads((root / "content/docs/0.8.0/release.json").read_text())
metadata = json.loads((root / "content/docs/0.8.0/downloads.json").read_text())
output = root / ".cache/release-0.8.0/receipts"
source = Path("verification/docs/0.8.0")
scripts = {"install-run.py": "run.py", "binary-start.sh": "start.sh", "binary-client.sh": "client.sh",
           "admin-start.sh": "admin-start.sh", "admin-run.py": "admin-run.py"}
mounts = {source / src: dst for src, dst in scripts.items()}
mounts[Path("verification/recipes.json")] = "recipes.json"
inputs = [*mounts, Path(__file__).relative_to(root), Path("content/docs/0.8.0/downloads.json")]
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def hashes():
    return {str(p): digest(root / p) for p in inputs}

receipt = dict(sourceCommit=lock["commit"], release=lock["release"], fileHashes=hashes(),
               scope="Native Linux x86_64 and aarch64. Server kernel TCP and io_uring, Admin loopback UI. No SPDK, DPDK or remote provisioning.")
assets = {a["name"]: a["digest"][7:] for a in metadata["assets"] if a["name"].endswith(".tar.gz")}
if sys.argv[1:] == ["merge"]:
    packages = []
    for arch in ("x86_64", "aarch64"):
        data = json.loads((output / f"install-{arch}.json").read_text())
        assert data == dict(receipt, packages=data["packages"], status="passed")
        assert len(data["packages"]) == 3
        assert all(p["architecture"] == arch and p["runtime"]["status"] == "passed" for p in data["packages"])
        packages.extend(data["packages"])
    assert len(assets) == 6 and {p["filename"]: p["sha256"] for p in packages} == assets
    (output / "install.json").write_text(json.dumps(dict(receipt, packages=packages, status="passed"), indent=2) + "\n")
    sys.exit()

arch = platform.machine()
image = json.loads(subprocess.check_output(["docker", "image", "inspect", "lavik-operations:minimal"]))[0]
assert image["Architecture"] == {"aarch64": "arm64", "x86_64": "amd64"}[arch]
packages = []
for name, sha in assets.items():
    if f"-linux-{arch}" not in name:
        continue
    archive = root / ".cache/release-0.8.0/downloads" / name
    assert digest(archive) == sha
    subprocess.run(["sha256sum", "-c", name + ".sha256"], cwd=archive.parent, check=True)
    admin = name.startswith("lavik-admin-")
    with tarfile.open(archive) as tar:
        files = sorted(str(Path(m.name).relative_to(name[:-7])) for m in tar if m.isfile())
    required = {"lavik-admin", "runtime/bin/node", "admin/server.mjs"} if admin else {"lavik", "lavik-meta"}
    assert required.union({"lavik-ctl", "VERSION", "REVISION"}) <= set(files)
    assert not ({"lavik", "lavik-meta"} if admin else {"lavik-admin", "runtime/bin/node"}).intersection(files)
    script = f"""set -euo pipefail
mkdir /tmp/package
tar -xzf /archive.tar.gz --strip-components=1 -C /tmp/package
cd /tmp/package
test "$(cat REVISION)" = '{lock["commit"]}'
test "$(cat VERSION)" = '{lock["tag"]}'
test "$(./lavik-ctl --version)" = 'lavik-ctl {lock["release"]}'
"""
    script += "python3 /verify/admin-run.py" if admin else """
./lavik-meta --version | grep -q "^lavik-meta 0[.]8[.]0"
python3 /verify/run.py basic-commands
"""
    container = "lavik-install-" + uuid.uuid4().hex[:10]
    args = ["docker","run","--rm","-i","--name",container,"--cpus=2","--network=none","--read-only","--cap-drop=ALL",
            "--security-opt=no-new-privileges","--security-opt=seccomp=unconfined","--memory=2g",
            "--pids-limit=128","--ulimit","memlock=268435456:268435456",
            "--tmpfs","/tmp:rw,exec,nosuid,nodev,size=1536m",
            "-e","EXPECTED_COMMIT="+lock["commit"],"-e","EXPECTED_RELEASE="+lock["release"],
            "-v",f"{archive}:/archive.tar.gz:ro"]
    for src,dst in mounts.items():
        args += ["-v",f"{root / src}:/verify/{dst}:ro"]
    args += ["--entrypoint","bash",image["Id"]]
    try:
        result = subprocess.run(args, input=script, text=True, stdout=subprocess.PIPE, timeout=240)
    finally:
        subprocess.run(["docker", "rm", "-f", container], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(result.stdout)
    result.check_returncode()
    runtime = json.loads(result.stdout.strip().splitlines()[-1])
    assert runtime["status"] == "passed" and receipt["fileHashes"] == hashes()
    packages.append(dict(filename=name, sha256=sha, files=files, role="admin" if admin else "server",
                         imageId=image["Id"], architecture=arch, native=True, status="passed", runtime=runtime))
assert len(packages) == 3
(output / f"install-{arch}.json").write_text(json.dumps(dict(receipt, packages=packages, status="passed"), indent=2) + "\n")
