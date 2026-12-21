import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import family_site, toolbox


class FamilySiteTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def test_full_flow(self):
        r = family_site.create(self.dir, "عائلة الاختبار", "الجد مثال",
                               ["ابن أول", "ابن ثان"], entry_code="e1", edit_code="e2")
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["site"]["counts"]["people"], 3)
        self.assertNotIn("entry_code", r["site"])
        # رمزان متطابقان مرفوضان
        bad = family_site.create(self.dir, "", "جد", [], entry_code="x", edit_code="x")
        self.assertFalse(bad["ok"])
        family_site.create(self.dir, "عائلة الاختبار", "الجد مثال",
                           ["ابن أول"], entry_code="e1", edit_code="e2")
        # دخول
        self.assertTrue(family_site.verify_entry(self.dir, "e1")["ok"])
        self.assertFalse(family_site.verify_entry(self.dir, "wrong")["ok"])
        # بيت بكلمة سر
        h = family_site.add_house(self.dir, "بيت الابن الأول", "pw", edit_code="e2")
        self.assertTrue(h["ok"], h)
        self.assertNotIn("password", h["house"])
        # إضافة ابن بكلمة سر البيت، ورفض بكلمة خاطئة ودون رمز تحرير
        p = family_site.add_person(self.dir, "حفيد مثال", house_id=h["house"]["id"],
                                   house_password="pw")
        self.assertTrue(p["ok"], p)
        self.assertFalse(family_site.add_person(
            self.dir, "دخيل", house_id=h["house"]["id"], house_password="bad")["ok"])
        self.assertFalse(family_site.add_person(self.dir, "دخيل")["ok"])
        # أقسام: قصة وقصيدة برمز التحرير فقط
        self.assertTrue(family_site.add_item(self.dir, "stories", "قصة المجلس",
                                             "كان المجلس يمتلئ", edit_code="e2")["ok"])
        self.assertFalse(family_site.add_item(self.dir, "poems", "قصيدة", "بيت")["ok"])
        self.assertFalse(family_site.add_item(self.dir, "nope", "x", "y", edit_code="e2")["ok"])
        # تصدير دون رموز
        e = family_site.export(self.dir)
        self.assertTrue(e["ok"], e)
        page = (Path(self.dir) / "uploads/family-site/index.html").read_text(encoding="utf-8")
        for word in ["شجرة العائلة", "قصص الأجداد", "ديوان القصائد", "الجد مثال", "حفيد مثال"]:
            self.assertIn(word, page)
        for secret in ["e1", "e2", "pw"]:
            self.assertNotIn(secret, page)
        self.assertIn("noindex", page)

    def test_catalog_and_suggest(self):
        cat = toolbox.catalog()
        tool = next(t for t in cat["tools"] if t["id"] == "family-site")
        self.assertEqual(tool["section"], "work")
        hits = toolbox.suggest_tools("اصنع لي موقع العائلة وشجرة عائلة")
        self.assertTrue(any(t["id"] == "family-site" for t in hits["tools"]))


if __name__ == "__main__":
    unittest.main()
