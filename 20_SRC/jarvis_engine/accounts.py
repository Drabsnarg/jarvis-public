"""Multiple Google account configurations and scoped, single-use PKCE connection boundary.

The production Gmail connector injects a Credential Manager vault and fixed Google token exchange.
Nothing imports Credential Manager or signs in by saving settings.
"""
import base64
import hashlib
import json
import secrets
import time
import uuid
from urllib.parse import urlencode,urlsplit
from . import availability,secretscan

SCOPES={'read':'https://www.googleapis.com/auth/gmail.modify',
        # Calendar events only (view and change events; never full calendar administration).
        # Granted INCREMENTALLY: its own Connect Calendar consent, separate from Gmail's.
        'calendar':'https://www.googleapis.com/auth/calendar.events',
        'send':'https://www.googleapis.com/auth/gmail.send',
        'drive_backup':'https://www.googleapis.com/auth/drive.file'}


def listing(conn):
    return [dict(id=r[0],label=r[1],provider='google',client_id=r[2],permissions=json.loads(r[3]),revision=r[4],status=r[5],
                 connection='Pending: secure token vault and OAuth exchange adapter are unconfigured.')
            for r in conn.execute('SELECT id,label,client_id,permissions,revision,status FROM connected_account ORDER BY rowid')]


@availability.atomic
def save(conn,log,values,actor,*,vault=None):
    availability._cj(actor)
    if not isinstance(values,dict) or set(values)!={'id','label','client_id','permissions','revision'}:raise ValueError('Exact account fields required')
    if not isinstance(values['label'],str) or not 1<=len(values['label'])<=80 or not values['label'].isprintable():raise ValueError('Account label required')
    client=values['client_id']
    if not isinstance(client,str) or len(client)>256 or (client and (not client.endswith('.apps.googleusercontent.com') or any(c.isspace() for c in client))):raise ValueError('Google Desktop client ID required')
    permissions=values['permissions']
    if not isinstance(permissions,dict) or set(permissions)!=set(SCOPES) or any(type(v)is not bool for v in permissions.values()):raise ValueError('Separate read/calendar/send choices required')
    if secretscan.find(values['label']):raise ValueError('No secrets in account metadata')
    ident=values['id']
    if ident is None:
        if values['revision']!=0:raise ValueError('New account revision is zero')
        ident=uuid.uuid4().hex
        conn.execute("INSERT INTO connected_account(id,label,client_id,permissions,revision,status) VALUES (?,?,?,?,1,'pending')",(ident,values['label'],client,json.dumps(permissions)))
    else:
        old=conn.execute('SELECT revision FROM connected_account WHERE id=?',(ident,)).fetchone()
        if not old or type(values['revision'])is not int or values['revision']!=old[0]:raise ValueError('Account changed; reload')
        pending=[r[0] for r in conn.execute('SELECT state_hash FROM google_connection WHERE account_id=? AND used=0',(ident,))]
        conn.execute("UPDATE connected_account SET label=?,client_id=?,permissions=?,revision=revision+1,status='pending',token_ref=NULL WHERE id=?",(values['label'],client,json.dumps(permissions),ident))
        conn.execute("UPDATE google_connection SET used=1,verifier='' WHERE account_id=?",(ident,))
        if vault is not None:
            for state_hash in pending:vault.remove_verifier(state_hash)
    log.write('setting','jarvis',actor,code='account_configuration',detail='google',count=1)
    from . import control
    control._withdraw_held(conn,'account_changed')  # v1.1.42 (D169, plan audit r7 L3): in this same transaction
    return ident


@availability.atomic
def begin(conn,log,ident,redirect_uri,actor,*,vault=None,exchange=None,clock=time.time,purpose='gmail'):
    """One PKCE authorization URL. `purpose` picks the INCREMENTAL consent: 'gmail' asks for
    exactly gmail.modify (unchanged); 'calendar' asks for exactly the Calendar events scope,
    its own browser consent, stored apart from Gmail so each disconnects alone."""
    availability._cj(actor)
    if vault is None or exchange is None:raise ValueError('Secure token storage and Google OAuth exchange are unconfigured')
    parts=urlsplit(redirect_uri)
    if parts.scheme!='http' or parts.hostname!='127.0.0.1' or not parts.port or parts.path!='/oauth/google/callback' or parts.query or parts.fragment or parts.username:raise ValueError('App loopback redirect required')
    row=conn.execute('SELECT client_id,permissions,revision FROM connected_account WHERE id=?',(ident,)).fetchone()
    if not row or not row[0]:raise ValueError('Configure a Google Desktop client ID')
    if purpose=='calendar':
        if not json.loads(row[1]).get('calendar'):raise ValueError('Turn on the Calendar permission for this account first')
        scopes=[SCOPES['calendar']]
    else:
        scopes=[s for s in (SCOPES[k] for k,on in json.loads(row[1]).items() if on) if s!=SCOPES['calendar']]
        if scopes != [SCOPES['read']]:raise ValueError('Gmail triage requires only the Gmail modify permission')
    state=secrets.token_urlsafe(32);verifier=secrets.token_urlsafe(48)
    challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
    state_hash=hashlib.sha256(state.encode()).hexdigest()
    if not all(hasattr(vault,name) for name in ('put_verifier','take_verifier','remove_verifier')):
        raise ValueError('Credential-backed OAuth verifier storage is required')
    old=conn.execute('SELECT state_hash FROM google_connection WHERE account_id=? AND used=0',(ident,)).fetchall()
    for pending in old:vault.remove_verifier(pending[0])
    conn.execute('UPDATE google_connection SET used=1,verifier=\'\' WHERE account_id=?',(ident,))
    vault.put_verifier(state_hash,verifier)
    try:
        conn.execute('INSERT INTO google_connection(state_hash,account_id,revision,verifier,redirect_uri,scopes,expires,used) VALUES (?,?,?,?,?,?,?,0)',
            (state_hash,ident,row[2],'',redirect_uri,json.dumps(scopes),clock()+600))
    except BaseException:
        vault.remove_verifier(state_hash)
        raise
    log.write('setting','jarvis',actor,code='google_connection_proposed')
    return 'https://accounts.google.com/o/oauth2/v2/auth?'+urlencode(dict(client_id=row[0],redirect_uri=redirect_uri,response_type='code',scope=' '.join(scopes),state=state,code_challenge=challenge,code_challenge_method='S256',access_type='offline',prompt='consent select_account'))


def set_calendar_permission(conn,log,ident,on,actor,*,vault=None):
    """CJ turns the account's Calendar permission on or off, WITHOUT touching the Gmail
    connection, its status or its tokens. Pending authorizations expire (revision guard)."""
    availability._cj(actor)
    row=conn.execute('SELECT permissions,revision FROM connected_account WHERE id=?',(ident,)).fetchone()
    if not row:raise ValueError('Account was not found')
    permissions=json.loads(row[0])
    if bool(permissions.get('calendar'))==bool(on):return
    permissions['calendar']=bool(on)
    conn.execute('UPDATE connected_account SET permissions=?,revision=revision+1 WHERE id=?',(json.dumps(permissions),ident))
    pending=[r[0] for r in conn.execute('SELECT state_hash FROM google_connection WHERE account_id=? AND used=0',(ident,))]
    conn.execute("UPDATE google_connection SET used=1,verifier='' WHERE account_id=?",(ident,))
    if vault is not None:
        for state_hash in pending:vault.remove_verifier(state_hash)
    log.write('setting','jarvis',actor,code='account_configuration',detail='calendar=%s'%('on' if on else 'off'))


def finish(conn,log,state,code,actor,*,vault=None,exchange=None,clock=time.time):
    """Single-use callback core; the production caller supplies its credential vault and exchange.
    A Gmail consent stores Gmail tokens and connects the account; a Calendar consent (detected by
    its requested scope) stores Calendar tokens under their own vault entry and never touches the
    Gmail connection."""
    availability._cj(actor)
    if vault is None or exchange is None:raise ValueError('Google connection is unconfigured')
    if not isinstance(state,str) or not 20<=len(state)<=100 or not isinstance(code,str) or not 1<=len(code)<=2048:raise ValueError('Invalid callback')
    digest=hashlib.sha256(state.encode()).hexdigest()
    conn.execute('BEGIN IMMEDIATE')
    try:
        row=conn.execute('SELECT account_id,revision,verifier,redirect_uri,scopes,expires,used FROM google_connection WHERE state_hash=?',(digest,)).fetchone()
        account=conn.execute('SELECT revision,client_id FROM connected_account WHERE id=?',(row[0],)).fetchone() if row else None
        if not row or row[6] or row[5]<=clock() or not account or row[1]!=account[0]:raise ValueError('Expired, changed or used connection')
        conn.execute('UPDATE google_connection SET used=1,verifier=\'\' WHERE state_hash=?',(digest,))
        conn.execute('COMMIT')
    except BaseException:
        conn.execute('ROLLBACK');raise
    # Consumed before the uncertain external exchange. Never automatically retry it.
    verifier=vault.take_verifier(digest)
    tokens=exchange(dict(code=code,client_id=account[1],redirect_uri=row[3],code_verifier=verifier,grant_type='authorization_code'))
    requested=set(json.loads(row[4]));effective=set(tokens.get('scope','').split())
    if not isinstance(tokens.get('access_token'),str) or effective!=requested:raise ValueError('Unexpected account permissions')
    calendar=requested=={SCOPES['calendar']}
    reference=None
    conn.execute('BEGIN IMMEDIATE')
    try:
        current=conn.execute('SELECT revision FROM connected_account WHERE id=?',(row[0],)).fetchone()
        if not current or current[0]!=row[1]:raise ValueError('Account configuration changed during sign-in')
        if calendar:
            reference=vault.put(row[0],tokens,kind='calendar')
            if not isinstance(reference,str) or not 1<=len(reference)<=200:raise ValueError('Token vault did not return a safe reference')
            availability._put(conn,'calendar:connected:'+row[0],json.dumps({'ref':reference}))
            log.write('setting','jarvis',actor,code='google_calendar_connected',detail='scoped')
        else:
            reference=vault.put(row[0],tokens)
            if not isinstance(reference,str) or not 1<=len(reference)<=200:raise ValueError('Token vault did not return a safe reference')
            changed=conn.execute("UPDATE connected_account SET status='connected',token_ref=? WHERE id=? AND revision=?",(reference,row[0],row[1])).rowcount
            if not changed:raise ValueError('Account configuration changed during sign-in')
            log.write('setting','jarvis',actor,code='google_connected',detail='scoped')
            from . import gmail_auth  # v1.1.26 item 1: the new token lifts the scheduled pause (alert clears on success)
            gmail_auth.reconnected(conn,row[0])
        conn.execute('COMMIT')
    except BaseException:
        if reference is not None:
            try:vault.remove(row[0],'calendar' if calendar else 'tokens')
            except Exception:pass
        conn.execute('ROLLBACK')
        raise


def backup_connection(conn):
    raw=availability._get(conn,'backup:google_drive')
    return json.loads(raw) if raw else dict(account_id=None,folder='backups',encrypted_only=True,recovery_key_separate=True,enabled=False)


@availability.atomic
def configure_backup(conn,log,values,actor):
    availability._cj(actor)
    if not isinstance(values,dict) or set(values)!={'account_id','folder','encrypted_only','recovery_key_separate','enabled'} or values['folder']!='backups' or values['encrypted_only']is not True or values['recovery_key_separate']is not True or values['enabled']is not False:raise ValueError('Only encrypted, unconfigured Drive backup setup is available')
    if values['account_id'] is not None and not conn.execute('SELECT 1 FROM connected_account WHERE id=?',(values['account_id'],)).fetchone():raise ValueError('Select a configured account')
    availability._put(conn,'backup:google_drive',json.dumps(values));log.write('setting','jarvis',actor,code='drive_backup_configuration',detail='off')
