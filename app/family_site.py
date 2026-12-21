#!/usr/bin/env python3
"""موقع العائلة الخاص — مستخرج من فيديو TikTok «أرشيف ستور: تصميم شجرة عائلة».

الفكرة: موقع خاص للعائلة يبدأ باسم الجد وأسماء أبنائه فقط، فيه شجرة
تفاعلية (كل شخص بصورته وولد من)، شخصيات وسير، تسجيلات صوتية، ألبومات
صور، مقاطع فيديو، قصص الأجداد وديوان قصائد، أخبار وإنجازات وتاريخ.
الدخول برمز، والتحرير برمز ثانٍ مختلف، ولكل بيت كلمة سر يضيف بها أبناءه
وصورهم. البيانات على جهاز أبو الحسن فقط؛ التصدير حزمة HTML ثابتة جاهزة
للرفع على استضافة خاصة بحسابه (مثل Cloudflare Pages) بموافقته، دون أي
بيانات حقيقية في مستودع عام ودون رموز داخل الحزمة المصدّرة.
"""
import hashlib, html, json, secrets, time, uuid
from pathlib import Path

SECTIONS = [
    {"id": "tree", "name": "🌳 شجرة العائلة التفاعلية"},
    {"id": "people", "name": "👤 شخصيات العائلة وسيرهم"},
    {"id": "audio", "name": "🎙️ التسجيلات الصوتية"},
    {"id": "albums", "name": "🖼️ ألبومات صور الذكريات"},
    {"id": "videos", "name": "🎬 مقاطع الفيديو"},
    {"id": "stories", "name": "📜 قصص الأجداد"},
    {"id": "poems", "name": "🪶 ديوان القصائد"},
    {"id": "news", "name": "🏆 الأخبار والإنجازات"},
    {"id": "history", "name": "🕰️ تاريخ العائلة"},
]
SECTION_IDS = {s["id"] for s in SECTIONS} - {"tree", "people"}


def _file(data_dir):
    return Path(data_dir) / "family-site.json"


def _load(data_dir):
    try:
        return json.loads(_file(data_dir).read_text(encoding="utf-8"))
    except Exception:
        return None


def _save(data_dir, site):
    p = _file(data_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(site, ensure_ascii=False, indent=1), encoding="utf-8")


def _hash(code, salt=None):
    salt = salt or secrets.token_hex(8)
    return salt, hashlib.pbkdf2_hmac("sha256", str(code).encode(), salt.encode(), 60_000).hex()


def _check(code, stored):
    if not stored or not code:
        return False
    salt, digest = stored
    return secrets.compare_digest(_hash(code, salt)[1], digest)


def _public(site):
    if not site:
        return None
    out = {k: v for k, v in site.items() if k not in ("entry_code", "edit_code")}
    out["houses"] = [{k: v for k, v in h.items() if k != "password"} for h in site.get("houses", [])]
    out["sections"] = SECTIONS
    out["counts"] = {"people": len(site.get("people", [])),
                     "items": len(site.get("items", [])),
                     "houses": len(site.get("houses", []))}
    return out


def create(data_dir, family_name="", grandfather="", children=None,
           entry_code="", edit_code=""):
    """إنشاء الموقع باسم الجد وأسماء أبنائه فقط — كما في الفيديو."""
    if not str(grandfather).strip():
        return {"ok": False, "error": "grandfather_required",
                "detail": "كل ما أحتاجه اسم الجد وأسماء أبنائه فقط لبدء موقع العائلة."}
    if entry_code and edit_code and str(entry_code) == str(edit_code):
        return {"ok": False, "error": "codes_must_differ",
                "detail": "رمز التحرير يجب أن يختلف عن رمز الدخول."}
    root = {"id": uuid.uuid4().hex[:10], "name": str(grandfather).strip(),
            "parent": "", "photo": "", "bio": "", "house": ""}
    people = [root]
    for name in (children or []):
        name = str(name).strip()
        if name:
            people.append({"id": uuid.uuid4().hex[:10], "name": name,
                           "parent": root["id"], "photo": "", "bio": "", "house": ""})
    site = {"family_name": str(family_name).strip() or f"عائلة {root['name']}",
            "root": root["id"], "people": people, "items": [], "houses": [],
            "created": int(time.time()),
            "entry_code": list(_hash(entry_code)) if entry_code else None,
            "edit_code": list(_hash(edit_code)) if edit_code else None}
    _save(data_dir, site)
    return {"ok": True, "site": _public(site),
            "detail": "أُنشئ موقع العائلة محليًا على جهازك. العائلة كلها تكمل فيه: "
                      "كل بيت بكلمة سره يضيف أبناءه وصورهم، والدخول برمز والتحرير برمز مختلف."}


def status(data_dir):
    site = _load(data_dir)
    if not site:
        return {"ok": True, "exists": False, "sections": SECTIONS,
                "detail": "لا موقع عائلة بعد. ابدأ باسم الجد وأسماء أبنائه فقط."}
    return {"ok": True, "exists": True, "site": _public(site),
            "detail": "موقع العائلة موجود محليًا على جهازك؛ لا يُنشر ولا يُرفع دون موافقتك."}


def add_house(data_dir, name="", password="", edit_code=""):
    site = _load(data_dir)
    if not site:
        return {"ok": False, "error": "no_site", "detail": "أنشئ موقع العائلة أولًا."}
    if site.get("edit_code") and not _check(edit_code, site["edit_code"]):
        return {"ok": False, "error": "edit_code_required",
                "detail": "إضافة بيت تحتاج رمز التحرير."}
    if not str(name).strip() or not str(password).strip():
        return {"ok": False, "error": "house_fields",
                "detail": "كل بيت يحتاج اسمًا وكلمة سر خاصة به."}
    house = {"id": uuid.uuid4().hex[:10], "name": str(name).strip(),
             "password": list(_hash(password))}
    site["houses"].append(house)
    _save(data_dir, site)
    return {"ok": True, "house": {"id": house["id"], "name": house["name"]},
            "detail": "أُضيف البيت؛ كلمة سره محفوظة مجزأة ولا تظهر لأحد."}


def add_person(data_dir, name="", parent="", photo="", bio="",
               house_id="", house_password="", edit_code=""):
    site = _load(data_dir)
    if not site:
        return {"ok": False, "error": "no_site", "detail": "أنشئ موقع العائلة أولًا."}
    if not str(name).strip():
        return {"ok": False, "error": "name_required", "detail": "اسم الشخص مطلوب."}
    authorized = _check(edit_code, site.get("edit_code")) if site.get("edit_code") else False
    if house_id:
        house = next((h for h in site["houses"] if h["id"] == house_id), None)
        if not house or not _check(house_password, house["password"]):
            return {"ok": False, "error": "house_password",
                    "detail": "كلمة سر البيت غير صحيحة؛ لا إضافة دونها."}
        authorized = True
    if site.get("edit_code") and not authorized:
        return {"ok": False, "error": "unauthorized",
                "detail": "الإضافة برمز التحرير أو بكلمة سر بيتك."}
    parent_id = parent or site["root"]
    if not any(p["id"] == parent_id for p in site["people"]):
        return {"ok": False, "error": "parent_not_found", "detail": "الأب/الأم غير موجود في الشجرة."}
    person = {"id": uuid.uuid4().hex[:10], "name": str(name).strip(),
              "parent": parent_id, "photo": str(photo or ""), "bio": str(bio or ""),
              "house": house_id or ""}
    site["people"].append(person)
    _save(data_dir, site)
    return {"ok": True, "person": person, "detail": "أُضيف إلى الشجرة بصورته وولد من."}


def add_item(data_dir, section="", title="", body="", media="", edit_code=""):
    site = _load(data_dir)
    if not site:
        return {"ok": False, "error": "no_site", "detail": "أنشئ موقع العائلة أولًا."}
    if section not in SECTION_IDS:
        return {"ok": False, "error": "bad_section",
                "detail": "القسم غير معروف؛ الأقسام: " + "، ".join(s["name"] for s in SECTIONS)}
    if site.get("edit_code") and not _check(edit_code, site["edit_code"]):
        return {"ok": False, "error": "edit_code_required",
                "detail": "إضافة المحتوى تحتاج رمز التحرير."}
    item = {"id": uuid.uuid4().hex[:10], "section": section,
            "title": str(title or "").strip(), "body": str(body or ""),
            "media": str(media or ""), "created": int(time.time())}
    site["items"].append(item)
    _save(data_dir, site)
    return {"ok": True, "item": item, "detail": "أُضيف إلى قسمه في موقع العائلة."}


def verify_entry(data_dir, code=""):
    site = _load(data_dir)
    if not site:
        return {"ok": False, "error": "no_site", "detail": "لا موقع عائلة بعد."}
    if not site.get("entry_code"):
        return {"ok": True, "detail": "الموقع بلا رمز دخول بعد؛ ضع رمزًا قبل مشاركة الرابط."}
    ok = _check(code, site["entry_code"])
    return {"ok": ok, "detail": "رمز الدخول صحيح." if ok else "رمز الدخول غير صحيح؛ لا يدخله إلا بموافقتك."}


def _tree_html(site):
    by_parent = {}
    for p in site["people"]:
        by_parent.setdefault(p["parent"], []).append(p)
    names = {p["id"]: p["name"] for p in site["people"]}

    def node(p, depth=0):
        kids = "".join(node(k, depth + 1) for k in by_parent.get(p["id"], []))
        photo = f'<img src="{html.escape(p["photo"])}" alt="">' if p.get("photo") else "👤"
        parent = f'<small>ولد {html.escape(names.get(p["parent"], ""))}</small>' if p.get("parent") else ""
        bio = f'<p>{html.escape(p["bio"])}</p>' if p.get("bio") else ""
        return (f'<li><div class="person">{photo}<b>{html.escape(p["name"])}</b>{parent}{bio}</div>'
                + (f"<ul>{kids}</ul>" if kids else "") + "</li>")

    root = next(p for p in site["people"] if p["id"] == site["root"])
    return f'<ul class="tree">{node(root)}</ul>'


def export(data_dir):
    """تصدير حزمة HTML ثابتة جاهزة للرفع على استضافة بحساب أبو الحسن.

    لا رموز ولا كلمات سر داخل الحزمة؛ الحماية الفعلية عند النشر تكون
    ببوابة الاستضافة/رمز الدخول على الخادم، لا بمجرد إخفاء الرابط.
    """
    site = _load(data_dir)
    if not site:
        return {"ok": False, "error": "no_site", "detail": "أنشئ موقع العائلة أولًا."}
    out = Path(data_dir) / "uploads" / "family-site"
    out.mkdir(parents=True, exist_ok=True)
    sections_html = []
    for s in SECTIONS:
        if s["id"] == "tree":
            body = _tree_html(site)
        elif s["id"] == "people":
            body = "".join(
                f'<div class="person"><b>{html.escape(p["name"])}</b>'
                f'<p>{html.escape(p.get("bio", ""))}</p></div>' for p in site["people"])
        else:
            items = [i for i in site["items"] if i["section"] == s["id"]]
            body = "".join(
                f'<article><h3>{html.escape(i["title"])}</h3><p>{html.escape(i["body"])}</p>'
                + (f'<p><a href="{html.escape(i["media"])}">الوسائط</a></p>' if i.get("media") else "")
                + "</article>" for i in items) or "<p>قسم ينتظر إضافات العائلة.</p>"
        sections_html.append(f'<section><h2>{s["name"]}</h2>{body}</section>')
    page = f"""<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>{html.escape(site['family_name'])}</title>
<style>body{{font-family:Tahoma,Arial;background:#0d2b1d;color:#f5ecd7;margin:0;padding:16px}}
h1,h2{{color:#e8c766}}section{{background:rgba(255,255,255,.06);border:1px solid #e8c76655;
border-radius:16px;padding:14px;margin:14px 0}}.person{{display:inline-block;margin:6px;
padding:10px;border:1px solid #ffffff33;border-radius:12px;text-align:center}}
.person img{{width:64px;height:64px;border-radius:50%;object-fit:cover;display:block;margin:auto}}
ul.tree,ul.tree ul{{list-style:none;padding-inline-start:18px}}a{{color:#8fe3b0}}</style></head>
<body><h1>🌳 {html.escape(site['family_name'])}</h1>
<p>موقع خاص بالعائلة — اجمعوا عائلتكم في مكان واحد قبل أن يُقفل المجلس.</p>
{''.join(sections_html)}</body></html>"""
    (out / "index.html").write_text(page, encoding="utf-8")
    (out / "family.json").write_text(
        json.dumps(_public(site), ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "README-النشر.md").write_text(
        "# نشر موقع العائلة\n\n"
        "1. ارفع هذا المجلد على استضافة بحسابك أنت (مثل Cloudflare Pages) بموافقتك.\n"
        "2. فعّل بوابة دخول/رمزًا على الاستضافة قبل مشاركة الرابط؛ الحزمة وحدها لا تحمي.\n"
        "3. لا ترفع بيانات عائلية حقيقية إلى مستودع عام أبدًا.\n"
        "4. الرابط المجاني قد ينتهي بـ pages.dev؛ النطاق الخاص شراء منفصل بقرارك.\n",
        encoding="utf-8")
    return {"ok": True,
            "files": ["uploads/family-site/index.html", "uploads/family-site/family.json",
                      "uploads/family-site/README-النشر.md"],
            "detail": "صُدّرت حزمة موقع العائلة دون رموز أو كلمات سر. النشر على استضافة "
                      "بحسابك وبوابة دخول قبل مشاركة الرابط، وبموافقتك فقط."}


def run(data_dir, action="status", **kw):
    actions = {"status": lambda: status(data_dir),
               "create": lambda: create(data_dir, kw.get("family_name", ""),
                                        kw.get("grandfather", ""), kw.get("children"),
                                        kw.get("entry_code", ""), kw.get("edit_code", "")),
               "add-house": lambda: add_house(data_dir, kw.get("name", ""),
                                              kw.get("password", ""), kw.get("edit_code", "")),
               "add-person": lambda: add_person(data_dir, kw.get("name", ""),
                                                kw.get("parent", ""), kw.get("photo", ""),
                                                kw.get("bio", ""), kw.get("house_id", ""),
                                                kw.get("house_password", ""), kw.get("edit_code", "")),
               "add-item": lambda: add_item(data_dir, kw.get("section", ""),
                                            kw.get("title", ""), kw.get("body", ""),
                                            kw.get("media", ""), kw.get("edit_code", "")),
               "verify-entry": lambda: verify_entry(data_dir, kw.get("code", "")),
               "export": lambda: export(data_dir)}
    fn = actions.get(action)
    if not fn:
        return {"ok": False, "error": "bad_action", "detail": "إجراء موقع عائلة غير معروف."}
    return fn()
