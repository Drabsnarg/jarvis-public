// Local one-frame camera review. No upload, background capture, or persistence.
(function(root){
  'use strict';
  function stopped(stream){if(stream && stream.getTracks)stream.getTracks().forEach(function(track){track.stop();});}
  function Controller(getMedia,frame,analyze,show){
    this.getMedia=getMedia;this.frame=frame;this.analyze=analyze;this.show=show;
    this.generation=0;this.stream=null;this.busy=false;this.pendingReject=null;
  }
  Controller.prototype.cancel=function(){this.generation++;if(this.pendingReject){this.pendingReject(Error('Camera cancelled'));this.pendingReject=null;}stopped(this.stream);this.stream=null;this.busy=false;this.show('cancelled',null);};
  Controller.prototype.capture=async function(){
    if(this.busy)throw Error('Camera busy');
    this.busy=true;var mine=++this.generation,self=this,stream=null;
    this.show('requesting',null);
    var late=Promise.resolve().then(function(){return self.getMedia({audio:false,video:{width:{ideal:1280},height:{ideal:720}}});});
    late.then(function(s){if(mine!==self.generation)stopped(s);},function(){});
    var timer=null,rejectPending=null;
    var deadline=new Promise(function(_,reject){rejectPending=reject;self.pendingReject=reject;timer=setTimeout(function(){reject(Error('Camera timeout'));},10000);});
    try{
      stream=await Promise.race([late,deadline]);
      if(mine!==this.generation){stopped(stream);return;}
      this.stream=stream;this.show('capturing',null);
      var image=await this.frame(stream);
      stopped(stream);if(this.stream===stream)this.stream=null;
      if(mine!==this.generation)return;
      if(!image || !Number.isInteger(image.width) || !Number.isInteger(image.height) ||
         image.width<1 || image.height<1 || image.width>1280 || image.height>720 ||
         typeof image.dataUrl!=='string' || !/^data:image\/jpeg;base64,/.test(image.dataUrl) || image.dataUrl.length>1000000)
        throw Error('Frame exceeds local limits');
      var result=await this.analyze(image);
      if(mine!==this.generation)return;
      this.show('review',{image:image,result:result});
    }catch(e){if(mine===this.generation){this.show('error',null);this.generation++;this.busy=false;}}
    finally{clearTimeout(timer);if(this.pendingReject===rejectPending)this.pendingReject=null;stopped(stream);if(this.stream===stream)this.stream=null;if(mine===this.generation)this.busy=false;}
  };
  root.JarvisLookOnceController=Controller;
  if(!root.document)return;
  var chat=document.getElementById('chat');if(!chat)return;
  var section=document.createElement('section'),button=document.createElement('button'),cancel=document.createElement('button');
  var status=document.createElement('span'),preview=document.createElement('div');
  section.className='g-row';button.type=cancel.type='button';button.className=cancel.className='g-btn g-btn-sm';
  button.textContent='Look once';cancel.textContent='Cancel camera';cancel.hidden=true;
  status.textContent='Camera off. One frame only, stored in this page until discarded.';
  section.appendChild(button);section.appendChild(cancel);section.appendChild(status);chat.appendChild(section);chat.appendChild(preview);
  async function makeFrame(stream){
    var video=document.createElement('video');video.autoplay=true;video.muted=true;video.playsInline=true;video.srcObject=stream;
    try{
      await Promise.race([video.play(),new Promise(function(_,reject){setTimeout(function(){reject(Error('Frame timeout'));},5000);})]);
      var width=Math.min(1280,video.videoWidth||0),height=Math.min(720,video.videoHeight||0);
      if(width<1 || height<1)throw Error('No camera frame');
      var canvas=document.createElement('canvas');canvas.width=width;canvas.height=height;
      canvas.getContext('2d').drawImage(video,0,0,width,height);
      var dataUrl=canvas.toDataURL('image/jpeg',0.8);
      return {width:width,height:height,dataUrl:dataUrl,canvas:canvas};
    }finally{video.pause();video.srcObject=null;}
  }
  async function analyze(image){
    if(typeof BarcodeDetector!=='function')return 'Frame captured locally. QR reader unavailable in this browser.';
    try{var decoder=new BarcodeDetector({formats:['qr_code']});var codes=await decoder.detect(image.canvas);
      return codes.length?'QR text (untrusted; review only): '+String(codes[0].rawValue||'').slice(0,500):'No QR code detected. Frame ready for review.';
    }catch(e){return 'Local QR read unavailable. Frame ready for review.';}
  }
  function show(state,data){
    button.disabled=state==='requesting'||state==='capturing';cancel.hidden=!(state==='requesting'||state==='capturing'||state==='review');
    status.style.color=(state==='requesting'||state==='capturing')?'#d43f3f':'';
    status.textContent={requesting:'● CAMERA PERMISSION — cancel anytime',capturing:'● CAPTURING ONE FRAME',
      cancelled:'Camera off. Capture discarded.',error:'Camera unavailable or frame refused. Camera off.',review:'Camera off. Review this one frame.'}[state]||'Camera off.';
    preview.textContent='';if(data){var image=document.createElement('img');image.src=data.image.dataUrl;image.alt='Captured frame for review';image.style.maxWidth='320px';
      preview.appendChild(image);var result=document.createElement('p');result.textContent=String(data.result||'');preview.appendChild(result);}
  }
  var controller=new Controller(function(c){if(!navigator.mediaDevices||!navigator.mediaDevices.getUserMedia)throw Error('No camera');return navigator.mediaDevices.getUserMedia(c);},makeFrame,analyze,show);
  button.onclick=function(){controller.capture();};cancel.onclick=function(){controller.cancel();};
  root.addEventListener('pagehide',function(){controller.cancel();});
  document.addEventListener('visibilitychange',function(){if(document.hidden)controller.cancel();});
})(window);
