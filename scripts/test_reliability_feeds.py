"""Offline regression tests. External GRIB/NetCDF and HTTP boundaries are isolated."""
import datetime as dt, importlib.util, pathlib, sys, tempfile, types, unittest
from unittest.mock import patch
import numpy as np
from PIL import Image
ROOT=pathlib.Path(__file__).resolve().parents[1]

def load(name,path):
    # Allow pure validation tests without the native data decoders installed.
    stubs={}
    for mod,attrs in {'eccodes':['codes_grib_new_from_file','codes_get','codes_get_values','codes_release','codes_new_from_message'], 'netCDF4':['Dataset']}.items():
        if importlib.util.find_spec(mod) is None:
            stub=types.ModuleType(mod)
            for attr in attrs: setattr(stub,attr,None)
            stubs[mod]=stub
    spec=importlib.util.spec_from_file_location(name,ROOT/path)
    module=importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules,stubs): spec.loader.exec_module(module)
    return module
icon=load('review_icon','cyclone/update-icon.py')
marine=load('review_marine','cyclone/update-marine.py')
world=load('review_world_motion','cyclone/update-world-motion.py')

class ReliabilityTests(unittest.TestCase):
    def test_dwd_new_official_path(self):
        cycle=dt.datetime(2026,12,18,6,tzinfo=dt.timezone.utc)
        self.assertEqual(icon.field_url(cycle,12,'T_2M'),'https://opendata.dwd.de/weather/nwp/v1/m/icon/p/T_2M/r/2026-12-18T06:00/s/PT012H00M.grib2')
        with self.assertRaises(ValueError): icon.field_url(cycle,12,'UNKNOWN')
    def test_dwd_coordinate_path_only_initialization(self):
        cycle=dt.datetime(2026,12,18,6,tzinfo=dt.timezone.utc)
        self.assertEqual(icon.field_url(cycle,0,'CLAT'),'https://opendata.dwd.de/weather/nwp/v1/m/icon/p/CLAT/r/2026-12-18T06:00/s/PT000H00M.grib2')
        with self.assertRaises(ValueError): icon.field_url(cycle,12,'CLON')
    def test_coordinate_pair_must_share_uuid(self):
        cycle=dt.datetime(2026,12,18,6,tzinfo=dt.timezone.utc)
        with patch.object(icon,'decode_coordinate',side_effect=[('grid-a',np.array([0.])),('grid-b',np.array([0.]))]),patch.object(icon,'target_indices') as sample:
            with self.assertRaisesRegex(ValueError,'grid mismatch'): icon.remap_files(ROOT,cycle)
            sample.assert_not_called()
        with patch.object(icon,'decode_coordinate',side_effect=[('grid-a',np.array([0.])),('grid-a',np.array([0.]))]),patch.object(icon,'target_indices',return_value=np.array([0])):
            grid,indices=icon.remap_files(ROOT,cycle)
            self.assertEqual(grid,'grid-a'); self.assertEqual(indices.tolist(),[0])
    def test_wrong_grid_reference_rejected(self):
        meta={'gridType':'unstructured_grid','numberOfGridUsed':26,'numberOfGridInReference':1,'numberOfDataPoints':icon.GRID_SIZE,'uuidOfHGrid':'a27b8de618c411e4820ab5b098c6a5c0'}
        with patch.object(icon,'codes_get',side_effect=lambda _,key:meta[key]):
            self.assertEqual(icon.validate_grid(None),meta['uuidOfHGrid'])
            meta['numberOfGridInReference']=2
            with self.assertRaisesRegex(ValueError,'native grid reference'): icon.validate_grid(None)
    def test_coordinate_field_metadata_and_sample_validation(self):
        cycle=dt.datetime(2026,12,18,6,tzinfo=dt.timezone.utc)
        meta={'discipline':0,'parameterCategory':191,'parameterNumber':1,'units':'Degree N','typeOfLevel':'surface','level':0,'dataDate':20261218,'dataTime':600,'validityDate':20261218,'validityTime':600,'stepType':'instant','gridType':'unstructured_grid','numberOfGridUsed':26,'numberOfGridInReference':1,'numberOfDataPoints':2,'uuidOfHGrid':'a27b8de618c411e4820ab5b098c6a5c0','numberOfMissing':0}
        with tempfile.TemporaryDirectory() as folder,patch.object(icon,'GRID_SIZE',2),patch.object(icon,'read',return_value=b'grib fixture'),patch.object(icon,'codes_get',side_effect=lambda _,key:meta[key]),patch.object(icon,'codes_release'),patch.object(icon,'codes_get_values',return_value=np.array([0.,90.])):
            with patch.object(icon,'codes_grib_new_from_file',side_effect=[1,None]):
                grid,values=icon.decode_coordinate(pathlib.Path(folder),cycle,'CLAT');self.assertEqual(grid,meta['uuidOfHGrid']);np.testing.assert_allclose(values,[0,np.pi/2])
            meta['units']='Degree E'
            with patch.object(icon,'codes_grib_new_from_file',return_value=1):
                with self.assertRaisesRegex(ValueError,'parameter or units'): icon.decode_coordinate(pathlib.Path(folder),cycle,'CLAT')
    def test_icon_validity_date_not_human_readable_endstep(self):
        cycle=dt.datetime(2026,12,18,18,tzinfo=dt.timezone.utc)
        metadata={'dataDate':20261218,'dataTime':1800,'validityDate':20261219,'validityTime':600,'stepType':'instant','endStep':'720m'}
        with patch.object(icon,'codes_get',side_effect=lambda _,key:metadata[key]):
            icon.validate_time(None,cycle,12)
            with self.assertRaises(ValueError): icon.validate_time(None,cycle,24)
    def test_native_grid_sampling_and_validation(self):
        lon,lat=np.meshgrid(np.deg2rad(np.arange(0,360,2)),np.deg2rad(np.arange(90,-91,-2)))
        index=icon.target_indices(lat.ravel(),lon.ravel());self.assertEqual(len(index),180*91)
        self.assertTrue(np.allclose(lat.ravel()[index],lat.ravel()))
        with self.assertRaises(ValueError): icon.target_indices(np.array([0.]),np.array([0.]))
        with self.assertRaises(ValueError): icon.normalized_uuid('not-a-grid')
    def test_dwd_error_preserves_existing_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            dest=pathlib.Path(folder)/'icon.json';dest.write_bytes(b'original')
            with patch.object(icon,'TARGET',dest),patch.object(icon,'remap_files',side_effect=OSError('source unavailable')):
                with self.assertRaises(SystemExit): icon.main()
            self.assertEqual(dest.read_bytes(),b'original')
    def test_noaa_celsius_metadata(self):
        for unit in ('Celsius','degree_C','degrees_Celsius','degC','degrees C'):
            self.assertTrue(marine.celsius_units(unit),unit)
        for unit in ('K','Fahrenheit','',None): self.assertFalse(marine.celsius_units(unit))
    def test_ir_units_and_missing_values(self):
        kelvin=np.array([270.,310.,180.,np.nan,500.]);celsius=kelvin-273.15
        b1,mask1=world.display_values(kelvin,'kelvin');b2,mask2=world.display_values(celsius,'degree_Celsius')
        np.testing.assert_allclose(b1,b2,equal_nan=True);np.testing.assert_array_equal(mask1,mask2)
        self.assertEqual(mask1.tolist(),[True,True,True,False,False])
        _,valid=world.display_values(np.array([0.,255.,256.]),'counts');self.assertEqual(valid.tolist(),[True,True,False])
        with self.assertRaises(ValueError): world.display_values(kelvin,'unknown')
    def test_noaa_v3_metadata_labeled_kelvin_but_encoded_counts(self):
        bright,valid=world.display_values(np.array([20.,100.,255.,256.,np.nan]),'K','0-255 Brightness Temperature')
        self.assertEqual(valid.tolist(),[True,True,True,False,False])
        self.assertAlmostEqual(bright[1],100/255)
        self.assertAlmostEqual(bright[2],1.)
    def test_invalid_cached_frame_is_not_reused(self):
        with tempfile.TemporaryDirectory() as folder:
            p=pathlib.Path(folder)/'frame.png';p.write_bytes(b'not an image');self.assertFalse(world.valid_cached_frame(p))
            size=(1600,round(1600*2*world.merc(60)/(2*np.pi)))
            Image.new('RGBA',size,(0,0,0,255)).save(p);self.assertTrue(world.valid_cached_frame(p))
            Image.new('RGBA',size,(0,0,0,0)).save(p);self.assertFalse(world.valid_cached_frame(p))
    def test_satellite_failure_preserves_manifest_and_frames(self):
        with tempfile.TemporaryDirectory() as folder:
            out=pathlib.Path(folder);manifest=out/'manifest.json';manifest.write_bytes(b'original')
            old=out/'2000010100.png';old.write_bytes(b'original-frame')
            with patch.object(world,'OUT',out),patch.object(world,'candidates',side_effect=OSError('source unavailable')):
                with self.assertRaises(SystemExit): world.main()
            self.assertEqual(manifest.read_bytes(),b'original');self.assertEqual(old.read_bytes(),b'original-frame')

if __name__=='__main__':unittest.main()
