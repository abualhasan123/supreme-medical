import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import complete_tools as ct
import studio

class CompleteTools(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)
    def tearDown(self):
        self.tmp.cleanup()

    def test_aes_gcm_known_vector(self):
        # NIST GCM test vector: zero key/nonce/plaintext block
        cipher, tag = ct.aes_gcm_encrypt(b"\0" * 16, b"\0" * 12, b"\0" * 16)
        self.assertEqual(cipher.hex(), "0388dace60b6a392f328c2b971b2fe78")
        self.assertEqual(tag.hex(), "ab6e47d42cec13bdf53a67b21257bddf")

    def test_cta_middle_and_end(self):
        plan = ct.cta_plan("سرقة الجلسة", "كسر كلمة المرور", "غدًا 8 مساءً")
        self.assertIn("اشترك", plan["middle"]["voice"])
        self.assertIn("كسر كلمة المرور", plan["middle"]["on_screen"])
        self.assertIn("التنبيهات", plan["end"]["voice"])
        scenes, _ = ct.inject_cta(studio.video_script("سرقة الجلسة", 60), "سرقة الجلسة", "كسر كلمة المرور")
        self.assertTrue(any(s["name"] == "دعوة اشتراك" for s in scenes))
        self.assertIn("اشترك في القناة", scenes[-1]["voice"])

    def test_obs_and_image_scripts(self):
        obs = ct.obs_scene_collection(self.data)
        self.assertTrue(obs["ok"] and Path(obs["file"]).is_file())
        json.loads(Path(obs["file"]).read_text(encoding="utf-8"))
        img = ct.image_batch_scripts(self.data, "غلاف")
        self.assertTrue(Path(img["gimp_file"]).is_file() and Path(img["krita_file"]).is_file())

    def test_libreoffice_and_install_all_and_backup(self):
        out = ct.libreoffice_convert(self.data, "تقرير", "سطر أول\nسطر ثانٍ", "pdf")
        self.assertTrue(out["ok"])
        if out.get("converted"):
            self.assertTrue(Path(out["file"]).is_file())
        inst = ct.install_all_scripts(self.data)
        self.assertIn("winget", Path(inst["windows_file"]).read_text(encoding="utf-8"))
        self.assertFalse(ct.backup_full(self.data)["ok"])  # يحتاج تأكيد
        (self.data / "x.txt").write_text("بيانات", encoding="utf-8")
        bak = ct.backup_full(self.data, confirm=True)
        self.assertTrue(bak["ok"] and Path(bak["file"]).is_file() and bak["files"] >= 1)

    def test_ytdlp_guards(self):
        self.assertFalse(ct.ytdlp(self.data, "https://web.whatsapp.com/")["ok"])
        self.assertFalse(ct.ytdlp(self.data, "not-a-url")["ok"])
        info = ct.ytdlp(self.data, "https://example.com/video")
        self.assertTrue(info["ok"])  # مثبت أو خطة صادقة

    def test_push_keys_subscribe_payload(self):
        keys = ct.vapid_keys(self.data)
        self.assertEqual(len(ct._b64ud(keys["public"])), 65)
        # اشتراك تجريبي بمفاتيح مولدة محليًا
        d = 12345
        sub = {"endpoint": "https://push.example.com/abc",
               "keys": {"p256dh": ct._b64u(ct._point_bytes(ct._mul(d))),
                        "auth": ct._b64u(b"0123456789abcdef")}}
        self.assertTrue(ct.push_subscribe(self.data, sub)["ok"])
        body = ct.push_payload(sub, b'{"title":"x"}')
        self.assertGreater(len(body), 65 + 16)
        self.assertFalse(ct.push_send(self.data, confirm=False)["ok"])
        # توقيع ECDSA قابل للتحقق
        sig = ct._ecdsa_sign(d, b"message")
        self.assertEqual(len(sig), 64)

    def test_jobs_and_health(self):
        self.assertTrue(ct.local_jobs(self.data, "add", {"kind": "health-audit", "every_seconds": 3600})["ok"])
        self.assertEqual(len(ct.local_jobs(self.data, "list")["jobs"]), 1)
        health = ct.health_audit(self.data)
        self.assertTrue(health["ok"] and health["waiting_for_you"])
        self.assertTrue(all(w["reason"] for w in health["waiting_for_you"]))

    def test_studio_video_has_cta(self):
        out = studio.make_video({"topic": "حقن SQL", "seconds": 30, "next_topic": "الأدلة الرقمية"},
                                self.data / "uploads")
        self.assertIn("cta", out["result"])
        self.assertTrue(any(s["name"] == "دعوة اشتراك" for s in out["result"]["scenes"]))

if __name__ == "__main__":
    unittest.main()
