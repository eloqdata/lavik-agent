import os,shutil,sys
from pathlib import Path as P
# Tables are immutable. Give each run its own manifest, log, and lock files.
db=sys.argv[1]
assert db in ('rocks','leveldb')
src=P('/mnt/bench/owbase')/db
dst=P(sys.argv[2])/db
assert dst.parent.parent==P('/mnt/bench') and (src/'CURRENT').is_file() and not dst.exists()
def cp(src,dst):
 if str(src).endswith(('.sst','.ldb')): os.link(src,dst)
 else:shutil.copy2(src,dst)
shutil.copytree(src,dst,copy_function=cp)
assert (src/'CURRENT').stat().st_ino!=(dst/'CURRENT').stat().st_ino
assert any(dst.glob('*.sst')) or any(dst.glob('*.ldb'))
