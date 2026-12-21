import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import animation, generation, toolbox

class AnimationTests(unittest.TestCase):
    def test_registry_complete(self):
        ids = {t["id"] for t in animation.REGISTRY}
        for need in ("naanaa-rig","manim","synfig","opentoonz","blender","rhubarb",
                     "mediapipe","comfyui","wan","rife","rembg","kdenlive","natron"):
            self.assertIn(need, ids)
        for t in animation.REGISTRY:
            self.assertTrue(t["what"] and t["license"] and t["needs"] and t["free_alternative"])
    def test_status_honest(self):
        st = animation.status()
        self.assertIn("naanaa-rig", st["installed_here"])
        self.assertNotIn("blender", st["installed_here"])
    def test_render_scene(self):
        with tempfile.TemporaryDirectory() as d:
            r = animation.render_scene(d, seconds=2, fps=12)
            self.assertTrue(r["ok"], r)
            self.assertGreater(r["bytes"], 10000)
    def test_generation_route_and_catalog(self):
        with tempfile.TemporaryDirectory() as d:
            r = generation.generate(d, "animation-tools")
            self.assertTrue(r["ok"])
        ids = {t["id"] for t in toolbox.catalog()["tools"]}
        self.assertIn("naanaa-rig", ids)
    def test_install_plan(self):
        plan = animation.install_plan()
        self.assertTrue(plan["here_now"] and plan["windows_once"] and plan["gpu"])
if __name__ == "__main__":
    unittest.main()
