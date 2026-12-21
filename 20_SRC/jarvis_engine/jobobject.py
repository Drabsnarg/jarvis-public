"""Windows Job Objects for service process trees (STEP3_DESIGN section 4; D15 kill switch).

Each service gets its own job with JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE and no breakaway, so every
process the service starts stays in the job, terminate() ends the whole tree at once, and if the
core itself dies Windows closes the job handle and ends the tree too.

The launcher starts the service suspended, assigns it to its job, and only then resumes its one
thread (resume_process), so nothing the service starts can run outside the job. Standard library
ctypes only; documented kernel32 calls only.
"""
import ctypes
from ctypes import wintypes

JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
JobObjectBasicAccountingInformation = 1
JobObjectBasicProcessIdList = 3
JobObjectExtendedLimitInformation = 9
PROCESS_SET_QUOTA = 0x0100
PROCESS_TERMINATE = 0x0001
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
THREAD_SUSPEND_RESUME = 0x0002
TH32CS_SNAPTHREAD = 0x00000004
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


class JobError(OSError):
    pass


class IO_COUNTERS(ctypes.Structure):
    _fields_ = [(n, ctypes.c_ulonglong) for n in ("ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                                                  "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]


class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong), ("PerJobUserTimeLimit", ctypes.c_longlong),
                ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]


class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION), ("IoInfo", IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]


class JOBOBJECT_BASIC_ACCOUNTING_INFORMATION(ctypes.Structure):
    _fields_ = [("TotalUserTime", ctypes.c_longlong), ("TotalKernelTime", ctypes.c_longlong),
                ("ThisPeriodTotalUserTime", ctypes.c_longlong), ("ThisPeriodTotalKernelTime", ctypes.c_longlong),
                ("TotalPageFaultCount", wintypes.DWORD), ("TotalProcesses", wintypes.DWORD),
                ("ActiveProcesses", wintypes.DWORD), ("TotalTerminatedProcesses", wintypes.DWORD)]


class THREADENTRY32(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ThreadID", wintypes.DWORD),
                ("th32OwnerProcessID", wintypes.DWORD), ("tpBasePri", wintypes.LONG), ("tpDeltaPri", wintypes.LONG),
                ("dwFlags", wintypes.DWORD)]


_k32 = None


def kernel32():
    global _k32
    if _k32 is None:
        if not hasattr(ctypes, "WinDLL"):
            raise JobError("Job Objects need Windows")
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        H, B, D = wintypes.HANDLE, wintypes.BOOL, wintypes.DWORD
        k.CreateJobObjectW.argtypes, k.CreateJobObjectW.restype = [ctypes.c_void_p, wintypes.LPCWSTR], H
        k.SetInformationJobObject.argtypes, k.SetInformationJobObject.restype = [H, ctypes.c_int, ctypes.c_void_p, D], B
        k.QueryInformationJobObject.argtypes = [H, ctypes.c_int, ctypes.c_void_p, D, ctypes.POINTER(D)]
        k.QueryInformationJobObject.restype = B
        k.AssignProcessToJobObject.argtypes, k.AssignProcessToJobObject.restype = [H, H], B
        k.TerminateJobObject.argtypes, k.TerminateJobObject.restype = [H, ctypes.c_uint], B
        k.OpenProcess.argtypes, k.OpenProcess.restype = [D, B, D], H
        k.OpenThread.argtypes, k.OpenThread.restype = [D, B, D], H
        k.ResumeThread.argtypes, k.ResumeThread.restype = [H], D
        k.CloseHandle.argtypes, k.CloseHandle.restype = [H], B
        k.CreateToolhelp32Snapshot.argtypes, k.CreateToolhelp32Snapshot.restype = [D, D], H
        k.Thread32First.argtypes = k.Thread32Next.argtypes = [H, ctypes.POINTER(THREADENTRY32)]
        k.Thread32First.restype = k.Thread32Next.restype = B
        _k32 = k
    return _k32


def _fail(what):
    raise JobError("%s failed (Windows error %d)" % (what, ctypes.get_last_error()))


class JobObject:
    """One service's job. close() releases the handle (which also ends anything still in it)."""

    def __init__(self):
        k = kernel32()
        h = k.CreateJobObjectW(None, None)
        if not h:
            _fail("CreateJobObjectW")
        self.handle = h
        info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE  # and no breakaway flags
        if not k.SetInformationJobObject(h, JobObjectExtendedLimitInformation, ctypes.byref(info), ctypes.sizeof(info)):
            self.close()
            _fail("SetInformationJobObject")

    def assign(self, pid):
        k = kernel32()
        hp = k.OpenProcess(PROCESS_SET_QUOTA | PROCESS_TERMINATE | PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not hp:
            _fail("OpenProcess")
        try:
            if not k.AssignProcessToJobObject(self.handle, hp):
                _fail("AssignProcessToJobObject")
        finally:
            k.CloseHandle(hp)

    def active(self):
        """How many processes are running in the job now (0 after close)."""
        if self.handle is None:
            return 0
        info = JOBOBJECT_BASIC_ACCOUNTING_INFORMATION()
        if not kernel32().QueryInformationJobObject(self.handle, JobObjectBasicAccountingInformation,
                                                    ctypes.byref(info), ctypes.sizeof(info), None):
            _fail("QueryInformationJobObject")
        return info.ActiveProcesses

    def pids(self, room=256):
        """The ids of the processes in the job now (includes the hidden console host Windows adds
        for a console program started without a window)."""
        if self.handle is None:
            return []

        class LIST(ctypes.Structure):
            _fields_ = [("Assigned", wintypes.DWORD), ("InList", wintypes.DWORD), ("Ids", ctypes.c_size_t * room)]

        info = LIST()
        if not kernel32().QueryInformationJobObject(self.handle, JobObjectBasicProcessIdList, ctypes.byref(info),
                                                    ctypes.sizeof(info), None):
            _fail("QueryInformationJobObject")
        return [int(info.Ids[i]) for i in range(info.InList)]

    def terminate(self, code=1):
        if self.handle is not None and not kernel32().TerminateJobObject(self.handle, code):
            _fail("TerminateJobObject")

    def close(self):
        if self.handle is not None:
            kernel32().CloseHandle(self.handle)
            self.handle = None


def resume_process(pid):
    """Resume every thread of a process started with CREATE_SUSPENDED (a new process has one).
    Returns how many threads were resumed; raises JobError if none could be."""
    k = kernel32()
    snap = k.CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0)
    if not snap or snap == INVALID_HANDLE_VALUE:
        _fail("CreateToolhelp32Snapshot")
    resumed = 0
    try:
        te = THREADENTRY32()
        te.dwSize = ctypes.sizeof(THREADENTRY32)
        ok = k.Thread32First(snap, ctypes.byref(te))
        while ok:
            if te.th32OwnerProcessID == pid:
                ht = k.OpenThread(THREAD_SUSPEND_RESUME, False, te.th32ThreadID)
                if ht:
                    try:
                        if k.ResumeThread(ht) != 0xFFFFFFFF:
                            resumed += 1
                    finally:
                        k.CloseHandle(ht)
            ok = k.Thread32Next(snap, ctypes.byref(te))
    finally:
        k.CloseHandle(snap)
    if not resumed:
        raise JobError("no thread of process %d could be resumed" % pid)
    return resumed
