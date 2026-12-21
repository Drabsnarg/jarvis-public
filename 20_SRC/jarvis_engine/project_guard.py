"""Containment guard shared by collect.py and server.py (audit M1).

Every project document is read through here. A document must live directly in one of a project's
permitted folders (50_HANDOFF, 60_AUDIT, or the project root for RESUME.md/README.md; 70_LOGS for
STATUS.json, which is read but never served). The project folder, the permitted folder and the file
must each be a real entry, not a reparse point (symlink or junction). After the file is opened, the
path Windows reports for the open handle must still be exactly <real root>/<project>/<folder>/<name>.

Multiply linked files are refused. File identity and metadata are rechecked on the open handle
and directory entry before and after reading. Choosing "newest" is not an atomic folder snapshot.
"""
import ctypes
import os
import stat
from pathlib import Path

REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
MAX_FILE_BYTES = 512 * 1024
# folder ("" = project root) -> allowed file names, or None for any .md file
ALLOWED = {
    "": ("RESUME.md", "README.md"),
    "50_HANDOFF": None,
    "60_AUDIT": None,
    "70_LOGS": ("STATUS.json",),
}


class Refused(ValueError):
    """The path is not allowed. `reason` is a short plain phrase."""

    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


class Missing(Refused):
    """The entry does not exist (not a containment problem)."""


class TooLarge(Refused):
    """The file is bigger than the read limit."""


def plain_name(name):
    return (isinstance(name, str) and bool(name) and name == os.path.basename(name)
            and "/" not in name and "\\" not in name and ":" not in name
            and name not in (".", "..") and not name.startswith(".")
            and all(ord(c) >= 32 for c in name))


def is_link(st):
    """True for a symlink, a junction or any other reparse point (from an lstat result)."""
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & REPARSE)


def _lstat(path, what):
    try:
        return os.lstat(path)
    except FileNotFoundError:
        raise Missing("%s does not exist" % what)
    except OSError as ex:
        raise Refused("%s could not be checked (%s)" % (what, ex.strerror or ex))


def _real_dir_entry(path, what):
    st = _lstat(path, what)
    if is_link(st):
        raise Refused("%s is a link" % what)
    if not stat.S_ISDIR(st.st_mode):
        raise Refused("%s is not a folder" % what)


def _same(a, b):
    return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def expected_path(root, pid, folder="", name=None):
    """<real root>/<pid>[/<folder>][/<name>] as a string. Only the root is resolved."""
    parts = [os.path.realpath(root), pid] + ([folder] if folder else []) + ([name] if name else [])
    return os.path.join(*parts)


def project_dir(root, pid):
    """root/pid if it is a real folder directly inside the real root. Raises Refused."""
    if not plain_name(pid) or pid.casefold()=='999_pcarchive':
        raise Refused("project name not allowed")
    return _top_dir(root, pid, "the project folder")


def _engine_dir(root, base_name):
    """The engine's own code root for read_internal_bytes (A1-06). Its folder name is whatever the
    checkout, release, staging or scratch copy is called (JARVIS-ENGINE, v1.0.0, .staging-v1.0.0,
    u4-v1.0.0-...): it is never an AITOOLS project name, so the project-name rule does not apply.
    Every other check does: a real folder, not a link, directly inside its real parent."""
    return _top_dir(root, base_name, "the engine folder")


def _top_dir(root, name, what):
    p = Path(root) / name
    _real_dir_entry(p, what)
    if not _same(os.path.realpath(p), expected_path(root, name)):
        raise Refused("%s resolves outside the root" % what)
    return p


def folder_dir(root, pid, folder):
    """The permitted folder inside a checked project. Raises Refused (Missing if absent)."""
    if folder not in ALLOWED:
        raise Refused("folder not allowed")
    return _folder_dir(root, pid, folder)


def _folder_dir(root, pid, folder, top=project_dir):
    """folder_dir without the allowlist: only for fixed internal reads (read_internal_bytes)."""
    if folder and not plain_name(folder):
        raise Refused("folder not allowed")
    p = top(root, pid)
    if not folder:
        return p
    d = p / folder
    _real_dir_entry(d, folder)
    if not _same(os.path.realpath(d), expected_path(root, pid, folder)):
        raise Refused("%s resolves outside the project" % folder)
    return d


def _name_allowed(folder, name):
    allowed = ALLOWED.get(folder, ())
    if not plain_name(name):
        return False
    if allowed is None:
        return name.lower().endswith(".md")
    return name in allowed


def doc_path(root, pid, folder, name, limit=MAX_FILE_BYTES):
    """Checked path of a permitted document. Raises Refused (Missing if the file is absent)."""
    if not _name_allowed(folder, name):
        raise Refused("name not allowed")
    folder_dir(root, pid, folder)
    return _doc_path(root, pid, folder, name, limit)


def _doc_path(root, pid, folder, name, limit, top=project_dir, with_stat=False):
    """doc_path without the allowlist: only for fixed internal reads (read_internal_bytes)."""
    if not plain_name(name):
        raise Refused("name not allowed")
    d = _folder_dir(root, pid, folder, top)
    p = d / name
    st = _lstat(p, name)
    if is_link(st):
        raise Refused("%s is a link" % name)
    if not stat.S_ISREG(st.st_mode):
        raise Refused("%s is not a regular file" % name)
    _document_identity(st)
    if not _same(os.path.realpath(p), expected_path(root, pid, folder, name)):
        raise Refused("%s resolves outside its folder" % name)
    if limit is not None and st.st_size > limit:
        raise TooLarge("%s is larger than %d KB" % (name, limit // 1024))
    return (p, st) if with_stat else p


def _document_identity(st):
    """Fail closed when a single-link, identifiable regular file cannot be established."""
    if is_link(st) or not stat.S_ISREG(st.st_mode):
        raise Refused("document is not an ordinary file")
    if getattr(st, "st_nlink", None) != 1:
        raise Refused("multiply linked document")
    if not getattr(st, "st_ino", None) or getattr(st, "st_dev", None) is None:
        raise Refused("document identity could not be established")
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)


def list_md(root, pid, folder):
    """Regular .md files directly in a permitted folder: [(name, mtime_epoch, size)].

    A missing folder gives []. A linked folder raises Refused; linked and multiply linked files in
    it are skipped, and so is a file that cannot be checked (F-4).
    """
    try:
        d = folder_dir(root, pid, folder)
    except Missing:
        return []
    out = []
    for e in os.scandir(d):
        if not _name_allowed(folder, e.name) or not e.name.lower().endswith(".md"):
            continue
        try:
            st = os.lstat(e.path)  # not e.stat(): a DirEntry reports st_nlink 0 on Windows
        except OSError:
            continue
        if stat.S_ISREG(st.st_mode) and not is_link(st) and st.st_nlink == 1:
            out.append((e.name, st.st_mtime, st.st_size))
    return out


# ---------------------------------------------------------------- open, then re-check

_final_path_fn = None


def _handle_path(f):
    """The path Windows reports for an open file (GetFinalPathNameByHandleW), or None off Windows."""
    global _final_path_fn
    if os.name != "nt":
        return None
    import msvcrt
    if _final_path_fn is None:
        from ctypes import wintypes
        fn = ctypes.WinDLL("kernel32", use_last_error=True).GetFinalPathNameByHandleW
        fn.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
        fn.restype = wintypes.DWORD
        _final_path_fn = fn
    fn = _final_path_fn
    size = 1024
    while True:
        buf = ctypes.create_unicode_buffer(size)
        n = fn(msvcrt.get_osfhandle(f.fileno()), buf, size, 0)  # FILE_NAME_NORMALIZED | VOLUME_NAME_DOS
        if n == 0:
            raise Refused("the opened file's location could not be read")
        if n < size:
            break
        size = n + 1
    p = buf.value
    if p.startswith("\\\\?\\UNC\\"):
        return "\\\\" + p[8:]
    if p.startswith("\\\\?\\"):
        return p[4:]
    return p


def _open(path):
    return open(path, "rb")


def read_bytes(root, pid, folder, name, limit=MAX_FILE_BYTES):
    """Bytes of a permitted document, checked before and after opening. Raises Refused."""
    if not _name_allowed(folder, name):
        raise Refused("name not allowed")
    return _read_checked(root, pid, folder, name, limit)


def read_internal_bytes(path, limit=MAX_FILE_BYTES):
    """Bytes of a fixed file the GUI reads for itself and never serves (audit G2-1: the About
    drafts, <code root>/10_DOCS/PROJECT_ABOUT.json). `path` is <base>/<folder>/<name>, where <base>
    is the engine's own resolved code root, whatever its folder is called (A1-06: never checked as
    an AITOOLS project name). It gets the same checks as a document (no link at the base, the folder
    or the file, containment under the base's real parent, the after-open handle check) but its
    folder is NOT added to ALLOWED, so no request can name it. Raises Refused (Missing, TooLarge)."""
    p = Path(path)
    name, folder, base, root = p.name, p.parent.name, p.parent.parent.name, p.parent.parent.parent
    if not p.is_absolute() or ".." in p.parts or not base or base == ".":
        raise Refused("the internal file path is not plain")
    if not plain_name(folder):
        raise Refused("folder not allowed")
    return _read_checked(root, base, folder, name, limit, top=_engine_dir)


def _read_checked(root, pid, folder, name, limit, top=project_dir):
    p, before = _doc_path(root, pid, folder, name, limit, top=top, with_stat=True)
    identity = _document_identity(before)
    want = expected_path(root, pid, folder, name)
    with _open(p) as f:
        opened_ctime = None
        def recheck():
            nonlocal opened_ctime
            got = _handle_path(f)
            if os.name == "nt" and got is None:
                raise Refused("the opened file's location could not be read")
            if got is not None and not _same(got, want):
                raise Refused("%s moved outside its folder while it was being opened" % name)
            try:
                opened = os.fstat(f.fileno())
            except OSError:
                raise Refused("document identity could not be established")
            _, current = _doc_path(root, pid, folder, name, limit, top=top, with_stat=True)
            # Windows lstat and fstat can report different ctime semantics. Compare each
            # source with itself; file ID, link count, size and mtime must agree across both.
            if (_document_identity(opened) != identity or _document_identity(current) != identity
                    or current.st_ctime_ns != before.st_ctime_ns
                    or (opened_ctime is not None and opened.st_ctime_ns != opened_ctime)):
                raise Refused("%s changed while it was being opened" % name)
            opened_ctime = opened.st_ctime_ns
        recheck()
        raw = f.read(limit + 1)
        recheck()  # never return bytes from a detected replacement, mutation or new hard link
    if len(raw) > limit:
        raise TooLarge("%s is larger than %d KB" % (name, limit // 1024))
    return raw


def read_text(root, pid, folder, name, limit=MAX_FILE_BYTES):
    """Text of a permitted document: utf-8-sig, CRLF -> LF. Raises Refused."""
    raw = read_bytes(root, pid, folder, name, limit)
    return raw.decode("utf-8-sig", errors="replace").replace("\r\n", "\n").replace("\r", "\n")


# CJ D54: broader ordinary project reads have a separate boundary. Document-serving routes
# keep ALLOWED unchanged. Hidden stores, credentials, links and multiply linked files stay out.
CONTENT_EXT={'.md','.txt','.py','.js','.ts','.tsx','.jsx','.html','.css','.json','.toml','.yaml','.yml','.xml','.csv','.ps1','.sql','.ini','.cfg','.rst','.c','.cpp','.h','.cs','.go','.rs','.bat'}
CONTENT_DENY={'999_pcarchive','credentials','credential','secrets','secret','tokens','token','certificates','certs','node_modules','__pycache__'}


def content_path(root,pid,parts):
    if pid.casefold()=='999_pcarchive':raise Refused('archive is excluded')
    p=project_dir(root,pid)
    for part in parts:
        if not plain_name(part) or part.casefold() in CONTENT_DENY or any(s in part.casefold() for s in ('credential','secret','password','token','private_key')):
            raise Refused('protected content')
        p=p/part
        st=_lstat(p,'content')
        if is_link(st) or not _same(os.path.realpath(p),p):raise Refused('linked content')
        if stat.S_ISREG(st.st_mode) and st.st_nlink!=1:raise Refused('multiply linked content')
    return p


def read_content(root,pid,parts,limit=MAX_FILE_BYTES):
    if not parts:raise Refused('pick a file')
    p=content_path(root,pid,parts)
    st=_lstat(p,'content')
    if not stat.S_ISREG(st.st_mode) or p.suffix.casefold() not in CONTENT_EXT:raise Refused('not ordinary text')
    with _open(p) as f:
        opened=os.fstat(f.fileno());got=_handle_path(f)
        if opened.st_nlink!=1 or (opened.st_dev,opened.st_ino)!=(st.st_dev,st.st_ino) or (got is not None and not _same(got,p)):
            raise Refused('content changed while opening')
        content_path(root,pid,parts)
        raw=f.read(limit+1)
    if len(raw)>limit:raise TooLarge('content too large')
    if b'\x00' in raw:raise Refused('binary content')
    return raw.decode('utf-8-sig',errors='replace').replace('\r\n','\n')
