import json,subprocess,tempfile,unittest
from pathlib import Path
from episode2_production.content import TASK,PARAGRAPHS,SETTINGS
from episode2_production.render import Renderer,reading_timeline,official_timeline,srt_text,TRIGGERS
from episode2_production.voice_server import preflight,PAGE,offset_timeline
from tts2_extension.timeline import phrase_time

@unittest.skipUnless((TASK/'01_Sources/facts.json').is_file(), 'historical acceptance requires private task fixtures, not published')
class Episode2Case(unittest.TestCase):
    def test_actual_words_drive_all_nine_scenes(self):
        words=[];t=.2
        for paragraph in PARAGRAPHS:
            for c in paragraph:
                words.append({'text':c,'start':t,'end':t+.11});t+=.15
        timeline,_=official_timeline(words,t+.1);r=Renderer(timeline,True)
        self.assertEqual(len(timeline['scenes']),9)
        self.assertLess(timeline['duration']-timeline['audioDurationSeconds'],.735)
        for s in timeline['scenes']:
            for p in TRIGGERS[s['scene']]:
                self.assertAlmostEqual(r.triggers[(s['scene'],p)]+s['start'],phrase_time(s,p))
        self.assertTrue(srt_text(timeline,1).startswith('1\n00:00:01,200'))
        shifted=offset_timeline(timeline)
        self.assertEqual(shifted['cues'][0]['words'][0]['start'],timeline['cues'][0]['words'][0]['start']+1)
        self.assertEqual(shifted['scenes'][0]['words'][0]['end'],timeline['scenes'][0]['words'][0]['end']+1)
        self.assertAlmostEqual(shifted['duration'],timeline['duration']+1)

    def test_all_scene_fallbacks_preserve_layout_and_single_caption(self):
        r=Renderer(reading_timeline())
        for s in r.timeline['scenes']:
            t=s['start']+3
            self.assertEqual(r.frame(t,fail_scenes={s['scene']}).tobytes(),r.frame(t,'basic').tobytes())
        self.assertEqual(r.fallback_scenes,set(range(1,10)))

    def test_source_and_local_calculation_gate(self):
        preflight();data=json.loads((TASK/'06_Graphics/演示数据.json').read_text())
        self.assertEqual(sum(data['inputs']),data['result'])
        self.assertIn('测试数据',data['label'])
        self.assertEqual(SETTINGS.speaker,'zh_female_mizai_uranus_bigtts')
        self.assertEqual(len(PARAGRAPHS),9)

    def test_episode2_page_isolated_and_valid_javascript(self):
        self.assertIn('EPISODE 02',PAGE)
        self.assertNotIn('第一期',PAGE)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'page.js';p.write_text(PAGE.split('<script>')[1].split('</script>')[0])
            r=subprocess.run(['node','--check',str(p)],capture_output=True)
            self.assertEqual(r.returncode,0,r.stderr.decode())

if __name__=='__main__':unittest.main()
