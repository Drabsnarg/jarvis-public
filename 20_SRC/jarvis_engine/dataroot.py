"""Data-root guard (audit O2, constraint 10): where the engine may keep its runtime data.

The permitted runtime data root is a fixed base on C: (ALLOWED_BASE). JARVIS_HOME must name that
base or a folder under it. check() runs before ANY mkdir or SQLite open, and again right before
each of them. It refuses (DataRootRefused, with a category) when:
- JARVIS_HOME is unset or empty (there is no default);
- the path is not an absolute drive path, is UNC or a device path, or contains ".." or a stream;
- it is not the allowed base or under it;
- any existing component, from the drive root down, is a reparse point (junction, symlink, mount
  point), or the real path of the deepest existing component differs from its plain path;
- its volume is the AITOOLS volume, identified by volume GUID or serial, never by drive letter;
- its volume is unknown, the volume list cannot be read, or the answers disagree (ambiguous).
Nothing overrides a refusal: there is no flag, setting or approval for it. The guard never creates
anything; ensure_dir() creates only after it passes and re-checks what it created.

Files (audit S2-1): pin_file() also checks the final file and each existing sidecar named with it
(for SQLite: -wal, -shm, -journal). Each must be absent or a plain regular file with one name, whose
real path is itself, inside the checked folder, on that folder's volume and not the AITOOLS volume.
It then opens the file without following a link (creating it empty if absent) and holds it: Windows
refuses to rename or delete an entry held open without FILE_SHARE_DELETE, so a later open by name
reaches this same file. Pinned.verify() re-checks the held handle's real path (as the GUI guard does).
Volume questions go through a resolver, so tests inject answers and never touch the real T:.
"""
import ctypes
import os
import re
import stat
from dataclasses import dataclass

ALLOWED_BASE = r"C:\Jarvis"
AITOOLS_LABEL = "AITOOLS"
_REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
_DRIVE_PATH = re.compile(r"^[A-Za-z]:\\")


class DataRootRefused(Exception):
    """The data root is not allowed. `category` is a fixed word; nothing can override it."""

    def __init__(self, category, detail=""):
        super().__init__("%s%s" % (category, ": " + detail if detail else ""))
        self.category = category


class VolumeListUnreadable(Exception):
    """The volume list could not be read completely; the text says why. check() refuses on it."""


ERROR_NO_MORE_FILES = 18


@dataclass(frozen=True)
class Volume:
    guid: str | None      # \\?\Volume{...}\
    serial: int | None
    label: str | None


class WindowsVolumes:
    """Read-only answers from kernel32. Nothing here writes anywhere."""

    def __init__(self):
        self._k32 = None

    def _kernel32(self):
        if self._k32 is None:
            if not hasattr(ctypes, "WinDLL"):
                raise OSError("not Windows")
            from ctypes import wintypes
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.GetVolumePathNameW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD]
            k.GetVolumePathNameW.restype = wintypes.BOOL
            k.GetVolumeNameForVolumeMountPointW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD]
            k.GetVolumeNameForVolumeMountPointW.restype = wintypes.BOOL
            k.GetVolumeInformationW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD,
                                                ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD),
                                                ctypes.POINTER(wintypes.DWORD), wintypes.LPWSTR, wintypes.DWORD]
            k.GetVolumeInformationW.restype = wintypes.BOOL
            k.FindFirstVolumeW.argtypes = [wintypes.LPWSTR, wintypes.DWORD]
            k.FindFirstVolumeW.restype = wintypes.HANDLE
            k.FindNextVolumeW.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD]
            k.FindNextVolumeW.restype = wintypes.BOOL
            k.FindVolumeClose.argtypes = [wintypes.HANDLE]
            k.FindVolumeClose.restype = wintypes.BOOL
            k.SetErrorMode.argtypes = [ctypes.c_uint]
            k.SetErrorMode.restype = ctypes.c_uint
            k.GetFinalPathNameByHandleW.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
            k.GetFinalPathNameByHandleW.restype = wintypes.DWORD
            self._k32 = k
        return self._k32

    def _info(self, root):
        """(label, serial) of a volume root (a mount point or a GUID path), or None."""
        from ctypes import wintypes
        k = self._kernel32()
        label = ctypes.create_unicode_buffer(261)
        fs = ctypes.create_unicode_buffer(261)
        serial, maxlen, flags = wintypes.DWORD(0), wintypes.DWORD(0), wintypes.DWORD(0)
        old = k.SetErrorMode(1)  # SEM_FAILCRITICALERRORS: no dialog for an empty drive
        try:
            ok = k.GetVolumeInformationW(root, label, 261, ctypes.byref(serial), ctypes.byref(maxlen),
                                         ctypes.byref(flags), fs, 261)
        finally:
            k.SetErrorMode(old)
        return (label.value, serial.value) if ok else None

    def volume_of(self, path):
        """The Volume holding `path` (which must exist), or None if it cannot be told."""
        try:
            k = self._kernel32()
        except OSError:
            return None
        mount = ctypes.create_unicode_buffer(1024)
        if not k.GetVolumePathNameW(path, mount, 1024):
            return None
        root = mount.value if mount.value.endswith("\\") else mount.value + "\\"
        guid = ctypes.create_unicode_buffer(64)
        g = guid.value if k.GetVolumeNameForVolumeMountPointW(root, guid, 64) else None
        info = self._info(root)
        if info is None:
            return None
        return Volume(guid=g or None, serial=info[1], label=info[0])

    def aitools_volumes(self):
        """Every volume labelled AITOOLS, found by enumerating volumes (not drive letters).

        Fails closed (audit S2-3): raises VolumeListUnreadable, with the reason, unless the list
        ends normally (ERROR_NO_MORE_FILES) and every volume's details could be read. A partial
        list is never returned."""
        try:
            k = self._kernel32()
        except OSError as ex:
            raise VolumeListUnreadable("the volume API is not available (%s)" % ex)
        buf = ctypes.create_unicode_buffer(64)
        h = k.FindFirstVolumeW(buf, 64)
        if h is None or h == ctypes.c_void_p(-1).value:
            raise VolumeListUnreadable("listing volumes failed (Windows error %d)" % ctypes.get_last_error())
        out = []
        try:
            while True:
                info = self._info(buf.value)
                if info is None:
                    raise VolumeListUnreadable("the details of volume %s could not be read" % buf.value)
                if info[0] == AITOOLS_LABEL:
                    out.append(Volume(guid=buf.value, serial=info[1], label=info[0]))
                if not k.FindNextVolumeW(h, buf, 64):
                    err = ctypes.get_last_error()
                    if err != ERROR_NO_MORE_FILES:
                        raise VolumeListUnreadable("listing volumes stopped early (Windows error %d)" % err)
                    break
        finally:
            k.FindVolumeClose(h)
        return out

    def lstat(self, path):
        return os.lstat(path)

    def handle_path(self, fd):
        """The path Windows reports for an open file descriptor (GetFinalPathNameByHandleW), or
        None off Windows. Refuses if Windows cannot say."""
        if os.name != "nt":
            return None
        import msvcrt
        k = self._kernel32()
        size = 1024
        while True:
            buf = ctypes.create_unicode_buffer(size)
            n = k.GetFinalPathNameByHandleW(msvcrt.get_osfhandle(fd), buf, size, 0)  # normalized, DOS name
            if n == 0:
                raise DataRootRefused("unreadable", "the opened file's location could not be read")
            if n < size:
                break
            size = n + 1
        p = buf.value
        if p.startswith("\\\\?\\UNC\\"):
            return "\\\\" + p[8:]
        return p[4:] if p.startswith("\\\\?\\") else p

    def realpath(self, path):
        return os.path.realpath(path)

    def longpath(self, path):
        """`path` with 8.3 short names expanded (GetLongPathNameW); the path itself if that fails.
        A short name is not a redirect; a subst drive or a junction still is (realpath differs)."""
        try:
            from ctypes import wintypes
            k = self._kernel32()
            k.GetLongPathNameW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD]
            k.GetLongPathNameW.restype = wintypes.DWORD
            buf = ctypes.create_unicode_buffer(1024)
            n = k.GetLongPathNameW(path, buf, 1024)
            return buf.value if 0 < n < 1024 else path
        except (OSError, AttributeError):
            return path


def _is_link(st):
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & _REPARSE)


def _same(a, b):
    return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def _under(path, base):
    p, b = os.path.normcase(os.path.normpath(path)), os.path.normcase(os.path.normpath(base))
    return p == b or p.startswith(b.rstrip("\\") + "\\")


def _shape(path, what):
    """Plain checks on the text of a path; returns its normalised form."""
    if not isinstance(path, str) or not path.strip():
        raise DataRootRefused("unset", "%s is not set" % what)
    if path.startswith(("\\\\", "//")):
        raise DataRootRefused("unc_or_device", "%s is a network or device path" % what)
    if not _DRIVE_PATH.match(path.replace("/", "\\")):
        raise DataRootRefused("not_absolute", "%s must be an absolute drive path" % what)
    parts = re.split(r"[\\/]+", path)
    if any(p == ".." for p in parts):
        raise DataRootRefused("dotdot", "%s may not contain '..'" % what)
    if ":" in path[2:]:
        raise DataRootRefused("stream", "%s may not name a stream" % what)
    return os.path.normpath(path)


def _deepest_existing(path, resolver):
    """Walk from the drive root down; refuse any reparse point. Returns the deepest existing folder."""
    drive, rest = os.path.splitdrive(path)
    cur = drive + "\\"
    deepest = cur
    for part in [p for p in rest.split("\\") if p]:
        cur = os.path.join(cur, part)
        try:
            st = resolver.lstat(cur)
        except FileNotFoundError:
            break
        except OSError as ex:
            raise DataRootRefused("unreadable", "%s could not be checked (%s)" % (cur, ex.strerror or ex))
        if _is_link(st):
            raise DataRootRefused("redirected", "%s is a link or junction" % cur)
        if not stat.S_ISDIR(st.st_mode):
            raise DataRootRefused("not_a_folder", "%s is not a folder" % cur)
        deepest = cur
    try:
        real = resolver.realpath(deepest)
    except OSError as ex:
        raise DataRootRefused("unreadable", "%s could not be resolved (%s)" % (deepest, ex))
    if not _same(real, resolver.longpath(deepest)):
        raise DataRootRefused("redirected", "%s resolves elsewhere" % deepest)
    return deepest


def _volume(path, resolver):
    vol = resolver.volume_of(path)
    if vol is None or not vol.guid or vol.serial is None:
        raise DataRootRefused("volume_unknown", "the volume of %s cannot be identified" % path)
    return vol


def _not_aitools(vol, aitools, what):
    """Refuse a volume that is, or partly matches, an AITOOLS volume (by GUID and serial, never letter)."""
    if vol.label == AITOOLS_LABEL:
        raise DataRootRefused("aitools_volume", "%s is on the AITOOLS volume" % what)
    guid_hit = any(a.guid and a.guid.lower() == vol.guid.lower() for a in aitools)
    serial_hit = any(a.serial is not None and a.serial == vol.serial for a in aitools)
    if guid_hit and serial_hit:
        raise DataRootRefused("aitools_volume", "%s is on the AITOOLS volume (another letter or mount)" % what)
    if guid_hit or serial_hit:
        raise DataRootRefused("volume_ambiguous", "the volume of %s matches the AITOOLS volume only in part" % what)


def _checked(home, allowed_base, resolver):
    """(normalised home, its volume, the AITOOLS volumes), or DataRootRefused. Creates nothing."""
    home = _shape(home, "JARVIS_HOME")
    base = _shape(allowed_base, "the allowed base")
    if not _under(home, base):
        raise DataRootRefused("outside_base", "JARVIS_HOME must be %s or a folder under it" % base)
    deepest = _deepest_existing(home, resolver)
    vol = _volume(deepest, resolver)
    try:
        aitools = resolver.aitools_volumes()
    except VolumeListUnreadable as ex:
        raise DataRootRefused("volume_list_unreadable", str(ex))
    if aitools is None:
        raise DataRootRefused("volume_list_unreadable", "the list of volumes cannot be read")
    _not_aitools(vol, aitools, "JARVIS_HOME")
    base_vol = _volume(_deepest_existing(base, resolver), resolver)
    if base_vol.label == AITOOLS_LABEL or base_vol.guid.lower() != vol.guid.lower():
        raise DataRootRefused("volume_ambiguous", "the allowed base and JARVIS_HOME are on different volumes")
    return home, vol, aitools


def check(home, allowed_base=ALLOWED_BASE, resolver=None):
    """The checked, normalised data root, or DataRootRefused. Creates nothing."""
    return _checked(home, allowed_base, resolver or WindowsVolumes())[0]


def home_from_env(environ=None):
    """JARVIS_HOME from the environment, unchecked ("" if unset)."""
    return (environ if environ is not None else os.environ).get("JARVIS_HOME", "")


def ensure_dir(home, sub, allowed_base=ALLOWED_BASE, resolver=None):
    """<home>\\<sub>, created if missing, only after check() passes, and re-checked afterwards."""
    resolver = resolver or WindowsVolumes()
    home = check(home, allowed_base, resolver)
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", sub):
        raise DataRootRefused("bad_name", "folder name not allowed")
    target = os.path.join(home, sub)
    drive, rest = os.path.splitdrive(target)
    cur = drive + "\\"
    for part in [p for p in rest.split("\\") if p]:
        cur = os.path.join(cur, part)
        if not os.path.lexists(cur):
            check(home, allowed_base, resolver)  # again, right before this mkdir
            try:
                os.mkdir(cur)
            except FileExistsError:
                pass  # another process (the core, the CLI) made it first; the check below decides
    check(target, allowed_base, resolver)  # what now exists is still a plain folder on the right volume
    return target


SQLITE_SIDECARS = ("-wal", "-shm", "-journal")
_FILE_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}")


def _check_entry(folder, name, vol, aitools, resolver):
    """One name directly in a checked folder: None if absent, else its lstat result. It must be a
    plain regular file with one name, whose real path is itself, on the folder's volume."""
    path = os.path.join(folder, name)
    try:
        st = resolver.lstat(path)
    except FileNotFoundError:
        return None
    except OSError as ex:
        raise DataRootRefused("unreadable", "%s could not be checked (%s)" % (name, ex.strerror or ex))
    if _is_link(st):
        raise DataRootRefused("redirected", "%s is a link or junction" % name)
    if not stat.S_ISREG(st.st_mode):
        raise DataRootRefused("not_a_file", "%s is not a regular file" % name)
    if getattr(st, "st_nlink", 1) > 1:
        raise DataRootRefused("redirected", "%s has another name elsewhere (a hard link)" % name)
    try:
        real = resolver.realpath(path)
    except OSError as ex:
        raise DataRootRefused("unreadable", "%s could not be resolved (%s)" % (name, ex))
    if not _same(real, os.path.join(resolver.longpath(folder), name)):
        raise DataRootRefused("redirected", "%s resolves elsewhere" % name)
    evol = _volume(path, resolver)
    _not_aitools(evol, aitools, name)
    if evol.guid.lower() != vol.guid.lower():
        raise DataRootRefused("volume_ambiguous", "%s is not on the data root's volume" % name)
    return st


def _checked_folder(folder, allowed_base, resolver):
    folder, vol, aitools = _checked(folder, allowed_base, resolver)
    try:
        st = resolver.lstat(folder)
    except OSError:
        st = None
    if st is None or not stat.S_ISDIR(st.st_mode):
        raise DataRootRefused("not_a_folder", "%s is not an existing folder" % folder)
    return folder, vol, aitools


def check_entries(folder, names, allowed_base=ALLOWED_BASE, resolver=None):
    """Check `folder` as check() does, then each of `names` in it: absent, or a plain regular file
    that stays in place (see _check_entry). Creates nothing. Raises DataRootRefused."""
    resolver = resolver or WindowsVolumes()
    folder, vol, aitools = _checked_folder(folder, allowed_base, resolver)
    for name in names:
        _check_entry(folder, name, vol, aitools, resolver)
    return folder


class Pinned:
    """A checked file held open by the guard (read-only, not inherited by children). The handle is
    opened without FILE_SHARE_DELETE, so while it is held nobody can rename or delete the entry."""

    def __init__(self, fd, path, expected, resolver):
        self.fd, self.path, self.expected, self.resolver = fd, path, expected, resolver

    def verify(self):
        """The held handle is still the entry at `path`, and Windows places it exactly there."""
        name = os.path.basename(self.path)
        got = self.resolver.handle_path(self.fd)
        if got is not None and not _same(got, self.expected):
            raise DataRootRefused("redirected", "%s moved outside its folder while it was being opened" % name)
        try:
            fst, lst = os.fstat(self.fd), self.resolver.lstat(self.path)
        except OSError as ex:
            raise DataRootRefused("unreadable", "%s could not be re-checked (%s)" % (name, ex.strerror or ex))
        if _is_link(lst) or (fst.st_dev, fst.st_ino) != (lst.st_dev, lst.st_ino):
            raise DataRootRefused("redirected", "%s changed while it was being opened" % name)
        if got is None and not _same(self.resolver.realpath(self.path), self.expected):
            raise DataRootRefused("redirected", "%s resolves elsewhere" % name)

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None


def pin_file(folder, name, allowed_base=ALLOWED_BASE, resolver=None, sidecars=()):
    """Check `folder` (as check() does), <folder>\\<name> and each existing <name><suffix> for
    `sidecars`; then open <name> (creating it empty if absent, never through a link) and confirm the
    open handle is that entry. Returns a Pinned that the caller closes. Raises DataRootRefused."""
    resolver = resolver or WindowsVolumes()
    if not isinstance(name, str) or not _FILE_NAME.fullmatch(name):
        raise DataRootRefused("bad_name", "file name not allowed")
    folder, vol, aitools = _checked_folder(folder, allowed_base, resolver)
    for n in [name] + [name + s for s in sidecars]:
        _check_entry(folder, n, vol, aitools, resolver)
    path = os.path.join(folder, name)
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOINHERIT", 0)
    try:
        try:
            fd = os.open(path, flags | os.O_CREAT | os.O_EXCL)  # a brand-new plain file
        except FileExistsError:
            fd = os.open(path, flags)  # checked above; verify() catches a swap in between
    except OSError as ex:
        raise DataRootRefused("unreadable", "%s could not be opened for checking (%s)" % (name, ex.strerror or ex))
    pinned = Pinned(fd, path, os.path.join(resolver.realpath(folder), name), resolver)
    try:
        pinned.verify()
        _check_entry(folder, name, vol, aitools, resolver)  # what is held is a plain file in place
    except BaseException:
        pinned.close()
        raise
    return pinned
