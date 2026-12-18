"""DWD ICON global: official triangular-grid remapping, then 2-degree sampling."""
import datetime as dt, json, pathlib, tempfile, urllib.request, os, uuid
from scipy.spatial import cKDTree
import numpy as np
from eccodes import codes_grib_new_from_file,codes_get,codes_get_values,codes_release
UTC=dt.timezone.utc
ROOT="https://opendata.dwd.de/weather/nwp/v1/m/icon/p/"
GRID_SIZE=2949120
GRID_REFERENCE=(26,1)
COORDS={"CLAT":(1,"Degree N",-90,90),"CLON":(2,"Degree E",-180,180)}
TARGET=pathlib.Path(__file__).with_name("icon.json")
STEPS=(0,12,24,48)
FIELDS={"U_10M":("u",0,2,2,"heightAboveGround",10,-150,150),"V_10M":("v",0,2,3,"heightAboveGround",10,-150,150),"PMSL":("p",0,3,1,"meanSea",None,800,1150),"T_2M":("t",0,0,0,"heightAboveGround",2,-100,75)}
def read(url,limit):
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Inside-Mauritius-CycloneWatch/39"}),timeout=60) as r:
        if not r.geturl().startswith(ROOT): raise ValueError("Untrusted ICON field redirect")
        b=r.read(limit+1)
    if len(b)>limit: raise ValueError("Download exceeds size limit")
    return b
def field_url(cycle,step,key):
    if (key not in FIELDS and key not in COORDS) or cycle.tzinfo is None or step not in STEPS or (key in COORDS and step!=0):
        raise ValueError("Invalid ICON request")
    return ROOT+f"{key}/r/{cycle.astimezone(UTC):%Y-%m-%dT%H:%M}/s/PT{step:03d}H00M.grib2"
def normalized_uuid(value):
    return uuid.UUID(str(value)).hex

def xyz(lat,lon):
    return np.column_stack((np.cos(lat)*np.cos(lon),np.cos(lat)*np.sin(lon),np.sin(lat)))

def target_indices(lat,lon):
    if lat.shape!=lon.shape or lat.ndim!=1 or not np.all(np.isfinite(lat)) or not np.all(np.isfinite(lon)) or np.any(abs(lat)>np.pi/2+.001) or np.any(abs(lon)>2*np.pi+.001):
        raise ValueError("Invalid ICON grid coordinates")
    target_lon,target_lat=np.meshgrid(np.deg2rad(np.arange(0,360,2)),np.deg2rad(np.arange(90,-91,-2)))
    tree=cKDTree(xyz(lat,lon));distance,indices=tree.query(xyz(target_lat.ravel(),target_lon.ravel()))
    if np.max(distance)>.02: raise ValueError("ICON grid does not cover target")
    return indices

def validate_grid(grib):
    if codes_get(grib,"gridType")!="unstructured_grid" or (codes_get(grib,"numberOfGridUsed"),codes_get(grib,"numberOfGridInReference"))!=GRID_REFERENCE or codes_get(grib,"numberOfDataPoints")!=GRID_SIZE:
        raise ValueError("Wrong ICON native grid reference")
    return normalized_uuid(codes_get(grib,"uuidOfHGrid"))

def decode_coordinate(folder,cycle,key):
    # Official CLAT and CLON fields are supplied with the same native grid as the forecasts.
    # No separate HTTP grid file, remapping archive or third-party coordinate source is needed.
    param,units,lo,hi=COORDS[key]
    path=folder/"coordinate.grib2"
    path.write_bytes(read(field_url(cycle,0,key),20_000_000))
    with path.open("rb") as f:
        g=codes_grib_new_from_file(f)
        if g is None: raise ValueError("Empty ICON coordinate field")
        try:
            if tuple(codes_get(g,k) for k in ("discipline","parameterCategory","parameterNumber"))!=(0,191,param) or codes_get(g,"units")!=units or codes_get(g,"typeOfLevel")!="surface" or codes_get(g,"level")!=0:
                raise ValueError("Wrong ICON coordinate parameter or units")
            validate_time(g,cycle,0)
            grid_id=validate_grid(g)
            if codes_get(g,"numberOfMissing")!=0: raise ValueError("Missing ICON coordinate values")
            values=np.asarray(codes_get_values(g),dtype=float)
            if values.shape!=(GRID_SIZE,) or not np.all(np.isfinite(values)) or np.any(values<lo) or np.any(values>hi):
                raise ValueError("Invalid ICON coordinate values")
        finally: codes_release(g)
        extra=codes_grib_new_from_file(f)
        if extra is not None:
            codes_release(extra)
            raise ValueError("Unexpected multiple coordinate messages")
    return grid_id,np.deg2rad(values)

def remap_files(folder,cycle):
    lat_id,lat=decode_coordinate(folder,cycle,"CLAT")
    lon_id,lon=decode_coordinate(folder,cycle,"CLON")
    if lat_id!=lon_id: raise ValueError("ICON latitude/longitude grid mismatch")
    return lat_id,target_indices(lat,lon)
def validate_time(grib,cycle,step):
    expected=cycle+dt.timedelta(hours=step)
    if (codes_get(grib,"dataDate"),codes_get(grib,"dataTime"))!=(int(cycle.strftime("%Y%m%d")),cycle.hour*100): raise ValueError("Wrong initialization timestamp")
    if (codes_get(grib,"validityDate"),codes_get(grib,"validityTime"))!=(int(expected.strftime("%Y%m%d")),expected.hour*100+expected.minute) or codes_get(grib,"stepType")!="instant": raise ValueError("Wrong forecast validity timestamp or step type")

def decode(folder,grid_id,indices,cycle,step,key):
    name,disc,cat,num,leveltype,level,lo,hi=FIELDS[key]
    grib=folder/"field.grib2"
    grib.write_bytes(read(field_url(cycle,step,key),20_000_000))
    with grib.open("rb") as f:
        g=codes_grib_new_from_file(f)
        if g is None: raise ValueError("Empty field")
        try:
            if tuple(codes_get(g,k) for k in ("discipline","parameterCategory","parameterNumber"))!=(disc,cat,num): raise ValueError("Wrong parameter")
            if codes_get(g,"typeOfLevel")!=leveltype or (level is not None and codes_get(g,"level")!=level): raise ValueError("Wrong level")
            validate_time(g,cycle,step)
            if validate_grid(g)!=grid_id: raise ValueError("Forecast and coordinate grid mismatch")
            values=np.asarray(codes_get_values(g),dtype=float)
            if values.size!=GRID_SIZE: raise ValueError("Wrong field size")
            a=values[indices]
        finally: codes_release(g)
        extra=codes_grib_new_from_file(f)
        if extra is not None:
            codes_release(extra)
            raise ValueError("Unexpected multiple messages")
    if name=="p": a=a/100
    if name=="t": a=a-273.15
    if len(a)!=16380 or not np.all(np.isfinite(a)) or np.any(a<lo) or np.any(a>hi): raise ValueError("Invalid ICON field")
    return [round(float(v),2) for v in a]
def build(folder,grid_id,indices,cycle):
    frames=[]
    for step in STEPS:
        f={"hour":step,"valid":(cycle+dt.timedelta(hours=step)).isoformat()}
        for key,(name,*_) in FIELDS.items(): f[name]=decode(folder,grid_id,indices,cycle,step,key)
        frames.append(f)
    return {"schema":1,"model":"DWD ICON","cycle":cycle.isoformat(),"spacing":2,"nx":180,"ny":91,"frames":frames,"attribution":"Source: Deutscher Wetterdienst (DWD), CC BY 4.0; native-grid nearest-neighbour sampled and unit-converted by Inside Mauritius"}
def main():
    now=dt.datetime.now(UTC); t=now-dt.timedelta(hours=6); t=t.replace(hour=t.hour//6*6,minute=0,second=0,microsecond=0)
    with tempfile.TemporaryDirectory() as tmp:
        folder=pathlib.Path(tmp)
        for offset in (0,6,12):
            cycle=t-dt.timedelta(hours=offset)
            if (now-cycle).total_seconds()>24*3600: continue
            try:
                if TARGET.exists() and dt.datetime.fromisoformat(json.loads(TARGET.read_text())["cycle"])>=cycle: return
            except (ValueError,KeyError,TypeError): pass
            try:
                grid_id,indices=remap_files(folder,cycle)
                data=build(folder,grid_id,indices,cycle)
                temp=TARGET.with_suffix(".tmp")
                temp.write_text(json.dumps(data,separators=(",",":"),allow_nan=False))
                os.replace(temp,TARGET)
                print("Published ICON",cycle.isoformat());return
            except Exception as exc: print("ICON unavailable",cycle.isoformat(),str(exc)[:250])
    raise SystemExit("No recent complete ICON run")
if __name__=="__main__": main()
