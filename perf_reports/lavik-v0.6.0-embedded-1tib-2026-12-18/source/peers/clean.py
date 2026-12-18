import os,sys
from pathlib import Path
for f in Path(sys.argv[1]).rglob('*'):
 if f.is_file():
  with f.open('rb') as fd:
   os.posix_fadvise(fd.fileno(),0,0,os.POSIX_FADV_DONTNEED)
