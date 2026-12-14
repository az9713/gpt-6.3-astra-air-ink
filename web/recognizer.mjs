// Original symmetric nearest-point matcher over resampled multistroke paths.
const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
function length(stroke){let total=0;for(let i=1;i<stroke.length;i++)total+=distance(stroke[i-1],stroke[i]);return total;}
export function normalize(strokes,count=96){
  if(!Array.isArray(strokes)||strokes.length>16||strokes.reduce((n,s)=>n+(Array.isArray(s)?s.length:0),0)>4096)return null;
  const clean=strokes.map(s=>Array.isArray(s)?s.filter(p=>Number.isFinite(p?.x)&&Number.isFinite(p?.y)):[]).filter(s=>s.length>=2&&length(s)>0.001);
  if(!clean.length)return null;
  const points=clean.flat(),minX=Math.min(...points.map(p=>p.x)),maxX=Math.max(...points.map(p=>p.x)),minY=Math.min(...points.map(p=>p.y)),maxY=Math.max(...points.map(p=>p.y));
  const scale=Math.max(maxX-minX,maxY-minY);if(!scale)return null;
  const sizes=clean.map(length),total=sizes.reduce((a,b)=>a+b,0),alloc=sizes.map(size=>2+Math.floor((count-clean.length*2)*size/total));
  for(let i=0;alloc.reduce((a,b)=>a+b,0)<count;i++)alloc[i%alloc.length]++;
  const sampled=[];
  clean.forEach((stroke,k)=>{const n=alloc[k],cumulative=[0];for(let i=1;i<stroke.length;i++)cumulative.push(cumulative.at(-1)+distance(stroke[i-1],stroke[i]));let segment=1;
    for(let j=0;j<n;j++){const target=j*sizes[k]/(n-1);while(segment<cumulative.length-1&&cumulative[segment]<target)segment++;const a=stroke[segment-1],b=stroke[segment],span=cumulative[segment]-cumulative[segment-1],t=span?(target-cumulative[segment-1])/span:0;sampled.push({x:(a.x+(b.x-a.x)*t-minX)/scale,y:(a.y+(b.y-a.y)*t-minY)/scale});}});
  const center=sampled.reduce((s,p)=>({x:s.x+p.x/sampled.length,y:s.y+p.y/sampled.length}),{x:0,y:0});
  return {points:sampled.map(p=>({x:p.x-center.x,y:p.y-center.y})),strokeCount:clean.length};
}
function directed(a,b){let total=0;for(const p of a){let best=Infinity;for(const q of b){const d=(p.x-q.x)**2+(p.y-q.y)**2;if(d<best)best=d;}total+=Math.sqrt(best);}return total/a.length;}
export class Recognizer{
  constructor(templates=[]){this.templates=[];templates.forEach(t=>this.add(t));}
  add(template){if(!/^[a-zA-Z0-9]{1,16}$/.test(template.label))return false;const shape=normalize(template.strokes);if(!shape)return false;this.templates.push({...template,shape});return true;}
  recognize(strokes,mode='letters'){
    const input=normalize(strokes);if(!input)return {candidates:[],accepted:false,reason:'No usable strokes yet.'};
    const scores=new Map();
    for(const template of this.templates){if(mode==='letters'&&!/^[A-Z]$/.test(template.label)||mode==='digits'&&!/^\d$/.test(template.label))continue;
      const score=(directed(input.points,template.shape.points)+directed(template.shape.points,input.points))/2+Math.min(.035,Math.abs(input.strokeCount-template.shape.strokeCount)*.008);
      if(!scores.has(template.label)||score<scores.get(template.label))scores.set(template.label,score);
    }
    const ranked=[...scores].map(([label,distance])=>({label,distance})).sort((a,b)=>a.distance-b.distance);
    const best=ranked[0],margin=best&&ranked[1]?ranked[1].distance-best.distance:Infinity;
    return {candidates:ranked.slice(0,4),accepted:!!best&&best.distance<.085&&margin>=.012,margin,reason:best?'Shape matching only; distances are not probabilities.':'No templates for this character set.'};
  }
}
