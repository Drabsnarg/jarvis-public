"""Provider keys in Windows Credential Manager (D9, D21, D25 #5-6), stdlib ctypes only.

- Targets: "Jarvis/provider/<id>"; the blob is the key's UTF-8 bytes (at most MAX_BLOB bytes).
- Keys go IN only through CJ's no-echo script 30_SCRIPTS\\set-provider-key.ps1. From Python, the
  backend writes and deletes nothing but "JarvisTest:" probe entries (credprobe.py).
- KeyStore.present() says yes or no and never returns the value. KeyStore.read() is for the
  provider wrapper only (a test checks that no other module calls it).
- Fail closed: no Credential Manager (not Windows), or any error other than "not found", raises
  KeyStoreUnavailable, and the wrapper then refuses every keyed provider for that call. There is no
  fallback to environment variables, .env or files.
- The ctypes copy of a blob is zeroed before CredFree. A Python str cannot be wiped; the key lives
  in the wrapper for one attempt (a known limit).
UNVERIFIED until CJ runs 30_SCRIPTS\\probe-credential-store.ps1: the real API calls.
"""
import ctypes
import re

TARGET_PREFIX = "Jarvis/provider/"
TEST_PREFIX = "JarvisTest:"
MAX_BLOB = 2560          # CRED_MAX_CREDENTIAL_BLOB_SIZE (5 * 512), UNVERIFIED
CRED_TYPE_GENERIC = 1
CRED_PERSIST_LOCAL_MACHINE = 2
ERROR_NOT_FOUND = 1168
_ID = re.compile(r"^[a-z][a-z0-9_-]{0,31}$")


class KeyStoreUnavailable(Exception):
    """Credential Manager cannot be used right now. Carries only an error number, never a value."""


class WinCredBackend:
    """advapi32 Cred* calls. read() returns bytes or None (not found); anything else raises."""

    def __init__(self):
        self._api = None

    def _advapi(self):
        if self._api is not None:
            return self._api
        if not hasattr(ctypes, "WinDLL"):
            raise KeyStoreUnavailable("not Windows")
        from ctypes import wintypes

        class FILETIME(ctypes.Structure):
            _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]

        class CREDENTIALW(ctypes.Structure):
            _fields_ = [("Flags", wintypes.DWORD), ("Type", wintypes.DWORD), ("TargetName", wintypes.LPWSTR),
                        ("Comment", wintypes.LPWSTR), ("LastWritten", FILETIME),
                        ("CredentialBlobSize", wintypes.DWORD), ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
                        ("Persist", wintypes.DWORD), ("AttributeCount", wintypes.DWORD), ("Attributes", ctypes.c_void_p),
                        ("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR)]

        try:
            a = ctypes.WinDLL("advapi32", use_last_error=True)
        except OSError:
            raise KeyStoreUnavailable("advapi32 not available") from None
        a.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                ctypes.POINTER(ctypes.POINTER(CREDENTIALW))]
        a.CredReadW.restype = wintypes.BOOL
        a.CredWriteW.argtypes = [ctypes.POINTER(CREDENTIALW), wintypes.DWORD]
        a.CredWriteW.restype = wintypes.BOOL
        a.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        a.CredDeleteW.restype = wintypes.BOOL
        a.CredFree.argtypes = [ctypes.c_void_p]
        a.CredFree.restype = None
        self._api = (a, CREDENTIALW)
        return self._api

    def read(self, target):
        a, CREDENTIALW = self._advapi()
        pcred = ctypes.POINTER(CREDENTIALW)()
        if not a.CredReadW(target, CRED_TYPE_GENERIC, 0, ctypes.byref(pcred)):
            err = ctypes.get_last_error()
            if err == ERROR_NOT_FOUND:
                return None
            raise KeyStoreUnavailable("CredReadW error %d" % err)
        try:
            size = pcred.contents.CredentialBlobSize
            if size > MAX_BLOB:
                raise KeyStoreUnavailable("blob too large")
            blob = pcred.contents.CredentialBlob
            data = ctypes.string_at(blob, size) if size else b""
            if size:
                ctypes.memset(blob, 0, size)
            return data
        finally:
            a.CredFree(pcred)

    def _test_target(self, target):
        if not (isinstance(target, str) and target.startswith(TEST_PREFIX) and len(target) <= 128):
            raise KeyStoreUnavailable("Python writes and deletes only %s probe entries" % TEST_PREFIX)

    def write(self, target, blob):
        """Probe use only (JarvisTest:). Real keys are written by set-provider-key.ps1."""
        self._test_target(target)
        return self._write_credential(target, blob, "jarvis-probe")

    def _write_credential(self, target, blob, username):
        if not isinstance(blob, (bytes, bytearray)) or not 0 < len(blob) <= MAX_BLOB:
            raise KeyStoreUnavailable("blob size not allowed")
        a, CREDENTIALW = self._advapi()
        buf = (ctypes.c_ubyte * len(blob)).from_buffer_copy(bytes(blob))
        cred = CREDENTIALW()
        cred.Type = CRED_TYPE_GENERIC
        cred.TargetName = target
        cred.CredentialBlobSize = len(blob)
        cred.CredentialBlob = ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte))
        cred.Persist = CRED_PERSIST_LOCAL_MACHINE
        cred.UserName = username
        try:
            if not a.CredWriteW(ctypes.byref(cred), 0):
                raise KeyStoreUnavailable("CredWriteW error %d" % ctypes.get_last_error())
        finally:
            ctypes.memset(buf, 0, len(blob))

    def write_application(self, target, blob):
        """Store app-owned secrets only under the fixed Gmail or provider namespace."""
        if not (isinstance(target, str) and re.fullmatch(r"Jarvis/(?:gmail/(?:[a-f0-9]{32}/(?:client|tokens|calendar)|oauth/[a-f0-9]{64})|provider/[a-f0-9]{32})", target)):
            raise KeyStoreUnavailable("application credential target is not allowed")
        return self._write_credential(target, blob, "jarvis")

    def delete(self, target):
        """Probe use only (JarvisTest:). True if deleted, False if it was not there."""
        self._test_target(target)
        a, _ = self._advapi()
        if a.CredDeleteW(target, CRED_TYPE_GENERIC, 0):
            return True
        err = ctypes.get_last_error()
        if err == ERROR_NOT_FOUND:
            return False
        raise KeyStoreUnavailable("CredDeleteW error %d" % err)

    def delete_application(self, target):
        if not (isinstance(target, str) and re.fullmatch(r"Jarvis/(?:gmail/(?:[a-f0-9]{32}/(?:client|tokens|calendar)|oauth/[a-f0-9]{64})|provider/[a-f0-9]{32})", target)):
            raise KeyStoreUnavailable("application credential target is not allowed")
        a, _ = self._advapi()
        if a.CredDeleteW(target, CRED_TYPE_GENERIC, 0):
            return True
        err = ctypes.get_last_error()
        if err == ERROR_NOT_FOUND:
            return False
        raise KeyStoreUnavailable("CredDeleteW error %d" % err)


ALERT_PREFIX = "Jarvis/alert/"
ALERT_SECRETS = ("email", "gmail_app_password", "ntfy_topic", "healthchecks_url")


class AlertSecrets:
    """The four alert secrets (STEP4_DESIGN section 3), written only by CJ's no-echo script
    30_SCRIPTS\\set-alert-secrets.ps1: CJ's own address, the Gmail app password, the ntfy topic and
    the Healthchecks URL. present() for anyone (never the value); read() only for channels.py (a
    test checks that). Read per send, never cached. Fail closed exactly as KeyStore."""

    def __init__(self, backend=None):
        self.backend = backend if backend is not None else WinCredBackend()

    def __repr__(self):
        return "AlertSecrets(%s)" % type(self.backend).__name__

    @staticmethod
    def target(name):
        if name not in ALERT_SECRETS:
            raise KeyStoreUnavailable("unknown alert secret")
        return ALERT_PREFIX + name

    def present(self, name):
        return bool(self.backend.read(self.target(name)))

    def read(self, name):
        """The value as text, or None. Only jarvis_engine.channels calls this."""
        blob = self.backend.read(self.target(name))
        if not blob:
            return None
        try:
            return bytes(blob).decode("utf-8").strip()
        except UnicodeDecodeError:
            raise KeyStoreUnavailable("stored value is not UTF-8") from None


BACKUP_KEY_TARGET = "Jarvis/backup/key"


class BackupKey:
    """The backup key (D30): 32 random bytes, base64, written only by CJ's
    30_SCRIPTS\\set-backup-key.ps1 (which shows it once as the recovery key). present() for anyone;
    read() only for jarvis_engine.backup (a test checks that), per run, never cached or logged.
    Fail closed exactly as KeyStore: no key, a malformed key or no Credential Manager -> no backup."""

    def __init__(self, backend=None):
        self.backend = backend if backend is not None else WinCredBackend()

    def __repr__(self):
        return "BackupKey(%s)" % type(self.backend).__name__

    def present(self):
        return bool(self.backend.read(BACKUP_KEY_TARGET))

    def read(self):
        """The key as base64 text (exactly 32 bytes when decoded), or None if there is none."""
        import base64
        import binascii
        blob = self.backend.read(BACKUP_KEY_TARGET)
        if not blob:
            return None
        try:
            text = bytes(blob).decode("ascii").strip()
            if len(base64.b64decode(text, validate=True)) != 32:
                raise ValueError
        except (UnicodeDecodeError, ValueError, binascii.Error):
            raise KeyStoreUnavailable("the stored backup key is not 32 bytes of base64") from None
        return text


class KeyStore:
    """The engine's view of the keys: present() for anyone, read() for the wrapper only."""

    def __init__(self, backend=None):
        self.backend = backend if backend is not None else WinCredBackend()

    def __repr__(self):
        return "KeyStore(%s)" % type(self.backend).__name__

    @staticmethod
    def target(provider_id):
        if not isinstance(provider_id, str) or not _ID.match(provider_id):
            raise KeyStoreUnavailable("bad provider id")
        return TARGET_PREFIX + provider_id

    def present(self, provider_id):
        blob = self.backend.read(self.target(provider_id))
        return bool(blob)

    def read(self, provider_id):
        """The key as text, or None. Only jarvis_engine.wrapper calls this."""
        blob = self.backend.read(self.target(provider_id))
        if not blob:
            return None
        try:
            return bytes(blob).decode("utf-8")
        except UnicodeDecodeError:
            raise KeyStoreUnavailable("stored key is not UTF-8") from None
