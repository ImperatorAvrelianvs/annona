// Routing laboratory. The relaxation uses a snapshot of previous-round distances:
// each edge uses only its endpoints' local state. The browser schedules the round
// and detects convergence globally; it is not a distributed termination protocol.
// All ORBIS costs in this release are strictly positive.
export function dijkstraRoute(n, edges, source) {
  const dist=Array(n).fill(Infinity), pred=Array(n).fill(-1), done=Array(n).fill(false);
  const out=Array.from({length:n},()=>[]);
  for(let k=0;k<edges.length;k++){const e=edges[k];if(!Number.isFinite(e.c)||e.c<0)throw new Error('Dijkstra requires nonnegative finite costs');out[e.i].push(k)}
  dist[source]=0;
  for(let a=0;a<n;a++){
    let u=-1;for(let i=0;i<n;i++)if(!done[i]&&(u===-1||dist[i]<dist[u]))u=i;
    if(u===-1||!Number.isFinite(dist[u]))break;
    done[u]=true;
    for(const k of out[u]){const e=edges[k],v=e.j,z=dist[u]+e.c;if(z<dist[v]){dist[v]=z;pred[v]=k}}
  }
  return {dist,pred};
}
export function distributedDistances(n,edges,source) {
  if(!Number.isInteger(source)||source<0||source>=n)throw new RangeError('Invalid source');
  const ref=dijkstraRoute(n,edges,source);
  let dist=Array(n).fill(Infinity),pred=Array(n).fill(-1);dist[source]=0;
  const frames=[];
  const equal=(a,b)=>a===b||Number.isFinite(a)&&Number.isFinite(b)&&Math.abs(a-b)<=1e-9*Math.max(1,Math.abs(b));
  function frame(round,changed,arcs){frames.push({round,distances:dist.map(v=>Number.isFinite(v)?v:null),changed,edges:arcs,reachable:dist.filter(Number.isFinite).length,settled:dist.reduce((a,v,i)=>a+Number(equal(v,ref.dist[i])),0),messages:round*edges.length})}
  frame(0,[],[]);
  // n-1 rounds suffice for distances, with one additional stability check.
  for(let k=1;k<=n;k++){
    const next=dist.slice(),p=pred.slice();
    for(let j=0;j<edges.length;j++){const e=edges[j],z=dist[e.i]+e.c;if(z<next[e.j]){next[e.j]=z;p[e.j]=j}}
    const changed=[];for(let i=0;i<n;i++)if(next[i]<dist[i])changed.push(i);
    dist=next;pred=p;frame(k,changed,changed.map(i=>pred[i]));if(!changed.length)break;
  }
  if(dist.some((v,i)=>!equal(v,ref.dist[i])))throw new Error('Bellman–Ford / Dijkstra distance disagreement');
  return {source,frames,dist,pred,reference:ref};
}
export function recoverRoute(edges,source,destination,dist,pred) {
  if(!Number.isFinite(dist[destination]))return null;
  const path=[],seen=new Set();let v=destination;
  while(v!==source){if(seen.has(v))throw new Error('Cyclic predecessor chain');seen.add(v);const k=pred[v],e=edges[k];if(!e||e.j!==v)throw new Error('Broken predecessor chain');path.push(k);v=e.i}
  path.reverse();const cost=path.reduce((a,k)=>a+edges[k].c,0);
  if(Math.abs(cost-dist[destination])>1e-8*Math.max(1,Math.abs(cost)))throw new Error('Route does not match computed distance');
  return {edges:path,cost,km:path.reduce((a,k)=>a+edges[k].km,0),days:path.reduce((a,k)=>a+edges[k].days,0),capacity:path.length?Math.min(...path.map(k=>edges[k].capacity)):0};
}
// The demonstration assumes an isolated consignment with no competing traffic.
// Do not imply that actual local surplus/demand suffices or reserve real capacity.
export function shipmentDemo(route,tonnes,enabled){
  const valid=!!route&&route.edges.length>0&&Number.isFinite(tonnes)&&tonnes>0&&tonnes/1000<=route.capacity+1e-12;
  return {valid,quantity:enabled&&valid?tonnes/1000:0};
}
