import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from news_production.render import EditorialRenderer,TASK

@unittest.skipUnless((TASK/'01_Sources/facts.json').is_file(), 'historical acceptance requires private task fixtures, not published')
class NewsCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.r=EditorialRenderer()
    def test_actual_fact_and_rights_gate(self):self.assertTrue(self.r.preflight())
    def test_unverified_core_news_blocks_render(self):
        with patch('news_production.render.json.loads',return_value={'core_verified':False,'facts':[]}):
            with self.assertRaises(AssertionError):self.r.preflight()
    def test_unapproved_release_asset_blocks_render(self):
        facts={'core_verified':True,'facts':[{'verified':True}]}
        manifest={'assets':[{'used_in_release':True,'usage_status':'reference_only','permission_verified':False,'commercial_use_allowed':False}]}
        with patch('news_production.render.json.loads',side_effect=[facts,manifest]):
            with self.assertRaises(AssertionError):self.r.preflight()
    def test_scene_failure_uses_same_reading_frame(self):
        self.assertEqual(self.r.frame(19,'motion',fail_scenes={3}).tobytes(),self.r.frame(19,'basic').tobytes())
    def test_graphics_really_change_inside_scene(self):
        for a,b in [(0.1,1),(10.5,13.5),(18.5,22.5),(29.3,32.3),(48,51)]:
            self.assertNotEqual(self.r.frame(a).crop((80,430,900,1290)).tobytes(),self.r.frame(b).crop((80,430,900,1290)).tobytes())
    def test_whole_motion_failure_preserves_basic_video(self):
        basic=TASK/'09_Storyboard/15秒动效测试_无配音.mp4'
        with tempfile.TemporaryDirectory() as directory:
            out=Path(directory)/'fallback.mp4'
            result=self.r.encode(out,duration=15,basic_video=basic,inject_global_failure=True)
            self.assertEqual(result['status'],'degraded_to_basic');self.assertEqual(out.read_bytes(),basic.read_bytes())
    def test_existing_export_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            file=Path(directory)/'keep.mp4';file.write_bytes(b'KEEP')
            with self.assertRaises(FileExistsError):self.r.encode(file)
            self.assertEqual(file.read_bytes(),b'KEEP')

if __name__=='__main__':unittest.main()
