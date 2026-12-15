"""Run one command and record its time, memory, disk growth and network sockets (Windows only).

    python measure.py <label> [--env NAME=VALUE ...] -- command args

Writes work/spike_hyperframes/results/<label>.json, <label>.log and <label>.netlog.
"""

import ctypes
import json
import os
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path

import scene

RESULTS = scene.TRIAL / "results"
WATCHED_FOLDERS = ("tmp", "renders", "cache", "project")
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
SNAPSHOT_PROCESSES = 0x00000002


class ProcessEntry(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * 260),
    ]


class MemoryCounters(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
        (name, ctypes.c_size_t)
        for name in (
            "PeakWorkingSetSize",
            "WorkingSetSize",
            "QuotaPeakPagedPoolUsage",
            "QuotaPagedPoolUsage",
            "QuotaPeakNonPagedPoolUsage",
            "QuotaNonPagedPoolUsage",
            "PagefileUsage",
            "PeakPagefileUsage",
            "PrivateUsage",
        )
    ]


kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)
kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
kernel32.OpenProcess.restype = wintypes.HANDLE
for function in (kernel32.Process32FirstW, kernel32.Process32NextW):
    function.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessEntry)]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.c_void_p] * 4
psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]


def processes() -> dict[int, tuple[int, str]]:
    snapshot = kernel32.CreateToolhelp32Snapshot(SNAPSHOT_PROCESSES, 0)
    entry = ProcessEntry(dwSize=ctypes.sizeof(ProcessEntry))
    found = {}
    more = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
    while more:
        found[entry.th32ProcessID] = (entry.th32ParentProcessID, entry.szExeFile)
        more = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
    kernel32.CloseHandle(snapshot)
    return found


def memory(process_id: int) -> tuple[int, int]:
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, process_id)
    if not handle:
        return (0, 0)
    counters = MemoryCounters(cb=ctypes.sizeof(MemoryCounters))
    succeeded = psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb)
    kernel32.CloseHandle(handle)
    return (counters.WorkingSetSize, counters.PrivateUsage) if succeeded else (0, 0)


def created_at(process_id: int) -> int:
    """Creation time in Windows file-time units, or 0 when the process cannot be opened."""
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, process_id)
    if not handle:
        return 0
    times = [wintypes.FILETIME() for _ in range(4)]
    succeeded = kernel32.GetProcessTimes(handle, *(ctypes.byref(item) for item in times))
    kernel32.CloseHandle(handle)
    return (times[0].dwHighDateTime << 32) + times[0].dwLowDateTime if succeeded else 0


def folder_bytes(folder: Path) -> int:
    total = 0
    pending = [folder]
    while pending:
        try:
            with os.scandir(pending.pop()) as entries:
                for entry in entries:
                    if entry.is_dir(follow_symlinks=False):
                        pending.append(Path(entry.path))
                    else:
                        # DirEntry.stat is stale on Windows for a file that is still being written.
                        total += os.stat(entry.path).st_size
        except OSError:
            continue
    return total


class Sampler:
    def __init__(self, root_id: int) -> None:
        self.tree = {root_id: "root"}
        self.root_created = created_at(root_id)
        self.stop = threading.Event()
        self.peak_working_set = 0
        self.peak_private = 0
        self.peak_processes = 0
        self.sockets: set[tuple[str, str, str, str, str]] = set()
        self.start_bytes = self.watched_bytes()
        self.peak_growth = 0

    def watched_bytes(self) -> int:
        return sum(folder_bytes(scene.TRIAL / name) for name in WATCHED_FOLDERS)

    def sample_memory(self) -> None:
        running = processes()
        grew = True
        while grew:
            grew = False
            for process_id, (parent_id, name) in running.items():
                # Windows reuses process IDs, so an old process can name a new one as its parent.
                if (
                    parent_id in self.tree
                    and process_id not in self.tree
                    and created_at(process_id) >= self.root_created
                ):
                    self.tree[process_id] = name
                    grew = True
        alive = [process_id for process_id in self.tree if process_id in running]
        usage = [memory(process_id) for process_id in alive]
        self.peak_working_set = max(self.peak_working_set, sum(item[0] for item in usage))
        self.peak_private = max(self.peak_private, sum(item[1] for item in usage))
        self.peak_processes = max(self.peak_processes, len(alive))

    def memory_loop(self) -> None:
        while not self.stop.wait(0.2):
            self.sample_memory()

    def socket_loop(self) -> None:
        while not self.stop.wait(0.1):
            listing = subprocess.run(["netstat", "-ano"], capture_output=True, text=True)
            for line in listing.stdout.splitlines():
                fields = line.split()
                if len(fields) < 4 or fields[0] not in ("TCP", "UDP"):
                    continue
                process_id = int(fields[-1])
                if process_id in self.tree:
                    state = fields[3] if fields[0] == "TCP" else ""
                    name = self.tree[process_id]
                    self.sockets.add((fields[0], fields[1], fields[2], state, name))

    def disk_loop(self) -> None:
        while not self.stop.wait(0.5):
            self.peak_growth = max(self.peak_growth, self.watched_bytes() - self.start_bytes)


def is_local(address: str) -> bool:
    host = address.rsplit(":", 1)[0]
    return host.startswith(("127.", "[::1]")) or host in ("0.0.0.0", "[::]", "*")


def main() -> None:
    arguments = sys.argv[1:]
    divider = arguments.index("--")
    label, options, command = arguments[0], arguments[1:divider], arguments[divider + 1 :]
    RESULTS.mkdir(parents=True, exist_ok=True)
    netlog = RESULTS / f"{label}.netlog"
    netlog.unlink(missing_ok=True)
    environment = dict(os.environ)
    environment["HF_NETLOG"] = str(netlog)
    preload = (Path(__file__).parent / "netlog.cjs").as_posix()
    environment["NODE_OPTIONS"] = f'--require "{preload}"'
    for assignment in options[1::2]:
        name, value = assignment.split("=", 1)
        environment[name] = value

    log_path = RESULTS / f"{label}.log"
    with log_path.open("wb") as log:
        started = time.perf_counter()
        process = subprocess.Popen(command, env=environment, stdout=log, stderr=subprocess.STDOUT)
        sampler = Sampler(process.pid)
        sampler.tree[process.pid] = Path(command[0]).name
        loops = (sampler.memory_loop, sampler.socket_loop, sampler.disk_loop)
        threads = [threading.Thread(target=loop) for loop in loops]
        for thread in threads:
            thread.start()
        exit_code = process.wait()
        seconds = time.perf_counter() - started
        sampler.stop.set()
        for thread in threads:
            thread.join()

    outside = sorted(
        socket for socket in sampler.sockets if not is_local(socket[2]) and socket[3] != "LISTENING"
    )
    listening = sorted(
        {(socket[0], socket[1], socket[4]) for socket in sampler.sockets if socket[3] != "TIME_WAIT"
         and (socket[3] == "LISTENING" or socket[0] == "UDP")}
    )  # fmt: skip
    node_events = []
    if netlog.exists():
        node_events = [json.loads(line) for line in netlog.read_text("utf-8").splitlines()]
    result = {
        "label": label,
        "exit_code": exit_code,
        "seconds": round(seconds, 2),
        "peak_working_set_mb": round(sampler.peak_working_set / 1e6),
        "peak_private_mb": round(sampler.peak_private / 1e6),
        "peak_processes": sampler.peak_processes,
        "peak_disk_growth_mb": round(sampler.peak_growth / 1e6),
        "sockets_seen": len(sampler.sockets),
        "non_loopback_sockets": outside,
        "listening_or_udp": listening,
        "node_hosts": sorted(
            {f"{event['kind']} {event['host']}" for event in node_events if "host" in event}
        ),
        "node_processes": sum(1 for event in node_events if event["kind"] == "process"),
        "node_udp_sends": sum(1 for event in node_events if event["kind"] == "udp-send"),
    }
    (RESULTS / f"{label}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
