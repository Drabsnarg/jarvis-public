// Fake-DOM driver for static/voice.js (no browser, no microphone). Prints one JSON object of observations.
'use strict';
var fs=require('fs'),vm=require('vm'),path=require('path');
var src=fs.readFileSync(process.env.VOICE_JS||path.join(__dirname,'..','20_SRC','jarvis_gui','static','voice.js'),'utf8');
var timers=[],now=0,posts=[],stops=0,streams=0,mode=process.argv[2];
function El(tag){return {tag:tag,children:[],listeners:{},style:{},hidden:false,disabled:false,value:'',textContent:'',appendChild:function(c){this.children.push(c);return c;},
  addEventListener:function(n,f){(this.listeners[n]=this.listeners[n]||[]).push(f);},focus:function(){},querySelector:function(){return input;}};}
var input=El('input');input.value='';
var chat=El('div');chat.querySelector=function(){return input;};
var win=El('window'),doc=El('document');doc.hidden=false;doc.getElementById=function(id){return id==='chat'?chat:null;};
var UI={el:function(t,c,x){var e=El(t);e.textContent=x||'';return e;},btn:function(t){var e=El('button');e.textContent=t;return e;}};
var cfg={input_enabled:true,spoken_enabled:false,wake_word:false,stt_model:'C:\\m',tts_model:'',stt_package:true,tts_package:false,stt_ready:mode!=='notready',stt_missing:['The faster-whisper package was not found in that interpreter'],interpreter:'C:\\p\\python.exe',note:'n'};
var api={get:function(){return Promise.resolve(cfg);},post:function(u,b){posts.push(b);if(mode==='refused')return Promise.resolve({ok:false,status:409,data:{error:'The faster-whisper package is not installed in this Python, so local dictation cannot run.'}});return Promise.resolve({ok:true,status:200,data:{text:'hello world'}});}};
function Track(){this.stop=function(){stops++;};}
var denied=mode==='denied',slow=mode==='slow';var gumResolve=null;
var nav={mediaDevices:{getUserMedia:function(){
  if(denied){var e=new Error('x');e.name='NotAllowedError';return Promise.reject(e);}
  streams++;var s={getTracks:function(){return [new Track()];}};
  if(slow)return new Promise(function(r){gumResolve=function(){r(s);};});return Promise.resolve(s);}}};
function Ctx(){this.sampleRate=parseInt(process.env.RATE||'16000',10);this.destination={};this.createMediaStreamSource=function(){return {connect:function(){},disconnect:function(){}};};
  var self=this;this.createScriptProcessor=function(){var p={connect:function(){},disconnect:function(){}};Ctx.last=p;return p;};this.close=function(){};}
var ctx={console:console,window:win,document:doc,navigator:nav,AudioContext:Ctx,Float32Array:Float32Array,Uint8Array:Uint8Array,ArrayBuffer:ArrayBuffer,DataView:DataView,Math:Math,Error:Error,String:String,Promise:Promise,
  btoa:function(s){return Buffer.from(s,'binary').toString('base64');},atob:function(s){return Buffer.from(s,'base64').toString('binary');},
  setTimeout:function(f,ms){timers.push({f:f,at:now+ms});return timers.length;},clearTimeout:function(id){if(id&&timers[id-1])timers[id-1]=null;}};
win.UI=UI;win.JarvisApi=api;vm.createContext(ctx);ctx.window=win;ctx.window.addEventListener=win.addEventListener.bind(win);
function fire(el,name,ev){(el.listeners[name]||[]).forEach(function(f){f(ev||{preventDefault:function(){},code:'Space'});});}
function tick(){return new Promise(function(r){setImmediate(r);});}
function advance(ms){now+=ms;timers.forEach(function(t,i){if(t&&t.at<=now){timers[i]=null;t.f();}});}
function chunk(){var fn=Ctx.last.onaudioprocess;fn({inputBuffer:{getChannelData:function(){return new Float32Array(4096).fill(0.25);}}});}
vm.runInContext(src,ctx);
var hold=chat.children[0].children[0],status=chat.children[1];
(async function(){
  await tick();await tick();var out={mode:mode,enabledAtLoad:!hold.disabled};
  fire(hold,'pointerdown');await tick();await tick();
  out.statusWhileHeld=status.textContent;out.holdWasEnabled=!hold.disabled;
  if(mode==='normal'){chunk();chunk();fire(win,'pointerup');await tick();await tick();await tick();
    out.posts=posts.length;out.action=posts[0]&&posts[0].action;out.b64Bytes=posts[0]&&Buffer.from(posts[0].base64,'base64').length;out.riff=posts[0]&&Buffer.from(posts[0].base64,'base64').slice(0,4).toString();
    out.chatBox=input.value;out.statusAfter=status.textContent;out.tracksStopped=stops;out.sentAnywhere=posts.some(function(p){return p.action==='send';});}
  if(mode==='timeout'){chunk();advance(29999);await tick();out.postsAt29999=posts.length;advance(2);await tick();await tick();await tick();out.postsAt30001=posts.length;out.tracksStopped=stops;out.chatBox=input.value;}
  if(mode==='denied'){out.tracksStopped=stops;out.posts=posts.length;out.statusAfter=status.textContent;}
  if(mode==='slow'){fire(win,'pointerup');await tick();gumResolve();await tick();await tick();await tick();out.posts=posts.length;out.tracksStopped=stops;out.streams=streams;out.statusAfter=status.textContent;}
  if(mode==='blur'){chunk();fire(win,'blur');await tick();out.tracksStopped=stops;out.posts=posts.length;fire(win,'pointerup');await tick();out.postsAfterRelease=posts.length;}
  if(mode==='refused'){chunk();fire(win,'pointerup');await tick();await tick();await tick();out.chatBox=input.value;out.statusAfter=status.textContent;}
  if(mode==='convert'){var raw=fs.readFileSync(process.env.INFILE),f=new Float32Array(raw.buffer,raw.byteOffset,raw.length/4);
    for(var o=0;o<f.length;o+=4096){var piece=f.slice(o,o+4096);if(piece.length<4096){var pad=new Float32Array(4096);pad.set(piece);piece=pad;}
      Ctx.last.onaudioprocess({inputBuffer:{getChannelData:function(){return piece;}}});}
    fire(win,'pointerup');await tick();await tick();await tick();fs.writeFileSync(process.env.OUTFILE,Buffer.from(posts[0].base64,'base64'));out.wrote=true;}
  if(mode==='notready'){out.holdDisabled=hold.disabled;out.status=status.textContent;}
  if(mode==='twice'){fire(hold,'pointerdown');await tick();out.streams=streams;}
  console.log(JSON.stringify(out));
})();
