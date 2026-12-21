import dataclasses,hashlib,json,os,sqlite3,tempfile,unittest,zipfile
from pathlib import Path
from engine_support import temp_home
from jarvis_engine.config import BackupConfig
from jarvis_engine import db
from jarvis_gui.runtime import RuntimeView


def bundle_bytes(database):
    files={"jarvis.db":database,"config/default_config.json":b"{}","config/registry.json":b"{}"}
    info={"format":"jarvis-backup/1","created":"2026-11-09T00:00:00+00:00","schema":db.SCHEMA_VERSION,"release":"fixture","files":{k:hashlib.sha256(v).hexdigest() for k,v in files.items()}}
    import io
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        for k,v in files.items():z.writestr(k,v)
        z.writestr("BACKUP.json",json.dumps(info))
    return out.getvalue()


class BackupCenterTests(unittest.TestCase):
    def setUp(self):
        self.fx=temp_home();self.base,self.home,self.volumes=self.fx.__enter__();self.target=tempfile.TemporaryDirectory(prefix="jarvis-backup-fixture-");self.folder=Path(self.target.name)
        with db.Store(self.home,self.base,self.volumes).connect() as c:
            mem=sqlite3.connect(":memory:");c.backup(mem);self.database=mem.serialize();mem.close()
        cfg=__import__("jarvis_engine.config",fromlist=["load"]).load();cfg=dataclasses.replace(cfg,backup=BackupConfig(local_dir=str(self.folder),keep=14,offsite_dir=None))
        self.view=RuntimeView(self.home,self.base,self.volumes,cfg=cfg)
        self.name="jarvis-backup-20261109-000000.jvbk";self.original=b"fake encrypted fixture; decrypted only by injected fake provider"
        (self.folder/self.name).write_bytes(self.original);self.bundle=bundle_bytes(self.database)
        self.view._backup_key_reader=lambda:"fixture-key-not-secret"
        def fake_crypt(mode,src,dst,key):
            self.assertEqual(mode,"decrypt");self.assertEqual(key,"fixture-key-not-secret");Path(dst).write_bytes(self.bundle)
        self.view._backup_crypt=fake_crypt
    def tearDown(self):self.view.close();self.target.cleanup();self.fx.__exit__(None,None,None)
    def test_verify_is_read_only_and_restore_preview_is_not_executed(self):
        before=(self.folder/self.name).read_bytes();initial=self.view.backup_center();self.assertEqual(initial["restore_points"][0]["state"],"unverified")
        verified=self.view.backup_center({"action":"verify","name":self.name});self.assertEqual(verified["verification"]["state"],"verified",verified["verification"]);self.assertEqual(verified["verification"]["schema"],db.SCHEMA_VERSION)
        preview=self.view.backup_center({"action":"restore_command","name":self.name})["restore_preview"]
        self.assertIn("restore-jarvis.ps1",preview["command"]);self.assertFalse(preview["executed"]);self.assertIn("database",preview["contents"])
        self.assertEqual((self.folder/self.name).read_bytes(),before)
        self.assertFalse(list(Path(self.home).glob("backup-verify-*")))
    def test_tampered_member_hash_refuses_verification(self):
        import io
        bad=io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(self.bundle)) as src,zipfile.ZipFile(bad,"w") as dst:
            for info in src.infolist():dst.writestr(info.filename,b"corrupt" if info.filename=="config/registry.json" else src.read(info.filename))
        from jarvis_engine import backup_state
        with tempfile.NamedTemporaryFile(suffix=".zip",delete=False) as f:f.write(bad.getvalue());p=f.name
        try:
            with self.assertRaises(ValueError):backup_state.inspect_bundle(p,str(Path(p).with_suffix('.db')))
        finally:os.unlink(p)

if __name__=="__main__":unittest.main()
