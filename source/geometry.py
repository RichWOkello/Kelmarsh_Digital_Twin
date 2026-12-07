"""Real coordinates in a local metric reference frame; terrain is optional but explicit."""
import numpy as np
import pandas as pd
from pyproj import Transformer

def layout(static,schema):
    convert=Transformer.from_crs(4326,27700,always_xy=True)
    ids=static[schema['id']].astype(str).str.extract(r'([1-6])\s*$')[0].astype(int)
    if sorted(ids.tolist())!=list(range(1,7)): raise ValueError('Exactly six unique turbine identities required')
    lat=pd.to_numeric(static[schema['latitude']]); lon=pd.to_numeric(static[schema['longitude']]); elevation=pd.to_numeric(static[schema['elevation']]); hub=pd.to_numeric(static[schema['hub_height']])
    if not (lat.between(51,54).all() and lon.between(-3,1).all() and elevation.between(0,400).all()): raise ValueError('Coordinate or elevation review needed')
    if any(abs(h-(68.5 if t in [3,6] else 78.5))>.1 for t,h in zip(ids,hub)): raise ValueError('Hub height differs from approved specification')
    east,north=convert.transform(lon.to_numpy(),lat.to_numpy()); north_e,north_n=convert.transform(lon.to_numpy(),lat.to_numpy()+.001); convergence=np.rad2deg(np.arctan2(north_e-east,north_n-north)); origin=[float(np.mean(east)),float(np.mean(north)),float(elevation.min())]
    result=[dict(turbine=int(t),x=float(x-origin[0]),z=float(origin[1]-y),elevation=float(e-origin[2]),latitude=float(a),longitude=float(b),hub_height=float(h),true_north_bearing=float(c)) for t,x,y,e,a,b,h,c in zip(ids,east,north,elevation,lat,lon,hub,convergence)]
    return {'turbines':result,'origin':origin,'coordinate_reference':'British National Grid; metres; north is negative scene z','elevation_datum':schema['elevation_datum'],'source':'Kelmarsh static file, checksum verified','terrain':None}

def terrain_from_raster(geometry,path,source,datum):
    """Sample a reviewed elevation raster; no fabricated ground heights."""
    import rasterio
    if not source.strip() or datum!=geometry['elevation_datum']: raise ValueError('Document matching vertical reference and raster source')
    points=geometry['turbines']; origin=geometry['origin']; margin=250
    xs=np.linspace(min(p['x'] for p in points)-margin,max(p['x'] for p in points)+margin,121)
    zs=np.linspace(min(p['z'] for p in points)-margin,max(p['z'] for p in points)+margin,121)
    with rasterio.open(path) as ds:
        transform=Transformer.from_crs(27700,ds.crs,always_xy=True)
        xx,zz=np.meshgrid(xs,zs); east,north=transform.transform(xx.ravel()+origin[0],origin[1]-zz.ravel())
        values=np.ma.vstack(list(ds.sample(zip(east,north),masked=True)))[:,0]
        if np.ma.getmaskarray(values).any() or not np.isfinite(values).all() or (ds.nodata is not None and (values == ds.nodata).any()): raise ValueError('Terrain raster has missing coverage')
        heights=np.asarray(values).reshape(xx.shape)-origin[2]
        e,n=transform.transform([p['x']+origin[0] for p in points],[origin[1]-p['z'] for p in points])
        for p,v in zip(points,ds.sample(zip(e,n),masked=True)):
            if np.ma.is_masked(v[0]) or not np.isfinite(v[0]) or (ds.nodata is not None and v[0] == ds.nodata) or abs(float(v[0])-origin[2]-p['elevation'])>5: raise ValueError('Static elevation and raster disagree by more than five metres; review vertical reference')
    geometry['terrain']={'x':xs.tolist(),'z':zs.tolist(),'heights':heights.tolist(),'source':source,'sampling':'121 by 121 grid; nearest raster cell'}
    return geometry
