"""Offline encrypted-backup restore companion; invoked by jarvis-backup-lib.ps1 only.

No service, credential, certificate, network or process operations. The PowerShell caller
stops all owned DB holders first. Existing release DB restore is reused without modification.
"""
import argparse
import os
from pathlib import Path
import sys
import datetime as dt
import uuid

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'20_SRC'))
sys.path.insert(0,str(Path(__file__).resolve().parent))
from jarvis_engine import backup_state, dataroot
import jarvis_release


def deployment_snapshot(backup_file,root,resolver):
    """Local predeploy companion, protected like the existing plaintext DB snapshot.

    Never uploaded/offsite. Account payloads are already opaque; no credential store is read.
    A matching file tree is necessary when downgrading to old version-number allocation.
    """
    from jarvis_engine import backup
    parent=dataroot.check(os.path.dirname(backup_file),root,resolver);leaf=os.path.basename(backup_file)
    backup_file=os.path.join(parent,leaf)
    dataroot.check_entries(parent,[leaf,leaf+'.manager.zip'],root,resolver)
    if os.path.lexists(backup_file+'.manager.zip'):raise ValueError('Deployment snapshot already exists')
    ok,version=jarvis_release.schema(backup_file)
    if ok!='ok' or not version:raise ValueError('Deployment database snapshot invalid')
    work=dataroot.ensure_dir(root,'deploy-snap-'+uuid.uuid4().hex[:16],root,resolver)
    bundle=backup.make_bundle(work,backup_file,version,str(Path(__file__).resolve().parents[1]/'20_SRC'),'',dt.datetime.now(dt.timezone.utc),os.path.join(root,'home'),root,resolver)
    dataroot.check_entries(work,['bundle.zip'],root,resolver)
    dataroot.check_entries(parent,[leaf+'.manager.zip'],root,resolver)
    os.rename(bundle,backup_file+'.manager.zip');os.rmdir(work)
    return backup_file+'.manager.zip'


def deployment_restore(backup_file,root,tag,resolver,wait=30):
    """Restore the matching file tree AND DB; retain post-upgrade state instead of deleting it."""
    parent=dataroot.check(os.path.dirname(backup_file),root,resolver)
    backup_file=os.path.join(parent,os.path.basename(backup_file));leaf=os.path.basename(backup_file)+'.manager.zip'
    dataroot.check_entries(parent,[leaf],root,resolver)
    work=dataroot.ensure_dir(root,'deploy-restore-'+uuid.uuid4().hex[:16],root,resolver)
    fmt=backup_state.unpack(backup_file+'.manager.zip',work,root,resolver)
    if fmt!='jarvis-backup/2':raise ValueError('Full deployment snapshot required')
    path=os.path.join(work,'jarvis.db');home=os.path.join(root,'home')
    backup_state.safe_database(path,os.path.join(work,'manager'),root,resolver)
    return backup_state.restore_files(home,work,root,resolver,lambda:jarvis_release.restore_db(home,path,tag,os.path.join(root,'backups'),root,resolver,wait_s=wait))


def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=('unpack','restore','deployment-snapshot','deployment-restore'))
    p.add_argument('--root',required=True);p.add_argument('--work')
    p.add_argument('--backup')
    p.add_argument('--bundle');p.add_argument('--tag');p.add_argument('--wait',type=float,default=30)
    a=p.parse_args();resolver=dataroot.WindowsVolumes()
    root=dataroot.check(a.root,a.root,resolver)
    if a.action=='deployment-snapshot':
        print('SNAPSHOT '+deployment_snapshot(a.backup,root,resolver));return
    if a.action=='deployment-restore':
        keep,version=deployment_restore(a.backup,root,a.tag,resolver,a.wait)
        print('RESTORED ok %s (failed set kept in %s)'%(version,keep));return
    work=dataroot.check(a.work,root,resolver)
    if a.action=='unpack':
        fmt=backup_state.unpack(a.bundle,work,root,resolver)
        path=os.path.join(work,'jarvis.db')
        backup_state.safe_database(path,os.path.join(work,'manager') if fmt=='jarvis-backup/2' else None,root,resolver)
        ok,version=jarvis_release.schema(path)
        if ok!='ok' or not version:raise ValueError('Backup database refused')
        print('UNPACKED ok '+str(version))
    else:
        home=os.path.join(root,'home')
        def database():
            return jarvis_release.restore_db(home,os.path.join(work,'jarvis.db'),a.tag,
                os.path.join(root,'backups'),root,resolver,wait_s=a.wait)
        keep,version=backup_state.restore_files(home,work,root,resolver,database)
        print('RESTORED ok %s (failed set kept in %s)'%(version,keep))


if __name__=='__main__':
    try:main()
    except jarvis_release.Refused as error:
        # The existing release tool supplies fixed operational diagnostics (including
        # the holder's name/PID), never imported content or credential values.
        print('REFUSED: '+str(error));sys.exit(1)
    except Exception as error:
        # Fixed reason, never print imported file contents or credentials.
        print('REFUSED manager restore ('+type(error).__name__+'); inspect retained recovery state')
        sys.exit(1)
