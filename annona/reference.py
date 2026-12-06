"""Stage II: reconstruct a coarse c.164 CE scenario, never label it HYDE AD200."""
from pathlib import Path
import hashlib, json, tempfile, zipfile, shutil
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

ROOT = Path(__file__).resolve().parents[1]

def sha(path):
    with open(path,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def xyz(lon,lat):
    l,p=np.radians(lon),np.radians(lat)
    return np.column_stack((np.cos(p)*np.cos(l),np.cos(p)*np.sin(l),np.sin(p)))

def great_circle(a,b):
    return 6371*2*np.arcsin(np.clip(np.linalg.norm(a-b,axis=-1)/2,0,1))

def read_reference(archive):
    import rasterio
    from rasterio.windows import from_bounds
    arrays={}; audit=[]
    with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory() as tmp:
        for name,key in [('maxln_cr.asc','land'),('garea_cr.asc','area')]:
            files=[f for f in z.namelist() if Path(f).name==name]
            if len(files)!=1: raise ValueError(f'Missing or ambiguous {name}')
            p=Path(tmp)/name
            with z.open(files[0]) as f,p.open('wb') as w: shutil.copyfileobj(f,w)
            with rasterio.open(p) as ds:
                if ds.shape!=(2160,4320) or not np.allclose([ds.transform.a,ds.transform.e,ds.transform.c,ds.transform.f],[1/12,-1/12,-180,90],atol=1e-4,rtol=0): raise ValueError('Unexpected HYDE geometry')
                win=from_bounds(-15,20,45,57,ds.transform).round_offsets().round_lengths()
                arr=ds.read(1,window=win,masked=True).astype('float64').filled(np.nan)
                aff=ds.window_transform(win)
                if arrays and (arr.shape!=arrays['land'].shape or tuple(aff)!=tuple(transform)): raise ValueError('Grid mismatch')
                transform=aff; arrays[key]=arr
                audit.append(dict(member=files[0],role=key,global_shape=list(ds.shape),window_shape=list(arr.shape),valid_cells=int(np.isfinite(arr).sum()),nodata=ds.nodata,units='km2'))
            p.unlink()
    a=arrays['area']; l=arrays['land']; finite=np.isfinite(a)&np.isfinite(l)
    bad=finite & ((l<0)|(l>a+np.maximum(.05,.001*a)))
    if bad.any(): raise ValueError(f'{bad.sum()} land area inconsistencies')
    rows,cols=np.where(finite&(l>0))
    lon=transform.c+(cols+.5)*transform.a;lat=transform.f+(rows+.5)*transform.e
    return pd.DataFrame({'lon':lon,'lat':lat,'land_ha':100*l[rows,cols]}),audit

def allocate(total, weights, caps):
    """Proportional, capped allocation. Raises rather than silently losing mass."""
    weights=np.asarray(weights,float);caps=np.asarray(caps,float)
    if total<0 or total>caps.sum()+1e-6: raise ValueError('Total outside land budget')
    x=np.zeros(len(weights)); rem=float(total)
    for _ in range(len(x)+1):
        active=(caps-x>1e-8)&(weights>0)
        if rem<1e-6: break
        if not active.any(): raise ValueError('No remaining eligible land')
        a=np.minimum(rem*weights[active]/weights[active].sum(),caps[active]-x[active]);x[active]+=a;rem=total-x.sum()
    if not np.isclose(x.sum(),total,rtol=1e-10,atol=1e-5): raise ValueError('Allocation did not conserve total')
    return x

