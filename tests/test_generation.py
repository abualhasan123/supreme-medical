import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import generation, toolbox

class GenerationTests(unittest.TestCase):
    def test_registry_and_catalog_sections(self):
        ids=[t["id"] for t in toolbox.catalog()["tools"]]
        for x in ("gemma-ollama","piper-ar","faster-whisper","flux-comfyui","wan-video","ace-step"):
            self.assertIn(x,ids)
        self.assertTrue(all(t["section"] in toolbox.SECTIONS for t in generation.REGISTRY))
    def test_real_local_outputs(self):
        with tempfile.TemporaryDirectory() as d:
            img=generation.generate(d,"image","إعلان قهوة نعناع")
            self.assertTrue(img["ok"] and Path(img["file"]).stat().st_size>1000)
            mus=generation.generate(d,"music","لحن هادئ",seconds=3)
            self.assertTrue(mus["ok"] and Path(mus["file"]).stat().st_size>1000)
            vid=generation.generate(d,"video","مزارع الخرج",seconds=3)
            self.assertTrue(vid["ok"] and Path(vid["file"]).stat().st_size>1000,vid)
    def test_status_honest(self):
        s=generation.status(); self.assertTrue(s["ok"])
        self.assertTrue(any(t["id"]=="ffmpeg-pillow" and t["installed_here"] for t in s["tools"]))

if __name__=="__main__": unittest.main()
