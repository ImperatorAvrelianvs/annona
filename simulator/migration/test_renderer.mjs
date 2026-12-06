import assert from 'node:assert/strict';
import {linkGeometry,samplePolyline,atDistance} from './renderer.mjs';
import {flowStyle,FLOW_SCALE_KT} from './flow-style.mjs';
const nodes=[{x:0,y:0},{x:4,y:3}];
let g=linkGeometry({i:0,j:1,geometry:'itinere_candidate',points:[[0,0],[4,0],[4,3]]},nodes);
assert(g.candidate);let r=samplePolyline(g.points);assert.equal(r.length,7);
assert.deepEqual(atDistance(r,2),{x:2,y:0,angle:0});assert.deepEqual(atDistance(r,5),{x:4,y:1,angle:Math.PI/2});
assert.equal(linkGeometry({i:0,j:1,geometry:'abstract',mode:'sea'},nodes).candidate,false);
let prev=-1;for(let q=1;q<=FLOW_SCALE_KT;q++){const s=flowStyle(q,0);assert(s.widthPx<=2.4+1e-12);assert(s.intensity>=prev);prev=s.intensity;}
assert.equal(flowStyle(0,0),null);assert.equal(flowStyle(.5,1),null);console.log('PASS polyline arc length/direction, candidate vs abstract geometry, monotone fixed flow encoding and stroke cap');
