"""Checks the units of each field with real GRIB2 labels, the way NOAA and ECMWF write them. Snow in metres must become millimetres; ground height must not change."""
import os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import numpy as np,eccodes as ec,collect as c
def field(value,cat,num,sfc=1,centre='kwbc',pdt=0,**kw):
    g=ec.codes_grib_new_from_samples('regular_ll_sfc_grib2')
    for k,v in dict(centre=centre,tablesVersion=2,productDefinitionTemplateNumber=pdt,parameterCategory=cat,parameterNumber=num,typeOfFirstFixedSurface=sfc,**kw).items():ec.codes_set(g,k,v)
    ec.codes_set(g,'bitsPerValue',16);ec.codes_set_values(g,np.full(ec.codes_get(g,'numberOfValues'),float(value)));return g
acc=dict(pdt=8,typeOfStatisticalProcessing=1)
for name,g,want in(('snowfall, 0.5 m',field(.5,1,29,**acc),500),('snowfall, one ensemble member',field(.5,1,29,pdt=11,typeOfStatisticalProcessing=1),500),('rain, 12 mm',field(12,1,8,**acc),12),('ground height, 400 m',field(400,3,5),400),('height of 850 mb',field(1470,3,5,100),1470),('temperature',field(270,0,0,103),270)):
    got=float(ec.codes_get_values(g).mean()*c.scale(g));print(name,'->',round(got,2));assert abs(got-want)<want*.01,name
print('units ok')
