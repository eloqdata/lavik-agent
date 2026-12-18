from pathlib import Path
import shutil,os
src=Path('/mnt/bench/rocks')
dst=Path('/mnt/bench/alt/rocks')
assert (src/'CURRENT').is_file() and not dst.exists()
def duplicate(src,dst):
 if str(src).endswith('.sst'):
  os.link(src,dst)
 else:
  shutil.copy2(src,dst)
shutil.copytree(src,dst,copy_function=duplicate)
assert (src/'CURRENT').stat().st_ino!=(dst/'CURRENT').stat().st_ino
assert len(list(src.glob('*.sst')))==len(list(dst.glob('*.sst')))>0
