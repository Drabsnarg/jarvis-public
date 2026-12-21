"""Where is the AITOOLS drive? (D24 Step 3 item 2; P0 1.4, T-m1, T-m2). Read-only.

States, decided by volume identity and never by guessing a letter:
- ("mounted", "T"): exactly one volume labelled AITOOLS, reachable by exactly one drive letter;
- ("not_mounted_here", ""): no volume labelled AITOOLS on this machine;
- ("ambiguous", why): the volume list could not be read, or several AITOOLS volumes, or the
  volume has no drive letter or more than one.
"""
import ctypes

from jarvis_engine import dataroot

MOUNTED, NOT_MOUNTED, AMBIGUOUS = "mounted", "not_mounted_here", "ambiguous"


def letters_of(volume_guid):
    """(drive letters like ["T"], number of mount points) for a volume GUID path. Read-only."""
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.GetVolumePathNamesForVolumeNameW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD,
                                                   ctypes.POINTER(wintypes.DWORD)]
    k.GetVolumePathNamesForVolumeNameW.restype = wintypes.BOOL
    size = 1024
    while True:
        buf = ctypes.create_unicode_buffer(size)
        need = wintypes.DWORD(0)
        if k.GetVolumePathNamesForVolumeNameW(volume_guid, buf, size, ctypes.byref(need)):
            break
        if ctypes.get_last_error() != 234 or size > 65536:  # ERROR_MORE_DATA
            raise OSError("GetVolumePathNamesForVolumeNameW failed (%d)" % ctypes.get_last_error())
        size = max(size * 2, need.value + 1)
    paths = [p for p in buf[:size].split("\0") if p]
    return [p[0].upper() for p in paths if len(p) == 3 and p[1:] == ":\\"], len(paths)


def locate(volumes=None, letters=letters_of):
    """(state, letter-or-reason, the AITOOLS Volume or None). `volumes` answers aitools_volumes()
    like dataroot.WindowsVolumes."""
    volumes = volumes or dataroot.WindowsVolumes()
    try:
        found = volumes.aitools_volumes()
    except dataroot.VolumeListUnreadable:
        return AMBIGUOUS, "unreadable", None
    if found is None:
        return AMBIGUOUS, "unreadable", None
    if not found:
        return NOT_MOUNTED, "", None
    if len(found) > 1:
        return AMBIGUOUS, "several", None
    try:
        drive_letters, mount_points = letters(found[0].guid)
    except OSError:
        return AMBIGUOUS, "unreadable", None
    if len(drive_letters) == 1 and mount_points == 1:
        return MOUNTED, drive_letters[0], found[0]
    return AMBIGUOUS, ("no_letter" if not drive_letters else "several_mounts"), None


def state(volumes=None, letters=letters_of):
    """(state, letter-or-reason)."""
    return locate(volumes, letters)[:2]


def same_volume(a, b):
    """Two Volume answers are the same volume only if GUID and serial both agree."""
    return (a is not None and b is not None and a.guid.lower() == b.guid.lower() and a.serial == b.serial)
