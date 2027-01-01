"""Builds radar-map.json (borders for the radar page) from the same Census town files as make_basemap.py and ski-map.json.
Only needed again if you want a different area. Usage: make_radar_map.py FOLDER_WITH_SOURCE_FILES SKI_MAP OUTPUT"""
import json,sys,shapely
from shapely.geometry import shape
from shapely.ops import unary_union
src,ski,out=sys.argv[1:4]
parts=[]
for s in('09','23','25','33','36','44','50'):
    by={}
    for f in json.load(open(f'{src}/s{s}.json'))['features']:
        if f['geometry']:by.setdefault(f['properties']['COUNTYFP'],[]).append(shape(f['geometry']).buffer(0))
    parts+=[(s+c,unary_union(v).buffer(1e-5).buffer(-1e-5)) for c,v in by.items()]
simp=shapely.coverage_simplify([u for _,u in parts],0.004)
def rings(g,small):return [[round(x,3) for p in q.exterior.coords[:-1] for x in p] for q in getattr(g,'geoms',[g]) if q.geom_type=='Polygon' and q.area>small]
counties=[[f,rings(u,2e-5)] for (f,_),u in zip(parts,simp)]
states=[]
for st in sorted({f[:2] for f,_ in parts}):
    u=unary_union([g.buffer(1e-4) for (f,_),g in zip(parts,simp) if f[:2]==st]).buffer(-1e-4)
    states.append([st,rings(u.simplify(.001),4e-4)])
# everything else: Canada and the states farther out, trimmed to the map area
BOX=shapely.box(-82,38,-59,50);near=[]
mine=unary_union(simp).buffer(.002)
for r in json.load(open(ski))['neighbors']:
    g=shapely.Polygon(r).buffer(0).intersection(BOX)
    for q in getattr(g,'geoms',[g]):
        if q.geom_type!='Polygon' or q.area<4e-3:continue
        if q.intersection(mine).area>.9*q.area:continue   # New York is already here in more detail
        near+=rings(q.simplify(.004),4e-3)
json.dump(dict(counties=counties,states=states,near=near),open(out,'w'),separators=(',',':'))
print(len(counties),'counties',len(states),'states',len(near),'neighbors')
