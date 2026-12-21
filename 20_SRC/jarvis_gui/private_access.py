"""Authenticated phone GUI, loopback-only behind a manually configured Tailscale HTTPS proxy.

No network/certificate/policy setup is performed. No Tailscale identity header is authority.
Password settings are local-app controlled; sessions expire/revoke and every POST checks Origin
plus the existing per-start application token. The optional listener ships disabled.
"""
import base64
import hashlib
import hmac
import json
import re
import secrets
import socket
import threading
import time
from http.cookies import SimpleCookie
from urllib.parse import urlsplit,parse_qs
from jarvis_engine import availability
from . import phone_policy, server

KEY='private_access:settings'
COOKIE='__Host-jarvis_session'
DEFAULT=dict(enabled=False,origin='',port=8766,password_hash='',revision=0)
# Explicit remote authority, independent of the production integration gates.
# v1.1.41 (D168): routes with something the phone may do WITHOUT the password (only takes away, or display).
# Every other dashboard route works from the phone with the password on that request, except phone_policy.PC_ONLY_ROUTES.
REMOTE_POSTS=phone_policy.FREE_ROUTES
SESSION_SECONDS=12*3600
STEP_UP_FAILS=3
WINDOW_SECONDS=10*60  # v1.1.42 (D170): a correct fresh password is remembered for THIS session for 10 minutes, fixed from entry


def settings(conn):
    raw=availability._get(conn,KEY)
    return dict(DEFAULT,**json.loads(raw)) if raw else dict(DEFAULT)


def view(conn):
    cfg=settings(conn)
    return dict(enabled=cfg['enabled'],origin=cfg['origin'],port=cfg['port'],revision=cfg['revision'],
        password_configured=bool(cfg['password_hash']),
        # v1.1.42 design review L5/L6/M5 (D169): plain words, one sentence for what works at once, "Jarvis password"
        status=('Phone access is set up. ' if cfg['enabled'] and cfg['password_hash'] else 'Phone access is off. ')+
            'Stop, Undo, chat and turning things off work at once (an area or a new freedom, an agent\'s pause, kill switch or tool, a task, the mail-rules switch, the prospecting team); turning off "Auto-send to me" and anything else asks for your Jarvis password. '+
            'Jarvis listens only on this PC (127.0.0.1) and changes no network settings.')


def origin(value):
    if not isinstance(value,str):raise ValueError('Use the HTTPS Tailscale DNS origin')
    try:
        parts=urlsplit(value)
        port=parts.port
    except ValueError as exc:
        raise ValueError('Use a valid HTTPS .ts.net origin') from exc
    hostname=parts.hostname or ''
    labels=hostname.split('.')
    valid_host=(hostname.endswith('.ts.net') and len(hostname)<=253 and
        all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',label) for label in labels))
    canonical_netloc=hostname if port is None else f'{hostname}:{port}'
    if (parts.scheme!='https' or not valid_host or parts.username or parts.password
            or parts.path or parts.query or parts.fragment or (port is not None and (port==443 or port<1))):
        raise ValueError('Use an exact HTTPS .ts.net origin without a path')
    if value!='https://'+canonical_netloc:
        raise ValueError('Use a lowercase canonical Tailscale HTTPS origin')
    return value


def password_hash(password):
    if not isinstance(password,str) or not 16<=len(password)<=128:raise ValueError('Use a Jarvis password of 16 to 128 characters')
    salt=secrets.token_bytes(20)
    digest=hashlib.scrypt(password.encode(),salt=salt,n=16384,r=8,p=1,dklen=32)
    return base64.b64encode(salt).decode()+'.'+base64.b64encode(digest).decode()


def password_matches(password,stored):
    if not isinstance(password,str) or not 16<=len(password)<=128:return False
    try:
        salt,expected=[base64.b64decode(x,validate=True) for x in stored.split('.')]
        if len(salt)!=20 or len(expected)!=32:return False
        actual=hashlib.scrypt(password.encode(),salt=salt,n=16384,r=8,p=1,dklen=32)
        return hmac.compare_digest(actual,expected)
    except (ValueError,TypeError):return False


@availability.atomic
def configure(conn,log,values,actor):
    availability._cj(actor)
    if not isinstance(values,dict) or set(values)!={'enabled','origin','port','password','revision'}:raise ValueError('Exact private access fields required')
    old=settings(conn)
    if type(values['enabled'])is not bool or type(values['port'])is not int or not 1024<=values['port']<=65535 or type(values['revision'])is not int or values['revision']!=old['revision']:raise ValueError('Private access settings changed; reload')
    if values['origin']:origin(values['origin'])
    if not isinstance(values['password'],str):raise ValueError('Jarvis password text required')
    hashed=password_hash(values['password']) if values['password'] else old['password_hash']
    if values['enabled'] and (not values['origin'] or not hashed):raise ValueError('Set your Tailscale address and Jarvis password first')
    cfg=dict(enabled=values['enabled'],origin=values['origin'],port=values['port'],password_hash=hashed,revision=old['revision']+1)
    availability._put(conn,KEY,json.dumps(cfg))
    log.write('setting','jarvis',actor,code='private_access_configured',detail='loopback only; sessions revoked')


class Sessions:
    def __init__(self,clock=time.monotonic):self.clock=clock;self.lock=threading.Lock();self.tokens={};self.attempts=[]
    def login(self,password,cfg):
        now=self.clock()
        with self.lock:
            self.attempts=[t for t in self.attempts if now-t<60]
            if len(self.attempts)>=5:return None,429
        if not password_matches(password,cfg['password_hash']):
            with self.lock:self.attempts.append(now)  # v1.1.42 (audit v1.1.41 L3): only wrong passwords count
            return None,403
        token=secrets.token_urlsafe(32);digest=hashlib.sha256(token.encode()).hexdigest()
        with self.lock:
            self.tokens={k:v for k,v in self.tokens.items() if v[0]>now and v[1]==cfg['revision']}
            if len(self.tokens)>=4:self.tokens.pop(next(iter(self.tokens)))
            self.tokens[digest]=[now+SESSION_SECONDS,cfg['revision'],0,0.0]  # expiry, revision, wrong step-ups, window end (D170)
        return token,200
    def step_up(self,token,password,cfg):
        """v1.1.41: the password again, for this one request. 200 ok; 403 wrong; 429 too many tries this minute;
        401 the session ended (no session, or this was its third wrong password). Shares the login limit.
        v1.1.42 (D170): a right password (re)starts THIS session's 10-minute window, fixed from now."""
        if not self.authorized(token,cfg):return 401
        now=self.clock()
        with self.lock:
            self.attempts=[t for t in self.attempts if now-t<60]
            if len(self.attempts)>=5:return 429
        digest=hashlib.sha256(token.encode()).hexdigest()
        if password_matches(password,cfg['password_hash']):
            with self.lock:
                row=self.tokens.get(digest)
                if row is None:return 401
                row[3]=now+WINDOW_SECONDS
            return 200
        with self.lock:
            self.attempts.append(now)  # only wrong step-ups count toward the shared limit
            row=self.tokens.get(digest)
            if row is None:return 401
            row[2]+=1
            if row[2]>=STEP_UP_FAILS:
                self.tokens.pop(digest,None);return 401
        return 403
    def window_left(self,token,cfg):
        """Whole seconds left in this session's password window (0 = none). Same pruning as authorized(): a revision
        change, sign-out or the session's end takes the window with it. Never extended by use."""
        if not self.authorized(token,cfg):return 0
        digest=hashlib.sha256(token.encode()).hexdigest()
        with self.lock:
            row=self.tokens.get(digest)
            left=(row[3]-self.clock()) if row else 0
        return int(left+0.999) if left>0 else 0
    def forget(self,token):
        """Forget now: ends this session's window at once (only takes away)."""
        if not isinstance(token,str):return
        digest=hashlib.sha256(token.encode()).hexdigest()
        with self.lock:
            row=self.tokens.get(digest)
            if row is not None:row[3]=0.0
    def logout_all(self):
        with self.lock:self.tokens={}
    def authorized(self,token,cfg):
        if not isinstance(token,str) or not re.fullmatch('[A-Za-z0-9_-]{43}',token):return False
        digest=hashlib.sha256(token.encode()).hexdigest()
        with self.lock:
            self.tokens={k:v for k,v in self.tokens.items() if v[0]>self.clock() and v[1]==cfg['revision']}
            row=self.tokens.get(digest)
            return bool(row and row[0]>self.clock() and row[1]==cfg['revision'])
    def logout(self,token):
        if token:
            with self.lock:self.tokens.pop(hashlib.sha256(token.encode()).hexdigest(),None)


LOGIN='<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><title>Jarvis private sign-in</title></head><body><h1>Jarvis private sign-in</h1><p>Tailscale membership does not sign you in. Use your Jarvis password.</p><form method="post" action="/login"><label>Jarvis password <input type="password" name="password" required minlength="16" maxlength="128" autocomplete="current-password"></label><button type="submit">Sign in</button></form></body></html>'


class PrivateHandler(server.Handler):
    ACTOR='cj_phone'
    # Preserve Origin on native same-origin form POSTs; suppress cross-origin referrers.
    referrer_policy = 'same-origin'
    def setup(self):
        super().setup();self.connection.settimeout(5);self.deadline=None
    def abort_request(self):
        self.close_connection=True
        try:self.connection.shutdown(socket.SHUT_RDWR)
        except OSError:pass
    def arm_deadline(self,seconds):
        if self.deadline:self.deadline.cancel()
        self.deadline=threading.Timer(seconds,self.abort_request)
        self.deadline.daemon=True;self.deadline.start()
    def handle_one_request(self):
        self.arm_deadline(5)  # includes the request line, not only parsed headers
        try:super().handle_one_request()
        except (ConnectionError,TimeoutError):self.close_connection=True
        finally:
            if self.deadline:self.deadline.cancel()
    def parse_request(self):
        result=super().parse_request()
        if result:
            self.arm_deadline(10)  # total body/handler budget, not a resettable idle timeout
            self._settings=None
            # Reject ambiguous framing before any read or route dispatch. HTTP/1.0
            # responses close the connection, so unread rejected bodies aren't reused.
            singles=('Host','Origin','X-Forwarded-Proto','X-Forwarded-Host',
                     'Content-Length','Content-Type',server.TOKEN_HEADER,'Cookie')
            lengths=self.headers.get_all('Content-Length',[])
            if (any(len(self.headers.get_all(k,[]))>1 for k in singles)
                    or self.headers.get_all('Transfer-Encoding',[])
                    or (lengths and not re.fullmatch(r'[0-9]{1,8}',lengths[0]))):
                self._json(400,{'error':'Ambiguous request headers refused.'})
                return False
            if (not self.path.startswith('/') or self.path.startswith('//')
                    or '\\' in self.path or '#' in self.path):
                self._json(400,{'error':'Use an origin-relative request path.'})
                return False
        return result
    def cfg(self):
        if self._settings is None:
            with self.server.access_store.connect() as conn:self._settings=settings(conn)
        return self._settings
    def _host_ok(self):
        # Every admission phase reloads revocation state; Origin/session/token
        # checks in that phase share the snapshot. Parent POST calls this again
        # after its blocking body read. Never cache across that read or requests.
        self._settings=None
        cfg=self.cfg()
        host=urlsplit(cfg['origin']).netloc
        forwarded=self.headers.get_all('X-Forwarded-Host',[])
        return bool(cfg['enabled'] and cfg['origin'] and self.headers.get_all('X-Forwarded-Proto',[])==['https'] and not self.headers.get_all('Tailscale-Funnel-Request',[]) and len(self.headers.get_all('Host',[]))==1 and self.headers.get('Host','').lower()==host and (not forwarded or forwarded==[host]))
    def _origin_ok(self):
        if self.command in ('GET','HEAD') and not self.headers.get_all('Origin',[]):return True
        return self.headers.get_all('Origin',[])==[self.cfg()['origin']]
    def cookie(self):
        values=self.headers.get_all('Cookie',[])
        if len(values)!=1 or values[0].count(COOKIE+'=')!=1:return None
        try:
            cookies=SimpleCookie();cookies.load(values[0]);return cookies[COOKIE].value if COOKIE in cookies else None
        except Exception:return None
    def authorized(self):return self.server.sessions.authorized(self.cookie(),self.cfg())
    def _token_ok(self):return self.authorized() and super()._token_ok()
    def _phone_log(self,code,detail):
        """A cj_phone History row (never the body or the password). False if it could not be written."""
        view=getattr(self.server,'runtime',None)
        if view is None:return False
        try:
            from jarvis_engine import actionlog
            with view._store().connect() as conn:
                actionlog.ActionLog(conn,view.tree.nodes()).write('setting','jarvis','cj_phone',code=code,detail=detail)
            return True
        except Exception:return False
    def _card_kind(self,path,body):
        """The STORED kind of the chat card a phone confirm names (chat.draft_kind), or None (then a fresh password)."""
        if path!='/api/chat' or body.get('action')!='confirm':return None
        view=getattr(self.server,'runtime',None)
        if view is None:return None
        try:
            from jarvis_engine import chat
            with view._store().connect() as conn:return chat.draft_kind(conn,body.get('id'))
        except Exception:return None
    def _admit_body(self,path,body):
        """v1.1.41 (D168): after the final body read and the Host/Origin/session/token recheck, before any runtime call.
        Takes the password out of the body, classifies the request from the body, checks the password when needed."""
        password=body.pop('step_up_password',None) if isinstance(body,dict) else None
        kind=phone_policy.classify(path,body,server.POST_ROUTES)
        route=path.strip('/').replace('/','.')
        if kind==phone_policy.REFUSE:
            self._json(400,{'error':'The request was not understood.'});return False,None
        if kind==phone_policy.PC_ONLY:
            self._json(403,{'error':'This stays at the PC: sign-in settings, keys, backups, programs, folders and account connections.'});return False,None
        if isinstance(password,str) and kind in (phone_policy.STEP_UP,phone_policy.FREE):
            # A password sent is always checked, inside a window too (v1.1.42, D169: a free chat send with it = phone_verified)
            code=self.server.sessions.step_up(self.cookie(),password,self.cfg())
            if code!=200:
                self._phone_log('phone_step_up_'+{401:'ended',429:'limited'}.get(code,'refused'),'route='+route)
                msg={401:'Wrong password too many times. Sign in again.',429:'Too many tries. Wait a minute.'}.get(code,'That password was not right.')
                self._json(code,{'error':msg});return False,None
            self.step_up='fresh'
        elif kind==phone_policy.STEP_UP:
            # v1.1.42 (D170, plan audit r1 M6 / r2 M2): the 10-minute window admits only actions on shown items, Undo,
            # scans and pause/stop; the chat card's kind is the STORED one, never the body's.
            if (phone_policy.window_admits(path,body,self._card_kind(path,body))
                    and self.server.sessions.window_left(self.cookie(),self.cfg())>0):
                self.step_up='window'
            else:
                self._json(403,{'error':'Enter your Jarvis password to do this from the phone.','step_up_required':True,'fresh':True});return False,None
        self.stepped_up=self.step_up is not None  # compatibility: True for "fresh" and "window"
        action=body.get('action') if isinstance(body.get('action'),str) else (body.get('level') if path=='/api/autonomy' else '')
        act=action if isinstance(action,str) and re.fullmatch('[a-z_]{1,32}',action) else '-'
        if not self._phone_log('phone_action','route=%s,action=%s,step_up=%s'%(route,act,{'fresh':'yes','window':'window'}.get(self.step_up,'no'))):
            self._json(409,{'error':'Jarvis could not record this phone action, so nothing was changed.'});return False,None
        return True,body
    def redirect(self,path,cookie=None):
        self.send_response(303);self.send_header('Location',path);self.send_header('Content-Length','0');self.send_header('Cache-Control','no-store')
        if cookie:self.send_header('Set-Cookie',cookie)
        self.end_headers()
    def do_GET(self):
        if not self._host_ok():return self._json(403,{'error':'Private origin disabled or incorrect.'})
        if not self._origin_ok():return self._json(403,{'error':'Incorrect private Origin.'})
        if self.path=='/login':return self._send(200,LOGIN,'text/html; charset=utf-8',server.CSP.replace("form-action 'none'","form-action 'self'"))
        if not self.authorized():
            if self.path=='/':return self.redirect('/login')
            return self._json(401,{'error':'Private session expired. Sign in again.'})
        if urlsplit(self.path).path == '/api/workspaces':
            # A real project snapshot can exceed ten seconds during cold startup.
            # Only this authenticated, body-free read gets a bounded work budget;
            # headers, login, POST bodies and every admission check stay unchanged.
            self.arm_deadline(30)
        if self.path=='/private-session.js':return self._send(200,SESSION_SCRIPT,'text/javascript; charset=utf-8')
        if self.path=='/private-window':  # v1.1.42 (D170): seconds left in this session's password window (no secret)
            if not super()._token_ok():return self._json(403,{'error':'Current application token required.'})
            return self._json(200,{'seconds_left':self.server.sessions.window_left(self.cookie(),self.cfg())})
        # All data/assets/API paths pass the same authenticated gate, not just the main page.
        return super().do_GET()
    def do_HEAD(self):return self.do_GET()
    def do_POST(self):
        if not self._host_ok() or not self._origin_ok():return self._json(403,{'error':'Exact private HTTPS Origin required.'})
        if self.path=='/login':
            lengths=self.headers.get_all('Content-Length',[])
            try:length=int(lengths[0]) if len(lengths)==1 else -1
            except ValueError:length=-1
            if self.headers.get('Transfer-Encoding') or not 0<length<=1024 or self.headers.get('Content-Type','').split(';')[0]!='application/x-www-form-urlencoded':return self._json(400,{'error':'Bounded sign-in form required.'})
            self.connection.settimeout(5)
            try:
                raw=self.rfile.read(length)
                values=parse_qs(raw.decode('utf-8'),strict_parsing=True)
                if len(raw)!=length or set(values)!={'password'} or len(values['password'])!=1:raise ValueError()
            except (OSError,ValueError):return self._json(400,{'error':'Invalid sign-in form.'})
            token,code=self.server.sessions.login(values['password'][0],self.cfg())
            if not token:return self._json(code,{'error':'Sign-in refused. Wait a minute after repeated attempts.'})
            return self.redirect('/',COOKIE+'='+token+'; Path=/; Secure; HttpOnly; SameSite=Strict; Max-Age=%d'%SESSION_SECONDS)
        if not self.authorized():return self._json(401,{'error':'Private session required.'})
        if self.path=='/forget':  # v1.1.42 (D170): Forget now ends this session's password window (free: only takes away)
            if not self._token_ok():return self._json(403,{'error':'Current application token required.'})
            self.server.sessions.forget(self.cookie());self._phone_log('phone_forget_now','')
            return self._json(200,{'ok':True,'seconds_left':0,'message':'Forgotten. The next risky action asks for your password.'})
        if self.path in ('/logout','/logout-all'):
            if not self._token_ok():return self._json(403,{'error':'Current application token required.'})
            if self.path=='/logout-all':
                self.server.sessions.logout_all();self._phone_log('phone_sign_out_all','')
            else:self.server.sessions.logout(self.cookie())
            return self.redirect('/login',COOKIE+'=; Path=/; Secure; HttpOnly; SameSite=Strict; Max-Age=0')
        path=urlsplit(self.path).path
        from jarvis_engine import release_policy
        if (path not in server.POST_ROUTES or path in phone_policy.PC_ONLY_ROUTES or
                (not self.server.integration_preview and path in release_policy.DEFERRED_ROUTES)):
            return self._json(403,{'error':'This stays at the PC.'})
        lengths=self.headers.get_all('Content-Length',[])
        if lengths and int(lengths[0])>server.MAX_DRAIN_BYTES:  # digits only, checked in parse_request
            self.close_connection=True;return self._json(403,{'error':'Large uploads stay at the PC.'})
        return super().do_POST()  # the body rules run in _admit_body, after the body is read and rechecked

    def _send(self,code,body,ctype,csp=server.CSP):
        if code==200 and ctype.startswith('text/html') and urlsplit(self.path).path=='/':
            data=body if isinstance(body,bytes) else body.encode('utf-8')
            body=data.replace(b'</body>',b'<script src="/private-session.js"></script></body>')
        return super()._send(code,body,ctype,csp)


SESSION_SCRIPT="""(function(){
'use strict';
// v1.1.41 (D168): everything works from the phone. Turning things down needs nothing more; anything that acts or
// gives Jarvis more asks for the Jarvis password. The password is never stored by the page.
// v1.1.42 (D170): a right password is remembered by Jarvis (server side, this session only) for 10 minutes, fixed from
// entry, for actions on items you are shown; "Forget now" ends it. Everything that gives Jarvis more asks every time.
// v1.1.42 design review M2 (D169) and r2 M-new-2: the banner is its own fixed layer (g-panel, shell.css [data-phone-bar])
// above the rail, the sphere and the drawer, ONE row: a short status, [Forget now] while the 10-minute window is open,
// and one "Phone" menu (Help, Send my next chat message with my password, Sign out, Sign out everywhere). It tells the
// page its height (--phone-bar-h) so the drawer and fixed panels start below it. What works at once is in Help.
var banner=document.createElement('div');banner.setAttribute('role','status');banner.className='g-panel';banner.setAttribute('data-phone-bar','');
var status=document.createElement('span');status.className='g-muted';
banner.appendChild(status);
function tokenValue(){var t=document.querySelector('meta[name="jarvis-token"]');return t?t.content:'';}
function button(label,onClick){
if(window.UI&&window.UI.btn)return window.UI.btn(label,'g-btn-sm',onClick);
var b=document.createElement('button');b.type='button';b.textContent=label;b.onclick=onClick;return b;}
var fetchOriginal=window.fetch;
var note='';  // a sign-out or connection problem, shown in the status until the next change
var armed=false,seconds=0;
function say(){
var minutes=Math.ceil(seconds/60);
status.title=seconds>0?('Password remembered for '+minutes+' more minutes.'):'';
status.textContent=note||(armed?'Next: with password':(seconds>0?('Password: '+minutes+' min'):'Phone access'));status.title=armed?'Your next chat message is sent with your Jarvis password':'';}
function signOut(path){return function(){
fetchOriginal(path,{method:'POST',headers:{'X-Jarvis-Token':tokenValue()}}).then(function(response){
if(response.ok||response.status===401)window.location.replace('/login');else{note='Sign-out failed. Reload and retry.';say();}
}).catch(function(){note='Connection unavailable. Reload to sign out.';say();});};}
var forget=button('Forget now',function(){
fetchOriginal('/forget',{method:'POST',headers:{'X-Jarvis-Token':tokenValue()}}).then(function(r){
if(r.status===401){window.location.replace('/login');return;}showWindow(0);}).catch(function(){note='Connection unavailable.';say();});});
banner.appendChild(forget);
function arm(on){armed=on;note='';say();}
function openHelp(){if(window.JarvisHelp)window.JarvisHelp.open('Phone access');}
var items=function(){return [
{label:'Help',run:openHelp},
// a toggle: the item says what pressing it does now; the armed state also shows in the status
{label:armed?'Cancel: send my next chat message with my password':'Send my next chat message with my password',run:function(){arm(!armed);}},
{label:'Sign out',run:signOut('/logout')},
{label:'Sign out everywhere',danger:true,run:signOut('/logout-all')}];};
if(window.UI&&window.UI.menu)banner.appendChild(window.UI.menu('Phone ▾',items));
else items().forEach(function(it){banner.appendChild(button(it.label,it.run));});
document.body.prepend(banner);
function barHeight(){document.documentElement.style.setProperty('--phone-bar-h',(banner.offsetHeight+8)+'px');}
barHeight();window.addEventListener('resize',barHeight);
if(window.ResizeObserver)new ResizeObserver(barHeight).observe(banner);
function showWindow(s){seconds=s>0?s:0;forget.hidden=!(seconds>0);say();}
function checkWindow(){
fetchOriginal('/private-window',{headers:{'X-Jarvis-Token':tokenValue()},cache:'no-store'}).then(function(r){
if(r.status===401){window.location.replace('/login');return null;}return r.ok?r.json():null;
}).then(function(d){if(d&&typeof d.seconds_left==='number')showWindow(d.seconds_left);},function(){});}
showWindow(0);checkWindow();setInterval(checkWindow,30000);
function askPassword(why){return new Promise(function(resolve){
var d=document.createElement('dialog');var f=document.createElement('form');f.method='dialog';
var label=document.createElement('label');label.textContent=why||'Jarvis password, for this action ';
var input=document.createElement('input');input.type='password';input.autocomplete='current-password';input.minLength=16;input.maxLength=128;input.required=true;
label.appendChild(input);
var note=document.createElement('p');note.className='g-muted';
note.textContent='For 10 minutes after this, Jarvis remembers it for cards and approvals you are shown on this phone. Forget now ends that.';
var ok=document.createElement('button');ok.value='ok';ok.className='g-btn';ok.textContent='Continue';
var no=document.createElement('button');no.value='cancel';no.type='button';no.className='g-btn';no.textContent='Cancel';
no.onclick=function(){d.close('cancel');};
f.appendChild(label);f.appendChild(note);f.appendChild(ok);f.appendChild(no);d.appendChild(f);document.body.appendChild(d);
d.addEventListener('close',function(){var v=d.returnValue==='ok'?input.value:null;input.value='';d.remove();resolve(v);});
d.showModal();});}
function withPasswordBody(init,password){
var body;try{body=JSON.parse(init.body);}catch(e){return null;}
body.step_up_password=password;
return Object.assign({},init,{body:JSON.stringify(body)});}
function after(response){if(response.status===401)window.location.replace('/login');checkWindow();return response;}
function isChatSend(resource,init){
if(String(resource)!=='/api/chat'||!init||typeof init.body!=='string')return false;
try{return JSON.parse(init.body).action==='send';}catch(e){return false;}}
window.fetch=function(resource,init){var args=arguments;var self=this;
if(armed&&isChatSend(resource,init)){
// so a chat message is sent as password-verified (origin phone_verified): the password goes with it, once
arm(false);
return askPassword('Jarvis password, sent with this chat message ').then(function(password){
if(password===null)return fetchOriginal.apply(self,args).then(after);
var again=withPasswordBody(init,password);password=null;
return fetchOriginal(resource,again||init).then(after);});}
return fetchOriginal.apply(this,args).then(function(response){
if(response.status===401){window.location.replace('/login');return response;}
if(response.status!==403||!init||typeof init.body!=='string')return response;
return response.clone().json().then(function(data){
if(!data||data.step_up_required!==true)return response;
return askPassword(data.fresh===true?'Jarvis password (this one always asks) ':'Jarvis password, for this action ').then(function(password){
if(password===null)return response;
var again=withPasswordBody(init,password);password=null;
if(!again)return response;
return fetchOriginal(resource,again).then(after);
});},function(){return response;});}).then(function(response){
if(init&&init.method==='POST')checkWindow();return response;});};
})();"""


class PrivateGuiServer(server.GuiServer):
    # Serve multiplexes the page's assets over HTTP/2, then fans them out to this
    # HTTP/1 backend. Keep the active-handler cap, but let a bounded burst wait
    # for a slot instead of dropping essential scripts during normal page load.
    request_queue_size = 64
    admission_wait_s = 1.0
    def __init__(self,port,root,access_store,**kwargs):
        self.access_store=access_store;self.sessions=Sessions();self.request_slots=threading.BoundedSemaphore(16)
        super().__init__(port,root,**kwargs)
        self.RequestHandlerClass=PrivateHandler
    def process_request(self,request,client_address):
        if not self.request_slots.acquire(timeout=self.admission_wait_s):request.close();return
        try:super().process_request(request,client_address)
        except BaseException:self.request_slots.release();raise
    def process_request_thread(self,request,client_address):
        try:super().process_request_thread(request,client_address)
        finally:self.request_slots.release()


def configured_server(root,view):
    if not getattr(view,'connected',False):return None
    store=view._store()
    with store.connect() as conn:cfg=settings(conn)
    if not cfg['enabled']:return None
    origin(cfg['origin'])
    if not cfg['password_hash']:raise ValueError('Jarvis password not set')
    return PrivateGuiServer(cfg['port'],root,store,runtime_view=view)


class ListenerOwner:
    """Dashboard-owned listener; local settings reconcile after their transaction commits.

    No polling or second configuration store. Remote handlers cannot call configuration.
    The lock serializes saves and shutdown so a late save cannot resurrect a stopped service.
    """
    def __init__(self, root, view, log):
        self.root, self.view, self.log = root, view, log
        self.lock = threading.RLock()
        self.listener = self.thread = None
        self.closed = False
        self.error = ''

    def _stop(self):
        if self.listener is not None:
            self.listener.shutdown()
            self.listener.server_close()
            self.thread.join(5)
            self.listener = self.thread = None

    def reconcile(self):
        with self.lock:
            if self.closed:return
            try:
                with self.view._store().connect() as conn:cfg = settings(conn)
                if self.listener is not None and (not cfg['enabled'] or
                        self.listener.server_port != cfg['port']):
                    self._stop()
                if cfg['enabled'] and self.listener is None:
                    listener = configured_server(self.root, self.view)
                    if listener is not None:
                        worker = threading.Thread(target=listener.serve_forever,
                            kwargs={'poll_interval': .1}, daemon=True)
                        try:worker.start()
                        except BaseException:
                            listener.server_close()
                            raise
                        self.listener, self.thread = listener, worker
                        self.log('run', code='private_listener', detail='authenticated loopback only')
                self.error = ''
            except (ValueError, OSError, server.PortBusy):
                self.error = 'Private listener unavailable; check the dedicated port and save again. Local dashboard remains available.'
                self.log('refuse', code='private_listener_unavailable', detail=self.error)

    def status(self):
        with self.lock:
            return dict(running=self.listener is not None,
                        port=self.listener.server_port if self.listener else None, error=self.error)

    def close(self):
        with self.lock:
            self.closed = True
            self._stop()
