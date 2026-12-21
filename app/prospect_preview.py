#!/usr/bin/env python3
"""سيستم معاينة موقع العميل المحتمل + عامل 24 ساعة + تقرير يومي.

مستخرج من فيديو TikTok (Abdallah Khraisat): ورّي العميل كيف يتطور موقعه
قبل عرض خدمتك — ابنِ معاينة لموقع شركة محلية وشاركها مع عرض واضح.
تنفيذ محلي حقيقي: معاينة HTML كاملة من بيانات مدخلة فقط (لا اختراع)،
عرض/رسالة جاهزة للاعتماد، حزمة Prompts، قائمة عمل تعمل على مدار الساعة
ما دام خادم نعناع يعمل، وتقرير يومي. لا إرسال/نشر/دفع دون موافقة أبو الحسن.
"""
import html, json, os, re, threading, time, uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

RIYADH = timezone(timedelta(hours=3))
_lock = threading.Lock()
_worker = {"thread": None, "stop": False}

def _now(): return int(time.time())
def _today(): return datetime.now(RIYADH).strftime("%Y-%m-%d")
def _dir(data): p = Path(data) / "prospect-system"; p.mkdir(parents=True, exist_ok=True); return p
def _state_file(data): return _dir(data) / "state.json"

def _load(data):
    try: return json.loads(_state_file(data).read_text(encoding="utf-8"))
    except Exception:
        return {"prospects": [], "jobs": [], "log": [], "paused": False,
                "last_report_date": "", "heartbeat": 0, "started": 0}

def _save(data, st):
    _state_file(data).write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")

def _log(st, kind, detail):
    st["log"].append({"at": _now(), "kind": kind, "detail": str(detail)[:500]})
    st["log"] = st["log"][-300:]

# ---------- بناء المعاينة ----------
def _esc(s): return html.escape(str(s or ""), quote=True)

def audit(p):
    gaps = []
    if not p.get("current_site"): gaps.append("لا موقع حالي مذكور — المعاينة تريه حضورًا رقميًا من الصفر")
    else: gaps.append("يوجد موقع حالي — المعاينة تقترح تطويره لا استبداله دون موافقته")
    if not p.get("phone"): gaps.append("لا رقم تواصل مذكور — زر الاتصال/واتساب يحتاج رقمه الحقيقي")
    if not p.get("services"): gaps.append("الخدمات غير مذكورة — لا تُخترع، تُطلب منه أو من موقعه")
    gaps += ["حجز/طلب مباشر من الموقع بدل الاعتماد على الاتصال فقط",
             "ظهور أوضح في بحث Google المحلي (الاسم + المدينة + الخدمة)",
             "صفحة سريعة على الجوال مع أزرار تواصل ثابتة"]
    return gaps

def build_preview_html(p):
    name = _esc(p["name"]); city = _esc(p.get("city") or "مدينتك")
    kind = _esc(p.get("business_type") or "نشاط محلي")
    services = [s.strip() for s in re.split(r"[،,\n]", str(p.get("services") or "")) if s.strip()][:8]
    svc = "".join(f'<div class="card"><h3>{_esc(s)}</h3><p>خدمة من {name} في {city} — التفاصيل والسعر عند التواصل.</p></div>' for s in services) \
        or '<div class="card"><h3>خدماتنا</h3><p>تُضاف الخدمات الحقيقية بعد اعتمادها من صاحب النشاط — لا ننشر معلومة غير مؤكدة.</p></div>'
    phone = _esc(p.get("phone") or "")
    contact = (f'<a class="cta" href="tel:{phone}">اتصل الآن</a>' if phone
               else '<span class="cta disabled">زر الاتصال يفعَّل برقم النشاط الحقيقي</span>')
    return f"""<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{name} — معاينة موقع مقترحة</title>
<style>body{{font-family:system-ui,Tahoma,sans-serif;margin:0;background:#07130c;color:#f4f7f4}}
header{{padding:56px 20px;text-align:center;background:linear-gradient(135deg,#0b3d22,#14663a)}}
h1{{font-size:40px;margin:0 0 8px}}.sub{{opacity:.9;font-size:18px}}
.cta{{display:inline-block;margin-top:20px;background:#d4af37;color:#07130c;padding:14px 28px;border-radius:999px;font-weight:700;text-decoration:none}}
.cta.disabled{{background:#37503f;color:#cfe3d4}}
main{{max-width:980px;margin:auto;padding:28px 18px}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px}}
.card{{background:#0e2417;border:1px solid #1f4d31;border-radius:18px;padding:20px}}
.note{{background:#12291a;border:1px dashed #d4af37;border-radius:14px;padding:14px;margin:24px 0}}
footer{{text-align:center;padding:24px;opacity:.75;font-size:14px}}</style></head><body>
<header><h1>{name}</h1><div class="sub">{kind} في {city}</div>{contact}</header>
<main><h2>خدماتنا</h2><div class="grid">{svc}</div>
<div class="note"><b>هذه معاينة مقترحة</b> أُعدّت ليرى صاحب النشاط كيف يمكن أن يبدو موقعه قبل أي التزام.
لا تُنشر ولا تُربط بنطاق دون موافقته، والمعلومات فيها مما قُدّم فقط.</div>
<h2>لماذا موقع؟</h2><div class="grid">
<div class="card"><h3>عملاء يبحثون الآن</h3><p>من يبحث عن {kind} في {city} يجدك أولًا بدل منافسك.</p></div>
<div class="card"><h3>طلب مباشر</h3><p>زر اتصال/واتساب ثابت يختصر خطوات العميل.</p></div>
<div class="card"><h3>ثقة</h3><p>حضور رسمي واضح بالخدمات وطريقة التواصل.</p></div></div></main>
<footer>معاينة أعدّها نعناع — بانتظار اعتماد صاحب النشاط</footer></body></html>"""

def offer_text(p):
    site = f"موقعكم الحالي ({p['current_site']}) يمكن تطويره" if p.get("current_site") else "نشاطكم بلا موقع حتى الآن"
    return (f"السلام عليكم، أنا أبو الحسن من مكتب آفاق الإنجاز. لاحظت أن {site}، "
            f"فجهزت لكم معاينة فعلية لكيف يمكن أن يبدو موقع {p['name']} قبل أن أعرض أي خدمة — "
            f"شاهدوها أولًا ثم قرروا. المعاينة جاهزة للإرسال عند موافقتكم، ولا التزام عليكم. "
            f"إن أعجبتكم أكملها بمحتواكم الحقيقي وأربطها بنطاقكم، والسعر والمدة نتفق عليهما كتابة قبل البدء.")

def prompts_pack(p):
    return [
        f"ابنِ صفحة هبوط عربية RTL لنشاط «{p['name']}» ({p.get('business_type','')}) في {p.get('city','')} بخدمات: {p.get('services','تُطلب من العميل')} — دون اختراع أسعار أو شهادات.",
        "حسّن سرعة الجوال وSEO المحلي: عنوان ووصف بالاسم+المدينة+الخدمة، وبيانات منظمة LocalBusiness بمعلومات مؤكدة فقط.",
        "أضف أزرار اتصال/واتساب ثابتة ونموذج طلب قصيرًا، واختبر على عرض جوال 390px.",
        "راجع النصوص: لا وعود مبالغ فيها، كل معلومة من العميل أو موقعه، وعلّم الناقص بسؤال واضح.",
    ]

def create_prospect(data, fields):
    name = str(fields.get("name") or "").strip()
    if not name: return {"ok": False, "error": "اكتب اسم الشركة/النشاط"}
    p = {"id": str(uuid.uuid4())[:8], "name": name[:120],
         "business_type": str(fields.get("business_type") or "")[:80],
         "city": str(fields.get("city") or "")[:60],
         "services": str(fields.get("services") or "")[:600],
         "current_site": str(fields.get("current_site") or "")[:300],
         "phone": str(fields.get("phone") or "")[:30],
         "notes": str(fields.get("notes") or "")[:600],
         "status": "queued", "created": _now()}
    with _lock:
        st = _load(data); st["prospects"].append(p)
        st["jobs"].append({"id": str(uuid.uuid4())[:8], "kind": "build_preview",
                           "prospect_id": p["id"], "status": "pending", "created": _now(), "result": ""})
        _log(st, "prospect_added", f"أُضيف عميل محتمل: {name} — مهمة بناء معاينة في القائمة")
        _save(data, st)
    run_due_jobs(data)  # تنفيذ فوري إن لم يكن العامل موقوفًا، والعامل يكمل الباقي
    return {"ok": True, "prospect": _get(data, p["id"]),
            "detail": "أُضيف لقائمة العمل 24 ساعة وبُنيت معاينته محليًا؛ الإرسال للعميل بموافقتك فقط."}

def _get(data, pid):
    return next((p for p in _load(data)["prospects"] if p["id"] == pid), None)

def _build_one(data, st, p):
    folder = _dir(data) / "previews" / p["id"]; folder.mkdir(parents=True, exist_ok=True)
    (folder / "index.html").write_text(build_preview_html(p), encoding="utf-8")
    p["gaps"] = audit(p); p["offer"] = offer_text(p); p["prompts"] = prompts_pack(p)
    p["preview_path"] = str(folder / "index.html"); p["status"] = "preview_ready"
    p["built_at"] = _now()
    _log(st, "preview_built", f"بُنيت معاينة {p['name']} وعرضها وحزمة Prompts — بانتظار موافقة الإرسال")

def run_due_jobs(data):
    """ينفذ المهام المعلقة محليًا. لا إرسال خارجي هنا أبدًا."""
    with _lock:
        st = _load(data)
        if st.get("paused"): return {"ok": True, "ran": 0, "detail": "العامل موقوف بأمر أبو الحسن"}
        ran = 0
        for job in st["jobs"]:
            if job["status"] != "pending": continue
            p = next((x for x in st["prospects"] if x["id"] == job["prospect_id"]), None)
            if not p:
                job["status"] = "blocked"; job["result"] = "العميل غير موجود"; continue
            try:
                _build_one(data, st, p); job["status"] = "done"; job["result"] = "معاينة جاهزة"
            except Exception as e:
                job["status"] = "blocked"; job["result"] = str(e)[:200]
                _log(st, "job_blocked", f"تعذرت مهمة {p['name']}: {job['result']}")
            ran += 1
        st["heartbeat"] = _now(); _save(data, st)
        return {"ok": True, "ran": ran}

# ---------- تقرير يومي ----------
def daily_report(data, force=False):
    with _lock:
        st = _load(data); today = _today()
        if st.get("last_report_date") == today and not force:
            path = _dir(data) / "daily-reports" / f"{today}.md"
            return {"ok": True, "date": today, "already": True,
                    "report": path.read_text(encoding="utf-8") if path.exists() else ""}
        day_start = int(datetime.now(RIYADH).replace(hour=0, minute=0, second=0).timestamp())
        done = [p for p in st["prospects"] if p.get("built_at", 0) >= day_start]
        ready = [p for p in st["prospects"] if p["status"] == "preview_ready"]
        blocked = [j for j in st["jobs"] if j["status"] == "blocked"]
        pending = [j for j in st["jobs"] if j["status"] == "pending"]
        lines = [f"# تقرير نعناع اليومي — {today} (الرياض)", "",
                 "## ما أُنجز اليوم",
                 *( [f"- معاينة جاهزة: {p['name']} ({p.get('business_type','')} — {p.get('city','')})" for p in done]
                    or ["- لا معاينات جديدة اليوم."] ),
                 "", "## بانتظار قرارك",
                 *( [f"- اعتماد إرسال معاينة {p['name']} للعميل أو تعديلها" for p in ready]
                    or ["- لا قرارات معلقة."] ),
                 "", "## ما تعذر وسببه",
                 *( [f"- مهمة محجوبة: {j['result']}" for j in blocked]
                    or ["- لا تعذر مسجل. الإرسال الخارجي والنشر والاستضافة بموافقتك دائمًا، وتكاليف الأدوات/الاستضافة منفصلة عن الكود المجاني."] ),
                 "", f"## حالة العامل 24 ساعة",
                 f"- الحالة: {'موقوف بأمرك' if st.get('paused') else 'يعمل ما دام خادم نعناع يعمل'}؛ مهام معلقة: {len(pending)}؛ آخر نبض: {st.get('heartbeat') or '—'}",
                 "- حدود صادقة: إن أُغلق الجهاز/الخادم يتوقف العمل حتى يعود، ولا يُدّعى عمل أثناء الإغلاق.",
                 "", "## الخطوة التالية المقترحة",
                 "- أضف شركات محلية حقيقية (اسم/نشاط/مدينة/خدمات) وسأبني معايناتها تباعًا، أو اعتمد إرسال الجاهز."]
        text = "\n".join(lines)
        folder = _dir(data) / "daily-reports"; folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{today}.md").write_text(text, encoding="utf-8")
        st["last_report_date"] = today; _log(st, "daily_report", f"صدر التقرير اليومي {today}")
        _save(data, st)
        return {"ok": True, "date": today, "report": text}

# ---------- عامل 24 ساعة ----------
def _loop(data):
    while not _worker["stop"]:
        try:
            run_due_jobs(data)
            hour = int(os.environ.get("NAANAA_DAILY_REPORT_HOUR", "8"))
            if datetime.now(RIYADH).hour >= hour:
                daily_report(data)
            with _lock:
                st = _load(data); st["heartbeat"] = _now(); _save(data, st)
        except Exception:
            pass
        time.sleep(60)

def start_worker(data):
    if _worker["thread"] and _worker["thread"].is_alive(): return status(data)
    _worker["stop"] = False
    with _lock:
        st = _load(data); st["started"] = _now(); st["heartbeat"] = _now(); _save(data, st)
    t = threading.Thread(target=_loop, args=(data,), daemon=True, name="naanaa-24h")
    t.start(); _worker["thread"] = t
    return status(data)

def set_paused(data, paused):
    with _lock:
        st = _load(data); st["paused"] = bool(paused)
        _log(st, "worker_paused" if paused else "worker_resumed",
             "أوقف أبو الحسن عامل 24 ساعة" if paused else "استأنف أبو الحسن عامل 24 ساعة")
        _save(data, st)
    if not paused: run_due_jobs(data)
    return status(data)

def approve_send(data, pid):
    """اعتماد أبو الحسن يجهز الإرسال فقط؛ التنفيذ الخارجي بقناة رسمية وخطوة أخيرة منه."""
    with _lock:
        st = _load(data)
        p = next((x for x in st["prospects"] if x["id"] == pid), None)
        if not p: return {"ok": False, "error": "عميل غير موجود"}
        if p["status"] != "preview_ready": return {"ok": False, "error": "المعاينة غير جاهزة بعد"}
        p["status"] = "approved_to_send"; _log(st, "send_approved", f"اعتمد أبو الحسن إرسال معاينة {p['name']}")
        _save(data, st)
        return {"ok": True, "prospect": p,
                "detail": "معتمدة للإرسال. أرسلها أنت أو عبر قناة رسمية مرتبطة؛ لم يُرسل شيء تلقائيًا."}

def status(data):
    st = _load(data)
    alive = bool(_worker["thread"] and _worker["thread"].is_alive())
    return {"ok": True, "worker_alive": alive, "paused": bool(st.get("paused")),
            "heartbeat": st.get("heartbeat") or None, "started": st.get("started") or None,
            "prospects": st["prospects"][-50:],
            "counts": {"prospects": len(st["prospects"]),
                       "ready": sum(1 for p in st["prospects"] if p["status"] == "preview_ready"),
                       "approved": sum(1 for p in st["prospects"] if p["status"] == "approved_to_send"),
                       "pending_jobs": sum(1 for j in st["jobs"] if j["status"] == "pending"),
                       "blocked_jobs": sum(1 for j in st["jobs"] if j["status"] == "blocked")},
            "last_report_date": st.get("last_report_date") or "",
            "log": st["log"][-30:],
            "honesty": "يعمل 24 ساعة ما دام خادم نعناع يعمل على جهاز دائم التشغيل؛ إن أُغلق الجهاز يتوقف حتى يعود. لا إرسال/نشر/دفع دون موافقة أبو الحسن."}
