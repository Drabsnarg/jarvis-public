"""Read-only Drive connector contract with a bounded fake provider for offline workflows."""
import re
from urllib.parse import urlsplit

class DriveRefused(ValueError):pass

class FakeDriveProvider:
    def __init__(self,accounts=None):
        self.accounts=accounts or {"fixture-account":{"label":"Fixture Drive account","folders":[{"id":"fixture-folder","name":"Fixture folder"}],"files":[{"id":"fixture-file","folder_id":"fixture-folder","name":"Project notes","mime_type":"text/plain","modified_at":"2026-11-09T12:00:00Z","snippet":"Fixture Drive content for local search.","url":"https://drive.google.test/file/fixture-file"}]}}
        self.calls=[]
    def folders(self,account_id):
        account=self.accounts.get(account_id)
        if not account:raise DriveRefused("Drive account is unavailable.")
        self.calls.append(("folders",account_id));return [dict(x) for x in account.get("folders",[])[:50]]
    def search(self,account_id,folder_ids,query,limit):
        if not isinstance(folder_ids,list) or len(folder_ids)>20 or not folder_ids:raise DriveRefused("Select one or more Drive folders explicitly.")
        account=self.accounts.get(account_id)
        if not account:raise DriveRefused("Drive account is unavailable.")
        allowed={x["id"] for x in account.get("folders",[])}
        if any(x not in allowed for x in folder_ids):raise DriveRefused("Drive folder selection is not allowed.")
        terms=[x.casefold() for x in re.findall(r"[\w.-]+",query)][:12]
        if len(query)>200:raise DriveRefused("Search text is too long.")
        self.calls.append(("search",account_id,tuple(folder_ids)))
        return [dict(x) for x in account.get("files",[]) if x.get("folder_id") in folder_ids and all(t in (x.get("name","")+" "+x.get("snippet","")).casefold() for t in terms)][:max(1,min(limit,50))]


class DriveService:
    def __init__(self,provider=None):self.provider=provider
    def view(self):
        if self.provider is None:return {"state":"consent_required","connected":False,"accounts":[],"items":[],"message":"Drive access is disabled until CJ grants read-only Drive consent. No Drive data was accessed."}
        accounts=self.provider.accounts
        return {"state":"current" if accounts else "empty","connected":bool(accounts),"accounts":[{"id":ident,"label":a.get("label","Drive account"),"permission":"read_only"} for ident,a in list(accounts.items())[:5]],"message":"Read-only Drive metadata; folders must be selected explicitly."}
    def folders(self,account_id):
        if self.provider is None:raise DriveRefused("Drive consent is required; no account was accessed.")
        return {"state":"current","account_id":account_id,"folders":self.provider.folders(account_id)[:50]}
    def search(self,account_id,folder_ids,query):
        if self.provider is None:raise DriveRefused("Drive consent is required; no account was accessed.")
        items=self.provider.search(account_id,folder_ids,query,50)
        result=[]
        for x in items:
            url=x.get("url")
            if url:
                parsed=urlsplit(url)
                if parsed.scheme!="https" or parsed.hostname not in ("drive.google.com","drive.google.test") or parsed.username or parsed.password:raise DriveRefused("Drive returned an invalid source link.")
            result.append({"id":x["id"],"title":x.get("name","Drive file"),"snippet":x.get("snippet",""),"timestamp":x.get("modified_at"),"state":"current","url":url,"mime_type":x.get("mime_type")})
        return {"state":"current","items":result}
