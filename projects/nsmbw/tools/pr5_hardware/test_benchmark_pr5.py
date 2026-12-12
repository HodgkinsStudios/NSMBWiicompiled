import copy
import tempfile
import unittest
from pathlib import Path
from benchmark_pr5 import samples,adapter,summarize,stage_profile,ORDER
LOG = '''  API: Vulkan
  Device: Test physical GPU
  Driver: 1.2
[nsmbw][interp] game frames/s=60.0 retraces per frame 0:0 1:120 2:0 3+:0
[nsmbw][interp]   fifo drain wait for worker: 4.0 ms per 2 s, longest 0.20 ms
[nsmbw][interp] scene=3 target=0 slots=0/0 fps=60.0 effective=60.0 p95=17.00ms | sealed+0 late+0 lowmatch+0 unsafe+0 reductions+0
'''
class Tests(unittest.TestCase):
    def fixtures(self):
        return [{'variant':v,'complete':True,'config_unchanged':True,'exit_status':0,'fatal_marker':False,'samples':samples(LOG)*3,'renderer':adapter(LOG),'measurement_config_sha256':'abc','cpu_percent_one_core':150 if v=='baseline' else 120} for v in ORDER]
    def test_parse(self):
        s=samples(LOG)[0];self.assertEqual(s['scene'],3);self.assertEqual(s['guest_frames_per_s_reported'],60);self.assertEqual(s['fifo_wait_ms_per_2s'],4);self.assertEqual(s['reported_p95_ms'],17)
    def test_summary(self):
        self.assertAlmostEqual(summarize(self.fixtures(),3)['cpu_percent_one_core']['percent_change'],-20)
    def test_bad_scene(self):self.assertIsNone(summarize(self.fixtures(),5))
    def test_incomplete(self):
        r=self.fixtures();r[0]['complete']=False;self.assertIsNone(summarize(r,3))
    def test_different_gpu(self):
        r=self.fixtures();r[1]['renderer']['device']='other';self.assertIsNone(summarize(r,3))
    def test_software_gpu(self):
        r=self.fixtures()
        for x in r:x['renderer']['device']='SwiftShader Device (Subzero) (CPU)'
        self.assertIsNone(summarize(r,3))
    def test_different_settings(self):
        r=self.fixtures();r[2]['measurement_config_sha256']='def';self.assertIsNone(summarize(r,3))
    def test_short_window(self):
        r=self.fixtures();r[1]['samples']=r[1]['samples'][:2];self.assertIsNone(summarize(r,3))
    def test_failure(self):
        r=self.fixtures();r[0]['exit_status']=1;self.assertIsNone(summarize(r,3))
    def test_profile_copy(self):
        with tempfile.TemporaryDirectory() as d:
            s=Path(d)/'source';s.mkdir();(s/'Config.toml').write_text('x');(s/'private.log').write_text('private');t=Path(d)/'dest';stage_profile(s,t);(t/'Config.toml').write_text('y');self.assertEqual((s/'Config.toml').read_text(),'x');self.assertFalse((t/'private.log').exists());self.assertTrue((t/'options_menu_shown').exists())
if __name__=='__main__':unittest.main(verbosity=2)
