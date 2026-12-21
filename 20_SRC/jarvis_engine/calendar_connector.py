"""Calendar domain helpers and a deterministic fake provider for offline connector workflows."""
import copy
import datetime as dt
import hashlib
import json
import re
import secrets
from . import home_time

_ID=re.compile(r"^[A-Za-z0-9_-]{1,80}$")
_MAX_GUESTS=20

class CalendarRefused(ValueError):pass

def _when(value,zone):
    if not isinstance(value,str) or len(value)>64:raise CalendarRefused("Calendar time is invalid.")
    try:parsed=dt.datetime.fromisoformat(value.replace("Z","+00:00"))
    except ValueError:raise CalendarRefused("Calendar time is invalid.") from None
    if parsed.tzinfo is None:raise CalendarRefused("Calendar times must include an offset.")
    try:home_time.validate(zone);return home_time.local_time(parsed.timestamp(),zone)
    except ValueError:raise CalendarRefused("Timezone is not recognized.") from None

def validate_event(value):
    required={"title","start","end","timezone","location","guests","description","reminders","notify_guests"}
    if not isinstance(value,dict) or set(value)-required-{"id"} or not required<=set(value):raise CalendarRefused("Exact Calendar event fields are required.")
    if "id" in value and (not isinstance(value["id"],str) or not _ID.fullmatch(value["id"])):raise CalendarRefused("Calendar event ID is invalid.")
    if not isinstance(value["timezone"],str) or len(value["timezone"])>64:raise CalendarRefused("Timezone is invalid.")
    try:home_time.validate(value["timezone"])
    except ValueError:raise CalendarRefused("Timezone is not recognized.") from None
    title=value["title"]
    if not isinstance(title,str) or not title.strip() or len(title)>200:raise CalendarRefused("Event title is invalid.")
    start,end=_when(value["start"],value["timezone"]),_when(value["end"],value["timezone"])
    if end<=start or end-start>dt.timedelta(days=2):raise CalendarRefused("Event duration must be positive and no longer than two days.")
    if not isinstance(value["location"],str) or len(value["location"])>500:raise CalendarRefused("Location is too long.")
    guests=value["guests"]
    if not isinstance(guests,list) or len(guests)>_MAX_GUESTS or not all(isinstance(x,str) and len(x)<=254 and "@" in x for x in guests):raise CalendarRefused("Guest list is invalid.")
    if not isinstance(value["description"],str) or len(value["description"])>4000:raise CalendarRefused("Description is too long.")
    reminders=value["reminders"]
    if not isinstance(reminders,list) or len(reminders)>5 or not all(type(x)is int and 0<=x<=10080 for x in reminders):raise CalendarRefused("Reminders are invalid.")
    if type(value["notify_guests"]) is not bool:raise CalendarRefused("Guest notification choice is required.")
    result=dict(value);result.update(title=title.strip(),start=start.isoformat(),end=end.isoformat(),guests=sorted(set(x.lower() for x in guests)),reminders=sorted(set(reminders)))
    return result

class FakeCalendarProvider:
    """Explicit test provider; production never creates or returns fixture events."""
    def __init__(self,events=None,account="Fixture calendar account",calendar="Fixture calendar"):
        self.account,self.calendar=account,calendar;self.events=copy.deepcopy(events or []);self.calls=[]
    def agenda(self,start,end,timezone):
        lo,hi=_when(start,timezone),_when(end,timezone);rows=[]
        for event in self.events:
            item=validate_event(event);a,b=_when(item["start"],timezone),_when(item["end"],timezone)
            if a<hi and b>lo:rows.append(item)
        rows.sort(key=lambda x:x["start"])
        return rows[:50]
    def apply(self,action,event_id,event):
        self.calls.append((action,event_id))
        if action=="create":
            row=dict(event,id=secrets.token_hex(8));self.events.append(row);return row
        for i,row in enumerate(self.events):
            if row.get("id")==event_id:
                if action=="edit":self.events[i]=dict(event,id=event_id);return self.events[i]
                if action=="cancel":return self.events.pop(i)
        raise CalendarRefused("Calendar event changed or is missing; refresh and preview again.")

class CalendarService:
    def __init__(self,provider):self.provider=provider;self.proposals={};self.operations=[]
    def agenda(self,start,end,timezone):
        events=self.provider.agenda(start,end,timezone);overlap=set()
        for i,a in enumerate(events):
            for b in events[i+1:]:
                if _when(a["start"],timezone)<_when(b["end"],timezone) and _when(b["start"],timezone)<_when(a["end"],timezone):overlap.update((a.get("id"),b.get("id")))
        label=getattr(self.provider,"source_label","Google Calendar (fake provider)")
        return {"state":"current" if events else "empty","account":self.provider.account,"calendar":self.provider.calendar,
                "events":[dict(e,conflict=e.get("id") in overlap,source=label,timestamp=e["start"],state="conflict" if e.get("id") in overlap else "scheduled") for e in events]}
    def preview(self,action,event=None,event_id=None):
        if action not in ("create","edit","cancel"):raise CalendarRefused("Unsupported Calendar action.")
        if action!="create" and (not isinstance(event_id,str) or not _ID.fullmatch(event_id)):raise CalendarRefused("Calendar event ID is invalid.")
        value=validate_event(event) if action!="cancel" else None
        if action=="cancel":
            value=next((copy.deepcopy(x) for x in self.provider.events if x.get("id")==event_id),None)
            if not value:raise CalendarRefused("Calendar event is missing; refresh and preview again.")
        proposal={"id":secrets.token_hex(12),"action":action,"account":self.provider.account,"calendar":self.provider.calendar,
                  "event_id":event_id,"event":value,"notify_guests":bool(value and value["notify_guests"]),"expires":dt.datetime.now(dt.timezone.utc).timestamp()+600}
        proposal["digest"]=hashlib.sha256(json.dumps(proposal,sort_keys=True,separators=(",",":" )).encode()).hexdigest();self.proposals[proposal["id"]]=proposal
        return copy.deepcopy(proposal)
    def confirm(self,proposal_id,digest,approver=None):
        proposal=self.proposals.pop(proposal_id,None)
        if not proposal or proposal["expires"]<dt.datetime.now(dt.timezone.utc).timestamp() or proposal["digest"]!=digest:raise CalendarRefused("Calendar preview expired or changed; preview again.")
        from . import permissions  # F0 (D107): a cancel deletes the event (builder default: permanent delete)
        gated="permanent_delete" if proposal["action"]=="cancel" else "calendar_change"
        # `approver` is the CJ actor of the click handler that confirmed this exact preview (chat or dashboard)
        if not permissions.check(None,"calendar",gated,actor=approver,approval=permissions.Approval(gated,approver or "",proposal_id,digest)):
            raise CalendarRefused("This Calendar change needs your own confirmation.")
        result=self.provider.apply(proposal["action"],proposal["event_id"],proposal["event"])
        op={"action":proposal["action"],"before":copy.deepcopy(proposal["event"]) if proposal["action"]=="cancel" else None,
            "event_id":result.get("id") if isinstance(result,dict) else proposal["event_id"],"result":"applied"}
        self.operations.append(op);return {"operation":op,"result":result}
    def undo(self,index=-1):
        if not self.operations:raise CalendarRefused("No Calendar operation is available to undo.")
        op=self.operations[index]
        if op["action"]=="create":
            result=self.provider.apply("cancel",op["event_id"],None)
        elif op["action"]=="cancel":
            result=self.provider.apply("create",None,op["before"])
        else:raise CalendarRefused("Editing reversal requires a new exact preview.")
        op["result"]="undone";return result
