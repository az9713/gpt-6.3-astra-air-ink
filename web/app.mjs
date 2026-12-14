import {Ink,Gate,AutoPen,pose,model,points,match} from './hand.mjs'
const $=id=>document.getElementById(id)
const presentation=new URLSearchParams(location.search).get('present')
if(presentation)document.body.classList.add('presentation')
const icons={
 lock:'M6 10h12v11H6z M8 10V7a4 4 0 0 1 8 0v3 M12 14v3',
 help:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0 M9 9a3 3 0 1 1 5 2l-2 2v1 M12 17h.01',
 camera:'M3 6h12v12H3z M15 10l6-4v12l-6-4',
 play:'M6 4l13 8-13 8z', pause:'M8 5v14 M16 5v14',
 download:'M12 3v12m-5-5 5 5 5-5 M4 16v4h16v-4',
 undo:'M3 10h12a6 6 0 0 1 0 12h-4 M8 5l-5 5 5 5',
 redo:'M21 10H9a6 6 0 0 0 0 12h4 M16 5l5 5-5 5',
 clear:'M2 14l12-12 8 8-10 10H8z M7 9l8 8 M11 20h11',
 spark:'M10 3Q9 12 2 13q7 1 8 9 1-8 8-9-7-1-8-10 M19 2v6m-3-3h6',
 pen:'M4 16L17 3l4 4L8 20l-5 1z M14 6l4 4', check:'M4 12l5 5L20 6', stop:'M5 5h14v14H5z'
}
function icon(key){return '<svg aria-hidden="true" viewBox="0 0 24 24" fill="'+(key==='play'?'currentColor':'none')+'" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="'+icons[key]+'"/></svg>'}
document.querySelectorAll('[data-icon]').forEach(i=>i.outerHTML=icon(i.dataset.icon))
const canvas=$('ink'),ctx=canvas.getContext('2d'),gate=new Gate(),video=document.createElement('video')
const pen=new AutoPen(), resultPanel=document.querySelector('.result')
let recentSave='',polling=false
$('player').append($('exports'))
video.playsInline=true;video.muted=true
let takes=[],token,current,frames=[],length=0,playing=false,rate=1,lastTick,epoch=0,rec=null,stream=null,held=false,device='',saving=false,arm=0,lastSeen=0,noticeTimer,fetchId=0,starting=false
function line(points,color,width,fill=false){
 if(!points.length)return
 ctx.beginPath();ctx.moveTo(...points[0]);for(const pt of points)ctx.lineTo(...pt)
 if(points.length===1)ctx.lineTo(points[0][0]+.02,points[0][1])
 ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke()
 if(fill){ctx.fillStyle=color;ctx.fill()}
}
function dot(p,r,c,outline=false){
 ctx.beginPath();ctx.arc(...p,r,0,2*Math.PI)
 if(outline){ctx.strokeStyle=c;ctx.lineWidth=3;ctx.stroke()}else{ctx.fillStyle=c;ctx.fill()}
}
function draw(strokes,hand=null,tip=null,zoom=false){
 ctx.resetTransform();ctx.clearRect(0,0,1200,900)
 ctx.scale(1.5,1.5);ctx.translate(-32,-88)
 ctx.lineJoin=ctx.lineCap='round'
 if(zoom&&frames.length){
  const pts=frames.map(row=>row[3]).filter(Boolean),xs=pts.map(p=>p[0]),ys=pts.map(p=>p[1])
  const x=Math.min(...xs),y=Math.min(...ys),w=Math.max(...xs)-x,h=Math.max(...ys)-y
  const k=Math.min(2.2,610/w,390/h)
  ctx.translate(432,402);ctx.scale(k,k);ctx.translate(-x-w/2,-y-h/2)
 }
 if(hand){
  line([0,1,5,9,13,17,0].map(i=>hand[i]),'#243755',3,true)
  for(const ids of [[0,1,2,3,4],[0,5,6,7,8],[5,9,10,11,12],[9,13,14,15,16],[13,17,18,19,20],[17,0]])line(ids.map(i=>hand[i]),'#798fc6',5)
  hand.forEach(p=>dot(p,5,'#b6c8fa'))
  line(hand.slice(5,9),'#dbe3fc',5)
 }
 ctx.shadowColor='#4af3c955';ctx.shadowBlur=15
 for(const s of strokes)line(s,'#67f5cd',5.4)
 ctx.shadowBlur=0
 if(tip){dot(tip,13,rec?.active?'#67f5cd':'#ffce83',true);dot(tip,4,'#fff')}
 const n=strokes.length
 $('stroke').textContent=n+' stroke'+(n===1?'':'s')
}
const time=t=>Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0')
function display(t){
 const paths=[];let hand,tip
 for(const [at,h,i,p] of frames){
  if(at>t+.00001)break
  hand=h;tip=p||h?.[8]
  if(p)(paths[i]??=[]).push(p)
 }
 const end=t>=length-.0001
 draw(paths,end?null:hand,end?null:tip,true)
 $('time').value=t;$('at').textContent=time(t)
 if(current)result(current,!end)
}
function stop(){
 playing=false;cancelAnimationFrame(arm)
 $('play').innerHTML=icon('play');$('play').setAttribute('aria-label','Play replay')
}
function play(){
 if(!frames.length||rec)return
 if(playing){stop();return}
 playing=true
 let t=+$('time').value
 if(t>=length-.001)t=0
 lastTick=performance.now()
 $('play').innerHTML=icon('pause');$('play').setAttribute('aria-label','Pause replay')
 const step=now=>{
  t=Math.min(length,t+(now-lastTick)/1000*rate);lastTick=now;display(t)
  if(t>=length)stop();else arm=requestAnimationFrame(step)
 }
 arm=requestAnimationFrame(step)
}
$('play').onclick=play
$('time').oninput=()=>{stop();display(+$('time').value)}
$('speed').onclick=()=>{rate=rate===1?.5:rate===.5?2:1;$('speed').textContent=rate+'×'}
function answer(value,source,title='My guess'){
 delete resultPanel.dataset.pen
 $('guessTitle').textContent=title;$('guess').textContent=value
 $('guess').classList.toggle('long',value.length>7)
 $('origin').textContent=source
}
const chosen=new Map()
const version=new URLSearchParams(location.search).get('reading')
function useSecond(t){
 if(!t?.second?.guess)return false
 if(presentation)return version==='second'
 return chosen.get(t.id)??(t.guess==='Unclear'&&t.second.guess!=='Unclear')
}
function selected(t){return useSecond(t)?{...t,...t.second}:t}
function readingPath(t){return t.id+(useSecond(t)?'/second':'')}
function result(original,partial=false){
 const t=selected(original),alt=original.second,second=useSecond(original)
 const reading=['reading','queued'].includes(t.state)
 const label=second?'Second guess':alt?.guess?'First guess':t.source==='Codex'?'My guess':'Local guess'
 const pending=alt?.state==='reading'
 let desc={blind:'Click Read again to read these strokes.',queued:'Reading your saved strokes…',rendering:'Making your video…',failed:'Video export failed. Your ink is saved.',reading:'Reading your handwriting on this computer…'}[t.state]||t.source+' · '+(t.video?'MP4 ready':'Trace saved')
 if(t.guess==='Unclear')desc='Click Read again for another local reading.'
 if(pending)desc='Checking this ink with a second model on your computer…'
 if(alt?.state==='failed'&&!alt.guess)desc='The second reader could not start. Click Retry.'
 if(alt?.guess){
  desc=(second?'First guess · '+original.guess:'Second guess · '+alt.guess)
  if(alt.guess===original.guess)desc=t.guess==='Unclear'?'Neither model could read this. Try larger, separated letters.':'Both readings agree.'
  if(second&&t.guess.endsWith('?'))desc+=' · Tentative'
 }
 if(presentation)desc=t.source==='Codex'?'Read by Codex from the ink alone':t.source==='Shape match'?'Local shape match':'Local handwriting recognition'
 const shown=t.guess||(reading?'Reading…':t.state==='failed'?'Saved':'Awaiting review')
 answer(partial?'…':shown,partial?'Following your strokes…':desc,reading?'Take saved':label)
 if(!partial){
  playback()
  if(!presentation&&!rec&&!starting){
   const saved=recentSave===t.id
   $('name').classList.toggle('saved',saved)
   $('name').textContent=name(t)+(saved?' · Saved':'')
   if(saved||alt){
    status(pending?'Reading again…':t.video?'Video ready':reading?'Reading…':'Take saved')
    note(pending?'Your first reading is saved. The second will appear here.':alt?.guess?'Play and download use the selected guess. The original is preserved.':t.video?'Press Play to watch your strokes. Download the MP4 or record a screen replay.':'Your ink is saved. Press Play to replay your strokes now.')
   }
  }
 }
}
function playback(){
 const t=rec||starting?null:selected(current)
 const alt=t?.second
 $('reread').disabled=!t||!frames.length||alt?.state==='reading'||['queued','reading'].includes(t.state)
 $('reread').textContent=alt?.state==='reading'?'Reading…':alt?.guess?(useSecond(current)?'Show first':'Show second'):alt?.state==='failed'?'Retry':'Read again'
 $('reread').title=alt?.guess?'Switch the reading used in replay and downloads':'Run a second handwriting model on this computer'
 const ready=!!t&&frames.length>0
 $('play').disabled=$('speed').disabled=$('time').disabled=!ready
 if(!ready){$('time').value=0;$('at').textContent=$('duration').textContent='0:00'}
 $('download').setAttribute('aria-disabled',String(!t?.video))
 if(t?.video)$('download').href='/take/'+readingPath(current)+'/movie'
 else $('download').removeAttribute('href')
 const hasScreen=t?.screen==='ready'
 $('screen').hidden=!hasScreen
 if(hasScreen)$('screen').href='/take/'+readingPath(current)+'/screen'
 $('record').hidden=hasScreen
 $('record').disabled=!t?.guess||t.screen==='recording'
 $('record').textContent=t?.screen==='recording'?'Recording…':t?.screen==='error'?'Retry recording':'Record screen'
}
$('reread').onclick=async()=>{
 if(!current||rec||starting)return
 const t=current
 stop()
 if(t.second?.guess){
  chosen.set(t.id,!useSecond(t))
  display(length)
  library()
  return
 }
 $('reread').disabled=true
 $('reread').textContent='Reading…'
 $('origin').textContent='Checking your saved strokes…'
 chosen.set(t.id,true)
 try{
  const response=await fetch('/api/reread/'+t.id,{method:'POST',headers:{'X-Ink-Token':token}})
  if(!response.ok)throw Error('Second reading unavailable. Please retry.')
  const updated=await response.json()
  if(current?.id===t.id&&!rec&&!starting){current=updated;display(length)}
  await refresh()
 }catch(err){
  if(current?.id===t.id&&!rec){playback();$('origin').textContent=err.message}
 }
}
$('record').onclick=async()=>{
 if(!current||rec)return
 $('record').disabled=true
 try{
  const response=await fetch('/api/screen/'+readingPath(current),{method:'POST',headers:{'X-Ink-Token':token}})
  if(!response.ok)throw Error('Could not start recording.')
  await refresh()
 }catch(e){note(e.message);$('record').disabled=false}
}
function name(t){return 'Take '+String(takes.length-takes.findIndex(x=>x.id===t.id)).padStart(2,'0')}
function library(){
 $('count').textContent=takes.length
 $('list').replaceChildren()
 for(const t of takes){
  const b=document.createElement('button'),im=new Image(),title=document.createElement('span'),meta=document.createElement('small')
  b.className='take'+(current?.id===t.id&&!rec?' selected':'')
  im.src='/take/'+t.id+'/ink';im.alt=''
  title.textContent=name(t)+'   ·   '+(selected(t).guess||'Awaiting guess')
  meta.textContent=t.id.slice(4,6)+'/'+t.id.slice(6,8)+'  ·  '+t.id.slice(9,11)+':'+t.id.slice(11,13)+'  ·  '+(t.video?'MP4':'Ink')
  title.append(meta);b.append(im,title);b.disabled=!!rec||starting
  b.onclick=()=>{$('takes').close();select(t)}
  $('list').append(b)
 }
 if(!takes.length)$('list').textContent='Your finished takes will appear here.'
}
async function refresh(){
 const resp=await fetch('/api/takes')
 if(!resp.ok)throw Error('Could not reach the local studio.')
 const data=await resp.json()
 token=data.token
 const changed=JSON.stringify(takes)!==JSON.stringify(data.takes)
 takes=data.takes
 if(changed)library()
 if(current&&!rec&&changed){
  current=takes.find(t=>t.id===current.id)||current
  if(!starting)result(current,playing&&+$('time').value<length)
 }
}
async function select(t){
 stop();const id=++fetchId;current=t;frames=[];library();buttons()
 if(t?.id!==recentSave){status('Camera off');note('')}
 $('prompt').hidden=!!t
 if(!t){$('prompt').textContent='Start the camera or draw with a pointer';draw([]);answer('—','Finish a take to see a reading.');return}
 $('name').textContent=name(t);result(t)
 const input=await (await fetch('/take/'+t.id+'/motion')).json()
 if(id!==fetchId||rec)return
 frames=[];let last=input[0][0],s=0,gap=0
 for(const [time,h,i,p] of input.slice(0,input.findLastIndex(f=>f[3])+1)){
  const dt=Math.max(0,time-last);last=time
  s+=Math.min(dt,Math.max(0,1.2-gap));gap=p?0:gap+dt
  frames.push([s,h,i,p])
 }
 length=Math.max(.1,s);$('time').max=length;$('duration').textContent=time(length);display(length)
}
let alertTimer
function note(msg){
 const alert=/unavailable|could not|disconnected|failed|tracking stopped/i.test(msg)
 $('note').classList.toggle('alert',alert)
 clearTimeout(alertTimer)
 if(alert)alertTimer=setTimeout(()=>$('note').classList.remove('alert'),6000)
 $('note').textContent=msg||(($('manual').checked?'Hold Space to write. Release to move.':'Point to draw. Make a loose fist to lift.')+'    V for 1 second erases one stroke.    Open palm for 2 seconds erases all.')
}
function status(s,on=false){
 $('live').classList.toggle('on',on);$('live').dataset.state=s;$('status').textContent=s
 if(!on||resultPanel.dataset.pen===s)return
 const manual=$('manual').checked
 const hint=s==='Drawing'?(manual?'Release Space to lift the pen.':'Make a loose fist to lift the pen.'):
  s==='Pen lifted'?(manual?'Move freely. Hold Space to draw.':'Move freely. Point again to draw.'):
  s==='Finding hand'?'Bring one hand into view.':s==='Lifting…'?'Hold still for a moment.':'Hold the pose or lower your hand to cancel.'
 answer(s,hint,'Camera on')
 resultPanel.dataset.pen=s
}
function buttons(){
 const busy=starting||saving, hasInk=!!rec?.strokes.length
 $('camera').innerHTML=starting?icon('stop')+'Cancel start':stream?icon('pause')+'Pause camera':icon('camera')+(rec?'Resume camera':'Start camera')
 $('camera').disabled=saving
 $('camera').classList.toggle('active',!!stream)
 $('alternate').disabled=busy
 $('alternate').setAttribute('aria-pressed',String(device==='pointer'))
 $('action').disabled=busy||!hasInk
 $('undo').disabled=$('clear').disabled=busy||!hasInk
 $('restore').disabled=busy||!rec?.backup
 $('cancel').disabled=busy||!rec
 $('history').disabled=busy||!!rec
 $('mode').disabled=saving
 $('manual').disabled=busy
 playback()
}
function message(s,progress){
 clearTimeout(noticeTimer);$('notice').hidden=false;$('message').textContent=s
 $('hold').hidden=progress===undefined
 if(progress!==undefined)$('hold').value=progress
 else noticeTimer=setTimeout(()=>$('notice').hidden=true,1800)
}
function lift(){held=false;pen.reset();rec?.lift()}
function erase(kind){
 if(!rec||saving)return
 lift()
 if(kind==='Restore'){if(!rec.backup)return;rec.restore();message('Ink restored')}
 else{
  if(!rec.strokes.length)return
  rec.erase(kind==='Clear all')
  message((kind==='Undo'?'Stroke erased':'All ink erased')+' · R to restore')
 }
 draw(rec.strokes);buttons()
}
$('undo').onclick=()=>erase('Undo');$('clear').onclick=()=>erase('Clear all');$('restore').onclick=()=>erase('Restore')
function cameraOff(){
 epoch++;starting=false;lift()
 stream?.getTracks().forEach(t=>t.stop());stream=null;video.srcObject=null
 gate.reset();status('Camera off');$('notice').hidden=true
 if(rec){
  device='pointer';canvas.classList.add('draw');draw(rec.strokes);$('prompt').hidden=true
  answer('Paused','Resume the camera or drag on the canvas.','Camera off')
  note('Your strokes are still here. Resume camera to keep writing.')
 }else if(current&&frames.length)display(length)
 buttons()
}
function begin(type){
 ++fetchId;stop();rec??=new Ink();lift();rec.tip=null;device=type;lastSeen=performance.now()
 draw(rec.strokes);$('name').classList.remove('saved');$('name').textContent='New take';$('prompt').hidden=true
 canvas.classList.toggle('draw',type==='pointer');library();buttons()
 answer(type==='camera'?($('manual').checked?'Hold Space':'Point to draw'):'Drag to draw',type==='camera'?'Show your index finger.':'Release to lift your pen.','Ready to draw')
 note('')
 canvas.focus({preventScroll:true})
}
function modeHint(){note($('mode').value==='auto'?'Finish take automatically reads one line of handwriting on this computer.':'Automatic matching works best with one capital letter, digit or simple shape.')}
$('manual').onchange=()=>{lift();gate.reset();delete resultPanel.dataset.pen;note('');if(rec)canvas.focus({preventScroll:true})}
$('mode').onchange=()=>{modeHint();if(rec)canvas.focus({preventScroll:true})}
async function start(){
 const run=++epoch;starting=true;buttons();stop();library();status('Preparing camera');note('Allow camera access when prompted. Only your hand outline will appear.')
 try{
  const detector=await model()
  if(run!==epoch)return
  const media=await navigator.mediaDevices.getUserMedia({video:{width:{ideal:640},height:{ideal:480},facingMode:'user'},audio:false})
  if(run!==epoch){media.getTracks().forEach(tr=>tr.stop());return}
  stream=media;video.srcObject=media;await video.play()
  if(run!==epoch)return
  starting=false;begin('camera')
  let old=-1,prev=0
  const tick=t=>{
   if(run!==epoch||!rec)return
   if(t-lastSeen>=300000||!media.active){cameraOff();return}
   if(video.readyState>=2&&video.currentTime!==old&&t-prev>=30){
    try{
     old=video.currentTime;prev=t
     const p=points(detector,video,t)
     const focused=document.hasFocus()&&!$('guide').open
     const manual=$('manual').checked
     const cmd=gate.update(t,rec.strokes.length&&focused&&(!manual||!held)?pose(p):'')
     if(cmd)erase(cmd)
     else if(gate.kind)message(gate.kind+' · Keep holding',gate.progress)
     else if(!$('hold').hidden)$('notice').hidden=true
     let drawing=false
     if(!focused){lift();rec.sample(t,p,false)}
     else if(manual){drawing=held&&!!p;rec.sample(t,p,held)}
     else drawing=pen.track(rec,t,p)
     const state=!p?'Finding hand':gate.kind|| (drawing?'Drawing':pen.down?'Lifting…':'Pen lifted')
     status(state,true)
     $('prompt').textContent='Raise your index finger'
     $('prompt').hidden=!!p||!!rec.strokes.length
     draw(rec.strokes,p,rec.tip)
     if(($('action').disabled&&rec.strokes.length)||(!$('restore').disabled&&!rec.backup))buttons()
    }catch(e){cameraOff();note('Hand tracking stopped. '+e.message);return}
   }
   requestAnimationFrame(tick)
  }
  requestAnimationFrame(tick)
 }catch(e){
  if(run!==epoch)return
  cameraOff();library();note('Camera unavailable. Check browser permission and close any other camera app, or draw with a pointer. '+e.message)
 }
}
function reset(){
 cameraOff();rec=null;device='';saving=false;canvas.classList.remove('draw')
 $('notice').hidden=true;buttons();note('');library()
}
$('cancel').onclick=()=>{if(rec?.strokes.length&&!confirm('Discard this unfinished take?'))return;reset();select(current)}
async function finish(){
 if(!rec?.strokes.length||saving)return
 cameraOff();saving=true;buttons();status('Saving…');answer('Saving…','Your camera is off.','Finishing take');note('Saving hand points and ink…')
 try{
  const response=await fetch('/api/takes',{method:'POST',headers:{'Content-Type':'application/json','X-Ink-Token':token},body:JSON.stringify({frames:rec.export(),mode:$('mode').value,match:$('mode').value==='fast'?match(rec.strokes):''})})
  if(!response.ok)throw Error('Could not save. Check the local server or take length.')
  const t=await response.json()
  recentSave=t.id
  reset()
  takes=[t,...takes.filter(x=>x.id!==t.id)]
  await select(t)
  if(!rec&&current?.id===t.id)message(name(t)+' saved · '+$('stroke').textContent)
 }catch(e){
  saving=false;buttons();status('Camera off')
  answer(rec?'Save failed':'Saved',rec?'Your strokes are still here. Try Finish take again.':'Open Saved takes to replay your ink.','Take status')
  note(e.message)
 }
}
$('action').onclick=finish
$('camera').onclick=()=>{if(starting||stream){cameraOff();library();if(!rec)note('');return}start()}
$('alternate').onclick=()=>{if(stream)cameraOff();begin('pointer')}
$('history').onclick=()=>$('takes').showModal()
$('help').onclick=()=>{$('guide').showModal();lift()}
function pointer(e){
 if(!rec||device!=='pointer'||!held||saving)return
 const box=canvas.getBoundingClientRect(),k=Math.min(box.width/800,box.height/600)
 const x=Math.round(432+(e.clientX-box.left-box.width/2)/k),y=Math.round(388+(e.clientY-box.top-box.height/2)/k)
 if(x<32||x>=832||y<88||y>=688){rec.lift();return}
 rec.sample(performance.now(),null,true,[x,y]);draw(rec.strokes,null,[x,y])
 if($('action').disabled||!$('restore').disabled)buttons()
}
canvas.onpointerdown=e=>{
 if(device!=='pointer'||saving||starting)return
 if($('guess').textContent==='Paused')begin('pointer')
 canvas.setPointerCapture(e.pointerId);held=true;pointer(e)
}
canvas.onpointermove=pointer
canvas.onpointerup=canvas.onpointercancel=()=>{if(device==='pointer'){lift();draw(rec.strokes)}}
window.addEventListener('keydown',e=>{
 if(!rec||saving||starting||$('guide').open||e.ctrlKey||e.metaKey||e.altKey||e.target.tagName==='SELECT')return
 if(e.code==='Space'&&device==='camera'){e.preventDefault();if($('manual').checked){held=true;gate.reset();$('notice').hidden=true}}
 if(e.repeat)return
 const cmd={KeyZ:'Undo',KeyC:'Clear all',KeyR:'Restore'}[e.code]
 if(cmd){e.preventDefault();erase(cmd)}
 if(e.code==='Enter'){e.preventDefault();finish()}
 if(e.code==='Escape'&&stream)cameraOff()
})
window.addEventListener('keyup',e=>{if(e.code==='Space'&&$('manual').checked)lift()})
window.addEventListener('blur',lift)
document.addEventListener('visibilitychange',()=>{if(document.hidden){stop();if(stream||starting)cameraOff()}})
window.addEventListener('pagehide',cameraOff)
window.addEventListener('beforeunload',e=>{if(rec?.strokes.length&&!saving){e.preventDefault();e.returnValue=true}})
note('')
buttons()
try{
 await refresh()
 await select(presentation?takes.find(t=>t.id===presentation):takes[0])
 if(presentation&&frames.length){
  $('status').textContent='Handwriting replay'
  $('play').innerHTML=icon('pause')
  display(0)
  document.body.dataset.ready='yes'
 }
}catch(e){note(e.message)}
async function poll(){
 if(polling||rec||starting||document.hidden)return
 polling=true
 try{await refresh()}catch{note('Local studio disconnected. Reopen the launcher to reconnect.')}
 finally{polling=false}
}
if(!presentation){
 setInterval(()=>{if([current?.state,current?.second?.state].some(s=>['queued','reading','rendering'].includes(s)))poll()},450)
 setInterval(poll,2600)
}
