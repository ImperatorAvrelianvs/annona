import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {distributedDistances,dijkstraRoute,recoverRoute,shipmentDemo} from './routing.mjs';
const html=readFileSync(new URL('./migration-preview.html',import.meta.url),'utf8');
const data=JSON.parse(html.match(/<script type="application\/json" id="data">([\s\S]*?)<\/script>/)[1]);
const {nodes,edges}=data,n=nodes.length;assert.equal(n,677);assert.equal(edges.length,2208);assert(edges.every(e=>e.c>0&&e.capacity>0));
let pairs=0,roundMax=0;
for(let src=0;src<n;src++){
 const run=distributedDistances(n,edges,src);roundMax=Math.max(roundMax,run.frames.length-1);assert.equal(run.frames.at(-1).changed.length,0);assert.equal(run.frames.at(-1).reachable,n);
 // All predecessor paths must connect the proper endpoints, attain the
 // independently computed Dijkstra distance and respect the bottleneck.
 for(let dst=0;dst<n;dst++){
  const r=recoverRoute(edges,src,dst,run.dist,run.pred);assert(r);let u=src,cap=Infinity,cost=0;
  for(const k of r.edges){const e=edges[k];assert.equal(e.i,u);u=e.j;cap=Math.min(cap,e.capacity);cost+=e.c;}
  assert.equal(u,dst);assert(Math.abs(cost-run.reference.dist[dst])<=1e-8*Math.max(1,cost));assert.equal(r.capacity,src===dst?0:cap);
  if(src!==dst){assert(shipmentDemo(r,cap*1000,true).valid);assert.equal(shipmentDemo(r,cap*1000+1,true).quantity,0);assert.equal(shipmentDemo(r,cap*1000,false).quantity,0);}else assert.equal(shipmentDemo(r,1,true).quantity,0);
  pairs++;
 }
}
for(const name of ['Roma','Alexandria']){const saved=data.routing[name],run=distributedDistances(n,edges,saved.source);assert.equal(run.frames.length,saved.frames.length);for(let i=0;i<run.frames.length;i++)for(let j=0;j<n;j++){const a=run.frames[i].distances[j],b=saved.frames[i].distances[j];if(a===null||b===null)assert.equal(a,b);else assert(Math.abs(a-b)<1e-8);}}
const fixture=[{i:0,j:1,c:2,km:10,days:1,capacity:4},{i:0,j:1,c:1,km:12,days:2,capacity:3},{i:1,j:2,c:1,km:11,days:1,capacity:2}];
const r=distributedDistances(4,fixture,0),p=recoverRoute(fixture,0,2,r.dist,r.pred);assert.deepEqual(p.edges,[1,2]);assert.equal(p.capacity,2);assert.equal(recoverRoute(fixture,0,3,r.dist,r.pred),null);assert(!shipmentDemo(p,NaN,true).valid);assert(!shipmentDemo(p,-1,true).valid);
console.log(`PASS ${n} BF origins, ${pairs} ordered endpoint pairs incl. self-pairs; all recovered costs match Dijkstra, all paths continuous, all bottlenecks verified; maximum ${roundMax} rounds incl. stability check; frozen Roma/Alexandria traces agree; parallel links, disconnected and invalid quantity cases`);
