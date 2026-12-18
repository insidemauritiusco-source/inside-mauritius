"""DWD ICON global: official triangular-grid remapping, then 2-degree sampling."""
import datetime as dt, json, pathlib, tempfile, urllib.request, os, uuid
from scipy.spatial import cKDTree
import numpy as np
from eccodes import codes_grib_new_from_file,codes_get,codes_get_values,codes_release
from netCDF4 import Dataset
UTC=dt.timezone.utc
ROOT="https://opendata.dwd.de/weather/nwp/v1/m/icon/p/"
GRID_URL="https://icon-downloads.mpimet.mpg.de/grids/public/edzw/icon_grid_0026_R03B07_G.nc"
GRID_SIZE=2949120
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
    if key not in FIELDS or cycle.tzinfo is None or step not in STEPS:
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

def remap_files(folder):
    # The retired DWD archive was replaced by the official native-grid file referenced in DWD's ICON tutorial.
    # Require HTTPS and verify grid identity against every GRIB field before sampling.
    if os.environ.get("ICON_GRID_FILE"):
        dest=pathlib.Path(os.environ["ICON_GRID_FILE"])
        if not dest.is_file(): raise ValueError("Configured native grid file not found")
        return load_native_grid(dest)
    dest=folder/"icon-grid.nc"
    with urllib.request.urlopen(urllib.request.Request(GRID_URL,headers={"User-Agent":"Inside-Mauritius-CycloneWatch/45"}),timeout=90) as response, dest.open("wb") as target:
        if not response.geturl().startswith("https://icon-downloads.mpimet.mpg.de/"): raise ValueError("Untrusted ICON grid redirect")
        total=0
        while chunk:=response.read(1024*1024):
            total+=len(chunk)
            if total>2_000_000_000: raise ValueError("ICON grid download too large")
            target.write(chunk)
    return load_native_grid(dest)
def load_native_grid(dest):
    with Dataset(dest) as ds:
        grid_id=normalized_uuid(ds.getncattr("uuidOfHGrid"))
        lat_var,lon_var=ds.variables["clat"],ds.variables["clon"]
        if str(lat_var.units).lower() not in ("radian","radians","rad") or str(lon_var.units).lower() not in ("radian","radians","rad"): raise ValueError("Unexpected ICON grid units")
        lat=np.ma.asarray(lat_var[:],dtype=float).filled(np.nan);lon=np.ma.asarray(lon_var[:],dtype=float).filled(np.nan)
        if lat.size!=GRID_SIZE or lon.size!=GRID_SIZE: raise ValueError("Wrong native ICON grid size")
        indices=target_indices(lat,lon)
    return grid_id,indices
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
            if codes_get(g,"gridType")!="unstructured_grid" or normalized_uuid(codes_get(g,"uuidOfHGrid"))!=grid_id: raise ValueError("Wrong ICON native grid")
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
        folder=pathlib.Path(tmp);grid_id,indices=remap_files(folder)
        for offset in (0,6,12):
            cycle=t-dt.timedelta(hours=offset)
            if (now-cycle).total_seconds()>24*3600: continue
            try:
                if TARGET.exists() and dt.datetime.fromisoformat(json.loads(TARGET.read_text())["cycle"])>=cycle: return
            except (ValueError,KeyError,TypeError): pass
            try:
                data=build(folder,grid_id,indices,cycle)
                temp=TARGET.with_suffix(".tmp")
                temp.write_text(json.dumps(data,separators=(",",":"),allow_nan=False))
                os.replace(temp,TARGET)
                print("Published ICON",cycle.isoformat());return
            except Exception as exc: print("ICON unavailable",cycle.isoformat(),str(exc)[:250])
    raise SystemExit("No recent complete ICON run")
if __name__=="__main__": main()
