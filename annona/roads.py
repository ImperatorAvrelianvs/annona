"""Geometry crosswalk, NOT a replacement optimization graph.

Match ORBIS road arcs to date-compatible reconstructed Itiner-e polylines.
All approximate joins and unmatched arcs are exposed. Never invent a road path
for an unmatched link. Distances/costs in the optimization remain ORBIS values.
"""
from pathlib import Path
import gzip,json
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra, connected_components
from pyproj import Transformer, Geod
import geopandas as gpd
import shapely
ROOT=Path(__file__).resolve().parents[1]
YEAR=164
SIMPLIFY_M=50. # World Mercator projected metres; original vertices preserved in source.
DENSIFY_M=750.
JOIN_M=200. # ground distance; inferred local junction, not archaeological observation
SNAP_KM=8.
GEOD=Geod(ellps='WGS84')

def _dist(a,b):
    return GEOD.inv(a[:,0],a[:,1],b[:,0],b[:,1])[2]/1000

def build(root=ROOT):
    root=Path(root);out=root/'data'
    n=pd.read_csv(out/'settlements.csv');e=pd.read_csv(out/'transport_network.csv');road=e[e['mode']=='road']
    r=gpd.read_file(root/'raw/itinere_roads.gpkg',fid_as_index=True)
    assert r.crs.to_epsg()==3395 and len(r)==14769
    # 9999 is missing. Reject known dates excluding the baseline; uncertainty
    # in all other dated/undated records is retained, not interpreted as certainty.
    lower=r.Lower_Date;upper=r.Upper_Date
    le=r.Low_Date_E.where(r.Low_Date_E.between(0,1000),0)
    ue=r.Up_Date_E.where(r.Up_Date_E.between(0,1000),0)
    eligible=((lower==9999)|lower.isna()|(lower-le<=YEAR))&((upper==9999)|upper.isna()|(upper+ue>=YEAR))
    meta=pd.DataFrame({'road_fid':r.index.astype(int),'name':r.Name,'certainty':r.Segment_s,'hierarchy':r.Type,'lower_date':lower,'lower_date_error':r.Low_Date_E,'upper_date':upper,'upper_date_error':r.Up_Date_E,'chronology_eligible':eligible,'chronology_unknown':(lower==9999)|(upper==9999)|lower.isna()|upper.isna()})
    meta.to_csv(out/'itinere_segments.csv',index=False)
    r=r.loc[eligible];fids=r.index.to_numpy(int)
    geoms=shapely.segmentize(shapely.simplify(shapely.force_2d(r.geometry.array),SIMPLIFY_M),DENSIFY_M)
    chunks=[];owners=[];starts=[];ends=[];off=0
    for fid,g in zip(fids,geoms):
        for line in g.geoms if g.geom_type=='MultiLineString' else [g]:
            a=np.asarray(line.coords,float)[:,:2]
            if len(a)<2:continue
            chunks.append(a);owners.append(np.full(len(a),fid,int));starts.append(off);off+=len(a);ends.append(off-1)
    pts=np.concatenate(chunks);own=np.concatenate(owners);ends=np.asarray(ends);starts=np.asarray(starts)
    # Merge coordinates only to metre precision; near gaps handled separately.
    xy,inv=np.unique(np.round(pts).astype(np.int64),axis=0,return_inverse=True)
    to_ll=Transformer.from_crs(3395,4326,always_xy=True);to_xy=Transformer.from_crs(4326,3395,always_xy=True)
    ll=np.column_stack(to_ll.transform(xy[:,0],xy[:,1]));tree=cKDTree(pts)
    keep=np.ones(len(pts)-1,bool);keep[ends[:-1]]=False
    u=inv[:-1][keep];v=inv[1:][keep];seg=own[:-1][keep]
    # Inferred gap connections only at line endpoints. At most two nearest
    # distinct foreign segments per endpoint, and ground-distance cap 200m.
    endpoint=np.r_[starts,ends];dd,jj=tree.query(pts[endpoint],k=16,distance_upper_bound=JOIN_M/0.50)
    ju=[];jv=[]
    for k,p in enumerate(endpoint):
        seen=set()
        for q in jj[k]:
            if q>=len(pts) or own[q]==own[p] or own[q] in seen or inv[q]==inv[p]:continue
            if _dist(ll[inv[p]:inv[p]+1],ll[inv[q]:inv[q]+1])[0]>.001*JOIN_M:continue
            seen.add(own[q]);ju.append(inv[p]);jv.append(inv[q])
            if len(seen)>=2:break
    u=np.r_[u,np.asarray(ju,int)];v=np.r_[v,np.asarray(jv,int)];seg=np.r_[seg,np.full(len(ju),-1,int)]
    valid=u!=v;u=u[valid];v=v[valid];seg=seg[valid]
    # Undirected geographic road graph. Dedup; prefer attested geometry to a gap.
    a=np.minimum(u,v);b=np.maximum(u,v);key=a.astype(np.int64)*len(xy)+b
    order=np.lexsort((seg<0,key));a=a[order];b=b[order];seg=seg[order];keys=key[order]
    unique=np.r_[True,keys[1:]!=keys[:-1]];a=a[unique];b=b[unique];seg=seg[unique];keys=keys[unique]
    w=_dist(ll[a],ll[b]);w=np.maximum(w,1e-6)
    graph=csr_matrix((np.r_[w,w],(np.r_[a,b],np.r_[b,a])),shape=(len(xy),len(xy)))
    ncc,cc=connected_components(graph,directed=False)
    # Snap to densified road vertices, preserve real endpoint displacement.
    site_xy=np.column_stack(to_xy.transform(n.lon.to_numpy(),n.lat.to_numpy()));_,idx=cKDTree(xy).query(site_xy)
    snap=_dist(n[['lon','lat']].to_numpy(),ll[idx]);pos={int(v):i for i,v in enumerate(n.id)}
    pd.DataFrame({'id':n.id,'snap_lon':ll[idx,0],'snap_lat':ll[idx,1],'snap_km':snap,'within_threshold':snap<=SNAP_KM,'component':cc[idx]}).to_csv(out/'itinere_site_snaps.csv',index=False)
    records=[];geometries=[];lookup=meta.set_index('road_fid')
    for source,group in road.groupby('source',sort=True):
        si=pos[int(source)];start=idx[si];dists=pred=None
        valid_target=[p for p in group.itertuples() if snap[si]<=SNAP_KM and snap[pos[p.target]]<=SNAP_KM and cc[start]==cc[idx[pos[p.target]]]]
        if valid_target:
            limit=max(2*p.km+15 for p in valid_target)
            dists,pred=dijkstra(graph,directed=False,indices=int(start),return_predecessors=True,limit=limit)
        for p in group.itertuples():
            ti=pos[int(p.target)];end=idx[ti];rec=dict(edge_id=int(p.edge_id),source=int(source),target=int(p.target),orbis_km=float(p.km),source_snap_km=float(snap[si]),target_snap_km=float(snap[ti]),matched=False,reason='',path_km=np.nan,gap_km=np.nan,gap_count=0,segment_count=0,certain_segments=0,conjectured_segments=0,hypothetical_segments=0,unknown_chronology_segments=0)
            if max(snap[si],snap[ti])>SNAP_KM:rec['reason']='endpoint farther than 8 km from eligible road vertex'
            elif cc[start]!=cc[end]:rec['reason']='different reconstructed road components'
            elif dists is None or not np.isfinite(dists[end]):rec['reason']='no route within search distance'
            else:
                length=float(dists[end]);rec['path_km']=length
                # Endpoint connector distances count against compatibility.
                total=length+snap[si]+snap[ti]
                if start==end or length<max(0.25,0.55*p.km-4) or total>1.65*p.km+10:rec['reason']='route length inconsistent with ORBIS link'
                else:
                    path=[int(end)]
                    while path[-1]!=start:
                        parent=int(pred[path[-1]])
                        if parent<0 or len(path)>len(xy):raise ArithmeticError('broken predecessor')
                        path.append(parent)
                    path=np.asarray(path[::-1]);k=np.minimum(path[:-1],path[1:]).astype(np.int64)*len(xy)+np.maximum(path[:-1],path[1:]);ix=np.searchsorted(keys,k)
                    assert (keys[ix]==k).all()
                    ss=seg[ix];gaps=ss<0;gap_km=float(w[ix[gaps]].sum());rec['gap_km']=gap_km;rec['gap_count']=int(gaps.sum())
                    if gap_km>max(.75,.05*length):rec['reason']='too much inferred junction length'
                    else:
                        unique_fid=np.unique(ss[~gaps]);q=lookup.loc[unique_fid];counts=q.certainty.value_counts()
                        rec.update(matched=True,reason='accepted geometric candidate, not identification of exact ancient itinerary',segment_count=len(unique_fid),certain_segments=int(counts.get('Certain',0)),conjectured_segments=int(counts.get('Conjectured',0)),hypothetical_segments=int(counts.get('Hypothetical',0)),unknown_chronology_segments=int(q.chronology_unknown.sum()))
                        # Endpoint connectors and inferred junctions separately flagged.
                        geometries.append(dict(edge_id=int(p.edge_id),coordinates=np.round(ll[path],6).tolist(),segment_ids=ss.tolist(),source_connector=[n.loc[si,['lon','lat']].tolist(),ll[start].round(6).tolist()],target_connector=[ll[end].round(6).tolist(),n.loc[ti,['lon','lat']].tolist()]))
            records.append(rec)
    matches=pd.DataFrame(records).sort_values('edge_id');matches.to_csv(out/'road_matches.csv',index=False)
    with gzip.GzipFile(filename=str(out/'road_paths.json.gz'),mode='wb',mtime=0) as f:f.write(json.dumps(geometries,separators=(',',':')).encode())
    accepted=int(matches.matched.sum());summary=dict(segments_input=len(meta),segments_date_eligible=len(r),segments_date_excluded=int((~eligible).sum()),chronology_unknown=int(meta.chronology_unknown.sum()),geometry_vertices=len(xy),graph_edges=len(a),inferred_junction_edges=int((seg<0).sum()),components=int(ncc),orbis_directed_road_links=len(road),accepted=accepted,unmatched=len(road)-accepted,match_rate=accepted/len(road),unmatched_reasons=matches.loc[~matches.matched,'reason'].value_counts().to_dict(),settings=dict(year=YEAR,projected_simplification_m=SIMPLIFY_M,projected_densification_m=DENSIFY_M,junction_ground_m=JOIN_M,site_snap_km=SNAP_KM),note='Geometry candidate only; unmatched edges retain ORBIS topology and cost, no invented geometry. Other transport modes not geometrically matched.')
    (out/'road_report.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2));return summary
if __name__=='__main__':build()
