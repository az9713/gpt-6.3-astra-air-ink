import {Recognizer} from './recognizer.mjs'
import {TEMPLATES} from './templates.mjs'
const templates=new Recognizer(TEMPLATES)
const shapes={
 Heart:[[[50,23],[35,6],[15,4],[1,18],[3,40],[50,95],[97,40],[99,18],[85,4],[65,6],[50,23]]],
 Triangle:[[[50,0],[100,90],[0,90],[50,0]]],
 Square:[[[0,0],[100,0],[100,100],[0,100],[0,0]]],
 Star:[[[50,0],[80,100],[0,37],[100,37],[20,100],[50,0]]],
 Plus:[[[0,50],[100,50]],[[50,0],[50,100]]],
 Minus:[[[0,50],[100,50]]],
 Infinity:[Array.from({length:65},(_,i)=>[50+50*Math.sin(i*Math.PI/32),50+27*Math.sin(i*Math.PI/16)])],
 Check:[[[0,55],[30,95],[100,0]]],
 Arrow:[[[0,50],[100,50]],[[60,10],[100,50],[60,90]]]
}
for(const [label,ss] of Object.entries(shapes))templates.add({label,strokes:ss.map(s=>s.map(([x,y])=>({x,y})))})
export function match(strokes){
 const r=templates.recognize(strokes.map(s=>s.map(([x,y])=>({x,y}))),'all').candidates[0]
 if(!r||r.distance>.085)return ''
 return r.label+(r.distance>.06?'?':'')
}
const dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1])
export function pose(p){
 if(!p)return ''
 const d=(i,j)=>dist(p[i],p[j]), scale=d(5,17)
 if(scale<29)return ''
 const ext=i=>d(i,0)-d(i-2,0)>.24*scale&&d(i,i-3)>1.32*d(i-2,i-3)
 if(ext(8)&&ext(12)){
  if(!ext(16)&&!ext(20)&&d(8,12)>.39*scale)return 'Undo'
  if(ext(16)&&ext(20)&&d(8,20)>1.18*scale&&d(4,5)>.48*scale)return 'Clear all'
 }
 return ''
}
export class Gate{
 constructor(){this.reset()}
 reset(){this.kind='';this.last=-1000;this.latched=false;this.progress=0}
 update(t,kind){
  if(!kind){
   if(t-this.last>130)this.kind=''
   if(t-this.last>500)this.latched=false
   return
  }
  if(this.latched){this.last=t;return}
  if(this.kind!==kind||t-this.last>260){this.kind=kind;this.start=t}
  this.last=t;this.progress=(t-this.start)/(kind==='Undo'?1000:2000)
  if(this.progress>=1){this.kind='';this.latched=true;return kind}
 }
}
// Measure the index fingertip relative to the palm, so that tilting the
// wrist or moving closer to the camera does not require a new calibration.
export function pointing(p,continuing=false){
 if(!p||pose(p))return false
 const d=(i,j)=>dist(p[i],p[j])
 const unit=Math.max(20,d(5,17),.75*d(0,9))
 const reach=(d(8,0)-d(6,0))/unit
 const lead=(d(8,0)-d(12,0))/unit
 const middle=(d(12,0)-d(10,0))/unit
 if(middle>.23&&lead<.25)return false
 return continuing ? (lead>.23||reach>.14) : (lead>.48||reach>.24&&lead>.12)
}
export class AutoPen{
 constructor(){this.reset()}
 reset(){this.down=false;this.pending=[];this.last=-1000}
 track(ink,t,p){
  if(t-this.last>190){this.reset();ink.lift()}
  this.last=t
  if(!p||pose(p)){
   this.pending=[]
   if(!p&&this.down){
    ink.sample(t,null,true)
    if(!ink.active)this.down=false
   }else{
    this.down=false
    ink.sample(t,p,false)
   }
   return false
  }
  if(pointing(p,this.down)){
   // Keep the start of a stroke while confirming a point. Restore a
   // momentary tilt at a corner only when the fingertip returns quickly.
   if(!this.down){
    this.pending.push([t,p])
    if(t-this.pending[0][0]<65)return false
    this.down=true
   }else this.pending.push([t,p])
   for(const [at,hand] of this.pending)ink.sample(at,hand,true)
   this.pending=[]
   return true
  }
  if(this.down){
   this.pending.push([t,p])
   if(t-this.pending[0][0]<135)return false
  }
  this.pending=[]
  this.down=false
  ink.sample(t,p,false)
  return false
 }
}
let detector
export async function model(){
 if(!detector){
  const {FilesetResolver,HandLandmarker}=await import('./mediapipe/vision_bundle.mjs')
  const files=await FilesetResolver.forVisionTasks('/mediapipe/wasm')
  detector=await HandLandmarker.createFromOptions(files,{baseOptions:{modelAssetPath:'/hand_landmarker.task',delegate:'CPU'},runningMode:'VIDEO',numHands:1,minHandDetectionConfidence:.45,minHandPresenceConfidence:.45,minTrackingConfidence:.45})
 }
 return detector
}
export function points(detector,video,t){
 const h=detector.detectForVideo(video,t).landmarks[0]
 if(!h)return null
 const w=video.videoWidth,v=video.videoHeight,k=Math.min(800/w,600/v)
 const p=h.map(l=>[Math.round(432+(.5-l.x)*k*w),Math.round(388+(l.y-.5)*k*v)])
 const [x,y]=p[8]
 return x>=32&&x<832&&y>=88&&y<688?p:null
}
export class Ink{
 constructor(){this.frames=[];this.strokes=[];this.last=-1000;this.tip=null;this.active=false}
 lift(){this.active=false}
 sample(t,p,down,mouse=null){
  const xy=mouse||p?.[8]
  const jump=this.tip&&xy?dist(this.tip,xy):0
  if(!xy){
   this.tip=null
   if(t-this.last>160)this.lift()
  }else{
   if(!mouse&&(jump>135||t-this.last>180))this.lift()
   const a=mouse||!this.tip||jump>135?1:Math.min(.94,.32+.022*jump)
   this.tip=xy.map((v,i)=>Math.round(v*a+(this.tip?.[i]||0)*(1-a)))
   this.last=t
   if(down){
    if(!this.active){this.strokes.push([]);this.active=true;this.backup=null}
    this.strokes.at(-1).push(this.tip)
   }else this.lift()
  }
  if(this.strokes.length)this.frames.push([t/1000,p,this.strokes.length-1,down&&xy?this.tip:null])
 }
 erase(all){
  this.lift()
  if(!this.strokes.length)return
  this.backup=[this.frames,this.strokes]
  this.strokes=all?[]:this.strokes.slice(0,-1)
  this.frames=all?[]:this.frames.filter(r=>r[2]<this.strokes.length)
 }
 restore(){
  if(!this.backup)return
  this.lift()
  ;[this.frames,this.strokes]=this.backup
  this.backup=null
 }
 export(){
  const until=this.frames.findLastIndex(r=>r[3])
  let previous=this.frames[0][0],s=0,gap=0
  const out=[]
  for(const [t,h,i,tip] of this.frames.slice(0,until+1)){
   const dt=Math.max(t-previous,0)
   previous=t
   if(!tip){if(gap>=1.2)continue;gap+=dt}
   s+=Math.min(dt,Math.max(0,1.2-gap))
   if(tip)gap=0
   out.push([+s.toFixed(4),h,i,tip])
  }
  return out
 }
}
