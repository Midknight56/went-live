"""Free memory in GB on Windows, Linux and macOS, for the browser tests' floor. An unknown system counts as enough."""
import ctypes
import re
import subprocess
import sys


class _Memory(ctypes.Structure):
    _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                ("free", ctypes.c_ulonglong), ("total_page", ctypes.c_ulonglong), ("free_page", ctypes.c_ulonglong),
                ("total_virtual", ctypes.c_ulonglong), ("free_virtual", ctypes.c_ulonglong), ("extended", ctypes.c_ulonglong)]


def from_meminfo(text: str) -> float:
    return int(re.search(r"MemAvailable:\s+(\d+) kB", text).group(1)) / 1024 ** 2


def from_vm_stat(text: str) -> float:
    size = int(re.search(r"page size of (\d+) bytes", text).group(1))
    pages = sum(int(re.search(rf"Pages {name}:\s+(\d+)\.", text).group(1)) for name in ("free", "inactive"))
    return pages * size / 1024 ** 3


def free_memory_gb(platform: str | None = None) -> float:
    platform = platform or sys.platform
    if platform == "win32":
        info = _Memory()
        info.length = ctypes.sizeof(_Memory)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(info))
        return info.free / 1024 ** 3
    if platform.startswith("linux"):
        with open("/proc/meminfo", encoding="utf-8") as fh:
            return from_meminfo(fh.read())
    if platform == "darwin":
        return from_vm_stat(subprocess.run(["vm_stat"], capture_output=True, text=True, check=True).stdout)
    return float("inf")
