"""
Same job, three interfaces: browse a repository's commit history with
git log (CLI), tig (TUI) and gitk (GUI), all shipped with Git for Windows.

Measures, on Windows only (uses the Win32 API through ctypes, no packages):
  1. git log --oneline: wall time and peak working set (median of 5 runs).
  2. tig and gitk: memory of the whole process tree (launcher, app and any
     git children) a fixed number of seconds after launch, median of 3 runs.
     The console host process that draws tig's window is reported on its own
     line, not added to tig, and the CLI run has no window at all, so both
     text tools are first measured without their terminal.
  3. How many bytes colour escape codes add to the same git log output.

Usage (from inside any git repository):
    python cli-tui-gui-measure.py [seconds_to_wait]   # default 6

The script opens a tig console window and a gitk window several times and
closes them itself. Do not type into them while it runs.
"""
import ctypes
import ctypes.wintypes as wt
import shutil
import statistics
import subprocess
import sys
import time

WAIT = float(sys.argv[1]) if len(sys.argv) > 1 else 6.0
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
PROCESS_TERMINATE = 0x0001
TH32CS_SNAPPROCESS = 0x00000002


class PMC(ctypes.Structure):  # PROCESS_MEMORY_COUNTERS_EX
    _fields_ = [("cb", wt.DWORD), ("PageFaultCount", wt.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
                ("PrivateUsage", ctypes.c_size_t)]


class PE32(ctypes.Structure):  # PROCESSENTRY32W
    _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                ("th32DefaultHeapID", ctypes.c_void_p), ("th32ModuleID", wt.DWORD),
                ("cntThreads", wt.DWORD), ("th32ParentProcessID", wt.DWORD),
                ("pcPriClassBase", ctypes.c_long), ("dwFlags", wt.DWORD),
                ("szExeFile", ctypes.c_wchar * 260)]


k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
k32.OpenProcess.restype = wt.HANDLE


def mem_of_handle(h):
    pmc = PMC()
    pmc.cb = ctypes.sizeof(PMC)
    if not psapi.GetProcessMemoryInfo(wt.HANDLE(h), ctypes.byref(pmc), pmc.cb):
        return None
    return pmc


def process_table():
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    entry = PE32()
    entry.dwSize = ctypes.sizeof(PE32)
    table = []
    ok = k32.Process32FirstW(wt.HANDLE(snap), ctypes.byref(entry))
    while ok:
        table.append((entry.th32ProcessID, entry.th32ParentProcessID, entry.szExeFile))
        ok = k32.Process32NextW(wt.HANDLE(snap), ctypes.byref(entry))
    k32.CloseHandle(wt.HANDLE(snap))
    return table


def tree(root_pid):
    table = process_table()
    found, frontier = [], [root_pid]
    while frontier:
        pid = frontier.pop()
        for p, parent, name in table:
            if p == pid and (p, name) not in found:
                found.append((p, name))
            if parent == pid and p != pid:
                frontier.append(p)
    return found


# Names of terminal hosts. They belong to the window, not the app, so they are
# left out for every interface alike.
TERMINAL_HOSTS = {"conhost.exe", "openconsole.exe", "windowsterminal.exe"}


def tree_memory(root_pid):
    """Working set and private bytes of the app's processes, plus the working
    set of any terminal host in the tree, reported separately."""
    total_ws = total_private = host_ws = 0
    names = []
    for pid, name in tree(root_pid):
        h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
        if not h:
            continue
        pmc = mem_of_handle(h)
        k32.CloseHandle(wt.HANDLE(h))
        if not pmc:
            continue
        if name.lower() in TERMINAL_HOSTS:
            host_ws += pmc.WorkingSetSize
            names.append(f"[{name} {pmc.WorkingSetSize / 2**20:.1f}]")
            continue
        total_ws += pmc.WorkingSetSize
        total_private += pmc.PrivateUsage
        names.append(f"{name} {pmc.WorkingSetSize / 2**20:.1f}")
    return total_ws, total_private, host_ws, names


def kill_tree(root_pid):
    for pid, _ in reversed(tree(root_pid)):
        h = k32.OpenProcess(PROCESS_TERMINATE, False, pid)
        if h:
            k32.TerminateProcess(wt.HANDLE(h), 1)
            k32.CloseHandle(wt.HANDLE(h))


MB = 2**20


def measure_cli(runs=5):
    git = shutil.which("git") or "git"
    times, peaks = [], []
    for _ in range(runs):
        t0 = time.perf_counter()
        p = subprocess.Popen([git, "--no-pager", "log", "--oneline"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        p.wait()
        times.append(time.perf_counter() - t0)
        pmc = mem_of_handle(int(getattr(p, "_handle")))  # handle stays valid after exit
        peaks.append(pmc.PeakWorkingSetSize if pmc else 0)
    return statistics.median(times), statistics.median(peaks)


def measure_long_running(cmd, runs=3, new_console=False):
    results = []
    for _ in range(runs):
        flags = subprocess.CREATE_NEW_CONSOLE if new_console else 0
        p = subprocess.Popen(cmd, creationflags=flags)
        time.sleep(WAIT)
        ws, private, host, names = tree_memory(p.pid)
        kill_tree(p.pid)
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        time.sleep(1)
        results.append((ws, private, host, names))
    results.sort(key=lambda r: r[0])
    return results[len(results) // 2]


def main():
    git = shutil.which("git") or "git"
    commits = subprocess.run([git, "rev-list", "--count", "HEAD"],
                             capture_output=True, text=True).stdout.strip()
    version = subprocess.run([git, "--version"], capture_output=True, text=True).stdout.strip()
    print(f"{version}, repository with {commits} commits, wait {WAIT:.0f} s for TUI/GUI")
    print()

    t, peak = measure_cli()
    print(f"CLI  git log --oneline   median wall {t * 1000:.0f} ms, "
          f"peak working set {peak / MB:.1f} MiB (5 runs, process exits when done)")

    tig = shutil.which("tig") or "tig"
    ws, private, host, names = measure_long_running([tig], new_console=True)
    print(f"TUI  tig                 working set {ws / MB:.1f} MiB, private {private / MB:.1f} MiB "
          f"after {WAIT:.0f} s (median of 3); its console host adds {host / MB:.1f} MiB")
    print(f"     processes: {', '.join(names)}")

    # On Git for Windows, gitk on PATH is a launcher .exe that starts wish.exe
    # with the real gitk Tcl script, so launch it as is and measure the tree.
    gitk = shutil.which("gitk") or "gitk"
    ws, private, _, names = measure_long_running([gitk])
    print(f"GUI  gitk                working set {ws / MB:.1f} MiB, private {private / MB:.1f} MiB "
          f"after {WAIT:.0f} s (median of 3)")
    print(f"     processes: {', '.join(names)}")
    print()

    plain = subprocess.run([git, "log", "--oneline", "--decorate", "--color=never"],
                           capture_output=True).stdout
    colour = subprocess.run([git, "log", "--oneline", "--decorate", "--color=always"],
                            capture_output=True).stdout
    print(f"git log --oneline --decorate: {len(plain):,} bytes plain, {len(colour):,} bytes "
          f"with --color=always (+{(len(colour) / len(plain) - 1) * 100:.1f}%), "
          f"{colour.count(bytes([27])):,} ESC characters")


if __name__ == "__main__":
    main()
