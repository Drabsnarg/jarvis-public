(function(){
  'use strict';
  var box=document.getElementById('personal-tasks'); if(!box||!window.JarvisApi)return;
  var active='today', data={tasks:[],settings:{}}, tabs=['today','upcoming','overdue','snoozed','completed','all'];
  function el(tag,cls,text){var n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;}
  function button(text,fn){var b=el('button','g-btn g-btn-sm',text);b.type='button';b.onclick=fn;return b;}
  function input(label,type,value){var wrap=el('label','g-field');wrap.appendChild(el('span','',label));var x=document.createElement(type==='textarea'?'textarea':'input');x.className='g-input';if(type==='textarea'){x.rows=3;x.maxLength=4000;}else x.type=type;x.value=value||'';wrap.appendChild(x);return {wrap:wrap,node:x};}
  function localValue(iso){if(!iso)return '';var d=new Date(iso);return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16);}
  function render(){box.textContent='';
    var nav=el('div','g-tabs');tabs.forEach(function(v){var b=button(v.charAt(0).toUpperCase()+v.slice(1),function(){active=v;render();});b.setAttribute('aria-pressed',String(active===v));nav.appendChild(b);});box.appendChild(nav);
    var form=el('div','settings-card');form.appendChild(el('h3','','Add a personal task'));
    var title=input('Title','text',''),notes=input('Notes (optional)','textarea',''),due=input('Due date and time (your local timezone)','datetime-local','');title.node.maxLength=200;
    var priority=document.createElement('select');priority.className='g-select';['normal','high','low'].forEach(function(v){var o=document.createElement('option');o.value=v;o.textContent=v;o.selected=v==='normal';priority.appendChild(o);});
    [title,notes,due].forEach(function(x){form.appendChild(x.wrap);});var pf=el('label','g-field','Priority');pf.appendChild(priority);form.appendChild(pf);
    var msg=el('p','g-muted','');form.appendChild(button('Add task',function(){
      if(!title.node.value.trim()){msg.textContent='Enter a title.';return;}
      var dt=due.node.value?new Date(due.node.value):null;
      var payload={action:'create',title:title.node.value,notes:notes.node.value,priority:priority.value,timezone:Intl.DateTimeFormat().resolvedOptions().timeZone||'local',due_utc:dt?dt.toISOString():null,source_type:'manual'};
      write(payload,msg);
    }));form.appendChild(msg);box.appendChild(form);
    var rows=(data.tasks||[]).filter(function(t){return active==='all'?t.status!=='dismissed':active==='completed'?t.status==='completed':active==='snoozed'?t.status==='snoozed':active==='overdue'?!!t.overdue:active==='today'?t.status!=='completed'&&(!t.due_utc||new Date(t.due_utc).toDateString()===new Date().toDateString()):t.status!=='completed'&&t.due_utc&&new Date(t.due_utc).toDateString()!==new Date().toDateString()&&new Date(t.due_utc)>new Date();});
    if(!rows.length)box.appendChild(el('p','g-muted','No tasks in this view. Enjoy it while it lasts.'));
    rows.forEach(function(t){var card=el('article','settings-card');card.appendChild(el('h3','',t.title));if(t.notes)card.appendChild(el('p','g-muted',t.notes));card.appendChild(el('p','g-muted',(t.due_utc?'Due '+new Date(t.due_utc).toLocaleString()+' · '+t.timezone+' · ':'No due date · ')+t.priority+' priority · '+t.status));
      if(t.overdue)card.appendChild(el('p','g-warning','Overdue reminder'));
      if(t.status==='completed'){card.appendChild(button('Reopen',function(){act('reopen',t.id);}));}
      else {card.appendChild(button('Complete',function(){act('complete',t.id);}));card.appendChild(button('Edit',function(){edit(t);}));card.appendChild(button('Snooze 1 hour',function(){act('snooze',t.id,{until_utc:new Date(Date.now()+3600000).toISOString()});}));card.appendChild(button('Dismiss reminder',function(){act('dismiss_reminder',t.id);}));}
      card.appendChild(button('Delete local task',function(){UI.confirm({title:'Delete this local task?',text:'This only removes the task stored on this PC.',ok:'Delete',danger:true}).then(function(ok){if(ok)act('delete',t.id);});}));box.appendChild(card);
    });
    var settings=el('details','settings-card');settings.appendChild(el('summary','','Reminder settings'));var s=data.settings||{};
    var reminder=input('Default reminder minutes','number',String(s.default_reminder_minutes||15)),start=input('Quiet hours start (HH:MM)','time',s.quiet_start||'22:00'),end=input('Quiet hours end (HH:MM)','time',s.quiet_end||'08:00'),ret=input('Completed task retention days','number',String(s.retention_days||90));
    [reminder,start,end,ret].forEach(function(x){settings.appendChild(x.wrap);});var notify=document.createElement('input');notify.type='checkbox';notify.checked=s.notifications!==false;var nf=el('label','g-field','Tray notifications');nf.appendChild(notify);settings.appendChild(nf);
    var missed=document.createElement('select');missed.className='g-select';[['deliver','Deliver missed reminders after restart'],['skip','Skip reminders whose due time passed']].forEach(function(x){var o=document.createElement('option');o.value=x[0];o.textContent=x[1];o.selected=s.missed_behavior===x[0];missed.appendChild(o);});settings.appendChild(missed);
    settings.appendChild(button('Save reminder settings',function(){post({action:'settings',settings:{default_reminder_minutes:Number(reminder.node.value),quiet_start:start.node.value,quiet_end:end.node.value,retention_days:Number(ret.node.value),notifications:notify.checked,missed_behavior:missed.value}}).then(load);}));box.appendChild(settings);
  }
  function post(body){return JarvisApi.post('/api/personal-tasks',body).then(function(r){if(!r.ok)throw Error(r.data.error||'Task request failed.');return r.data;});}
  function write(body,msg){post(body).then(function(r){if(r.result&&r.result.duplicate)msg.textContent='This task already exists.';else msg.textContent='Task saved locally.';load();}).catch(function(e){msg.textContent=e.message;});}
  function act(action,id,extra){post(Object.assign({action:action,id:id},extra||{})).then(load).catch(function(e){UI.toast(e.message);});}
  function edit(t){UI.ask({title:'Edit task',fields:[{label:'Task title',value:t.title},{label:'Task notes',value:t.notes||''},{label:'Due date and time in your local time (YYYY-MM-DDTHH:MM), blank for none',value:localValue(t.due_utc)}],ok:'Save task'}).then(function(v){if(!v)return;editSave(t,v[0],v[1],v[2]);});}  // v1.1.28: UI.ask, not prompt()
  function editSave(t,title,notes,due){var d=due?new Date(due):null;post({action:'edit',id:t.id,title:title,notes:notes,due_utc:d?d.toISOString():null,timezone:Intl.DateTimeFormat().resolvedOptions().timeZone||'local',priority:t.priority,source_type:t.source_type,source_reference:t.source_reference}).then(load).catch(function(e){UI.toast(e.message);});}
  function load(){JarvisApi.get('/api/personal-tasks?view='+encodeURIComponent(active)).then(function(r){data=r;render();}).catch(function(){box.textContent='Personal tasks are unavailable while JARVIS is offline.';});}
  document.addEventListener('jarvis:drawer',function(e){if(e.detail==='board')load();});
  document.addEventListener('jarvis:personal-task-created',function(e){var d=e.detail||{};post({action:'create',title:d.title,notes:d.notes||'',due_utc:d.due_utc||null,timezone:d.timezone||'local',priority:d.priority||'normal',source_type:'gmail_fixture',source_reference:d.source_reference||null}).then(load);});
})();
