import json
import tempfile
import unittest
from pathlib import Path
import subprocess
import numpy as np
from PIL import Image,ImageDraw
from effects.library import Frame,REGISTRY
from engine import render,probe,normalize,listing
from retime import speed_ramp
from workflow import find_phrase,captions

class FrameTests(unittest.TestCase):
    def test_all_effects(self):
        w,h=240,426
        a=np.zeros((h,w,3),dtype=np.uint8)
        a[:,:,0]=np.arange(w);a[:,:,1]=np.arange(h)[:,None]%256;a[:,:,2]=95
        base=Image.fromarray(a)
        mask=Image.new("L",(w,h));ImageDraw.Draw(mask).ellipse((65,90,175,310),fill=255)
        assets=[Image.new("RGB",(100,160),c) for c in ("#385A63","#D3A65F","#936A8E")]
        for name,fx in REGISTRY.items():
            with self.subTest(effect=name):
                changes=0;state={}
                for t in (.4,1.1,1.8,2.5):
                    f=Frame(base.copy(),t,0,3,dict(fx["defaults"]),mask.copy(),(120,125,65,82),assets,state,[.3]*400)
                    fx["render"](f)
                    self.assertEqual(f.image.size,(w,h))
                    self.assertEqual(f.image.mode,"RGB")
                    changes+=np.count_nonzero(np.asarray(base)!=np.asarray(f.image))
                self.assertGreater(changes,0)
    def test_catalog(self):
        catalog=json.loads(Path("effects/catalog.json").read_text())
        self.assertEqual(catalog["effects"],listing())
    def test_word_workflows(self):
        words=[{"text":"Bonjour","start":0.3,"end":0.6},{"text":"Madagascar !","start":0.6,"end":1.2}]
        self.assertEqual(find_phrase(words,"bonjour madagascar"),[(0.3,1.2)])
        self.assertEqual(captions(words)["effects"][0]["params"]["text"],"Bonjour Madagascar !")
    def test_validation(self):
        for p in [
            {"effects":[{"type":"fake"}]},
            {"effects":[{"type":"quick-punch","start":3,"end":1}]},
            {"effects":[{"type":"quick-punch","params":{"zoom":99}}]},
            {"effects":[{"type":"split-media","params":{"assets":["../../secret.jpg"]}}]},
            {"effects":[{"type":"task-board","params":{"items":[]}}]},
            {"effects":[{"type":"quick-punch","params":{"zoom":float("nan")}}]},
        ]:
            with self.subTest(p=p),self.assertRaises(ValueError):normalize(p,5,Path.cwd())

class VideoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=tempfile.TemporaryDirectory();cls.root=Path(cls.d.name)
        def ff(*args):subprocess.run(["ffmpeg","-v","error","-threads","1","-y",*args],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        ff("-f","lavfi","-i","testsrc2=s=240x426:r=15","-f","lavfi","-i","sine=frequency=440:sample_rate=16000","-t","2","-c:v","libx264","-threads","1","-pix_fmt","yuv420p","-c:a","aac",str(cls.root/"source.mp4"))
        ff("-f","lavfi","-i","color=black:s=240x426:r=15","-vf","drawbox=x=65:y=90:w=110:h=220:color=white:t=fill","-t","2","-c:v","libx264","-threads","1",str(cls.root/"mask.mp4"))
        Image.new("RGB",(120,160),"#DAA863").save(cls.root/"product.png")
    @classmethod
    def tearDownClass(cls):cls.d.cleanup()
    def test_render_stack(self):
        plan={"effects":[{"type":"warm-grade","start":0,"end":2},{"type":"rear-title","start":0,"end":1,"params":{"text":"FOCUS"}},{"type":"product-card","start":1,"end":2,"params":{"assets":["product.png"],"text":"Produit","value":"20 000 Ar"}}]}
        result=render("source.mp4","out.mp4",plan,root=self.root,short_side=240,fps=15,mask_video="mask.mp4")
        info=probe(self.root/"out.mp4")
        self.assertEqual(result["frames"],30);self.assertTrue(info["audio"]);self.assertAlmostEqual(info["duration"],2,places=1)
        self.assertEqual(result["skipped"],[])
    def test_preview_video_asset(self):
        plan={"effects":[{"type":"split-media","start":0,"end":2,"params":{"assets":["source.mp4"]}}]}
        result=render("source.mp4","preview.png",plan,root=self.root,short_side=240,fps=15,preview=1)
        self.assertEqual(result["frames"],1)
        with Image.open(self.root/"preview.png") as im:self.assertEqual(im.size,(240,426))
    def test_missing_mask(self):
        with self.assertRaises(ValueError):render("source.mp4","fail.mp4",{"effects":[{"type":"rear-title"}]},root=self.root,short_side=240,fps=15)
    def test_unsafe_output(self):
        with self.assertRaises(ValueError):render("source.mp4","../escape.mp4",{"effects":[{"type":"warm-grade"}]},root=self.root)
    def test_speed_ramp(self):
        speed_ramp("source.mp4","ramp.mp4",0,2,peak=2,steps=5,root=self.root)
        info=probe(self.root/"ramp.mp4")
        self.assertTrue(info["audio"]);self.assertLess(info["duration"],1.94);self.assertGreater(info["duration"],1)
    def test_audio_waveform(self):
        result=render("source.mp4","wave.mp4",{"effects":[{"type":"waveform"}]},root=self.root,short_side=240,fps=15)
        self.assertEqual(result["frames"],30)

if __name__=="__main__":unittest.main()
