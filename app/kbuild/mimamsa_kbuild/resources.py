"""Shared-host resource budget (B02 spec section 4, SG-6, RC-9).

The build host is shared with Codex's OCR. The spec carries a MEASURED budget; this module
- measures the host (logical CPUs, physical memory, free disk);
- computes the effective budget: the spec's limits, further capped on a shared host at half of what is measured NOW
  (a spec measured on a bigger machine can never take more than half of this one);
- applies it to the build process and every child it starts:
    Windows: a Job Object holding the build process (children inherit membership) with a hard job-wide memory limit,
             a hard CPU-rate cap of max_workers/logical_cpus of the machine and a below-normal priority class for
             every process in the job; the build process's I/O priority is set to LOW or VERY_LOW;
    POSIX:   nice only; the memory hard stop (a cgroup) and I/O priority are recorded as not applied;
- reads every setting back from the OS, so the build record states what was actually applied, not what was asked;
- checks disk: the build tree may not exceed max_disk_bytes and the volume keeps a free-space floor.
Memory and disk limits are hard stops: the build fails rather than starve the co-tenant. These are development
defaults and configurable, not final production decisions.
"""
from __future__ import annotations

import os
import shutil
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .errors import BuildRefused

IS_WINDOWS = sys.platform == "win32"
MIN_FREE_DISK_BYTES = 5 << 30   # floor kept free on the output volume for the co-tenant (configurable via env)

# Windows constants
_BELOW_NORMAL, _IDLE, _NORMAL = 0x4000, 0x40, 0x20
_PRIORITY = {"BELOW_NORMAL": _BELOW_NORMAL, "IDLE": _IDLE, "NORMAL": _NORMAL}
_PRIORITY_NAME = {v: k for k, v in _PRIORITY.items()}
_IO_PRIORITY = {"VERY_LOW": 0, "LOW": 1, "NORMAL": 2}
_IO_NAME = {v: k for k, v in _IO_PRIORITY.items()}


@dataclass
class HostMeasurement:
    logical_cpus: int
    memory_bytes: int
    free_disk_bytes: int | None = None


@dataclass
class Budget:
    shared_host: bool
    workers: int
    memory_bytes: int
    disk_bytes: int
    cpu_priority: str
    io_priority: str
    measured_now: dict = field(default_factory=dict)
    applied: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return asdict(self)


def _windows_memory() -> int:
    import ctypes

    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    st = MEMORYSTATUSEX()
    st.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st))
    return int(st.ullTotalPhys)


def measure_host(path: Path | None = None) -> HostMeasurement:
    cpus = os.cpu_count() or 1
    if IS_WINDOWS:
        mem = _windows_memory()
    else:
        mem = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    free = None
    if path is not None:
        p = Path(path)
        while not p.exists() and p.parent != p:
            p = p.parent
        free = shutil.disk_usage(p).free
    return HostMeasurement(cpus, int(mem), free)


def effective_budget(spec: dict, host: HostMeasurement) -> Budget:
    r = spec["resources"]
    workers, memory = r["max_workers"], r["max_memory_bytes"]
    if r["shared_host"]:
        workers = min(workers, max(1, host.logical_cpus // 2))
        memory = min(memory, host.memory_bytes // 2)
    return Budget(shared_host=r["shared_host"], workers=max(1, workers), memory_bytes=memory, disk_bytes=r["max_disk_bytes"],
                  cpu_priority=r["cpu_priority"], io_priority=r["io_priority"], measured_now=asdict(host))


def stage_workers(spec: dict, stage_id: str, budget: Budget) -> int:
    s = next(x for x in spec["stages"] if x["stage_id"] == stage_id)
    return max(1, min(s["max_workers"], budget.workers))


# ------------------------------------------------------------------ Windows job object

_JOB = None   # keep the handle for the life of the process


def _win_apply(budget: Budget) -> dict:
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    ntdll = ctypes.WinDLL("ntdll")
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.CreateJobObjectW.restype = wintypes.HANDLE
    k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    k32.QueryInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p]
    k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    k32.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k32.GetPriorityClass.argtypes = [wintypes.HANDLE]
    ntdll.NtSetInformationProcess.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.ULONG]
    ntdll.NtQueryInformationProcess.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.ULONG, ctypes.c_void_p]

    class BASIC(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64), ("LimitFlags", wintypes.DWORD),
                    ("MinimumWorkingSetSize", ctypes.c_size_t), ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]

    class IOC(ctypes.Structure):
        _fields_ = [(n, ctypes.c_ulonglong) for n in ("r", "w", "o", "rb", "wb", "ob")]

    class EXT(ctypes.Structure):
        _fields_ = [("Basic", BASIC), ("Io", IOC), ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

    class CPURATE(ctypes.Structure):
        _fields_ = [("ControlFlags", wintypes.DWORD), ("CpuRate", wintypes.DWORD)]

    JOB_MEMORY, PRIORITY_CLASS = 0x200, 0x20
    EXTENDED, CPU_RATE = 9, 15
    ENABLE, HARD_CAP = 0x1, 0x4
    global _JOB
    out: dict = {"platform": "windows"}
    me = k32.GetCurrentProcess()
    prio = _PRIORITY[budget.cpu_priority]
    k32.SetPriorityClass(me, prio)
    io = ctypes.c_ulong(_IO_PRIORITY[budget.io_priority])
    out["io_priority_set_status"] = ntdll.NtSetInformationProcess(me, 33, ctypes.byref(io), 4)

    job = k32.CreateJobObjectW(None, None)
    if not job:
        out["job"] = f"CreateJobObject failed ({ctypes.get_last_error()})"
    else:
        ext = EXT()
        ext.Basic.LimitFlags = JOB_MEMORY | PRIORITY_CLASS
        ext.Basic.PriorityClass = prio
        ext.JobMemoryLimit = budget.memory_bytes
        ok_ext = k32.SetInformationJobObject(job, EXTENDED, ctypes.byref(ext), ctypes.sizeof(ext))
        rate = CPURATE(ENABLE | HARD_CAP, max(1, min(10000, int(10000 * budget.workers / max(1, budget.measured_now.get("logical_cpus", 1))))))
        ok_cpu = k32.SetInformationJobObject(job, CPU_RATE, ctypes.byref(rate), ctypes.sizeof(rate))
        ok_assign = k32.AssignProcessToJobObject(job, me)
        out["job"] = {"set_limits": bool(ok_ext), "set_cpu_rate": bool(ok_cpu), "assigned": bool(ok_assign),
                      "error": None if ok_assign else ctypes.get_last_error()}
        if ok_assign:
            _JOB = job
            back = EXT()
            k32.QueryInformationJobObject(job, EXTENDED, ctypes.byref(back), ctypes.sizeof(back), None)
            rb = CPURATE()
            k32.QueryInformationJobObject(job, CPU_RATE, ctypes.byref(rb), ctypes.sizeof(rb), None)
            out["job"].update(job_memory_limit_bytes=int(back.JobMemoryLimit),
                              priority_class=_PRIORITY_NAME.get(back.Basic.PriorityClass, hex(back.Basic.PriorityClass)),
                              cpu_rate_hard_cap_percent=(rb.CpuRate / 100.0) if rb.ControlFlags & HARD_CAP else None)
    got = k32.GetPriorityClass(me)
    io_back = ctypes.c_ulong(99)
    ntdll.NtQueryInformationProcess(me, 33, ctypes.byref(io_back), 4, None)
    out["process_priority_class"] = _PRIORITY_NAME.get(got, hex(got))
    out["process_io_priority"] = _IO_NAME.get(io_back.value, str(io_back.value))
    return out


def _posix_apply(budget: Budget) -> dict:
    out: dict = {"platform": sys.platform}
    try:
        cur = os.nice(0)
        target = 19 if budget.cpu_priority == "IDLE" else 10 if budget.cpu_priority == "BELOW_NORMAL" else 0
        if target > cur:
            os.nice(target - cur)
        out["nice"] = os.nice(0)
    except OSError as exc:
        out["nice"] = f"not applied: {exc}"
    # RLIMIT_AS is not used: the .NET runtime reserves far more address space than it commits, so an address-space cap
    # breaks the S6 helper. A hard memory stop on Linux needs a cgroup (e.g. systemd-run --scope -p MemoryMax=...);
    # here the .NET child is bounded by DOTNET_GCHeapHardLimit only. Recorded, not hidden.
    out["memory_hard_limit"] = "not applied on this platform (use a cgroup); .NET child bounded by DOTNET_GCHeapHardLimit"
    out["process_io_priority"] = "not applied on this platform"
    return out


def apply_budget(budget: Budget) -> Budget:
    """Apply the budget to this process (and, through the job / inheritance, to every child). Idempotent per process."""
    if budget.applied:
        return budget
    budget.applied = _win_apply(budget) if IS_WINDOWS else _posix_apply(budget)
    check_applied(budget)
    return budget


def check_applied(budget: Budget) -> None:
    """Fail closed when a shared-host build is not actually running bounded."""
    if not budget.shared_host:
        return
    a = budget.applied
    if IS_WINDOWS:
        job = a.get("job") if isinstance(a.get("job"), dict) else {}
        problems = []
        if a.get("process_priority_class") not in ("BELOW_NORMAL", "IDLE"):
            problems.append("process priority is not below normal")
        if a.get("process_io_priority") not in ("LOW", "VERY_LOW"):
            problems.append("process I/O priority is not low")
        if not job.get("assigned") or job.get("job_memory_limit_bytes") != budget.memory_bytes:
            problems.append("job-wide memory limit not in force")
        if job.get("cpu_rate_hard_cap_percent") is None:
            problems.append("CPU-rate hard cap not in force")
        if problems:
            raise BuildRefused("BUILD_RESOURCES_NOT_APPLIED", "; ".join(problems))


def child_env(budget: Budget, workers: int) -> dict:
    """Environment for a .NET child: bounded processors and GC heap; never server GC."""
    env = dict(os.environ)
    env.update({
        "DOTNET_PROCESSOR_COUNT": str(workers),
        "DOTNET_gcServer": "0",
        "DOTNET_GCHeapHardLimit": hex(max(256 << 20, budget.memory_bytes // 2)),
        "DOTNET_CLI_TELEMETRY_OPTOUT": "1",
        "DOTNET_NOLOGO": "1",
    })
    return env


def gc_heap_hard_limit(env: dict | None) -> int | None:
    """The DOTNET_GCHeapHardLimit a child was actually started with (hex or decimal), or None."""
    v = (env or {}).get("DOTNET_GCHeapHardLimit")
    if not v:
        return None
    try:
        return int(v, 16)   # the runtime reads the value as hexadecimal (child_env writes hex(), "0x..." is accepted)
    except ValueError:
        return None


def _child_peak_committed(handle) -> int | None:
    """PeakPagefileUsage (peak committed bytes) of a child process from its still-open handle (Windows; also after exit)."""
    if not IS_WINDOWS or handle is None:
        return None
    import ctypes
    from ctypes import wintypes

    class PMC(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + \
                   [(n, ctypes.c_size_t) for n in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage",
                                                  "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]
    try:
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
        pmc = PMC()
        pmc.cb = ctypes.sizeof(PMC)
        if psapi.GetProcessMemoryInfo(wintypes.HANDLE(int(handle)), ctypes.byref(pmc), pmc.cb):
            return int(pmc.PeakPagefileUsage)
    except (OSError, AttributeError, TypeError, ValueError):
        pass
    return None


def run_child(cmd: list[str], *, env: dict | None, creationflags: int = 0, timeout: int | None = None):
    """subprocess.run(capture_output=True, text=True) for a budgeted child, also returning the child's own peak committed
    memory (Windows; None elsewhere), read from its process handle before the handle is closed (V3A-13)."""
    import subprocess
    with subprocess.Popen(cmd, env=env, creationflags=creationflags, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as p:
        try:
            out, err = p.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            p.kill()
            out, err = p.communicate()
            raise subprocess.TimeoutExpired(cmd, timeout, output=out, stderr=err)
        peak = _child_peak_committed(getattr(p, "_handle", None))
        return subprocess.CompletedProcess(cmd, p.returncode, out, err), peak


# V3A-13: what identifies a child that stopped at a configured memory limit. The .NET runtime prints "Out of memory." for
# an unhandled OutOfMemoryException (exit 0xE0434352) and fails to start with E_OUTOFMEMORY when the heap limit cannot be
# reserved; Windows ends a process whose commit is refused by the job with STATUS_NO_MEMORY / STATUS_COMMITMENT_LIMIT.
_OOM_MARKERS = ("out of memory", "outofmemoryexception", "0x8007000e", "insufficient memory", "gc heap initialization failed")
_MEMORY_EXIT_CODES = {0xC0000017: "STATUS_NO_MEMORY", 0xC000012D: "STATUS_COMMITMENT_LIMIT", 0x8007000E: "E_OUTOFMEMORY"}
JOB_PEAK_NEAR_LIMIT = 0.95


def memory_limit_refusal(budget: Budget, stage: str, child: str, returncode: int, stderr: str | None, env: dict | None,
                         child_peak_committed_bytes: int | None, job_peak_committed_bytes: int | None) -> BuildRefused | None:
    """V3A-13: a failed budgeted child that stopped at a configured MEMORY limit is refused as BUILD_MEMORY_LIMIT naming the
    limit (cap), the measured peaks, the stage and the evidence; any other failure returns None (the caller keeps its own
    generic code). The limit named is the job-wide commit limit when the job's peak reached it (or the exit status is a
    commit refusal), otherwise the .NET GC heap hard limit the child was started with (the only other memory cap applied).
    Inferences are labelled as such; nothing is guessed when a value was not measured (null)."""
    rc = returncode & 0xFFFFFFFF
    text = (stderr or "").lower()
    marker = next((m for m in _OOM_MARKERS if m in text), None)
    status = _MEMORY_EXIT_CODES.get(rc)
    job = budget.applied.get("job") if isinstance(budget.applied.get("job"), dict) else {}
    job_limit = job.get("job_memory_limit_bytes") if job.get("assigned") else None
    heap_limit = gc_heap_hard_limit(env)
    near_job = bool(job_limit and job_peak_committed_bytes and job_peak_committed_bytes >= JOB_PEAK_NEAR_LIMIT * job_limit)
    if not (marker or status or near_job):
        return None
    if near_job or status in ("STATUS_NO_MEMORY", "STATUS_COMMITMENT_LIMIT"):
        limit, cap, basis = "job_memory_limit", job_limit, ("job peak committed reached the job-wide limit" if near_job
                                                              else f"exit status {status} (commit refused)")
    else:
        limit, cap = "dotnet_gc_heap_hard_limit", heap_limit
        basis = ("the child reported running out of memory while the job peak stayed below the job-wide limit" if job_limit
                 else "the child reported running out of memory (no job-wide limit in force)")
    mib = lambda b: "not measured" if b is None else f"{b / (1 << 20):.1f} MiB"   # noqa: E731
    detail = {
        "resource": "memory", "limit": limit, "stage": stage, "child": child,
        "cap_bytes": cap,
        "caps": {"dotnet_gc_heap_hard_limit_bytes": heap_limit, "job_memory_limit_bytes": job_limit,
                 "budget_memory_bytes": budget.memory_bytes},
        "measured": {"child_peak_committed_bytes": child_peak_committed_bytes, "job_peak_committed_bytes": job_peak_committed_bytes},
        "evidence": {"exit_code": rc, "exit_code_hex": f"0x{rc:08X}", "exit_status": status, "stderr_marker": marker,
                     "stderr_tail": (stderr or "")[-400:], "limit_basis": basis},
    }
    msg = (f"{child} stopped at the configured memory limit in {stage}: {limit} = {mib(cap)} "
           f"(GC heap hard limit {mib(heap_limit)}, job limit {mib(job_limit) if job_limit else 'not in force'}, budget {mib(budget.memory_bytes)}); "
           f"measured child peak committed {mib(child_peak_committed_bytes)}, job peak committed {mib(job_peak_committed_bytes)}; "
           f"evidence: exit {detail['evidence']['exit_code_hex']}" + (f" ({status})" if status else "")
           + (f", stderr '{marker}'" if marker else "") + f"; basis: {basis}")
    return BuildRefused("BUILD_MEMORY_LIMIT", msg, stage, [detail])


def child_creationflags(budget: Budget) -> int:
    if not IS_WINDOWS:
        return 0
    return _PRIORITY.get(budget.cpu_priority, _BELOW_NORMAL) if budget.cpu_priority != "NORMAL" else 0


def check_disk(budget: Budget, build_root: Path, stage: str) -> dict:
    used = sum(p.stat().st_size for p in build_root.rglob("*") if p.is_file()) if build_root.exists() else 0
    free = shutil.disk_usage(build_root if build_root.exists() else build_root.parent).free
    floor = int(os.environ.get("MIMAMSA_KBUILD_MIN_FREE_BYTES", MIN_FREE_DISK_BYTES))
    if used > budget.disk_bytes:
        raise BuildRefused("BUILD_DISK_BUDGET", f"build tree uses {used} bytes, over max_disk_bytes {budget.disk_bytes}", stage)
    if free < floor:
        raise BuildRefused("BUILD_DISK_FLOOR", f"free space {free} below the co-tenant floor {floor}", stage)
    return {"build_tree_bytes": used, "volume_free_bytes": free}


def memory_snapshot() -> dict:
    """V3 Stream A (memory instrumentation): committed memory, which is what the Windows job object enforces.

    * `job_peak_committed_bytes`: PeakJobMemoryUsed of the build's job (this process and every child, e.g. KBuildAccel and
      KBuildVerify); monotone over the build. Recorded at the end of each stage, the stage at which it rises is the stage
      that set the new peak.
    * `process_peak_committed_bytes` / `process_committed_bytes`: this Python process alone (PeakPagefileUsage /
      PagefileUsage), so the children's share at the peak can be bounded from below.
    BUILD_RECORD only (not part of the release; not deterministic). Elsewhere, or without a job, the fields are null."""
    out: dict = {"job_peak_committed_bytes": None, "process_peak_committed_bytes": None, "process_committed_bytes": None}
    if not IS_WINDOWS:
        return out
    import ctypes
    from ctypes import wintypes

    class PMC(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + \
                   [(n, ctypes.c_size_t) for n in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage",
                                                  "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]

    class BASIC(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64), ("LimitFlags", wintypes.DWORD),
                    ("MinimumWorkingSetSize", ctypes.c_size_t), ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]

    class EXT(ctypes.Structure):
        _fields_ = [("Basic", BASIC), ("Io", ctypes.c_ulonglong * 6), ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]
    try:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        k32.QueryInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p]
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
        pmc = PMC()
        pmc.cb = ctypes.sizeof(PMC)
        if psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb):
            out["process_peak_committed_bytes"] = int(pmc.PeakPagefileUsage)
            out["process_committed_bytes"] = int(pmc.PagefileUsage)
        if _JOB:
            ext = EXT()
            if k32.QueryInformationJobObject(_JOB, 9, ctypes.byref(ext), ctypes.sizeof(ext), None):
                out["job_peak_committed_bytes"] = int(ext.PeakJobMemoryUsed)
    except (OSError, AttributeError):
        pass
    return out
