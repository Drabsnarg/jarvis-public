// Local push-to-talk dictation and independent local spoken replies. No cloud speech API.
(function(){
  'use strict';
  var UI=window.UI,api=window.JarvisApi,chat=document.getElementById('chat');if(!UI || !api || !chat)return;
  var cfg=null,held=false,generation=0,capture=null,timer=null,source=null,playContext=null,speechGeneration=0,lastAudio=null;
  var row=UI.el('div','g-row'),status=UI.el('span','g-faint','Microphone not checked. Local voice setup pending.');
  var hold=UI.btn('Hold to dictate; review before Send','g-btn'),speech=UI.btn('Speech off / text only','g-btn'),replay=UI.btn('Play latest reply','g-btn-sm');
  row.appendChild(hold);row.appendChild(speech);row.appendChild(replay);chat.appendChild(row);chat.appendChild(status);
  function values(){var out={};['input_enabled','spoken_enabled','wake_word','stt_model','tts_model','interpreter'].forEach(function(k){out[k]=cfg[k];});return out;}
  function stopSpeech(){speechGeneration++;if(source){try{source.stop();}catch(e){}source=null;}}
  function save(next){return UI.write('/api/voice',{action:'configure',values:next}).then(function(r){if(r.ok){cfg=r.data;paint();}return r;});}
  function paint(){
    if(!cfg)return;hold.disabled=!cfg.input_enabled || !cfg.stt_ready || !(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
    speech.textContent=cfg.spoken_enabled?'Speech on — switch to text only':'Speech off / text only — enable spoken replies';
    replay.disabled=!lastAudio || !cfg.spoken_enabled;
    status.textContent=!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia)?'Microphone unavailable in this browser. Spoken-output setting is independent.':
      (!cfg.input_enabled?'Microphone input is off in Settings > Local voice.':(!cfg.stt_ready?'Dictation is not ready. Missing: '+(cfg.stt_missing||[]).join('; ')+'.':'Microphone not checked. Hold to request permission; no listening outside a hold.'));
    var box=document.getElementById('voice-settings');if(!box)return;UI.clear(box);box.appendChild(UI.el('p','g-muted',cfg.note));
    box.appendChild(UI.el('p','g-faint','Dictation: '+(cfg.stt_ready?'ready to try (not yet used)':'not ready. Missing: '+(cfg.stt_missing||[]).join('; '))+'.'));
    box.appendChild(UI.el('p','g-faint','Spoken replies: '+(cfg.tts_ready?'ready to try (not yet used)':'not ready. Missing: '+(cfg.tts_missing||[]).join('; '))+'. Nothing is downloaded or installed from this page.'));
    var mic=UI.el('input'),spoken=UI.el('input'),stt=UI.input(cfg.stt_model || ''),tts=UI.input(cfg.tts_model || ''),interp=UI.input(cfg.interpreter || '');mic.type=spoken.type='checkbox';mic.checked=cfg.input_enabled;spoken.checked=cfg.spoken_enabled;
    box.appendChild(UI.field('Microphone input enabled (permission only on push-to-talk)',mic));box.appendChild(UI.field('Spoken replies enabled (independent of microphone availability)',spoken));
    box.appendChild(UI.field('Voice interpreter: full path to a python.exe that already has faster-whisper and piper-tts (it runs as you, only while voice is on)',interp));box.appendChild(UI.field('Existing local faster-whisper model folder',stt));box.appendChild(UI.field('Existing local Piper ONNX model file, with its JSON beside it',tts));
    box.appendChild(UI.el('p','g-faint','Wake word: off and unavailable. Voice settings stay at this PC; they are not changed from the phone.'));
    box.appendChild(UI.btn('Save local voice preferences','g-btn',function(){if(!spoken.checked)stopSpeech();if(!mic.checked)cancelCapture();save({input_enabled:mic.checked,spoken_enabled:spoken.checked,wake_word:false,stt_model:stt.value.trim(),tts_model:tts.value.trim(),interpreter:interp.value.trim()});}));
  }
  function releaseTracks(c){if(!c)return;c.stream.getTracks().forEach(function(t){t.stop();});c.processor.disconnect();c.input.disconnect();c.context.close();}
  function cancelCapture(){held=false;generation++;clearTimeout(timer);releaseTracks(capture);capture=null;status.style.color='';}
  function bytes64(bytes){var text='';for(var i=0;i<bytes.length;i+=8192)text+=String.fromCharCode.apply(null,bytes.subarray(i,i+8192));return btoa(text);}
  // D159: to 16 kHz with a low-pass first (windowed sinc, cutoff 7.2 kHz), so sound above 8 kHz cannot fold back into speech.
  function resample(all,rate){
    if(rate===16000)return all.length>480000?all.subarray(0,480000):all;
    var ratio=rate/16000,n=Math.min(480000,Math.floor(all.length/ratio)),out=new Float32Array(n),fc=Math.min(0.5,0.45/ratio),half=Math.ceil(8*Math.max(1,ratio)),step=256;
    var table=new Float32Array(2*half*step+1);
    for(var t=0;t<table.length;t++){var d=t/step-half,x=2*Math.PI*fc*d;table[t]=(d===0?1:Math.sin(x)/x)*0.5*(1+Math.cos(Math.PI*d/half));}
    for(var i=0;i<n;i++){
      var centre=i*ratio,k0=Math.max(0,Math.ceil(centre-half)),k1=Math.min(all.length-1,Math.floor(centre+half)),sum=0,weights=0;
      for(var k=k0;k<=k1;k++){var w=table[Math.round((k-centre+half)*step)];sum+=all[k]*w;weights+=w;}
      out[i]=weights>1e-6?sum/weights:0;
    }
    return out;
  }
  function wav(c){
    var length=c.chunks.reduce(function(n,a){return n+a.length;},0),all=new Float32Array(length),offset=0;c.chunks.forEach(function(a){all.set(a,offset);offset+=a.length;});
    var low=resample(all,c.rate),count=low.length,buffer=new ArrayBuffer(44+count*2),view=new DataView(buffer);
    function word(at,text){for(var k=0;k<text.length;k++)view.setUint8(at+k,text.charCodeAt(k));}
    word(0,'RIFF');view.setUint32(4,36+count*2,true);word(8,'WAVE');word(12,'fmt ');view.setUint32(16,16,true);view.setUint16(20,1,true);view.setUint16(22,1,true);view.setUint32(24,16000,true);view.setUint32(28,32000,true);view.setUint16(32,2,true);view.setUint16(34,16,true);word(36,'data');view.setUint32(40,count*2,true);
    for(var i=0;i<count;i++){var value=Math.max(-1,Math.min(1,low[i]));view.setInt16(44+i*2,value<0?value*32768:value*32767,true);}return new Uint8Array(buffer);
  }
  async function start(event){
    if(event)event.preventDefault();if(hold.disabled || held)return;held=true;var mine=++generation;stopSpeech();status.textContent='Requesting microphone permission…';
    var stream=null,context=null;
    try{
      stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1},video:false});
      if(!held || mine!==generation){stream.getTracks().forEach(function(t){t.stop();});if(!held)status.textContent='Released before the microphone was ready; nothing was recorded. Hold again to dictate.';return;}
      context=new AudioContext();var input=context.createMediaStreamSource(stream),processor=context.createScriptProcessor(4096,1,1);
      capture={stream:stream,context:context,input:input,processor:processor,chunks:[],rate:context.sampleRate};var active=capture;
      processor.onaudioprocess=function(e){if(held && capture===active)active.chunks.push(new Float32Array(e.inputBuffer.getChannelData(0)));};input.connect(processor);processor.connect(context.destination);
      status.textContent='● RECORDING — release to transcribe; maximum 30 seconds.';status.style.color='#d43f3f';timer=setTimeout(release,30000);
    }catch(error){if(stream && !capture)stream.getTracks().forEach(function(t){t.stop();});if(context && !capture)context.close();cancelCapture();status.textContent=error.name==='NotFoundError'?'Microphone unavailable. Spoken output remains independent.':(error.name==='NotAllowedError'?'Microphone permission was denied. Allow it for this page in the browser, then hold again. Text input still works.':'Microphone permission or capture unavailable. Text input still works.');}
  }
  async function release(){
    if(!held)return;held=false;var active=capture,mine=++generation;clearTimeout(timer);capture=null;status.style.color='';if(!active)return;releaseTracks(active);status.textContent='Transcribing locally…';
    try{var result=await api.post('/api/voice',{action:'transcribe',base64:bytes64(wav(active))});if(mine!==generation)return;
      if(!result.ok)throw Error(result.data && result.data.error || 'unconfigured');var input=chat.querySelector('.chat-input');input.value=result.data.text;input.focus();status.textContent='Dictation ready. Review the text, then press Send.';
    }catch(error){if(mine===generation)status.textContent=(error.message && error.message!=='unconfigured'?error.message+' ':'Local transcription unavailable. Check existing packages/models. ')+'Nothing was sent to cloud speech.';}
  }
  async function play(raw){
    if(!cfg || !cfg.spoken_enabled)return;stopSpeech();var mine=speechGeneration;
    if(!playContext)playContext=new AudioContext();await playContext.resume();var binary=atob(raw),bytes=new Uint8Array(binary.length);for(var i=0;i<bytes.length;i++)bytes[i]=binary.charCodeAt(i);
    var buffer=await playContext.decodeAudioData(bytes.buffer);if(mine!==speechGeneration || !cfg.spoken_enabled)return;source=playContext.createBufferSource();source.buffer=buffer;source.connect(playContext.destination);source.start();
  }
  speech.onclick=function(){if(!cfg)return;var next=values();next.spoken_enabled=!cfg.spoken_enabled;if(!next.spoken_enabled){cfg.spoken_enabled=false;stopSpeech();}if(!playContext)playContext=new AudioContext();playContext.resume();save(next);};
  replay.onclick=function(){if(lastAudio)play(lastAudio).catch(function(){status.textContent='Local playback unavailable.';});};
  hold.addEventListener('pointerdown',start);window.addEventListener('pointerup',release);hold.addEventListener('keydown',function(e){if(e.code==='Space')start(e);});hold.addEventListener('keyup',function(e){if(e.code==='Space'){e.preventDefault();release();}});
  window.addEventListener('pointercancel',cancelCapture);window.addEventListener('blur',cancelCapture);window.addEventListener('pagehide',function(){cancelCapture();stopSpeech();});
  document.addEventListener('visibilitychange',function(){if(document.hidden){cancelCapture();stopSpeech();}});
  document.addEventListener('jarvis:reply',async function(event){if(!cfg || !cfg.spoken_enabled || !cfg.tts_ready)return;var mine=++speechGeneration;
    try{var response=await api.post('/api/voice',{action:'speak',text:event.detail.text.slice(0,2000)});if(mine!==speechGeneration || !cfg.spoken_enabled)return;if(!response.ok)throw Error();lastAudio=response.data.base64;replay.disabled=false;await play(lastAudio);}catch(error){status.textContent='Local spoken output unavailable. The text reply is retained; use Play latest reply if playback needs a click.';}
  });
  function load(){api.get('/api/voice').then(function(s){if(s.release_disabled){row.hidden=true;status.textContent=s.error;var box=document.getElementById('voice-settings');if(box)box.textContent=s.error;return;}cfg=s;paint();}).catch(function(){status.textContent='Local voice connection unavailable. Text input still works.';});}
  document.addEventListener('jarvis:drawer',function(e){if(e.detail==='settings')load();});load();
})();
