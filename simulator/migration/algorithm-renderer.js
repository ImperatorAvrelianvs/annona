// Blue signals depict successful distance relaxations, not shipments.
// Gold in routing mode is a recovered path, with OPTIONAL illustrative particles.
class AlgorithmRenderer extends FlowRenderer {
 constructor(...args){super(...args);this.info=null;this.messages=[];this.routeHighlight=[];this.demoCurve=null;this.demoQuantity=0;}
 setFrame(flow){this.info=null;this.messages=[];this.routeHighlight=[];this.demoCurve=null;this.demoQuantity=0;super.setFrame(flow)}
 setInformation(frame,route=null,quantity=0){this.info=frame;this.path=route?.edges||[];this.demoQuantity=quantity;this.flow=Array(this.edges.length).fill(0);this.rebuild()}
 rebuild(){
  if(!this.info){this.messages=[];this.routeHighlight=[];this.demoCurve=null;return super.rebuild()}
  if(!this.screen.length)return;
  this.routes=[];this.network=[];this.messages=[];this.routeHighlight=[];this.demoCurve=null;
  const chosen=new Set(this.info.edges);
  for(let k=0;k<this.edges.length;k++){const e=this.edges[k],g=this.screen[k];if(!visible(g.box,this.width,this.height))continue;if(this.showNetwork)this.network.push(g);if(chosen.has(k))this.messages.push({k,e,...g})}
  // Keep path order and all segments (including off-screen), so a particle
  // travels continuously from the source to the destination through junctions.
  this.routeHighlight=this.path.map(k=>({k,e:this.edges[k],...this.screen[k],demo:true,q:this.demoQuantity}));
  if(this.routeHighlight.length){const p=[];for(const r of this.routeHighlight)p.push(...r.points.slice(p.length?1:0));this.demoCurve=samplePolyline(p)}
  this.drawLines();this.drawParticles();this.start();
 }
 drawLines(){
  if(!this.info)return super.drawLines();const ctx=this.lc;this.clear(ctx);ctx.lineCap='round';ctx.lineJoin='round';ctx.lineWidth=.55;ctx.strokeStyle='rgba(90,103,110,.18)';for(const g of this.network)routeStroke(ctx,g);
  for(const r of this.messages){ctx.strokeStyle='#315f81';ctx.lineWidth=1.3;ctx.globalAlpha=.9;routeStroke(ctx,r);ctx.globalAlpha=1;if(r.length>18)chevron(ctx,atDistance(r,r.length*.68),2.8,'#315f81',1)}
  const s=this.demoQuantity>0?flowStyle(this.demoQuantity,0):null;
  for(const r of this.routeHighlight){ctx.strokeStyle='#886122';ctx.lineWidth=2.4;routeStroke(ctx,r);ctx.strokeStyle='#f8cd71';ctx.lineWidth=1.65;ctx.globalAlpha=.98;routeStroke(ctx,r);ctx.globalAlpha=1;if(r.length>18)chevron(ctx,atDistance(r,r.length*.65),2.8,'#83521d',.95)}
 }
 drawParticles(){
  if(!this.info)return super.drawParticles();const ctx=this.pc;this.clear(ctx);this.draws++;this.particleCount=0;if(!this.motion)return;
  for(const r of this.messages){if(r.length<5)continue;const p=atDistance(r,(this.elapsed*42+(r.k*13)%r.length)%r.length);if(p.x<0||p.y<0||p.x>this.width||p.y>this.height)continue;this.particleCount++;ctx.fillStyle='#e9f9ff';ctx.strokeStyle='#376a8e';ctx.lineWidth=.8;ctx.beginPath();ctx.arc(p.x,p.y,2,0,2*Math.PI);ctx.fill();ctx.stroke()}
  if(this.demoQuantity>0&&this.demoCurve?.length>0){const s=flowStyle(this.demoQuantity,0),curve=this.demoCurve,L=curve.length,count=Math.min(80,Math.max(1,Math.ceil(L/s.particleSpacingPx)));for(let k=0;k<count;k++){const d=(this.elapsed*s.particleSpeedPxS+k*L/count)%L,p=atDistance(curve,d);if(p.x<0||p.y<0||p.x>this.width||p.y>this.height)continue;this.particleCount++;ctx.save();ctx.translate(p.x,p.y);ctx.rotate(p.angle);ctx.lineCap='round';ctx.globalAlpha=.55+.4*s.intensity;ctx.strokeStyle='#94601e';ctx.lineWidth=2.2;ctx.beginPath();ctx.moveTo(-3,0);ctx.lineTo(2,0);ctx.stroke();ctx.strokeStyle='#fff2b1';ctx.lineWidth=1.4;ctx.beginPath();ctx.moveTo(-2,0);ctx.lineTo(2,0);ctx.stroke();ctx.restore()}}
 }
 hit(x,y,radius=5){if(!this.info)return super.hit(x,y,radius);let best=null,dm=radius;for(const r of [...this.routeHighlight,...this.messages]){if(x<r.box.minX-radius||x>r.box.maxX+radius||y<r.box.minY-radius||y>r.box.maxY+radius)continue;const d=distToRoute(x,y,r);if(d<dm){best=r;dm=d}}return best}
 diagnostics(){return {...super.diagnostics(),kind:this.info?'information':'grain',improvingMessages:this.messages.map(r=>r.k),highlightedPath:this.routeHighlight.map(r=>r.k),demoQuantity:this.demoQuantity,demoPathLength:this.demoCurve?.length??0}}
}
