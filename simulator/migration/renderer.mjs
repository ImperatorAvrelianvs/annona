import {flowStyle} from './flow-style.mjs';
const TAU=2*Math.PI;
// Geographical candidates are preserved as projected polylines. Abstract links
// get a modest schematic arc and are always dashed. Never call these surveyed paths.
export function linkGeometry(edge,nodes){
 const a=nodes[edge.i],b=nodes[edge.j],A=[a.x,a.y],B=[b.x,b.y];
 if(edge.geometry==='itinere_candidate')return {points:[A,...edge.points,B],candidate:true};
 const dx=B[0]-A[0],dy=B[1]-A[1],L=Math.hypot(dx,dy),bend=Math.min(edge.mode==='sea'?22:10,L*(edge.mode==='sea'?.10:.055));
 if(L<1e-9)return {points:[A,B],candidate:false};
 const C=[(A[0]+B[0])/2-dy/L*bend,(A[1]+B[1])/2+dx/L*bend];
 const steps=Math.max(4,Math.min(40,Math.ceil(L/5)));
 return {points:Array.from({length:steps+1},(_,k)=>{const t=k/steps,u=1-t;return [u*u*A[0]+2*u*t*C[0]+t*t*B[0],u*u*A[1]+2*u*t*C[1]+t*t*B[1]]}),candidate:false};
}
export function samplePolyline(points){
 let lengths=[0];for(let k=1;k<points.length;k++)lengths.push(lengths[k-1]+Math.hypot(points[k][0]-points[k-1][0],points[k][1]-points[k-1][1]));
 return {points,lengths,length:lengths.at(-1)};
}
export function atDistance(curve,d){
 const {lengths,length,points}=curve;const v=Math.max(0,Math.min(length,d));let lo=0,hi=lengths.length-1;
 while(hi-lo>1){const mid=(hi+lo)>>1;if(lengths[mid]<=v)lo=mid;else hi=mid}
 let dx=points[hi][0]-points[lo][0],dy=points[hi][1]-points[lo][1],t=(v-lengths[lo])/Math.max(1e-12,lengths[hi]-lengths[lo]);
 return {x:points[lo][0]+dx*t,y:points[lo][1]+dy*t,angle:Math.atan2(dy,dx)};
}
function path(ctx,pts,start=0,end=pts.length-1){ctx.beginPath();ctx.moveTo(...pts[start]);for(let k=start+1;k<=end;k++)ctx.lineTo(...pts[k]);}
function chevron(ctx,p,size,color,alpha){ctx.save();ctx.translate(p.x,p.y);ctx.rotate(p.angle);ctx.globalAlpha=alpha;ctx.strokeStyle=color;ctx.lineWidth=Math.min(1.3,size*.44);ctx.lineCap='round';ctx.lineJoin='round';ctx.beginPath();ctx.moveTo(-size,-size*.68);ctx.lineTo(size*.5,0);ctx.lineTo(-size,size*.68);ctx.stroke();ctx.restore()}
function bbox(points){let minX=Infinity,minY=Infinity,maxX=-Infinity,maxY=-Infinity;for(const [x,y] of points){minX=Math.min(minX,x);maxX=Math.max(maxX,x);minY=Math.min(minY,y);maxY=Math.max(maxY,y)}return {minX,minY,maxX,maxY}}
function visible(b,w,h,pad=8){return !(b.maxX< -pad||b.minX>w+pad||b.maxY< -pad||b.minY>h+pad)}
function screenPath(g,project){const points=g.points.map(p=>project(...p));return {...samplePolyline(points),box:bbox(points),candidate:g.candidate};}
function routeStroke(ctx,r){
 if(!r.candidate){ctx.setLineDash([3,3]);path(ctx,r.points);ctx.stroke();ctx.setLineDash([]);return;}
 // Core is the candidate road, while site-snap connectors use dashes.
 ctx.setLineDash([]);path(ctx,r.points,1,r.points.length-2);ctx.stroke();ctx.setLineDash([2,2]);path(ctx,r.points,0,1);ctx.stroke();path(ctx,r.points,r.points.length-2,r.points.length-1);ctx.stroke();ctx.setLineDash([]);
}
function distToRoute(x,y,r){let dmin=Infinity;const p=r.points;for(let j=1;j<p.length;j++){const a=p[j-1],b=p[j],dx=b[0]-a[0],dy=b[1]-a[1];const t=Math.max(0,Math.min(1,((x-a[0])*dx+(y-a[1])*dy)/Math.max(1e-12,dx*dx+dy*dy)));dmin=Math.min(dmin,Math.hypot(x-a[0]-dx*t,y-a[1]-dy*t));}return dmin;}
export class FlowRenderer{
 constructor(lines,particles,edges,nodes){this.lines=lines;this.particles=particles;this.lc=lines.getContext('2d');this.pc=particles.getContext('2d');this.edges=edges;this.nodes=nodes;this.geometry=edges.map(e=>linkGeometry(e,nodes));this.flow=Array(edges.length).fill(0);this.threshold=1;this.onlyCity=false;this.selected=null;this.showNetwork=false;this.motion=!matchMedia('(prefers-reduced-motion: reduce)').matches;this.routes=[];this.network=[];this.elapsed=0;this.last=null;this.raf=0;this.draws=0;this.width=0;this.height=0;this.dpr=1;this.viewKey='';this.screen=[];this.tick=this.tick.bind(this);this.maxParticles=1400;this.particleCount=0;}
 setView(project,w,h,dpr){const key=JSON.stringify([project(0,0),project(1,1),w,h,dpr]);if(key===this.viewKey)return;this.viewKey=key;this.width=w;this.height=h;this.dpr=dpr;for(const canvas of [this.lines,this.particles]){const ww=Math.round(w*dpr),hh=Math.round(h*dpr);if(canvas.width!==ww||canvas.height!==hh){canvas.width=ww;canvas.height=hh}}this.screen=this.geometry.map(g=>screenPath(g,project));this.rebuild();}
 setFrame(flow){if(flow.length!==this.edges.length||flow.some(q=>!Number.isFinite(q)||q<0))throw new Error('Invalid flow array');this.flow=Array.from(flow);this.rebuild()}
 setOptions(o){if(Object.keys(o).some(k=>this[k]!==o[k])){Object.assign(this,o);this.rebuild()}}
 setMotion(value){this.motion=Boolean(value);this.last=null;if(this.motion)this.start();else{cancelAnimationFrame(this.raf);this.raf=0;this.drawParticles()}}
 start(){if(!this.raf&&this.motion)this.raf=requestAnimationFrame(this.tick)}
 tick(now){this.raf=0;if(!this.motion)return;if(this.last!==null)this.elapsed+=Math.min(.1,(now-this.last)/1000);this.last=now;this.drawParticles();this.start()}
 clear(ctx){ctx.setTransform(this.dpr,0,0,this.dpr,0,0);ctx.clearRect(0,0,this.width,this.height)}
 candidates(k){const e=this.edges[k],g=this.screen[k];return (!this.onlyCity||e.i===this.selected||e.j===this.selected)&&visible(g.box,this.width,this.height);}
 rebuild(){if(!this.screen.length)return;this.routes=[];this.network=[];for(let k=0;k<this.edges.length;k++){if(!this.candidates(k))continue;const e=this.edges[k],g=this.screen[k],q=this.flow[k];if(this.showNetwork)this.network.push(g);const style=flowStyle(q,this.threshold);if(style)this.routes.push({k,e,q,style,...g});}this.routes.sort((a,b)=>a.q-b.q);this.drawLines();this.drawParticles();this.start();}
 drawLines(){const ctx=this.lc;this.clear(ctx);ctx.lineCap='round';ctx.lineJoin='round';ctx.lineWidth=.55;ctx.strokeStyle='rgba(102,84,70,.18)';for(const g of this.network)routeStroke(ctx,g);
 for(const r of this.routes){const s=r.style;ctx.globalAlpha=1;ctx.strokeStyle=`rgba(105,59,18,${.27+.25*s.intensity})`;ctx.lineWidth=Math.min(2.4,s.widthPx+.35);routeStroke(ctx,r);ctx.globalAlpha=s.opacity;ctx.strokeStyle=s.stroke;ctx.lineWidth=s.widthPx;ctx.shadowColor='#f5b640';ctx.shadowBlur=1.5*s.intensity;routeStroke(ctx,r);ctx.shadowBlur=0;ctx.globalAlpha=1;if(r.length>19)chevron(ctx,atDistance(r,r.length*.59),2.6,'#83521d',.77);}}
 drawParticles(){const ctx=this.pc;this.clear(ctx);this.draws++;this.particleCount=0;if(!this.motion)return;
 // Finite per-frame budget; round-robin phase prevents a perpetual preference for one direction.
 const targets=this.routes.map(r=>r.length<9?0:Math.min(18,Math.max(1,Math.ceil(r.length/r.style.particleSpacingPx))));const total=targets.reduce((a,b)=>a+b,0),factor=Math.min(1,this.maxParticles/Math.max(1,total));
 for(let index=0;index<this.routes.length;index++){const r=this.routes[index],s=r.style;if(!targets[index])continue;const count=Math.floor(targets[index]*factor);if(!count)continue;const phase=(this.elapsed*s.particleSpeedPxS+(r.k*31.719)%r.length)%r.length;for(let k=0;k<count;k++){const distance=(phase+k*r.length/count)%r.length,p=atDistance(r,distance),fade=Math.min(1,distance/5,(r.length-distance)/5);if(fade<=0||p.x< -5||p.y< -5||p.x>this.width+5||p.y>this.height+5)continue;this.particleCount++;ctx.save();ctx.globalAlpha=(.5+.47*s.intensity)*fade;ctx.translate(p.x,p.y);ctx.rotate(p.angle);ctx.lineCap='round';ctx.lineWidth=1.1;ctx.strokeStyle='#a66d24';ctx.beginPath();ctx.moveTo(-3.0,0);ctx.lineTo(.7,0);ctx.stroke();ctx.strokeStyle=s.intensity>.5?'#fff7c8':'#ffe2a0';ctx.lineWidth=1.25;ctx.beginPath();ctx.moveTo(-2,0);ctx.lineTo(1.5,0);ctx.stroke();ctx.restore();}}}
 hit(x,y,radius=5){let best=null,dmin=radius;for(const r of [...this.routes].reverse()){if(x<r.box.minX-radius||x>r.box.maxX+radius||y<r.box.minY-radius||y>r.box.maxY+radius)continue;const d=distToRoute(x,y,r);if(d<dmin){best=r;dmin=d}}return best}
 diagnostics(){return {rendered:this.routes.length,matchedRendered:this.routes.filter(r=>r.candidate).length,motion:this.motion,elapsed:this.elapsed,draws:this.draws,threshold:this.threshold,particleCount:this.particleCount,maxWidth:Math.max(0,...this.routes.map(r=>r.style.widthPx)),routes:this.routes.map(r=>({id:r.e.id,q:r.q,width:r.style.widthPx,intensity:r.style.intensity,a:r.points[0],b:r.points.at(-1),pointCount:r.points.length,candidate:r.candidate}))}}
}
