import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"app"))
import toolbox

class ToolboxTest(unittest.TestCase):
    def test_catalog_sections_and_google15(self):
        c = toolbox.catalog()
        self.assertEqual(c["counts"]["google_shortcuts"], 15)
        self.assertGreaterEqual(c["counts"]["local_working"], 8)
        for t in c["tools"]:
            self.assertIn(t["section"], toolbox.SECTIONS)
            self.assertTrue(t["section_label"])
        studio = [t["id"] for t in c["tools"] if t["section"]=="studio"]
        self.assertIn("stitch", studio); self.assertIn("flow", studio)
    def test_router_fallback(self):
        r = toolbox.model_router(failed=["groq"])
        self.assertTrue(r["ok"]); self.assertIn("selected", r)
    def test_security_scan(self):
        bad = "api_key='1234567890abcdef'\neval(x)\n"
        r = toolbox.security_scan(code=bad)
        self.assertGreaterEqual(r["count"], 2)
        self.assertEqual(toolbox.security_scan(code="print('ok')")["count"], 0)
    def test_memory_and_companion(self):
        with tempfile.TemporaryDirectory() as d:
            toolbox.project_memory(d,"add","مشروع","قرار مهم")
            self.assertEqual(toolbox.project_memory(d,"list",q="قرار")["count"],1)
            toolbox.companion_profile(d,"save","رد بالعربية دائمًا")
            p = toolbox.companion_profile(d)
            self.assertIn("بالعربية", p["profile"]["instructions"])
            self.assertEqual(p["memory_count"],1)
    def test_convert_compress_suggest_orchestrate(self):
        self.assertIn("# عنوان", toolbox.doc_to_markdown("<h1>عنوان</h1><p>نص</p>")["markdown"])
        long = " ".join(f"جملة مهمة رقم {i} عن التسويق والعقار والعملاء." for i in range(30))
        self.assertLess(toolbox.context_compress(long)["after"], len(long))
        ids = [t["id"] for t in toolbox.suggest_tools("صمم واجهة تطبيق وافحص ثغرات الكود")["tools"]]
        self.assertTrue(set(ids) & {"stitch","security-scan"})
        with tempfile.TemporaryDirectory() as d:
            o = toolbox.orchestrate(d,"افحص ثغرات الكود",code="eval(x)")
            self.assertIn("النتيجة", o["final"]); self.assertTrue(o["steps"])
if __name__ == "__main__": unittest.main()

class MarketingSystemTest(unittest.TestCase):
    def test_campaign_and_conflicts(self):
        r = toolbox.marketing_system("استراحات الخرج")
        self.assertEqual(len(r["hooks"]), 3)
        self.assertTrue(r["conflicts"])
        ids = [t["id"] for t in toolbox.catalog()["tools"] if t["section"]=="marketing"]
        self.assertIn("marketing-system", ids); self.assertIn("pomelli", ids)

class BlenderTest(unittest.TestCase):
    def test_script_generated_honest_render(self):
        with tempfile.TemporaryDirectory() as d:
            r = toolbox.blender_scene(d, "كرة خضراء دوارة", "sphere", "green")
            self.assertTrue(r["ok"]); self.assertTrue((Path(d)/"uploads"/r["script_file"]).exists())
            if not r["blender_installed"]: self.assertIsNone(r["rendered"])

class ReelTeamTest(unittest.TestCase):
    def test_six_roles_approval_gate(self):
        r = toolbox.reel_team("أمن الحسابات")
        self.assertEqual(len(r["roles"]), 6)
        self.assertIn("توافق", r["approval_gate"])

class FiveToolsTest(unittest.TestCase):
    def test_catalog_and_local_equivalents(self):
        ids=[t["id"] for t in toolbox.catalog()["tools"]]
        for i in ["perplexity","firecrawl","posthog","playwright","composio","web-extract","analytics"]:
            self.assertIn(i,ids)
        self.assertTrue(toolbox.web_extract("https://example.com")["needs_confirm"])
        with tempfile.TemporaryDirectory() as d:
            toolbox.analytics(d,"log","فتح-الاستوديو")
            self.assertEqual(toolbox.analytics(d)["counts"]["فتح-الاستوديو"],1)


class JellyfinTest(unittest.TestCase):
    def test_plan_files_and_catalog(self):
        ids=[t["id"] for t in toolbox.catalog()["tools"]]
        for i in ["jellyfin-server","yt-dlp","libreoffice","obs-studio","gimp-krita"]: self.assertIn(i,ids)
        with tempfile.TemporaryDirectory() as d:
            r=toolbox.jellyfin(d,"plan")
            self.assertTrue(r["ok"]); self.assertTrue((Path(d)/"uploads/jellyfin/docker-compose.yml").exists())
            self.assertIn("Tailscale"," ".join(r["exploit_plan"]))
            self.assertFalse(toolbox.jellyfin(d,"test",confirm=True)["ok"])

class MoneyPrinterTest(unittest.TestCase):
    def test_job_pack(self):
        self.assertIn("moneyprinterturbo",[t["id"] for t in toolbox.catalog()["tools"]])
        with tempfile.TemporaryDirectory() as d:
            r=toolbox.money_printer(d,"سرقة الجلسة")
            self.assertTrue(r["ok"]); self.assertEqual(r["job"]["variants"],3)
            self.assertTrue((Path(d)/"uploads/moneyprinterturbo/مهمة-ريل.json").exists())


class ApiAnythingWhatsAppTest(unittest.TestCase):
    def test_whatsapp_blocked_and_safe_read_plan(self):
        self.assertIn("api-anything-safe",[t["id"] for t in toolbox.catalog()["tools"]])
        r=toolbox.api_anything("https://web.whatsapp.com")
        self.assertFalse(r["ok"]); self.assertTrue(r["blocked"])
        self.assertIn("Business Platform", " ".join(r["alternatives"]))
        self.assertTrue(toolbox.api_anything("https://example.com", confirm_terms=True)["ok"])
