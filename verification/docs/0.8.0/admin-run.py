"""Check the loopback UI without retaining the generated access token."""
import json
import os
import signal
import subprocess
import time
import urllib.request

node = subprocess.check_output(["runtime/bin/node", "--version"], text=True).strip()
subprocess.run(["./lavik-admin", "--help"], check=True, stdout=subprocess.DEVNULL)
with subprocess.Popen(["bash", "/verify/admin-start.sh"], env={**os.environ, "HOME": "/tmp"},
                      start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as admin:
    try:
        for _ in range(100):
            assert admin.poll() is None, "Admin exited during startup"
            try:
                with urllib.request.urlopen("http://127.0.0.1:4173/", timeout=2) as page:
                    assert page.status == 200 and b"Lavik" in page.read()
                    print(json.dumps(dict(status="passed", node=node, http=page.status)))
                    break
            except OSError:
                time.sleep(.1)
        else:
            raise RuntimeError("Admin did not serve the UI")
    finally:
        if admin.poll() is None:
            os.killpg(admin.pid, signal.SIGTERM)
