"""The browser tests check free memory on Windows, Linux and macOS."""
from tests import memory


def test_linux_reads_available_memory_from_proc_meminfo():
    text = "MemTotal:       16384000 kB\nMemFree:          500000 kB\nMemAvailable:    8388608 kB\nBuffers: 10 kB\n"
    assert memory.from_meminfo(text) == 8.0


def test_macos_reads_free_and_inactive_pages_from_vm_stat():
    text = ("Mach Virtual Memory Statistics: (page size of 16384 bytes)\nPages free:                               65536.\n"
            "Pages active:                            100000.\nPages inactive:                           65536.\n")
    assert memory.from_vm_stat(text) == 2.0      # (65536 + 65536) pages of 16384 bytes


def test_an_unknown_system_counts_as_enough_memory_and_says_so():
    assert memory.free_memory_gb(platform="plan9") == float("inf")
