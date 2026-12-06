"""Reconstruct a c.164 scenario on the COMPLETE uploaded ORBIS network.
HYDE reference areas are real; dated population and cropland are NOT present.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from .reference import read_reference,allocate,xyz,sha
from .classify import classify
ROOT=Path(__file__).resolve().parents[1]
# Urban fractions are scenario parameters, not measurements. Independent of
# agricultural weights. Anchored urban estimates are parts of regional totals.
URBAN_SHARE={'Italy':.27,'Sicily':.17,'Sardinia_Corsica':.10,'Maghreb':.14,'Cyrenaica':.15,'Egypt':.18,'Iberia':.13,'Gaul_Germany':.11,'Britannia':.09,'Danube':.10,'Dacia':.08,'Greece':.20,'Anatolia':.18,'Cyprus':.16,'Syria':.18}

def build(root=ROOT):
    root=Path(root);out=root/'data';out.mkdir(exist_ok=True)
    n,e=classify(root);n.to_csv(out/'node_classification.csv',index=False)
    r=pd.read_csv(root/'inputs/regions.csv').set_index('region');anchors=pd.read_csv(root/'inputs/legacy_population_anchors.csv').set_index('id')
    n['urban_anchor']=n.id.map(anchors.urban_anchor);n['anchor_basis']=n.id.map(anchors.anchor_basis).fillna('no separate population observation')
    # Drop weak/tentative or explicitly assumed anchors; retain original evidence separately.
    drop=n.anchor_basis.str.contains('tentative|assumed',case=False)|~n.economic_node
    n.loc[drop,'urban_anchor']=np.nan
    # Economic-role classification is independent of whether agriculture is possible.
    # Urban cores and dry Red Sea ports are retained as consumers, not automatically farmland.
    urban_core={50327,50286,50017,50024,50070,50262,50123,50218,50677,50790}
    n['crop_eligible']=n.economic_node&~n.id.isin(urban_core)
    n['land_eligible']=n.crop_eligible
    cells,audit=read_reference(root/'raw/general_files.zip')
    pos=xyz(n.lon,n.lat);eligible=np.flatnonzero(n.crop_eligible)
    dist,near=cKDTree(pos[eligible]).query(xyz(cells.lon,cells.lat));owner=eligible[near];km=6371*2*np.arcsin(np.clip(dist/2,0,1))
    radii=n.region.map(r.radius_km).fillna(0).to_numpy();keep=km<=radii[owner]
    # In Egypt, desert outside the main river corridor/oases is excluded by a
    # tighter nearest-site buffer. This is not a measured historical floodplain.
    keep&=(n.region.to_numpy()[owner]!='Egypt')|(km<=35)
    cells=cells.loc[keep].copy();owner=owner[keep];km=km[keep]
    cells['node_id']=n.id.to_numpy()[owner];cells['distance_km']=km
    # Land area and independent accessibility proxy. No claim of actual soil yields.
    land=cells.land_ha.to_numpy();geo_weight=land*np.exp(-.5*(km/np.maximum(radii[owner],1))**2)
    n['catchment_land_ha']=np.bincount(owner,weights=land,minlength=len(n));n['crop_weight']=np.bincount(owner,weights=geo_weight,minlength=len(n))
    # Rural concentration favours urban access, independent of area allocation.
    # Urban populations will be estimated first, then rural weights use the
    # local estimated urban concentration (not the cropland allocation).
    n['urban_population']=0.;n['rural_population']=0.;n['cropland_ha']=0.;n['gross_grain_t']=0.
    rank_weight=n['rank'].map({0:1,6:1,60:1,70:2,80:4,90:9,100:18}).fillna(1).to_numpy(float)
    role_weight=n.role.map({'settlement':1,'port_settlement':1,'fort_or_garrison':.45,'station':.18}).fillna(0).to_numpy(float)
    # Cartographic rank is NOT a census; it is used only as a transparent ordinal
    # imputation weight. These weights can be replaced with independent estimates.
    n['urban_imputation_weight']=rank_weight*role_weight
    for reg,a in r.iterrows():
        ids=np.flatnonzero((n.region==reg)&n.economic_node);known=n.urban_anchor.iloc[ids].notna().to_numpy();known_ids=ids[known];unknown=ids[~known]
        anchors_sum=float(n.urban_anchor.iloc[known_ids].sum());budget=max(URBAN_SHARE[reg]*a.population_164,anchors_sum)
        if budget>=a.population_164 or not len(ids):raise ValueError(f'urban budget {reg}')
        n.loc[known_ids,'urban_population']=n.urban_anchor.iloc[known_ids].to_numpy()
        w=n.urban_imputation_weight.iloc[unknown].to_numpy();
        if len(unknown):n.loc[unknown,'urban_population']=(budget-anchors_sum)*w/w.sum()
        elif budget>anchors_sum:raise ValueError(f'No unanchored sites in {reg}')
        area=n.catchment_land_ha.iloc[ids].to_numpy();weights=n.crop_weight.iloc[ids].to_numpy()
        # Separate rural distribution from cultivation: concave urban gravity.
        pop=n.urban_population.iloc[ids].to_numpy();urban_norm=pop/max(1.,pop.mean());rw=area*(.6+.4*np.sqrt(urban_norm))
        n.loc[ids,'rural_population']=(a.population_164-budget)*rw/rw.sum()
        crop=float(a.crop_ha_fixed if np.isfinite(a.crop_ha_fixed) else a.crop_ha_per_person*a.population_164)
        n.loc[ids,'cropland_ha']=allocate(crop,weights,area)
        n.loc[ids,'gross_grain_t']=n.cropland_ha.iloc[ids].to_numpy()*a.yield_t_ha*a.harvest_fraction
        assert np.isclose(n.urban_population.iloc[ids].sum()+n.rural_population.iloc[ids].sum(),a.population_164)
    n['population']=n.urban_population+n.rural_population
    # Preserve the unadjusted reconstruction; apply the user-selected sensitivity
    # scenario only to explicitly listed major western economic sites.
    n['reference_supply_t']=.75*n.gross_grain_t;n['reference_demand_t']=.2*n.population
    adjustments=pd.read_csv(root/'inputs/western_major_adjustments.csv').set_index('id')
    assert adjustments.index.is_unique and set(adjustments.index)<=set(n.loc[n.economic_node & n.region.isin(['Gaul_Germany','Iberia']),'id'])
    n['western_major_adjusted']=n.id.isin(adjustments.index)
    n['supply_factor']=n.id.map(adjustments.supply_factor).fillna(1.)
    n['demand_factor']=n.id.map(adjustments.demand_factor).fillna(1.)
    n['supply_t']=n.reference_supply_t*n.supply_factor;n['demand_t']=n.reference_demand_t*n.demand_factor
    n['net_surplus_t']=n.supply_t-n.demand_t;n['baseline_year']=164
    n.loc[n.western_major_adjusted,['id','name','region','reference_supply_t','reference_demand_t','supply_factor','demand_factor','supply_t','demand_t','net_surplus_t']].to_csv(out/'western_major_adjustments.csv',index=False)
    n['data_status']=np.where(n.economic_node,'historically anchored scenario; extrapolated hinterland, not measured','routing only; zero assigned economic activity, not a population claim')
    ids={int(v):i for i,v in enumerate(n.id)};e.insert(0,'edge_id',np.arange(len(e)));e['source_index']=e.source.map(ids);e['target_index']=e.target.map(ids)
    e['original_type']=e.type;e['mode']=e.type.map({'road':'road','coastal':'sea','overseas':'sea','slowcoast':'sea','slowover':'sea','ferry':'ferry','downstream':'river','upstream':'river','fastdown':'river','fastup':'river'})
    assert not e['mode'].isna().any();e['c']=e.expense;e['K_kt']=e['mode'].map({'road':150.,'river':500.,'sea':1500.,'ferry':150.});e['basis']='exact uploaded gorbit edge record';e['capacity_basis']='assumed annual directional capacity, not measured'
    # Keep original costs and all parallel modes. Flag physical distance anomalies.
    a=pos[e.source_index];b=pos[e.target_index];e['geodesic_km']=6371*2*np.arcsin(np.clip(np.linalg.norm(a-b,axis=1)/2,0,1));e['distance_flag']=e.geodesic_km>1.05*e.km
    assert e[['source_index','target_index','c','K_kt']].notna().all().all();adj=coo_matrix((np.ones(len(e)),(e.source_index,e.target_index)),shape=(len(n),len(n))).tocsr();cc=connected_components(adj,directed=True,connection='strong')[0]
    assert cc==1 and (n.cropland_ha<=n.catchment_land_ha+1e-5).all() and (n.loc[~n.economic_node,['population','supply_t','demand_t']]==0).all().all()
    n.to_csv(out/'settlements.csv',index=False);e.to_csv(out/'transport_network.csv',index=False);cells.to_csv(out/'catchment_cells.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    econ=n[n.economic_node];reg=econ.groupby('region').agg(sites=('id','size'),population=('population','sum'),urban_population=('urban_population','sum'),cropland_ha=('cropland_ha','sum'),supply_t=('supply_t','sum'),demand_t=('demand_t','sum'),net_surplus_t=('net_surplus_t','sum'),surplus_sites=('net_surplus_t',lambda x:(x>1e-6).sum()),deficit_sites=('net_surplus_t',lambda x:(x< -1e-6).sum())).reset_index();reg.to_csv(out/'regional_totals.csv',index=False)
    np.savez_compressed(out/'model_inputs.npz',node_id=n.id.to_numpy(),source=e.source_index.to_numpy(),target=e.target_index.to_numpy(),s=n.supply_t.to_numpy()/1000,d=n.demand_t.to_numpy()/1000,c=e.c.to_numpy(),K=e.K_kt.to_numpy())
    pd.DataFrame([dict(file=str(p.relative_to(root)),sha256=sha(p)) for p in [*sorted((root/'raw').glob('*')),*sorted((root/'inputs').glob('*.csv'))]]).to_csv(out/'provenance.csv',index=False)
    report=dict(baseline_year=164,nodes=len(n),edges=len(e),economic_nodes=int(n.economic_node.sum()),routing_only_nodes=int((~n.economic_node).sum()),population=float(n.population.sum()),supply_t=float(n.supply_t.sum()),demand_t=float(n.demand_t.sum()),strong_components=int(cc),coordinate_swaps=3,distance_anomalies=int(e.distance_flag.sum()),crop_cells=len(cells),urban_anchor_count=int(n.urban_anchor.notna().sum()),reference_audit=audit,regions_all_same_sign=reg.loc[(reg.deficit_sites==0)|(reg.surplus_sites==0),'region'].tolist(),western_major_adjusted_sites=int(n.western_major_adjusted.sum()),western_supply_factor=0.90,western_demand_factor=1.15,scope='scenario anchored to AD164; not dated HYDE population/cropland; complete ORBIS topology; targeted western major-site sensitivity')
    (out/'data_report.json').write_text(json.dumps(report,indent=2));return report
if __name__=='__main__':print(json.dumps(build(),indent=2))
