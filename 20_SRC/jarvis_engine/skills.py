"""The skills library and its import quarantine (D5; D33 part 5; 10_DOCS/FULLRUN_DESIGN.md part 5).

A skill is an agentskills.io-style folder (SKILL.md with `name` and `description` front matter, plus
files; the format's finer rules are UNVERIFIED). import_source() reads ONE local folder or .zip
(no git, no network), checks every name, link, size and the zip's expansion, and copies the files
INTO THE GUARDED DATABASE (nothing is unpacked on disk), with a SHA-256 per file and a tree hash.
Every import lands QUARANTINED, with a static scan's findings (scripts, executables, network use,
program starts). Only CJ enables a skill, bound to the tree hash he reviewed; any content change
puts it back in quarantine. Skills are NEVER executed: nothing here (or anywhere) runs their files.
"""
import datetime as dt
import hashlib
import json
import os
import re
import stat
import zipfile

from .db import CJ_ACTORS

MAX_FILES = 500
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_TOTAL_BYTES = 10 * 1024 * 1024
MAX_DEPTH = 8
MAX_RATIO = 100
_LOCAL_PATH = re.compile(r'^[A-Za-z]:\\[^\x00-\x1f<>"|?*]{1,240}$')
_PART = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9 _.()+-]{0,99}$")
_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
SCRIPT_EXT = (".py", ".ps1", ".psm1", ".sh", ".bat", ".cmd", ".js", ".vbs", ".exe", ".dll", ".msi", ".com", ".scr",
              ".jar")
NETWORK = re.compile(r"https?://|\burllib\b|\brequests\.|\bfetch\(|\bcurl\b|\bwget\b|Invoke-WebRequest|Invoke-RestMethod|"
                     r"\bsocket\b", re.I)
EXECUTION = re.compile(r"\bsubprocess\b|\bos\.system\b|\beval\(|\bexec\(|Start-Process|-EncodedCommand|\bInvoke-Expression\b",
                       re.I)


class SkillRefused(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def _is_link(st):
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & 0x400)


def check_source(path):
    if not isinstance(path, str) or not _LOCAL_PATH.match(path) or ".." in re.split(r"[\\/]+", path):
        raise SkillRefused("not_a_local_path")
    cur = path[:3]
    st = None
    for part in [p for p in re.split(r"[\\/]+", path[3:]) if p]:
        cur = os.path.join(cur, part)
        try:
            st = os.lstat(cur)
        except OSError:
            raise SkillRefused("missing")
        if _is_link(st):
            raise SkillRefused("link")
    if st is None:
        raise SkillRefused("not_a_local_path")
    if stat.S_ISDIR(st.st_mode):
        return "folder"
    if stat.S_ISREG(st.st_mode) and path.lower().endswith(".zip"):
        return "zip"
    raise SkillRefused("not_a_folder_or_zip")


def _rel_ok(rel):
    parts = rel.split("/")
    return (0 < len(parts) <= MAX_DEPTH + 1 and all(_PART.match(p) and p not in (".", "..") for p in parts))


def read_folder(root):
    """{relative path: bytes}. Any link or reparse point inside, or any limit passed, refuses."""
    files, total = {}, 0
    for dirpath, dirs, names in os.walk(root, followlinks=False):
        for d in list(dirs):
            if _is_link(os.lstat(os.path.join(dirpath, d))):
                raise SkillRefused("link")
        for n in names:
            full = os.path.join(dirpath, n)
            st = os.lstat(full)
            if _is_link(st) or not stat.S_ISREG(st.st_mode):
                raise SkillRefused("link")
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            if not _rel_ok(rel):
                raise SkillRefused("bad_name")
            if st.st_size > MAX_FILE_BYTES:
                raise SkillRefused("file_too_big")
            total += st.st_size
            if total > MAX_TOTAL_BYTES or len(files) >= MAX_FILES:
                raise SkillRefused("too_big")
            with open(full, "rb") as f:
                data = f.read(MAX_FILE_BYTES + 1)
            if len(data) > MAX_FILE_BYTES:
                raise SkillRefused("file_too_big")
            files[rel] = data
    return files


def read_zip(path):
    """{relative path: bytes} from a .zip, every entry name and size checked before it is read."""
    files, total = {}, 0
    try:
        z = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError):
        raise SkillRefused("bad_zip")
    with z:
        infos = z.infolist()
        if len(infos) > MAX_FILES * 2:
            raise SkillRefused("too_big")
        for info in infos:
            name = info.filename
            if info.is_dir():
                continue
            if (info.external_attr >> 16) & 0o170000 == 0o120000:  # a link entry
                raise SkillRefused("link")
            if "\\" in name or ":" in name or name.startswith("/") or not _rel_ok(name):
                raise SkillRefused("bad_name")
            if name in files:
                raise SkillRefused("bad_name")
            if info.file_size > MAX_FILE_BYTES:
                raise SkillRefused("file_too_big")
            if info.compress_size and info.file_size / max(1, info.compress_size) > MAX_RATIO:
                raise SkillRefused("zip_bomb")
            total += info.file_size
            if total > MAX_TOTAL_BYTES or len(files) >= MAX_FILES:
                raise SkillRefused("too_big")
            with z.open(info) as f:
                data = f.read(MAX_FILE_BYTES + 1)
            if len(data) > MAX_FILE_BYTES or len(data) != info.file_size:  # the header lied
                raise SkillRefused("zip_bomb")
            files[name] = data
    return files


def _strip_top(files):
    """A zip or folder with everything inside one top folder: that folder becomes the root."""
    tops = {p.split("/")[0] for p in files}
    if len(tops) == 1 and all("/" in p for p in files):
        top = tops.pop() + "/"
        return {p[len(top):]: d for p, d in files.items()}
    return files


def front_matter(text):
    """(name, description) from SKILL.md's front matter (simple `key: value` lines)."""
    m = re.match(r"\A---\s*\n(.*?)\n---\s*(\n|\Z)", text, re.S)
    if not m:
        raise SkillRefused("no_front_matter")
    fields = {}
    for line in m.group(1).splitlines():
        k, sep, v = line.partition(":")
        if sep:
            value=v.strip()
            if value.startswith('"'):
                try:value=json.loads(value)
                except ValueError:raise SkillRefused('bad_front_matter')
            else:value=value.strip("'")
            fields[k.strip().lower()] = value
    name, desc = fields.get("name", ""), fields.get("description", "")
    if not _NAME.match(name):
        raise SkillRefused("bad_skill_name")
    if not (0 < len(desc) <= 1024 and desc.isprintable()):
        raise SkillRefused("bad_description")
    return name, desc


def tree_hash(files):
    h = hashlib.sha256()
    for p in sorted(files):
        data = files[p]
        h.update(p.encode("utf-8") + b"\0" + str(len(data)).encode() + b"\0" + data)
    return h.hexdigest()


def scan(files):
    """{finding: [files]}: what CJ should look at before enabling. Never runs anything."""
    out = {}

    def add(kind, path):
        out.setdefault(kind, [])
        if path not in out[kind]:
            out[kind].append(path)
    for p, data in sorted(files.items()):
        if p.lower().endswith(SCRIPT_EXT):
            add("script_or_program_file", p)
        if data[:2] == b"MZ" or data[:4] == b"\x7fELF":
            add("executable_content", p)
        text = data.decode("utf-8", errors="replace")
        if NETWORK.search(text):
            add("network_use", p)
        if EXECUTION.search(text):
            add("starts_programs_or_evaluates_code", p)
    return out


def import_source(conn, log, path, actor="cj_cli"):
    """Import one local skill folder or zip into quarantine. Returns (name, state, findings)."""
    if actor not in CJ_ACTORS:
        raise SkillRefused("not_cj")
    kind = check_source(path)
    files = _strip_top(read_folder(path) if kind == "folder" else read_zip(path))
    return _store_files(conn,log,path,files,actor)


def create_text(conn,log,name,description,instructions,license_text,actor):
    """Original text-only Agent Skills subset. Activation still requires exact-hash CJ review."""
    if actor not in CJ_ACTORS:raise SkillRefused('not_cj')
    if not isinstance(name,str) or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*',name) or len(name)>64:raise SkillRefused('bad_skill_name')
    if not isinstance(description,str) or not 1<=len(description)<=1024 or not description.isprintable():raise SkillRefused('bad_description')
    if not isinstance(instructions,str) or not instructions.strip() or len(instructions)>20000 or not isinstance(license_text,str) or len(license_text)>200 or '\n' in license_text:raise SkillRefused('bad_skill_text')
    if conn.execute('SELECT 1 FROM skill WHERE name=?',(name,)).fetchone():raise SkillRefused('name_exists')
    text='---\nname: '+name+'\ndescription: '+json.dumps(description,ensure_ascii=False)+'\n'
    if license_text:text+='license: '+json.dumps(license_text,ensure_ascii=False)+'\n'
    text+='---\n\n'+instructions+'\n'
    return _store_files(conn,log,'app-created',{'SKILL.md':text.encode('utf-8')},actor,create_only=True)


def _store_files(conn,log,path,files,actor,create_only=False):
    if "SKILL.md" not in files:
        raise SkillRefused("no_skill_md")
    name, desc = front_matter(files["SKILL.md"].decode("utf-8", errors="replace"))
    tree, findings = tree_hash(files), scan(files)
    conn.execute("BEGIN IMMEDIATE")
    try:
        row = conn.execute("SELECT id, tree_sha256 FROM skill WHERE name = ?", (name,)).fetchone()
        if create_only and row:raise SkillRefused('name_exists')
        if row and row[1] == tree:
            conn.execute("COMMIT")
            return name, "unchanged", findings
        now, size = _now(), sum(len(d) for d in files.values())
        if row:  # new content for a known skill: back to quarantine (the reviewed hash no longer matches)
            sid = row[0]
            conn.execute("DELETE FROM skill_file WHERE skill_id = ?", (sid,))
            conn.execute("UPDATE skill SET description = ?, source = ?, tree_sha256 = ?, findings = ?, state = 'quarantined', "
                         "imported_ts = ?, files = ?, bytes = ? WHERE id = ?",
                         (desc, os.path.basename(path), tree, json.dumps(findings), now, len(files), size, sid))
            code = "skill_requarantined"
        else:
            sid = conn.execute("INSERT INTO skill (name, description, source, tree_sha256, findings, imported_ts, files, bytes) "
                               "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (name, desc, os.path.basename(path), tree,
                                                                    json.dumps(findings), now, len(files), size)).lastrowid
            code = "skill_quarantined"
        conn.executemany("INSERT INTO skill_file (skill_id, path, sha256, size, content) VALUES (?, ?, ?, ?, ?)",
                         [(sid, p, hashlib.sha256(d).hexdigest(), len(d), d) for p, d in sorted(files.items())])
        log.write("approval", "jarvis", actor, code=code, detail="skill=%s" % name[:40], count=sid)
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return name, "quarantined", findings


def stored_hash(conn, sid):
    return tree_hash({p: bytes(c) for p, c in conn.execute("SELECT path, content FROM skill_file WHERE skill_id = ?",
                                                          (sid,))})


def recheck(conn, log):
    """Recompute every enabled skill's tree hash from its stored files; a mismatch goes back to
    quarantine (logged). Returns how many were re-quarantined."""
    n = 0
    for sid, name, tree, reviewed in conn.execute("SELECT id, name, tree_sha256, reviewed_sha256 FROM skill WHERE state = "
                                                  "'enabled'").fetchall():
        now_hash = stored_hash(conn, sid)
        if now_hash != tree or now_hash != reviewed:
            conn.execute("UPDATE skill SET state = 'quarantined', tree_sha256 = ? WHERE id = ?", (now_hash, sid))
            log.write("approval", "jarvis", "core", code="skill_requarantined", detail="skill=%s,changed" % name[:30],
                      count=sid)
            n += 1
    return n


SKILL_KEYS = ("id", "name", "description", "source", "tree_sha256", "reviewed_sha256", "findings", "state",
              "imported_ts", "decided_by", "decided_ts", "files", "bytes")


def listing(conn, log=None):
    if log is not None:
        recheck(conn, log)
    out = []
    for r in conn.execute("SELECT %s FROM skill ORDER BY name" % ", ".join(SKILL_KEYS)):
        d = dict(zip(SKILL_KEYS, r))
        d["findings"] = json.loads(d["findings"])
        d["check_code"] = d["tree_sha256"][:12]
        out.append(d)
    return out


def skill_md(conn, name):
    """The SKILL.md text (for showing as text only), or None."""
    r = conn.execute("SELECT f.content FROM skill_file f JOIN skill s ON s.id = f.skill_id WHERE s.name = ? AND "
                     "f.path = 'SKILL.md'", (name,)).fetchone()
    return bytes(r[0]).decode("utf-8", errors="replace")[:100000] if r else None


def decide(conn, log, name, action, presented, actor):
    """CJ enables (bound to the tree hash he was shown) or disables a skill. Returns the new state."""
    if actor not in CJ_ACTORS:
        raise SkillRefused("not_cj")
    if action not in ("enable", "disable"):
        raise SkillRefused("bad_action")
    conn.execute("BEGIN IMMEDIATE")
    try:
        r = conn.execute("SELECT id, tree_sha256, state FROM skill WHERE name = ?", (name,)).fetchone()
        err = None
        if r is None:
            err = "not_found"
        elif action == "enable":
            stored = stored_hash(conn, r[0])
            ok_code = isinstance(presented, str) and len(presented) in (12, 64) and r[1].startswith(presented.lower())
            if stored != r[1] or not ok_code:
                err = "changed"
        if err:
            log.write("approval", "jarvis", actor, code="skill_refused_" + err, detail="skill=%s" % str(name)[:40])
            conn.execute("COMMIT")
            raise SkillRefused(err)
        if action == "enable":
            conn.execute("UPDATE skill SET state = 'enabled', reviewed_sha256 = tree_sha256, decided_by = ?, decided_ts = ? "
                         "WHERE id = ?", (actor, _now(), r[0]))
        else:
            conn.execute("UPDATE skill SET state = 'disabled', decided_by = ?, decided_ts = ? WHERE id = ?",
                         (actor, _now(), r[0]))
        log.write("approval", "jarvis", actor, code="skill_" + action + "d", detail="skill=%s" % name[:40], count=r[0])
        conn.execute("COMMIT")
        return "enabled" if action == "enable" else "disabled"
    except SkillRefused:
        raise
    except BaseException:
        conn.execute("ROLLBACK")
        raise
