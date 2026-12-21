"""Supervised HTTPS-only prospect search. Off until CJ reviews a configured JSON endpoint.

Original adapter for the documented SearXNG HTTP API; no upstream code/dependency bundled.
Only the scoped query and returned public HTTPS pages may be fetched, through public_fetch.
"""
import ipaddress
import json
import time
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
from . import availability,public_fetch

DEFAULT=dict(enabled=False,endpoint='',access_reviewed=False,max_day=20,candidate_domains=[])
KEY='pilot:source'


def settings(conn):
    raw=availability._get(conn,KEY)
    return dict(DEFAULT,**json.loads(raw)) if raw else dict(DEFAULT,candidate_domains=[])


def checked_url(url):
    if not isinstance(url,str) or len(url)>2000:raise ValueError('HTTPS URL required')
    p=urlsplit(url)
    if p.scheme!='https' or not p.hostname or p.username or p.password or p.port not in (None,443) or p.fragment or any(ord(c)<32 for c in url):raise ValueError('Plain HTTPS URL required')
    host=p.hostname.casefold()
    if '.' not in host or host.endswith(('.local','.localhost')):raise ValueError('Public host required')
    try:ipaddress.ip_address(host)
    except ValueError:pass
    else:raise ValueError('Public DNS host required')
    return host


@availability.atomic
def configure(conn,log,values,actor):
    availability._cj(actor)
    if not isinstance(values,dict) or set(values)!=set(DEFAULT):raise ValueError('Supply the exact pilot fields')
    if any(type(values[k]) is not bool for k in ('enabled','access_reviewed')) or type(values['max_day'])is not int or not 1<=values['max_day']<=20:raise ValueError('Pilot limit is 1–20 candidates/day')
    if values['endpoint']:
        checked_url(values['endpoint'])
        if urlsplit(values['endpoint']).query:raise ValueError('Endpoint must not contain a query or key')
    if values['enabled'] and (not values['endpoint'] or not values['access_reviewed']):raise ValueError('Review endpoint access restrictions before enabling')
    domains=values['candidate_domains']
    if not isinstance(domains,list) or len(domains)>50:raise ValueError('At most fifty candidate domains')
    for domain in domains:
        if not isinstance(domain,str) or checked_url('https://'+domain+'/')!=domain or '/' in domain:raise ValueError('Use plain lowercase candidate domains')
    availability._put(conn,KEY,json.dumps(values))
    log.write('setting','jarvis',actor,code='pilot_source',detail='enabled' if values['enabled'] else 'off')


def view(conn):
    s=settings(conn);day=availability.local(conn,time.time()).date().isoformat()
    return dict(s,used_today=conn.execute('SELECT COUNT(*) FROM pilot_visit WHERE day=?',(day,)).fetchone()[0],
                planning='Claude planning unconfigured; no access method or allowance configured. No paid calls.',
                browsing='HTTPS page/robots retrieval only; no visual browser, forms, cookies, login or terms acceptance.')


def reserve(conn,url,clock=time.time):
    """Persist a candidate slot before any candidate network use; failures still count."""
    from . import permissions  # F0 (D107)
    if not permissions.check(conn, "pilot", "web_fetch", actor="core"):
        raise ValueError("permission_refused")
    conn.execute('BEGIN IMMEDIATE')
    try:
        s=settings(conn);day=availability.local(conn,clock()).date().isoformat()
        if not s['enabled'] or not s['access_reviewed']:raise ValueError('source_disabled')
        if conn.execute('SELECT COUNT(*) FROM pilot_visit WHERE day=?',(day,)).fetchone()[0]>=s['max_day']:raise ValueError('pilot_daily_cap')
        conn.execute('INSERT INTO pilot_visit(day,url,ts) VALUES (?,?,?)',(day,url,clock()))
        conn.execute('COMMIT')
    except BaseException:
        conn.execute('ROLLBACK');raise


class Source:
    name='configured_https_json'
    enabled=True

    def __init__(self,conn,transport=public_fetch.transport,clock=time.time):
        self.conn,self.transport,self.clock=conn,transport,clock
        self.returned=set();self.robots={}

    def error(self,code):
        from jarvis_services.prospecting.sources import SourceError
        return SourceError(code)

    def get(self,url,robots=True):
        try:
            host=checked_url(url)
            if robots:
                base='https://'+host
                if host not in self.robots:
                    status,headers,body,cut=self.transport(base+'/robots.txt',host)
                    if status==404:self.robots[host]=None
                    elif status==200 and not cut:
                        parser=RobotFileParser();parser.parse(body.decode('utf-8','replace').splitlines());self.robots[host]=parser
                    else:raise ValueError('robots_unavailable')
                parser=self.robots[host]
                if parser and not parser.can_fetch('Jarvis',url):raise ValueError('robots_restricted')
                if parser and (parser.crawl_delay('Jarvis') or parser.request_rate('Jarvis')):
                    raise ValueError('robots_rate_requires_scheduler')
            status,headers,body,cut=self.transport(url,host)
            if cut or status!=200:raise ValueError('page_refused')
            return body,headers
        except (ValueError,OSError) as ex:raise self.error('restricted_or_unavailable') from ex

    def search(self,area,category):
        from jarvis_services.prospecting.sources import plain_text
        s=settings(self.conn);self.returned=set()
        if not s['enabled'] or not s['access_reviewed'] or not s['endpoint']:raise self.error('no_search_source')
        if not plain_text(area) or not plain_text(category):raise self.error('bad_search_scope')
        from . import research_desk  # D100r1: the composed query passes the shared guard as an unattended origin
        try:url=research_desk.search_url(self.conn,s['endpoint'],category+' '+area,origin='pilot')
        except research_desk.ResearchUnavailable as ex:raise self.error(ex.code) from ex  # logged by the worker
        body,headers=self.get(url)
        try:
            data=json.loads(body);rows=data['results']
            if not isinstance(rows,list):raise ValueError()
        except (ValueError,KeyError,TypeError):raise self.error('bad_search_response')
        out=[]
        for row in rows[:100]:
            if not isinstance(row,dict):continue
            url=row.get('url');name=row.get('title')
            try:host=checked_url(url)
            except ValueError:continue
            if s['candidate_domains'] and host not in s['candidate_domains']:continue
            if not isinstance(name,str) or url in self.returned:continue
            self.returned.add(url);out.append({'name':name[:120],'url':url})
            if len(out)>=20:break
        return out

    def fetch(self,url):
        from jarvis_services.prospecting.sources import Page
        s=settings(self.conn)
        if url not in self.returned or (s['candidate_domains'] and checked_url(url) not in s['candidate_domains']):raise self.error('outside_search_scope')
        self.returned.remove(url)
        try:reserve(self.conn,url,self.clock)
        except ValueError as ex:
            raise self.error('pilot_daily_cap' if str(ex)=='pilot_daily_cap' else 'pilot_slot_refused') from ex
        except Exception as ex:
            # Never expose provider errors or hidden URL contents in the action log.
            raise self.error('pilot_slot_refused') from ex
        started=self.clock();body,headers=self.get(url)
        if 'text/html' not in headers.get('content-type','').lower():raise self.error('not_html')
        return Page(200,url,body.decode('utf-8','replace'),int((self.clock()-started)*1000))
