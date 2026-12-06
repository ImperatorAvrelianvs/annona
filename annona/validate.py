"""Release audit. Recompute numerical metrics from serialized data, not logs."""
from pathlib import Path
import gzip, json, zipfile
import numpy as np
import pandas as pd
from scipy.sparse.csgraph import connected_components
from .algorithms import load_network, bellman_ford, dijkstra
from .reference import sha
ROOT=Path(__file__).resolve().parents[1]
ATOL=1e-5

def close(a,b,atol=ATOL):
    np.testing.assert_allclose(a,b,rtol=1e-9,atol=atol)

def audit(root=ROOT):
    root=Path(root); data=root/'data'; results=root/'results'
    n=pd.read_csv(data/'settlements.csv'); e=pd.read_csv(data/'transport_network.csv'); reg=pd.read_csv(root/'inputs/regions.csv').set_index('region'); rt=pd.read_csv(data/'regional_totals.csv').set_index('region')
    net,s,d=load_network(data/'model_inputs.npz'); meta=json.loads((results/'experiment_report.json').read_text()); M=meta['M']; rho=meta['rho']; lam=meta['lambda_penalty']; delta=meta['delta']
    assert len(n)==net.n==677 and len(e)==net.m==2208 and n.id.is_unique and e.edge_id.is_unique
    with np.load(data/'model_inputs.npz') as a:
        np.testing.assert_array_equal(a['node_id'],n.id); np.testing.assert_array_equal(n.id.to_numpy()[a['source']],e.source); np.testing.assert_array_equal(n.id.to_numpy()[a['target']],e.target)
    np.testing.assert_array_equal(e.edge_id,np.arange(net.m));close(s,n.supply_t/1000);close(d,n.demand_t/1000);close(net.c,e.expense);close(net.K,e.K_kt)
    assert (n.loc[~n.economic_node,['population','supply_t','demand_t']]==0).all().all(); assert n.economic_node.sum()==566
    assert (n[['population','supply_t','demand_t','cropland_ha','catchment_land_ha']]>=0).all().all()
    assert (n.cropland_ha<=n.catchment_land_ha+1e-5).all();close(n.population,n.urban_population+n.rural_population);close(n.reference_demand_t,.2*n.population);close(n.reference_supply_t,.75*n.gross_grain_t)
    adj=pd.read_csv(root/'inputs/western_major_adjustments.csv').set_index('id');selected=n.economic_node & n.region.isin(['Gaul_Germany','Iberia']) & ((n['rank']>=90)|(n.urban_anchor>=30000)|n.name.eq('Massilia'))
    assert len(adj)==22 and set(adj.index)==set(n.loc[selected,'id']);np.testing.assert_array_equal(n.western_major_adjusted,selected)
    close(n.supply_factor,np.where(selected,.9,1.));close(n.demand_factor,np.where(selected,1.15,1.));close(n.supply_t,n.reference_supply_t*n.supply_factor);close(n.demand_t,n.reference_demand_t*n.demand_factor)
    close(n.net_surplus_t,n.supply_t-n.demand_t)
    close(rt.population,reg.population_164.reindex(rt.index));close(n.groupby('region').population.sum().reindex(reg.index),reg.population_164)
    close(n.population.sum(),61200000.);close(rt.supply_t.sum(),n.supply_t.sum());close(rt.demand_t.sum(),n.demand_t.sum())
    cells=pd.read_csv(data/'catchment_cells.csv.gz');assert not cells.duplicated(['lon','lat']).any();assert set(cells.node_id)<=set(n.loc[n.crop_eligible,'id']);close(cells.groupby('node_id').land_ha.sum().reindex(n.id,fill_value=0),n.catchment_land_ha)
    assert (n.loc[n.urban_anchor.notna(),'urban_anchor']==n.loc[n.urban_anchor.notna(),'urban_population']).all()
    if (root/'raw/gorbit-master.zip').exists():
        with zipfile.ZipFile(root/'raw/gorbit-master.zip') as z:
            orig=pd.read_csv(z.open('gorbit-master/gorbit-edges.csv')); nd=pd.read_csv(z.open('gorbit-master/gorbit-nodes.csv'))
        pd.testing.assert_frame_equal(e[orig.columns].reset_index(drop=True),orig,check_dtype=False);np.testing.assert_array_equal(n.id,nd.id)
        close(n.source_lon,nd.x);close(n.source_lat,nd.y)
    for p in pd.read_csv(data/'provenance.csv').itertuples():
        if (root/p.file).is_file():assert sha(root/p.file)==p.sha256,p.file
    # Road geometry must match the exact exported ORBIS edge IDs and endpoint coordinates.
    road=pd.read_csv(data/'road_matches.csv').set_index('edge_id'); roadmeta=pd.read_csv(data/'itinere_segments.csv').set_index('road_fid'); snaps=pd.read_csv(data/'itinere_site_snaps.csv').set_index('id')
    assert set(road.index)==set(e.loc[e['mode']=='road','edge_id']); assert len(road)==978
    assert len(roadmeta)==14769; assert road.matched.sum()==954
    with gzip.open(data/'road_paths.json.gz','rt') as f: paths=json.load(f)
    assert set(p['edge_id'] for p in paths)==set(road.index[road.matched]); assert len(paths)==len(set(p['edge_id'] for p in paths))
    ni=n.set_index('id'); ei=e.set_index('edge_id')
    for p in paths:
        r=road.loc[p['edge_id']]; a=ei.loc[p['edge_id']];coords=np.asarray(p['coordinates']);ids=np.asarray(p['segment_ids']);assert len(coords)==len(ids)+1 and np.isfinite(coords).all()
        assert r.source==a.source and r.target==a.target;close(r.orbis_km,a.km)
        assert r.source_snap_km<=8 and r.target_snap_km<=8
        assert r.path_km>=max(.25,.55*a.km-4)-ATOL and r.path_km+r.source_snap_km+r.target_snap_km<=1.65*a.km+10+ATOL
        assert (roadmeta.loc[np.unique(ids[ids>=0]),'chronology_eligible']).all()
        close(p['source_connector'][0],ni.loc[a.source,['lon','lat']].to_numpy(float));close(p['target_connector'][-1],ni.loc[a.target,['lon','lat']].to_numpy(float));close(p['source_connector'][1],coords[0]);close(p['target_connector'][0],coords[-1])
    def feasible(x,S,D):
        assert np.isfinite(x).all() and np.min(x)>=-ATOL and np.max(x-net.K)<=ATOL
        z=S-net.balance(x); assert z.min()>=-ATOL
        consume=np.minimum(D,np.maximum(z,0));unused=np.maximum(z-D,0);close(consume.sum()+unused.sum(),S.sum());return net.stats(x,S,D,M)
    sf=pd.read_csv(results/'static_flows.csv');np.testing.assert_array_equal(sf.edge_id,e.edge_id)
    opt=feasible(sf.ssp_kt.to_numpy(),s,d)['objective'];close(opt,meta['ssp_objective']);ss=pd.read_csv(results/'static_sensitivity.csv');close(ss.loc[ss.scenario=='baseline','objective'].iloc[0],opt);assert np.max(np.abs(ss.objective_error))<ATOL
    pg=pd.read_csv(results/'pgd_convergence.csv');frames=0
    with np.load(results/'pgd_checkpoints.npz') as a:
        for mode in ['Theoretical step','Calibrated step']:
            k=mode.lower().replace(' ','_'); rows=pg[pg.method==mode].sort_values('round');np.testing.assert_array_equal(a[k+'_round'],rows['round']);
            for x,y,row in zip(a[k+'_planned_kt'],a[k+'_realized_kt'],rows.itertuples()):
                st=feasible(y,s,d); pre=net.stats(x,s,d,M);close(st['objective'],row.realized_objective);close(pre['objective']+lam*pre['violation'],row.surrogate);assert row.surrogate_gap<=row.bound+ATOL;assert (y<=x+ATOL).all();frames+=1
        close(a['calibrated_step_realized_kt'][-1],sf.pgd_kt)
    for label in ['Roma','Alexandria']:
        src=int(n.index[n.name==label][0]); dist,hist=bellman_ford(net,src);close(dist,dijkstra(net,src)); h=pd.read_csv(results/f'bellman_ford_{label}_distances.csv');np.testing.assert_array_equal(h.columns.astype(int),n.id);close(h.to_numpy(),hist)
    periods=pd.read_csv(results/'dynamic_periods.csv');summary=pd.read_csv(results/'dynamic_summary.csv');dynframes=0;planframes=0
    with np.load(results/'dynamic_flows.npz') as a:
        for scenario in ['smooth','shock']:
            S=a[scenario+'_supply_kt'];D=a[scenario+'_demand_kt'];U=a[scenario+'_oracle_kt'];T=meta['dynamic_periods'];assert S.shape==D.shape==(T,net.n) and U.shape==(T,net.m)
            opts=np.array([feasible(x,si,di)['objective'] for x,si,di in zip(U,S,D)]);dynframes+=T
            for method in ['OGD','Fixed','Lagged LP']:
                k=scenario+'_'+method.lower().replace(' ','_');X=a[k+'_planned_kt'];Y=a[k+'_realized_kt'];rows=periods[(periods.scenario==scenario)&(periods.method==method)].sort_values('period');assert X.shape==Y.shape==(T,net.m) and len(rows)==T
                close(X[0],sf.pgd_kt);cum=q=0.
                for t,(x,y,si,di,row) in enumerate(zip(X,Y,S,D,rows.itertuples())):
                    assert np.min(x)>=-ATOL and np.max(x-net.K)<=ATOL and np.max(y-x)<=ATOL
                    st=feasible(y,si,di); pre=net.stats(x,si,di,M);rev=np.abs(y-x).sum();C=st['objective']+rho*rev;g=C-opts[t];cum+=g;q+=pre['violation']
                    close([st['shortage'],pre['violation'],rev,C,opts[t],g,cum,q],[row.shortage,row.planned_violation,row.revision_kt,row.realized_cost,row.optimal_cost,row.regret,row.cumulative_regret,row.cumulative_violation]); assert g>=-ATOL and rev<=(net.n-1)*pre['violation']+ATOL;assert C+delta*pre['violation']<=pre['objective']+lam*pre['violation']+ATOL
                    if method=='OGD':
                        assert cum+delta*q<=row.joint_bound+ATOL
                        if t+1<T:close(X[t+1],net.step(x,si,di,M,lam,row.eta))
                    elif t+1<T:close(X[t+1],U[t] if method=='Lagged LP' else x)
                    dynframes+=1;planframes+=1
                row=summary[(summary.scenario==scenario)&(summary.method==method)].iloc[0];close([cum,q,rows.shortage.sum(),rows.avoidable_shortage.sum()],[row.total_regret,row.total_violation_kt,row.total_shortage_kt,row.avoidable_shortage_kt])
    # The western fix must result in actual internal shipments, not just an improved map.
    western={};f=e.merge(sf,on='edge_id');f['sr']=f.source.map(ni.region);f['tr']=f.target.map(ni.region)
    for r in ['Gaul_Germany','Iberia']:
        a=f[(f.sr==r)&(f.tr==r)];active=int((a.ssp_kt>1e-6).sum());assert active>0 and rt.loc[r,'deficit_sites']>0
        western[r]=dict(economic_sites=int(rt.loc[r,'sites']),deficit_sites=int(rt.loc[r,'deficit_sites']),active_internal_arcs=active,internal_edge_throughput_kt=float(a.ssp_kt.sum()),outbound_edge_throughput_kt=float(f[(f.sr==r)&(f.tr!=r)].ssp_kt.sum()))
    return dict(status='PASS',model_inputs_sha256=sha(data/'model_inputs.npz'),nodes=net.n,arcs=net.m,economic_sites=int(n.economic_node.sum()),matched_road_arcs=len(paths),pgd_checkpoints_recomputed=frames,dynamic_feasible_frames_recomputed=dynframes,dynamic_plans_recomputed=planframes,baseline_ssp_objective=opt,western=western,checks=['raw ORBIS topology and values','array/CSV alignment','regional population, land and production accounting; exactly 22 targeted western site adjustments','source hashes (when present)','road-path provenance and endpoint alignment','static objective and physical feasibility','BF histories and Dijkstra','PGD checkpoints and bounds','dynamic replay, no lookahead, physical repair, regret and bound'])

if __name__=='__main__':
    r=audit();(ROOT/'results/consistency_report.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
