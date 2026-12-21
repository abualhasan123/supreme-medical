import json, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
class InstallAppTest(unittest.TestCase):
    def test_manifest_shortcuts_standalone(self):
        m = json.loads((ROOT/"app/static/manifest.webmanifest").read_text(encoding="utf-8"))
        self.assertEqual(m["display"], "standalone"); self.assertEqual(m["dir"], "rtl")
        urls = [s["url"] for s in m["shortcuts"]]
        self.assertIn("/?page=marketing", urls); self.assertIn("/?page=tasks", urls)
    def test_sw_notifications_and_ui(self):
        sw = (ROOT/"app/static/sw.js").read_text(encoding="utf-8")
        self.assertIn("notificationclick", sw); self.assertIn("SHOW_NOTIFICATION", sw)
        html = (ROOT/"app/static/index.html").read_text(encoding="utf-8")
        self.assertIn("تثبيت نعناع كتطبيق على جهازك", html)
        self.assertIn("enableNotifications", html); self.assertIn("appinstalled", html)
    def test_installable_icons_and_version_and_cache(self):
        m = json.loads((ROOT/"app/static/manifest.webmanifest").read_text(encoding="utf-8"))
        srcs = {(i["sizes"], i["src"]) for i in m["icons"]}
        self.assertIn(("192x192","/assets/icon-192.png"), srcs)
        self.assertIn(("512x512","/assets/icon-512.png"), srcs)
        server = (ROOT/"app/server.py").read_text(encoding="utf-8")
        self.assertIn("icon_png", server); self.assertIn("no-store", server)
        self.assertIn("UI_VERSION", server)
        html = (ROOT/"app/static/index.html").read_text(encoding="utf-8")
        self.assertIn("نسخة الواجهة", html); self.assertIn("controllerchange", html)
        sw = (ROOT/"app/static/sw.js").read_text(encoding="utf-8")
        self.assertIn("naanaa-v4-", sw)
        import importlib.util, sys
        sys.path.insert(0, str(ROOT/"app"))
        spec = importlib.util.spec_from_file_location("naanaa_server_icons", ROOT/"app/server.py")
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        for size in (192, 512):
            png = mod.icon_png(size)
            self.assertTrue(png.startswith(b"\x89PNG")); self.assertGreater(len(png), 500)
if __name__ == "__main__": unittest.main()
