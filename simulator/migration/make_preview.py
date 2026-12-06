"""Export the verified v0.2 backend to a self-contained, offline atlas preview.
Exports frozen experiments and embeds an independent live browser scenario solver. No network download or change to the numerical backend.
Road paths are simplified only for drawing, in the atlas's projected coordinates.
"""
from pathlib import Path
import base64, gzip, json, math, re, sys
import numpy as np
import pandas as pd
from PIL import Image
from shapely.geometry import LineString
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT))
from annona.algorithms import load_network, bellman_ford
W,H=3000,1856
TOP,BOTTOM,APEX,MERIDIAN,X0,DX=57.853,25.1,107,12.5,1134,.98
N=math.sin(math.radians((TOP+BOTTOM)/2)); SCALE=H/(TOP-BOTTOM)

def project(lon,lat):
    t=N*math.radians(lon-MERIDIAN);r=APEX-lat
    return [X0+DX*SCALE*r*math.sin(t), SCALE*(TOP-APEX+r*math.cos(t))]

def encode(a):
    a=np.asarray(a);assert np.isfinite(a).all() and a.min()>=-1e-8
    return np.round(np.maximum(0,a),9).tolist()

def records(df):return json.loads(df.to_json(orient='records',double_precision=12))

def build():
    im=Image.open(HERE/'relief.webp');assert abs(im.width/im.height-W/H)<.002
    nd=pd.read_csv(ROOT/'data/settlements.csv');ed=pd.read_csv(ROOT/'data/transport_network.csv')
    net,s,d=load_network(ROOT/'data/model_inputs.npz');meta=json.loads((ROOT/'results/experiment_report.json').read_text())
    n,m=net.n,net.m;M=meta['M'];assert (n,m)==(677,2208)
    with np.load(ROOT/'data/model_inputs.npz') as z:assert np.array_equal(nd.id,z['node_id'])
    assert np.array_equal(ed.source_index,net.src) and np.array_equal(ed.target_index,net.dst) and np.allclose(ed.c,net.c) and np.allclose(ed.K_kt,net.K)
    assert np.allclose(nd.supply_t/1000,s) and np.allclose(nd.demand_t/1000,d)
    assert np.array_equal(ed.edge_id,np.arange(m))
    nodes=[]
    for r in nd.itertuples():
        x,y=project(r.lon,r.lat);assert 0<=x<=W and 0<=y<=H
        name=f'Waypoint {r.id}' if r.role=='waypoint' else str(r.display_name)
        nodes.append(dict(id=int(r.id),name=name,originalName=str(r.name),region=r.region,role=r.role,economic=bool(r.economic_node),confidence=r.role_confidence,scope=r.economic_scope,lon=r.lon,lat=r.lat,x=round(x,4),y=round(y,4),population=round(r.population),urban=round(r.urban_population),anchor=None if pd.isna(r.urban_anchor) else round(r.urban_anchor),supply=r.supply_t,demand=r.demand_t,westernAdjusted=bool(r.western_major_adjusted),referenceSupply=r.reference_supply_t,referenceDemand=r.reference_demand_t))
    assert sum(a['economic'] for a in nodes)==566
    with gzip.open(ROOT/'data/road_paths.json.gz','rt') as f:roads={a['edge_id']:a for a in json.load(f)}
    matches=pd.read_csv(ROOT/'data/road_matches.csv').set_index('edge_id');assert len(roads)==954 and len(matches)==978
    edges=[];num_before=num_after=0;max_deviation=0
    for r in ed.itertuples():
        i,j=r.source_index,r.target_index;assert (nodes[i]['id'],nodes[j]['id'])==(r.source,r.target)
        e=dict(id=r.edge_id,i=i,j=j,mode=r.mode,c=r.c,capacity=r.K_kt,km=r.km,days=r.days,basis=r.basis,geometry='abstract',originalMode=r.original_type)
        if r.edge_id in roads:
            p=roads[r.edge_id];q=matches.loc[r.edge_id];assert q.matched and r.mode=='road'
            points=[project(*a) for a in p['coordinates']];num_before+=len(points)
            # Endpoints are held fixed. Separate connectors distinguish approximate site snaps.
            line=LineString(points);simple=line.simplify(.20,preserve_topology=False)
            assert simple.geom_type=='LineString' and len(simple.coords)>=2
            max_deviation=max(max_deviation,line.hausdorff_distance(simple));num_after+=len(simple.coords)
            core=np.round(np.asarray(simple.coords),4).tolist()
            a,b=nodes[i],nodes[j]
            e.update(geometry='itinere_candidate',points=core,sourceSnapKm=float(q.source_snap_km),targetSnapKm=float(q.target_snap_km),gapCount=int(q.gap_count),gapKm=float(q.gap_km),certain=int(q.certain_segments),conjectured=int(q.conjectured_segments),hypothetical=int(q.hypothetical_segments),unknownChronology=int(q.unknown_chronology_segments),candidateKm=float(q.path_km))
            assert math.dist(core[0],project(*p['coordinates'][0]))<.001 and math.dist(core[-1],project(*p['coordinates'][-1]))<.001
            # Both connectors must begin/end at the same geographic site that the backend uses.
            assert math.dist(project(*p['source_connector'][0]),[a['x'],a['y']])<.001 and math.dist(project(*p['target_connector'][-1]),[b['x'],b['y']])<.001
        elif r.mode=='road':e['unmatchedReason']=str(matches.loc[r.edge_id,'reason'])
        edges.append(e)
    assert sum(e['geometry']=='itinere_candidate' for e in edges)==954
    max_flow=0.
    def check(flow,sup):
        nonlocal max_flow
        for f,u in zip(np.atleast_2d(flow),np.atleast_2d(sup),strict=True):
            assert f.shape==(m,) and np.isfinite(f).all() and np.min(f)>=-1e-8 and np.max(f-net.K)<1e-7
            assert np.maximum(net.balance(f)-u,0).sum()<1e-5
            max_flow=max(max_flow,float(np.max(f)))
    st=pd.read_csv(ROOT/'results/static_flows.csv');assert np.array_equal(st.edge_id,ed.edge_id)
    static={k:encode(st[k+'_kt']) for k in ('ssp','pgd')}
    for v in static.values():check(v,s)
    pg=pd.read_csv(ROOT/'results/pgd_convergence.csv');pgd={}
    with np.load(ROOT/'results/pgd_checkpoints.npz') as z:
        for prefix,label in [('calibrated_step','Calibrated step'),('theoretical_step','Theoretical step')]:
            f=z[prefix+'_realized_kt'];rounds=z[prefix+'_round'];plans=z[prefix+'_planned_kt'];check(f,np.repeat(s[None,:],len(f),axis=0));table=pg[pg.method==label].sort_values('round');assert np.array_equal(table['round'],rounds)
            frames=[]
            for k,(flow,plan,(_,r)) in enumerate(zip(f,plans,table.iterrows(),strict=True)):
                a=net.stats(flow,s,d,M);b=net.stats(plan,s,d,M);assert np.isclose(a['objective'],r.realized_objective,atol=1e-6) and np.isclose(b['violation'],r.planned_violation,atol=1e-6)
                frames.append(dict(round=int(rounds[k]),flow=encode(flow),objective=a['objective'],shortage=a['shortage'],violation=b['violation'],relative_gap=float(r.relative_gap),messages=int(r.edge_messages)))
            pgd[prefix]=frames
    assert np.allclose(pgd['calibrated_step'][-1]['flow'],static['pgd'],atol=1e-8)
    bf=pd.read_csv(ROOT/'results/bellman_ford.csv');routing={}
    for name in ('Roma','Alexandria'):
        src=next(i for i,n in enumerate(nodes) if n['name']==name);_,hist=bellman_ford(net,src);frozen=pd.read_csv(ROOT/f'results/bellman_ford_{name}_distances.csv');assert list(map(int,frozen.columns))==nd.id.tolist() and np.allclose(hist,frozen.to_numpy())
        trace=[]
        for k,dd in enumerate(hist):
            changed=[];new=[]
            if k:
                prev=hist[k-1]
                for v in np.flatnonzero(dd<prev-1e-10):
                    cand=np.flatnonzero((net.dst==v)&np.isfinite(prev[net.src])&np.isclose(prev[net.src]+net.c,dd[v],rtol=1e-10,atol=1e-10));assert len(cand);changed.append(int(cand[0]));new.append(int(v))
            r=bf[(bf.source==name)&(bf['round']==k)].iloc[0];trace.append(dict(round=k,distances=[float(v) if np.isfinite(v) else None for v in dd],edges=changed,changed=new,reachable=int(r.reachable),settled=int(r.equal_to_final),messages=int(r.edge_messages)))
        routing[name]=dict(source=src,frames=trace)
    dyn=pd.read_csv(ROOT/'results/dynamic_periods.csv');dynamic={}
    with np.load(ROOT/'results/dynamic_flows.npz') as z:
        for sc in ('smooth','shock'):
            S,D=z[sc+'_supply_kt'],z[sc+'_demand_kt'];assert S.shape==D.shape==(48,n)
            rec=dict(supply=encode(S),demand=encode(D),metrics={})
            for mode,label in [('ogd','OGD'),('fixed','Fixed'),('lagged_lp','Lagged LP'),('oracle',None)]:
                a=z[f'{sc}_{mode}'+('_realized' if label else '')+'_kt'];assert a.shape==(48,m);check(a,S);rec[mode]=encode(a)
                if label:
                    df=dyn[(dyn.scenario==sc)&(dyn.method==label)].sort_values('period');assert len(df)==48
                    for flow,ss,dd,(_,r) in zip(a,S,D,df.iterrows(),strict=True):
                        stat=net.stats(flow,ss,dd,M);assert np.isclose(stat['objective'],r.objective,atol=1e-6) and np.isclose(stat['shortage'],r.shortage,atol=1e-6)
                    rec['metrics'][mode]=records(df[['realized_cost','shortage','planned_violation','revision_kt','regret','cumulative_regret','avoidable_shortage','min_shortage']])
                else:
                    ref=dyn[(dyn.scenario==sc)&(dyn.method=='OGD')].sort_values('period');rec['metrics']['oracle']=[]
                    for flow,ss,dd,(_,r) in zip(a,S,D,ref.iterrows(),strict=True):
                        stat=net.stats(flow,ss,dd,M);assert np.isclose(stat['objective'],r.optimal_cost,atol=1e-5)
                        rec['metrics']['oracle'].append(dict(realized_cost=stat['objective'],shortage=stat['shortage'],planned_violation=0,revision_kt=0,regret=0,cumulative_regret=0,min_shortage=r.min_shortage,avoidable_shortage=max(0,stat['shortage']-r.min_shortage)))
            dynamic[sc]=rec
    assert max_flow<=350, max_flow
    report=dict(nodes=n,economic_nodes=566,edges=m,matched_roads=954,abstract_edges=m-954,road_vertices_before=num_before,road_vertices_after=num_after,hausdorff_map_units=max_deviation,display_scale_kt=350,max_export_flow_kt=max_flow,pgd_checkpoints=68,dynamic_frames=384,routing_frames=sum(len(r['frames']) for r in routing.values()))
    payload=dict(nodes=nodes,edges=edges,static=static,pgdTrace=pgd['calibrated_step'],pgdTraces=pgd,dynamic=dynamic,routing=routing,meta=meta,exportReport=report,localWiki='data:image/webp;base64,'+base64.b64encode((HERE/'relief.webp').read_bytes()).decode())
    # Avoid duplicating calibrated arrays in output: the UI uses pgdTrace only in this preview.
    del payload['pgdTraces']
    style=(HERE/'flow-style.mjs').read_text().replace('export ','');renderer=re.sub(r'^import .*?;\n','',(HERE/'renderer.mjs').read_text(),count=1).replace('export ','')
    css='\n'.join((HERE/f).read_text() for f in ['atlas-base.css','flow.css','algorithm.css','migration.css','final.css'])
    html=(HERE/'template.html').read_text().replace('/* CSS */',css).replace('/* MATRON */','data:image/webp;base64,'+base64.b64encode((HERE/'matron.webp').read_bytes()).decode()).replace('/* PLAQUE */','data:image/webp;base64,'+base64.b64encode((HERE/'plaque.webp').read_bytes()).decode()).replace('/* DATA */',json.dumps(payload,separators=(',',':'),allow_nan=False).replace('</','<\\/')).replace('/* JS */',style+'\n'+renderer+'\n'+(HERE/'routing.mjs').read_text().replace('export ','')+'\n'+(HERE/'algorithm-renderer.js').read_text()+'\n'+(HERE/'scenario.mjs').read_text().replace('export ','')+'\n'+(HERE/'atlas-integration.js').read_text())
    (HERE/'migration-preview.html').write_text(html);(HERE/'export-report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2));print('HTML bytes',len(html))
if __name__=='__main__':build()
