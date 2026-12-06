"""Explicit heuristic crosswalk; not a replacement for a Pleiades chronology audit.
All source rows retained. Grouped manual exceptions are keyed to ORBIS IDs.
"""
import json, zipfile, re
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from .reference import xyz
ROOT=Path(__file__).resolve().parents[1]
# Obvious geographic feature and non-residential site exceptions after review.
FEATURES={50036,50112,50371,50372,50476,50483,50485,50487,50493,50498,50509,50515,50518,50521,50522,50524,50529,50533,50541,50542,50546,50547,50551,50552,50554,50556,50557,50559,50582,50598,50617,50622,50626,50630,50634,50642,50758,50759,50762,50796}
# Not necessarily uninhabited; no independently defensible economic catchment.
MINOR_ISLE={50558,50572,50780,50782,50786,50788,50789,50790,50792}
STATIONS={50002,50003,50004,50005,50168,50177,50246,50298,50299,50314,50315,50319,50365,50370,50375,50388,50409,50465,50473,50553,50568}
MILITARY={50077,50085,50089,50105,50125,50133,50147,50154,50155,50158,50160,50197,50207,50222,50228,50229,50240,50249,50257,50276,50303,50316,50325,50342,50356,50359,50361,50367,50403,50419,50420,50471,50743}
SPECIAL={50317:('port_alias','Portus has separate ORBIS routing vertex; combined Ostia/Portus population anchor belongs to 50286'),50312:('inactive','Pompeii destroyed in AD 79; retain graph for source reproducibility'),50677:('quarry','Mons Porphyrites quarry, no independent agrarian catchment'),50218:('quarry','Mons Claudianus quarry, no independent agrarian catchment'),50550:('sanctuary','Isthmia sanctuary; no separately assigned hinterland'),50002:('station','Tigris itinerary station; external frontier scope')}
# Sites outside the main provincial population reconstruction c. 164. Even if
# occupied at other dates, no share of Frier's regional population is assigned.
EXTERNAL={50002,50067,50092,50106,50119,50155,50161,50275,50355,50197,50620,50621,50623,50627,50641,50646,50648,50650,50651,50652}
# Clear territorial grouping exceptions; other sites get nearest regional seed
# (seeds are the manually labelled anchor sites, not the economic eligibility list).
REGION_OVERRIDES={
'Italy': [50056,50099,50100,50212,50293,50314,50325,50370,50408,50473,50743,50137,50083,50502,50504,50317,50489,50522,50521,50524,50527,50529,50530,50720],
'Gaul_Germany':[50056,50099,50100,50293,50314,50325,50370,50408,50137,50083,50003,50052,50182,50124,50125,50238,50257,50416,50459,50460,50461,50462,50468],
'Danube':[50212,50473,50743,50114,50116,50166,50209,50228,50287,50310,50339,50343,50344,50351,50359,50361,50419,50420,50423,50187,50306,50247,50611,50618,50399,50200,50375,50263,50472,50259,50149,50158,50276,50282,50118,50356,50152,50079],
'Dacia':[50030,50341,50318,50316,50154,50392],
'Greece':[50029,50191,50146,50159,50187,50214,50301,50305,50306,50367,50528,50534,50535,50537,50539,50540,50544,50548,50549,50550,50555,50562,50564,50569,50572,50573,50577,50586,50609,50725,50741,50755,50775,50776,50777,50778,50779,50780,50781,50782,50783,50784,50785,50786,50787,50788,50789,50790,50792,50793,50795,50796,50797,50798,50799,50800,50801,50129],
'Anatolia':[50588,50592,50597,50602,50603,50604,50606,50608,50610,50612,50613,50614,50619,50624,50631,50632,50639,50647,50649,50791,50594,50599],
'Sicily':[50455,50456,50505,50507,50512,50513,50516,50714,50715,50501],
'Sardinia_Corsica':[50451,50486,50716],
'Cyprus':[50452,50453,50625,50628],
'Maghreb':[50474,50499,50281],
'Cyrenaica':[50138,50141,50320,50538,50545,50553,50567,50568,50531],
'Egypt':[50028,50070,50123,50130,50150,50189,50192,50194,50195,50196,50217,50218,50244,50254,50258,50262,50267,50284,50288,50291,50297,50321,50373,50382,50432,50660,50661,50674,50677,50678,50682,50690,50700],
'Syria':[50008,50140,50302,50304,50190,50213,50290,50338,50364,50428,50654,50658]}
# Known coordinate swaps; a source record with dubious location is kept flagged.
SWAP={50317,50522,50572}

def classify(root=ROOT):
    root=Path(root); z=zipfile.ZipFile(root/'raw/gorbit-master.zip')
    n=pd.read_csv(z.open('gorbit-master/gorbit-nodes.csv')).rename(columns={'label':'name','x':'lon','y':'lat'})
    e=pd.read_csv(z.open('gorbit-master/gorbit-edges.csv'))
    api={int(x[1][0]):x[1] for x in json.load(z.open('gorbit-master/api-sites.json'))}
    n['source_lon']=n.lon;n['source_lat']=n.lat;n['coordinate_note']='original ORBIS mirror coordinates'
    m=n.id.isin(SWAP);n.loc[m,['lon','lat']]=n.loc[m,['lat','lon']].to_numpy();n.loc[m,'coordinate_note']='latitude/longitude swapped: evident toponym and incident distance anomaly'
    n.loc[n.id==50790,'coordinate_note']='source location inconsistent with island of Leros; retained for routing, no catchment'
    n['api_record']=n.id.isin(api);n['pleiades']=[api.get(i,[None]*8)[4] for i in n.id];n['pleiades']=n.pleiades.where(n.pleiades.astype(str).str.fullmatch(r'\d+'),'')
    seeds=pd.read_csv(root/'inputs/legacy_population_anchors.csv')
    _,j=cKDTree(xyz(seeds.lon,seeds.lat)).query(xyz(n.lon,n.lat));n['region']=seeds.region.to_numpy()[j];n['region_basis']='nearest manually region-labelled anchor; coarse partition'
    for reg,ids in REGION_OVERRIDES.items():
        m=n.id.isin(ids);n.loc[m,'region']=reg;n.loc[m,'region_basis']='reviewed named-site geographic override'
    # Overrides to keep historically appropriate original region anchor assignments.
    amap=seeds.set_index('id').region;known=n.id.isin(amap.index);n.loc[known,'region']=n.loc[known,'id'].map(amap);n.loc[known,'region_basis']='named regional anchor (reviewed v0.1 seed)'
    # Explicit island assignments from coordinate/identity, not nearest mainland.
    for ids,reg in [([50499],'Maghreb'),([50512],'Sicily'),([50501],'Sicily'),([50489],'Italy'),([50613,50604],'Anatolia'),([50448,50756],'Iberia'),([50001,50013,50056,50100,50325,50370,50408,50293,50314],'Danube'),([50016,50328,50354],'Maghreb'),([50167],'Iberia'),([50434,50053],'Gaul_Germany'),([50439,50117],'Anatolia'),([50052,50209,50326,50417,50523],'Italy')]:
        n.loc[n.id.isin(ids),['region','region_basis']]=[reg,'reviewed geographic override']
    # Final geographic audit: Raetia and Dalmatia belong to the broad Danubian
    # grouping here; Sestus is on the European shore of the Hellespont.
    # These are broad demographic buckets, not precise provincial borders.
    for reg,ids in {'Danube':[50083,50137,50349,50151,50345,50528], 'Greece':[50594]}.items():
        n.loc[n.id.isin(ids),['region','region_basis']]=[reg,'reviewed Raetian/Dalmatian or Hellespont geographic assignment']
    marine=set(e.loc[e.type.isin(['coastal','overseas','slowcoast','slowover','ferry']),'source'])
    role=[];basis=[];confidence=[];scope=[]
    for a in n.itertuples():
        if a.name=='x':r,b,c='waypoint','explicit anonymous routing marker','high'
        elif a.id in SPECIAL:r,b=SPECIAL[a.id];c='high' if r in ('port_alias','inactive') else 'medium'
        elif a.id in FEATURES or re.search(r'\bPr\.|\(river\)|^Mouth of|\bMons\b|^Summus |Fretum',a.name):r,b,c='geographic_feature','reviewed geographic feature or explicit feature-name pattern','high'
        elif a.id in MINOR_ISLE:r,b,c='minor_island','small island / uncertain economic site; routing only in baseline','medium'
        elif a.id in STATIONS or a.name.startswith('Ad '):r,b,c='station','reviewed itinerary station or Ad-name; small eligible site','medium'
        elif a.id in MILITARY:r,b,c='fort_or_garrison','reviewed military or mixed civilian-military site','medium'
        elif a.id in marine:r,b,c='port_settlement','named non-feature with maritime connectivity; inhabited site presumed','medium'
        else:r,b,c='settlement','named non-feature; settlement presumed from gazetteer context','medium'
        # Additional chronological and regional restrictions are independent of site type.
        sc='external_or_frontier' if a.id in EXTERNAL else 'inactive_at_baseline' if r=='inactive' else 'included'
        role.append(r);basis.append(b);confidence.append(c);scope.append(sc)
    n['role']=role;n['role_basis']=basis;n['role_confidence']=confidence;n['economic_scope']=scope
    n['economic_node']=n.role.isin(['settlement','port_settlement','fort_or_garrison','station'])&(n.economic_scope=='included')
    n.loc[n.economic_scope=='external_or_frontier','region']='External'
    # Name is the mirror label, not a claim about the date of that name.
    n['display_name']=n.name.replace({'Constantinopolis':'Byzantium'})
    return n,e

if __name__=='__main__':
    n,e=classify();n.to_csv(ROOT/'data/node_classification.csv',index=False)
    print(n.groupby(['role','economic_node']).size());print(n[n.economic_node].groupby('region').size())
    for name,g in n[n.economic_node].groupby('region'): print(name, ':', ', '.join(g.name))
