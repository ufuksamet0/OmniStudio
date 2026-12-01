"""Measured host memory, bounded by the container cgroup limit when present."""
import os
from pathlib import Path

def memory_bytes():
 try:
  memory=os.sysconf('SC_PHYS_PAGES')*os.sysconf('SC_PAGE_SIZE')
 except (ValueError,AttributeError,OSError):
  import ctypes
  class Memory(ctypes.Structure):
   _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(name,ctypes.c_ulonglong) for name in ('total','available','pagefile','available_pagefile','virtual','available_virtual','extended')]
  status=Memory();status.length=ctypes.sizeof(status);ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status));memory=status.total
 for path in ('/sys/fs/cgroup/memory.max','/sys/fs/cgroup/memory/memory.limit_in_bytes'):
  try:
   limit=int(Path(path).read_text().strip())
   if limit>0:memory=min(memory,limit)
  except (OSError,ValueError):pass
 return memory
