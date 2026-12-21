import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
class ApkSessionTest(unittest.TestCase):
    def test_persistent_session_and_arabic_relogin(self):
        html=(ROOT/"app/static/index.html").read_text(encoding="utf-8")
        for s in ["NaanaaAndroid","getSession","saveSession","persistSession","autoRelogin",
                  "انتهت جلسة الدخول","naanaa_email","2026.12.21-5"]:
            self.assertIn(s,html)
        self.assertNotIn("الإشعارات غير مدعومة في هذا المتصفح",html)
    def test_native_notifications_no_longpress_dialog(self):
        kt=(ROOT/"android-main/app/src/main/java/com/naanaa/app/MainActivity.kt").read_text(encoding="utf-8")
        for s in ["AndroidBridge","@JavascriptInterface","NotificationChannel","session_json","POST_NOTIFICATIONS"]:
            self.assertIn(s,kt)
        self.assertNotIn("setOnLongClickListener",kt)
        man=(ROOT/"android-main/app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
        self.assertIn('versionCode="3"',man)
    def test_server_arabic_unauthorized(self):
        srv=(ROOT/"app/server.py").read_text(encoding="utf-8")
        self.assertIn('UI_VERSION = "2026.12.21-5"',srv)
        self.assertIn("انتهت جلسة الدخول",srv)
if __name__=="__main__": unittest.main()

class DeviceAutoLoginTest(unittest.TestCase):
    def test_first_device_leader_and_impersonation_blocked(self):
        import os, subprocess, sys, tempfile, time, urllib.request, json as J
        env=dict(os.environ, NAANAA_DATA=tempfile.mkdtemp(), NAANAA_EMAIL="owner@example.com",
                 NAANAA_INBOX_CODE="1234", PORT="18765")
        proc=subprocess.Popen([sys.executable,"app/server.py"],cwd=ROOT,env=env,
                              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        def post(path,body):
            req=urllib.request.Request("http://127.0.0.1:18765"+path,
                data=J.dumps(body).encode(),headers={"Content-Type":"application/json"})
            try:
                with urllib.request.urlopen(req,timeout=5) as r: return r.status,J.loads(r.read())
            except urllib.error.HTTPError as e: return e.code,J.loads(e.read())
        try:
            for _ in range(50):
                try:
                    urllib.request.urlopen("http://127.0.0.1:18765/api/health",timeout=2); break
                except Exception: time.sleep(0.2)
            key="k"*40
            st,d=post("/api/device-login",{"fingerprint":"fp-leader","device_key":key,"device_name":"S22 Ultra القائد"})
            self.assertEqual(st,200); self.assertTrue(d["leader"]); self.assertTrue(d["token"])
            st,d=post("/api/device-login",{"fingerprint":"fp-leader","device_key":"x"*40,"device_name":"منتحل"})
            self.assertEqual(st,401); self.assertIn("انتحال",d["message"])
            st,d=post("/api/device-login",{"fingerprint":"fp-other","device_key":"y"*40,"device_name":"جهاز آخر"})
            self.assertEqual(st,403)
            st,d=post("/api/device-login",{"fingerprint":"fp-leader","device_key":key,"device_name":"S22 Ultra القائد"})
            self.assertEqual(st,200); self.assertTrue(d["leader"])
        finally:
            proc.terminate()

class PermissionsOnceCloud(unittest.TestCase):
    def test_permissions_asked_once_and_cloud_package(self):
        kt=(ROOT/"android-main/app/src/main/java/com/naanaa/app/MainActivity.kt").read_text()
        self.assertIn("permissions_asked_once",kt)
        self.assertNotIn("requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 8)",kt)
        fly=(ROOT/"cloud/fly.toml").read_text()
        self.assertIn('auto_stop_machines = "off"',fly)
        self.assertIn("naanaa_data",fly)
        self.assertTrue((ROOT/"cloud/Dockerfile").exists())

class ChatFirstTest(unittest.TestCase):
    def test_chat_first_variants_rail_native_recording(self):
        html=(ROOT/"app/static/index.html").read_text(encoding="utf-8")
        for x in ["chatLog","composer","side-rail","addRailShortcut","النسخة أ: ذهبية صحراوية","النسخة ب: روبوت أخضر","يا نعناع","shareFile","artifactHtml","NaanaaAndroid.startRecording","restoreChat"]:
            self.assertIn(x,html)
        self.assertEqual(html.count('id="directOut"'),0)
        import re; ids=re.findall(r'id="([^"]+)"',html); self.assertEqual(len(ids),len(set(ids)))
        kt=(ROOT/"android-main/app/src/main/java/com/naanaa/app/MainActivity.kt").read_text(encoding="utf-8")
        for x in ["MediaRecorder","startRecording","stopRecording","audio/mp4","300000"]:
            self.assertIn(x,kt)
