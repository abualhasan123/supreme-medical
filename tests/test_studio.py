import json, os, shutil, subprocess, sys, tempfile, time, unittest, urllib.request, urllib.error
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
import studio

class DesignTest(unittest.TestCase):
    def test_svg_templates_sizes_colors(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = studio.make_design({"template": "episode", "title": "هل كاميرا بيتك مفتوحة؟",
                                      "subtitle": "تحليل عملي", "size": "1080x1920",
                                      "accent": "#7fe0a8"}, tmp)
            r = out["result"]
            self.assertEqual((r["width"], r["height"]), (1080, 1920))
            self.assertIn("هل كاميرا بيتك", r["svg"]); self.assertIn("مفتوحة؟", r["svg"])
            self.assertIn('direction="rtl"', r["svg"])
            self.assertTrue(os.path.isfile(os.path.join(tmp, r["svg_file"])))
            if r["png_file"]:
                self.assertGreater(os.path.getsize(os.path.join(tmp, r["png_file"])), 1000)
            bad = studio.make_design({"title": ""}, tmp)
            self.assertIn("error", bad)

class VideoTest(unittest.TestCase):
    def test_script_srt_and_preview(self):
        scenes = studio.video_script("سرقة الجلسة", 60)
        self.assertEqual(len(scenes), 7)
        self.assertIn("سرقة الجلسة", scenes[0]["voice"])
        srt = studio.make_srt(scenes)
        self.assertIn("-->", srt); self.assertIn(scenes[0]["voice"], srt)
        with tempfile.TemporaryDirectory() as tmp:
            out = studio.make_video({"topic": "سرقة الجلسة", "orientation": "vertical"}, tmp)
            r = out["result"]
            self.assertTrue(os.path.isfile(os.path.join(tmp, r["srt_file"])))
            self.assertTrue(os.path.isfile(os.path.join(tmp, r["script_file"])))
            if shutil.which("ffmpeg"):
                self.assertTrue(r["preview_file"], out["honesty"])
                self.assertGreater(os.path.getsize(os.path.join(tmp, r["preview_file"])), 5000)
            wide = studio.make_video({"topic": "اختبار", "orientation": "wide", "music": False}, tmp)
            if shutil.which("ffmpeg"):
                self.assertTrue(wide["result"]["preview_file"], wide["honesty"])

class CodeEnvTest(unittest.TestCase):
    def test_project_run_tests_git_gate_and_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            made = studio.create_project(tmp, "مشروعي الأول", "python")
            self.assertTrue(made["ok"]); proj = made["project"]
            files = studio.list_files(tmp, proj)["files"]
            self.assertTrue(any(f["path"] == "main.py" for f in files))
            run = studio.run_code(tmp, proj, "main.py")
            self.assertTrue(run["ok"], run); self.assertIn("نعناع", run["stdout"])
            tests = studio.run_tests(tmp, proj)
            self.assertTrue(tests["ok"], tests)
            # error + fix suggestion
            studio.write_file(tmp, proj, "bad.py", "print(undefined_name)\n")
            bad = studio.run_code(tmp, proj, "bad.py")
            self.assertFalse(bad["ok"]); self.assertIn("NameError", bad["stderr"])
            self.assertTrue(bad["fix"]["suggestion"])
            # timeout limit
            studio.write_file(tmp, proj, "slow.py", "import time; time.sleep(30)\n")
            slow = studio.run_code(tmp, proj, "slow.py")
            self.assertTrue(slow.get("timeout"))
            # path escape refused
            with self.assertRaises(ValueError):
                studio.read_file(tmp, proj, "../../etc/passwd")
            # git approval gate
            if shutil.which("git"):
                subprocess.run(["git", "init", "-q"], cwd=os.path.join(tmp, "workspace", "projects", proj))
                gated = studio.git_op(tmp, proj, "push", confirm=False)
                self.assertEqual(gated.get("error"), "approval_required")
                status = studio.git_op(tmp, proj, "status")
                self.assertTrue(status["ok"], status)
                committed = studio.git_op(tmp, proj, "commit", confirm=True, message="بداية")
                self.assertTrue(committed["ok"], committed)

class StudioServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        env = {**os.environ, "NAANAA_DATA": cls.tmp.name, "NAANAA_EMAIL": "owner@example.com",
               "NAANAA_INBOX_CODE": "test-code-123", "PORT": "18766", "HOST": "127.0.0.1"}
        cls.p = subprocess.Popen(["python3", "app/server.py"],
                                 cwd=os.path.join(os.path.dirname(__file__), ".."),
                                 env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        for _ in range(50):
            try:
                if cls.req("GET", "/api/health")[0] == 200: break
            except Exception: time.sleep(.1)
    @classmethod
    def tearDownClass(cls):
        cls.p.terminate(); cls.p.wait(timeout=5); cls.tmp.cleanup()
    @staticmethod
    def req(method, path, data=None, token=None):
        r = urllib.request.Request("http://127.0.0.1:18766" + path, method=method,
            data=json.dumps(data).encode() if data is not None else None,
            headers={"Content-Type": "application/json",
                     **({"Authorization": "Bearer " + token} if token else {})})
        try:
            with urllib.request.urlopen(r) as x: return x.status, json.loads(x.read() or b"{}")
        except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"{}")
    def test_studio_code_workspace_flow(self):
        s, u = self.req("POST", "/api/login", {"email": "owner@example.com",
                                                "fingerprint": "studio-fp", "device_name": "اختبار"})
        self.assertEqual(s, 200); tok = u["token"]
        s, d = self.req("GET", "/api/studio/status", token=tok)
        self.assertEqual(s, 200); self.assertEqual(len(d["templates"]), 5)
        s, d = self.req("POST", "/api/studio/design",
                        {"template": "realestate", "title": "أرض 5000 متر", "subtitle": "الرحمانية"}, tok)
        self.assertEqual(s, 200); self.assertIn("أرض 5000 متر", d["result"]["svg"])
        s, d = self.req("POST", "/api/studio/video", {"topic": "ثغرة اليوم الصفري"}, tok)
        self.assertEqual(s, 200); self.assertEqual(len(d["result"]["scenes"]), 8)  # 7 مشاهد + دعوة اشتراك داخل الفيديو
        s, d = self.req("POST", "/api/code/projects", {"name": "تجربة", "template": "python"}, tok)
        self.assertEqual(s, 200); proj = d["project"]
        s, d = self.req("POST", "/api/code/run", {"project": proj, "path": "main.py"}, tok)
        self.assertEqual(s, 200); self.assertTrue(d["ok"])
        s, d = self.req("POST", "/api/code/git", {"project": proj, "op": "push"}, tok)
        self.assertEqual(s, 403)
        s, d = self.req("GET", "/api/workspace", token=tok)
        self.assertEqual(s, 200); self.assertEqual(len(d["projects"]), 1)
        self.assertGreaterEqual(len(d["recent_runs"]), 1)
        s, d = self.req("POST", "/api/workspace/search", {"q": "تجربة"}, tok)
        self.assertEqual(s, 200)
        s, d = self.req("POST", "/api/code/file",
                        {"project": proj, "path": "../escape.py", "content": "x"}, tok)
        self.assertEqual(s, 400)

if __name__ == "__main__":
    unittest.main()
