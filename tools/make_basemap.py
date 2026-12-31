"""Builds geo.json (counties, highways, land fraction) from Census 1:500k town boundaries and Natural Earth roads.
Only needed again if you want a different area. Usage: make_basemap.py FOLDER_WITH_SOURCE_FILES OUTPUT"""
import json,sys,shapely
from shapely.geometry import shape
from shapely.ops import unary_union,linemerge
src,out=sys.argv[1:3]
BOX=shapely.box(-75.2,40.3,-67.6,44.2)
polys=[];parts=[]
for s in('09','23','25','33','36','44','50'):
    by={}
    for f in json.load(open(f'{src}/s{s}.json'))['features']:
        if f['geometry']:by.setdefault(f['properties']['COUNTYFP'],[]).append(shape(f['geometry']).buffer(0))
    for c,v in by.items():
        u=unary_union(v).buffer(1e-5).buffer(-1e-5)
        if u.intersects(BOX):parts.append((s+c,u))
# simplify all counties together so shared borders stay shared
simp=shapely.coverage_simplify([u for _,u in parts],0.0012)
for (fips,_),u in zip(parts,simp):
    rings=[]
    for g in getattr(u,'geoms',[u]):
        if g.geom_type!='Polygon' or g.area<3e-6:continue
        rings.append([round(x,4) for p in g.exterior.coords[:-1] for x in p])
    if rings:polys.append([fips,rings])
land=unary_union([u.buffer(1e-6) for u in simp])
keep={'90','91','93','95','495','84','89','195','395','290','190','295','2','3','24','6','101','146'}
states=[]
for st in sorted({f[:2] for (f,_) in parts}):
    u=unary_union([g.buffer(1e-5) for (f,_),g in zip(parts,simp) if f[:2]==st]).buffer(-1e-5)
    for g in getattr(u,'geoms',[u]):
        if g.area>2e-4:states.append([round(x,4) for p in g.exterior.simplify(.0008).coords[:-1] for x in p])
roads=[]
for f in json.load(open(f'{src}/roads.json'))['features']:
    p=f['properties']
    if p.get('type') not in('Major Highway','Beltway') or not f['geometry'] or p.get('name') not in keep:continue
    g=shape(f['geometry']).intersection(BOX).intersection(land.buffer(.01))
    for l in getattr(g,'geoms',[g]):
        if l.geom_type=='LineString' and l.length>.02:roads.append([p['name'],[round(x,4) for q in l.simplify(.002).coords for x in q]])
# share of each 0.25 degree cell that is land, so coastal towns lean on land points
lon0,lat0,d,nx,ny=-75.0,40.5,.25,30,15;frac=[]
for j in range(ny):
    for i in range(nx):
        c=shapely.box(lon0+(i-.5)*d,lat0+(j-.5)*d,lon0+(i+.5)*d,lat0+(j+.5)*d);frac.append(round(max(.03,land.intersection(c).area/c.area),2))
json.dump(dict(counties=polys,states=states,roads=roads,land=dict(lon0=lon0,lat0=lat0,d=d,nx=nx,ny=ny,f=frac)),open(out,'w'),separators=(',',':'))
print(len(polys),'counties',len(roads),'roads')
