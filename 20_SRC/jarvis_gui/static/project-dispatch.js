// Exact-action project requests and local approval inbox. No command or provider runs in the page.
(function(){
  "use strict";
  var UI=window.UI,api=window.JarvisApi;if(!UI||!api)return;var el=UI.el;
  function write(body){return UI.write('/api/projects/dispatch',body);}
  function open(project){
    var dlg=UI.dialog({title:project+' · supervised tasks',build:function(body){body.appendChild(el('p','','Loading…'));}});
    function load(){api.get('/api/projects/dispatch?project='+encodeURIComponent(project)).then(render);}
    function action(body){return write(Object.assign({project:project},body)).then(function(r){if(r.ok)load();return r;});}
    function render(d){
      var p=UI.clear(dlg.body);if(!d.connected){p.appendChild(el('p','g-muted',d.error||'Engine not connected.'));return;}
      p.appendChild(el('p','g-muted',d.limits));p.appendChild(el('p','g-faint',d.integration));
      var cfg=d.config,inputs={};
      Object.keys(cfg).filter(function(k){return k!=='version';}).forEach(function(k){
        var x;
        if(k==='engine')x=UI.select([['codex','Codex'],['claude','Claude Code']],cfg[k]);
        else if(typeof cfg[k]==='boolean'){x=el('input');x.type='checkbox';x.checked=cfg[k];}
        else x=UI.input(cfg[k],{type:typeof cfg[k]==='number'?'number':'text'});
        inputs[k]=x;p.appendChild(UI.field(k.replace(/_/g,' '),x));
      });
      p.appendChild(el('p','g-faint','Account verified means CJ has checked the existing CLI account and permission profile. Jarvis has not signed in or tested billing. Native codex.exe/claude.exe only; API keys and npm shims are not accepted here. Jarvis supplies only reviewed text; verify the CLI’s own account and global configuration before enabling. These jobs cannot edit project files.'));
      p.appendChild(UI.btn('Save project controls','',function(){var values={};Object.keys(inputs).forEach(function(k){values[k]=typeof cfg[k]==='boolean'?inputs[k].checked:typeof cfg[k]==='number'?Number(inputs[k].value):inputs[k].value;});action({action:'configure',values:values});}));
      var prompt=UI.input('',{multiline:true,maxlength:'16000'});prompt.style.minHeight='180px';p.appendChild(UI.field('Exact prompt to review',prompt));
      p.appendChild(UI.btn('Draft from project context','',function(){write({action:'draft',project:project}).then(function(r){if(r.ok)prompt.value=r.data.state.prompt;});}));
      p.appendChild(UI.btn('Request approval','g-btn-primary',function(){action({action:'propose',prompt:prompt.value});}));
      p.appendChild(el('h4','','One-file project work'));
      p.appendChild(el('p','g-faint','Select one existing ordinary UTF-8 text file, up to 4096 bytes. Its exact content joins the reviewed prompt. The CLI only proposes JSON. A separate exact approval is required to replace this file; the original bytes remain in the approval for manual recovery. No file creation, deletion or arbitrary commands.'));
      var file=UI.input('');p.appendChild(UI.field('Project-relative file (forward slashes)',file));
      p.appendChild(UI.btn('Request file-work approval','',function(){action({action:'file_work',path:file.value,prompt:prompt.value});}));
      p.appendChild(el('h4','','Time-limited waiver (this exact draft only)'));
      var seconds=UI.input('900',{type:'number',min:'30',max:'3600'}),count=UI.input('1',{type:'number',min:'1',max:'10'});
      p.appendChild(UI.field('Expires after seconds',seconds));p.appendChild(UI.field('Maximum identical launches',count));
      if(d.waiver)p.appendChild(el('p','','Expires '+new Date(d.waiver.expires*1000).toLocaleString()+' · '+d.waiver.remaining+' uses left'));
      p.appendChild(UI.btn('Approve bounded waiver','',function(){UI.confirm({title:'Approve repeated draft launches?',text:'Only this exact project, prompt, executable, settings and time limit, for the shown expiry and count. No destructive actions, secrets, sends, spending or publishing.',ok:'Approve scope'}).then(function(y){if(y)action({action:'waiver',prompt:prompt.value,seconds:Number(seconds.value),count:Number(count.value)});});}));
      p.appendChild(UI.btn('Revoke waiver','',function(){action({action:'revoke'});}));
      p.appendChild(el('h4','','Optional GPT API prompt drafting (off)'));
      p.appendChild(el('p','g-faint','Connection setup only. No API adapter is enabled; no paid calls. Account reference, model and daily cost cap are required before a separately verified connection can be enabled.'));
      var dc=d.prompt_drafter,account=UI.input(dc.account_ref),model=UI.input(dc.model),cap=UI.input(dc.cost_cap,{type:'number',min:'0',max:'100'});
      p.appendChild(UI.field('Account reference (no key)',account));p.appendChild(UI.field('Model',model));p.appendChild(UI.field('Daily cost cap (USD)',cap));
      p.appendChild(UI.btn('Save disabled drafting connection','',function(){write({action:'configure_drafter',values:{enabled:false,account_ref:account.value,model:model.value,cost_cap:Number(cap.value)}});}));
      jobs(p,d.jobs.filter(function(j){return j.payload.project_id===project;}),load);
      inbox(p,d.approvals,load);
    }
    load();
  }
  function jobs(p,rows,done){
    p.appendChild(el('h4','','Owned process jobs'));
    rows.forEach(function(j){var c=el('div','g-card');c.appendChild(el('p','',j.payload.project_id+' · '+j.state));
      c.appendChild(el('pre','',j.result||'No result yet.'));
      if(j.state==='done' && j.payload.file_work)c.appendChild(UI.btn('Review proposed file replacement','',function(){write({action:'review_write',id:j.id}).then(done||refresh);}));
      if(j.state==='running')c.appendChild(UI.btn('Stop owned job','',function(){write({action:'stop',id:j.id}).then(done||refresh);}));p.appendChild(c);
    });
  }
  function inbox(p,rows,done){
    rows.filter(function(a){return (a.kind==='project_dispatch'||a.kind==='project_file_write')&&(a.state==='pending'||a.kind==='project_file_write'&&(a.state==='approved'||a.state==='consumed'));}).forEach(function(a){
      var c=el('div','g-card'),q=a.payload.request;
      if(a.kind==='project_file_write'){
        c.appendChild(el('h4','','Replace '+q.project_id+'/'+q.path+'?'));
        c.appendChild(el('p','',q.limits));c.appendChild(el('p','','Expires '+new Date(a.expires*1000).toLocaleString()));
        c.appendChild(el('p','','Original SHA256: '+q.before_sha256));
        c.appendChild(el('h4','','Original content'));
        var originalBytes=Uint8Array.from(atob(q.before_base64),function(x){return x.charCodeAt(0);});
        c.appendChild(el('pre','',new TextDecoder().decode(originalBytes)));
        c.appendChild(el('h4','','Exact replacement'));c.appendChild(el('pre','',q.replacement));
        c.appendChild(UI.btn('Download original for recovery','',function(){var bytes=Uint8Array.from(atob(q.before_base64),function(x){return x.charCodeAt(0);}),u=URL.createObjectURL(new Blob([bytes]));var link=el('a');link.href=u;link.download=q.path.split('/').pop()+'.original';link.click();setTimeout(function(){URL.revokeObjectURL(u);},1000);}));
        if(a.state==='pending')[['approve','Approve exact replacement'],['reject','Reject']].forEach(function(x){c.appendChild(UI.btn(x[1],'',function(){write({action:'decide',id:a.id,sha256:a.sha256,decision:x[0]}).then(done);}));});
        else if(a.state==='approved') c.appendChild(UI.btn('Apply approved replacement','g-btn-primary',function(){write({action:'apply_write',id:a.id,sha256:a.sha256}).then(done);}));
        if(a.state==='consumed')c.appendChild(el('p','g-muted','Write result: '+(a.execution?(a.execution.state==='applying'?'applying or interrupted; verify the file before manual recovery':a.execution.state):'unknown')+'. The approval cannot run again; original content remains available for recovery.'));
        p.appendChild(c);return;
      }
      c.appendChild(el('h4','','Approve '+q.engine+' draft for '+q.project_id+'?'));
      c.appendChild(UI.kv([['Project',q.project],['Executable',q.executable],['Time limit',q.max_seconds+' seconds'],['Limits',q.limits],['Expiry',new Date(a.expires*1000).toLocaleString()]]));
      c.appendChild(el('pre','',q.prompt));
      [['approve','Approve exact action'],['reject','Reject']].forEach(function(x){c.appendChild(UI.btn(x[1],'',function(){write({action:'decide',id:a.id,sha256:a.sha256,decision:x[0]}).then(function(r){if(r.ok)done();});}));});p.appendChild(c);
    });
  }
  function refresh(){var p=document.getElementById('managed-approvals');if(!p)return;api.get('/api/projects/dispatch').then(function(d){
    UI.clear(p);if(!d.connected){p.hidden=true;return;}p.hidden=false;inbox(p,d.approvals,refresh);jobs(p,d.jobs);
  });}
  document.addEventListener('jarvis:drawer',function(e){if(e.detail==='notify')refresh();});
  window.JarvisProjectDispatch={open:open};
})();
