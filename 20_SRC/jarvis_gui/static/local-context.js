(function(){
  'use strict';
  var box=document.getElementById('local-context-settings');if(!box||!window.JarvisApi)return;
  var keys=['health','project_status','recent_files','tasks','connectors','storage','reviews','failures','drafts'];
  function el(tag,cls,text){var n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;}
  function load(){JarvisApi.get('/api/local-context').then(function(d){render(d);}).catch(function(){box.textContent='Local Context settings are unavailable.';});}
  function render(d){box.textContent='';if(!d.connected){box.appendChild(el('p','g-muted','Engine unavailable. Local Context has no folder access.'));return;}
    var s=d.settings||{}, paths=el('label','g-field'),label=el('span','','Allowed folders (one existing local folder per line; empty means no filesystem access)'),area=document.createElement('textarea');area.className='g-input';area.rows=4;area.maxLength=5120;area.value=(s.allowed_folders||[]).join('\n');paths.appendChild(label);paths.appendChild(area);box.appendChild(paths);
    box.appendChild(el('p','g-muted','Only file names and modification times are read. Contents, credentials and hidden command data are never sent. Network shares, drive roots, links and junctions are refused.'));
    var sources=el('fieldset','settings-card');sources.appendChild(el('legend','','Sources'));var names={health:'JARVIS health',project_status:'Project status',recent_files:'Recent files',tasks:'Upcoming personal tasks',connectors:'Connector status',storage:'Storage warnings',reviews:'Pending reviews',failures:'Recent failures',drafts:'Local draft proposals'};var checks={};
    keys.forEach(function(k){var line=el('label','g-field',names[k]);var c=document.createElement('input');c.type='checkbox';c.checked=!!(s.sources||{})[k];checks[k]=c;line.appendChild(c);sources.appendChild(line);});box.appendChild(sources);
    var recency=el('label','g-field','Recent files window (days)'),r=document.createElement('input');r.type='number';r.min='1';r.max='365';r.value=String(s.recency_days||14);r.className='g-input';recency.appendChild(r);box.appendChild(recency);
    var msg=el('p','g-muted',''),advanced=el('details','settings-card');advanced.appendChild(el('summary','','Advanced settings: local integration launcher'));
    advanced.appendChild(el('pre','',JSON.stringify({mcpServers:{'jarvis-local-context':d.launcher}},null,2)));
    advanced.appendChild(el('p','g-muted','For a compatible local integration host, copy this launcher. It uses the installed engine and closes with the host.'));
    box.appendChild(advanced);
    var row=el('div','g-row');var save=el('button','g-btn g-btn-primary','Save Local Context settings');save.type='button';save.onclick=function(){var values={allowed_folders:area.value.split(/\r?\n/).map(function(x){return x.trim();}).filter(Boolean),sources:{},recency_days:Number(r.value)};keys.forEach(function(k){values.sources[k]=checks[k].checked;});JarvisApi.post('/api/local-context',{action:'settings',settings:values}).then(function(x){if(!x.ok){msg.textContent=(x.data&&x.data.error)||'Settings were not saved.';return;}msg.textContent='Local Context settings saved. No folder contents were read during setup.';load();}).catch(function(){msg.textContent='Settings could not be saved.';});};row.appendChild(save);
    var preview=el('button','g-btn g-btn-sm','Preview recent files');preview.type='button';preview.onclick=function(){JarvisApi.get('/api/local-context/results?source=recent_files').then(function(x){var lines=['State: '+x.state,'Source: '+x.source,'Timestamp: '+x.timestamp].concat((x.data||[]).map(function(f){return f.name+' · '+f.modified_at+' · '+f.source;}));msg.textContent=lines.join('\n');}).catch(function(){msg.textContent='Recent files are unavailable.';});};row.appendChild(preview);box.appendChild(row);box.appendChild(msg);
  }
  document.addEventListener('jarvis:drawer',function(e){if(e.detail==='settings')load();});
})();
