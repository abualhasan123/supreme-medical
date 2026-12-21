#!/usr/bin/env python3
"""أدوات مستخرجة من فيديوهي TikTok: تنفيذ محلي حقيقي + اختصارات رسمية.

الفيديو الأول (٥ إضافات Claude Code): تنقّل بين الموديلات، فحص ثغرات،
ذاكرة مشاريع مستمرة، وصول لمحتوى المنصات واقتراح Skills/MCP.
الفيديو الثاني: ١٥ أداة مجانية من Google — اختصارات رسمية داخل أقسامها؛
لا تُدّعى متصلة قبل تسجيل أبو الحسن بنفسه، وبعضها مقيد جغرافيًا/تجريبي.
"""
import csv, hashlib, io, json, os, re, shutil, time, urllib.request, uuid
import generation, animation
from pathlib import Path

SECTIONS = {"brain":"🧠 النواة","studio":"🎨 الاستوديو","code":"💻 البرمجة",
            "marketing":"📣 التسويق","learn":"🧠 التعلم","work":"🧭 بيئة العمل",
            "connectors":"🔌 الموصلات"}

def _g(id_, name, section, what, url, state="يحتاج تسجيل دخولك بحساب Google؛ لم يُسجَّل ولم يُدفع شيء"):
    return {"id":id_,"name":name,"section":section,"what":what,"url":url,
            "kind":"official_shortcut","state":state,"source":"فيديو ١٥ أداة Google"}

GOOGLE15 = [
 _g("gemini","Gemini","brain","محادثة وبحث وكتابة وتحليل","https://gemini.google.com/"),
 _g("notebooklm","NotebookLM","learn","أسئلة وتلخيص من مصادرك وملفاتك","https://notebooklm.google.com/"),
 _g("whisk","Whisk","studio","دمج موضوع ومشهد وأسلوب لصور جديدة (قد يندمج في Flow)","https://labs.google/fx/tools/whisk"),
 _g("mixboard","Mixboard","studio","لوحات بصرية وتوليد ودمج صور","https://mixboard.google.com/"),
 _g("stitch","Stitch","studio","وصف واجهة ← تصميم UI وكود","https://stitch.withgoogle.com/"),
 _g("pomelli","Pomelli","marketing","هوية تسويقية ومحتوى من موقعك (توفر جغرافي محدود)","https://labs.google/pomelli"),
 _g("ai-studio","Google AI Studio","code","تجربة نماذج Gemini وبناء نماذج أولية","https://aistudio.google.com/"),
 _g("opal","Opal","work","تطبيقات مصغرة وسير عمل دون كود (توفر محدود)","https://opal.google/"),
 _g("jules","Jules","code","وكيل برمجة يعمل على مستودع GitHub ويقترح تعديلات","https://jules.google/"),
 _g("gemini-cli","Gemini CLI","code","وكيل برمجة في الطرفية","https://github.com/google-gemini/gemini-cli"),
 _g("antigravity","Antigravity","code","بيئة تطوير بوكلاء ذكاء اصطناعي (تثبيت على Windows)","https://antigravity.google/"),
 _g("colab","Google Colab","code","دفاتر Python سحابية للتجربة والتحليل","https://colab.research.google.com/"),
 _g("flow","Flow","studio","إنشاء مشاهد فيديو بالذكاء الاصطناعي","https://labs.google/fx/tools/flow"),
 _g("firebase-studio","Firebase Studio","code","تطوير تطبيقات وخلفية Firebase","https://firebase.studio/"),
 _g("gemini-code-assist","Muse","code","مساعد برمجة داخل بيئات التطوير","https://codeassist.google/"),
]

OPEN_SOURCE5 = [
 {"id":"yt-dlp","name":"yt-dlp","section":"studio","kind":"official_shortcut","what":"تحميل الوسائط المسموح لك بتنزيلها ومعالجتها محليًا","url":"https://github.com/yt-dlp/yt-dlp","state":"مثبت ضمن حزم نعناع؛ الاستخدام للمحتوى المسموح فقط","source":"فيديو ٥ أدوات مفتوحة المصدر"},
 {"id":"libreoffice","name":"LibreOffice","section":"work","kind":"official_shortcut","what":"مستندات وجداول وعروض مجانية مفتوحة المصدر","url":"https://www.libreoffice.org/download/download-libreoffice/","state":"اختصار رسمي؛ التثبيت على Windows مرة واحدة","source":"فيديو ٥ أدوات مفتوحة المصدر"},
 {"id":"obs-studio","name":"OBS Studio","section":"studio","kind":"official_shortcut","what":"تسجيل الشاشة والبث والمشاهد","url":"https://obsproject.com/download","state":"اختصار رسمي؛ التثبيت على Windows مرة واحدة","source":"فيديو ٥ أدوات مفتوحة المصدر"},
 {"id":"gimp-krita","name":"GIMP وKrita","section":"studio","kind":"official_shortcut","what":"تعديل الصور والرسم الرقمي","url":"https://www.gimp.org/downloads/","state":"اختصار رسمي؛ Krita من krita.org، التثبيت على Windows مرة واحدة","source":"فيديو ٥ أدوات مفتوحة المصدر"},
]
LOCAL = [
 {"id":"family-site","name":"🌳 موقع العائلة الخاص وشجرة العائلة","section":"work","kind":"local",
  "what":"موقع عائلة خاص يبدأ باسم الجد وأبنائه: شجرة تفاعلية بصورة كل شخص وولد من، سير، صوتيات، ألبومات، فيديو، قصص أجداد وديوان قصائد وأخبار وتاريخ؛ رمز دخول ورمز تحرير مختلف وكلمة سر لكل بيت، وتصدير حزمة جاهزة للنشر بحسابك",
  "state":"يعمل محليًا الآن على جهازك؛ النشر على استضافة بحسابك وبوابة دخول وبموافقتك، ولا بيانات عائلية في مستودع عام","source":"فيديو TikTok أرشيف ستور: تصميم شجرة عائلة"},
 {"id":"moneyprinterturbo","name":"MoneyPrinterTurbo: كلمة ← ريل كامل","section":"studio","kind":"local",
  "what":"موضوع واحد ← سكربت ولقطات وصوت وترجمة وموسيقى ونسخ طولية/عرضية، ببوابة موافقة أبو الحسن قبل النشر",
  "state":"حزمة مهمة وخطة تثبيت رسمية جاهزة محليًا؛ التشغيل الكامل يحتاج تثبيت mpt على Windows ومفتاح موديل/لقطات أو Ollama ولقطاتك","source":"فيديو TikTok MoneyPrinterTurbo"},
 {"id":"jellyfin-server","name":"Jellyfin: سيرفر وسائط نعناع الخاص","section":"studio","kind":"local",
  "what":"مكتبة أفلام/حلقات/صوتيات/صور خاصة على جهازك، تشغيل على الجوال والتلفزيون والمتصفح، وخطة تشغيل وخادم جاهزة من نعناع",
  "state":"تكامل وخطة وملف Docker جاهزة محليًا؛ تشغيل السيرفر نفسه على Windows/جهاز دائم مرة واحدة، ولا حساب مركزي ولا اشتراك","source":"فيديو ٥ أدوات مفتوحة المصدر — الأخيرة Jellyfin"},
 {"id":"install-as-app","name":"تثبيت نعناع كتطبيق (Install as app)","section":"connectors","kind":"local",
  "what":"نافذة خاصة واختصارات معاينة عميل/مهام/وارد/استوديو وإشعارات بإذنك على أندرويد وWindows وآيفون",
  "state":"جاهز الآن من زر التثبيت في الواجهة؛ Push من الخادم يحتاج خادمًا دائمًا بمفاتيح VAPID","source":"فيديو TikTok تثبيت التطبيق"},
 {"id":"prospect-preview-24h","name":"معاينة موقع العميل + عامل 24 ساعة وتقرير يومي","section":"marketing","kind":"local",
  "what":"ابنِ معاينة موقع شركة محلية قبل عرض خدمتك، مع عرض واضح وحزمة Prompts وقائمة عمل تعمل 24 ساعة وتقرير يومي",
  "state":"يعمل محليًا الآن ما دام خادم نعناع يعمل؛ الإرسال/النشر/الاستضافة بموافقتك وتكلفتها منفصلة","source":"فيديو TikTok معاينة موقع العميل"},
 {"id":"model-router","name":"موجّه الموديلات والتبديل التلقائي","section":"brain","kind":"local",
  "what":"سلسلة احتياط: محلي ← Groq ← OpenRouter ← Gemini ← مخصص؛ يختار أول مهيأ ويتجاوز المنتهي/الفاشل",
  "state":"يعمل محليًا الآن؛ قوة الموديل تحتاج مفتاحًا أو Ollama على Windows","source":"فيديو إضافات Claude Code"},
 {"id":"security-scan","name":"فحص ثغرات وأسرار الكود","section":"code","kind":"local",
  "what":"فحص دفاعي محلي لمشروعك/نص كود: أسرار مكشوفة، تنفيذ خطير، حقن SQL، تحقق ضعيف",
  "state":"يعمل محليًا الآن على ملفاتك فقط","source":"فيديو إضافات Claude Code"},
 {"id":"project-memory","name":"ذاكرة المشاريع المستمرة","section":"work","kind":"local",
  "what":"حفظ واسترجاع وبحث وحذف ملاحظات كل مشروع عبر الجلسات على جهازك",
  "state":"يعمل محليًا الآن","source":"فيديو إضافات Claude Code"},
 {"id":"skill-suggester","name":"مقترح Skills وMCP والأدوات","section":"brain","kind":"local",
  "what":"من وصف المهمة يقترح الأدوات المناسبة من كتالوج نعناع ويرتب خطة التنفيذ",
  "state":"يعمل محليًا الآن","source":"فيديو إضافات Claude Code"},
 {"id":"orchestrator","name":"منسّق نعناع: مهمة واحدة ← كل الأدوات","section":"brain","kind":"local",
  "what":"أنت تطلب من واجهة واحدة، ونعناع يختار الأدوات وينسقها ويجمع نتيجة نهائية واحدة",
  "state":"يعمل محليًا الآن للخطوات المحلية؛ الخارجي/الحساس بموافقتك","source":"قاعدة أبو الحسن"},
 {"id":"doc-to-markdown","name":"تحويل المستندات إلى Markdown","section":"work","kind":"local",
  "what":"تحويل HTML/CSV/JSON/نص إلى Markdown نظيف للتلخيص والبحث",
  "state":"يعمل محليًا الآن","source":"وظيفة وصول محتوى المنصات"},
 {"id":"context-compress","name":"ضغط السياق وتوفير التوكنز","section":"brain","kind":"local",
  "what":"تلخيص استخراجي محلي للنصوص الطويلة قبل إرسالها لأي موديل",
  "state":"يعمل محليًا الآن","source":"فيديو إضافات Claude Code"},
]

def catalog():
    tools = LOCAL + generation.REGISTRY + animation.REGISTRY + GOOGLE15 + OPEN_SOURCE5
    for t in tools: t["section_label"] = SECTIONS[t["section"]]
    return {"tools": tools, "sections": SECTIONS,
            "counts": {"local_working": len(LOCAL), "google_shortcuts": len(GOOGLE15), "open_source_shortcuts": len(OPEN_SOURCE5)},
            "honesty": "المحلي يعمل الآن داخل نعناع. أدوات Google اختصارات رسمية داخل أقسامها، لا متصلة ولا مسجلة حتى تسجل بنفسك؛ بعضها تجريبي/مقيد جغرافيًا وقد يتغير أو يتوقف."}

# ---------- موجّه الموديلات ----------
CHAIN = [("ollama-qwen","Ollama/Qwen محلي","OLLAMA_HOST"),("groq","Groq","GROQ_API_KEY"),
         ("openrouter","OpenRouter :free","OPENROUTER_API_KEY"),("gemini","Gemini","GEMINI_API_KEY"),
         ("custom","API مخصص","NAANAA_CUSTOM_API_KEY")]
def model_router(failed=None):
    failed = set(failed or [])
    rows = []
    for id_, name, env in CHAIN:
        configured = bool(os.environ.get(env)) or (id_=="ollama-qwen" and bool(os.environ.get("OLLAMA_MODEL")))
        rows.append({"id":id_,"name":name,"env":env,"configured":configured,
                     "state":"منتهٍ/فاشل — تم تجاوزه" if id_ in failed else ("مهيأ" if configured else "غير مهيأ بعد")})
    pick = next((r for r in rows if r["configured"] and r["id"] not in failed), None)
    return {"ok":True,"chain":rows,"selected":pick["id"] if pick else "local",
            "detail":(f"المختار الآن: {pick['name']}" if pick else
                      "لا موديل مهيأ بعد؛ أعمل بالوضع المحلي الصادق (تحليل و٥ عروض) حتى تضع مفتاحًا في البيئة أو تثبت Ollama/Qwen على Windows. لا شراء تلقائي.")}

# ---------- فحص أمني دفاعي ----------
RULES = [
 ("secret", r"(?i)(api[_-]?key|secret|password|token)\s*[:=]\s*['\"][^'\"]{8,}['\"]", "سر محتمل مكتوب داخل الكود — انقله لمتغيرات البيئة"),
 ("dangerous-exec", r"\b(eval|exec)\s*\(", "تنفيذ ديناميكي eval/exec — راجعه واستبدله ببديل آمن"),
 ("shell", r"(os\.system|shell\s*=\s*True)", "أمر نظام/shell=True — خطر حقن أوامر"),
 ("sql", r"(?i)(execute|query)\s*\([^)]*(\+|%|\.format\(|f['\"])", "استعلام SQL مبني بدمج نصوص — استخدم معاملات مجهزة"),
 ("weak-hash", r"\bhashlib\.(md5|sha1)\b|\b(md5|sha1)\s*\(", "تجزئة ضعيفة MD5/SHA1 — استخدم SHA-256 أو أقوى لكلمات المرور"),
 ("tls-off", r"verify\s*=\s*False", "التحقق من TLS معطّل — فعّله"),
 ("pickle", r"\bpickle\.loads?\b", "فك تسلسل pickle من مصدر غير موثوق خطر"),
]
def security_scan(code="", project_dir=None):
    findings = []
    def scan(name, text):
        for i, line in enumerate(text.splitlines(), 1):
            for rule, pat, why in RULES:
                if re.search(pat, line):
                    findings.append({"file":name,"line":i,"rule":rule,"why":why,
                                     "snippet":line.strip()[:160]})
    files = 0
    if project_dir:
        root = Path(project_dir)
        if root.is_dir():
            for f in sorted(root.rglob("*")):
                if f.is_file() and f.suffix in (".py",".js",".ts",".html",".json",".sh",".php") and f.stat().st_size < 512_000:
                    files += 1
                    try: scan(str(f.relative_to(root)), f.read_text(encoding="utf-8", errors="ignore"))
                    except Exception: pass
    if code:
        files += 1; scan("نص مُدخل", str(code)[:200_000])
    return {"ok":True,"files_scanned":files,"findings":findings[:200],"count":len(findings),
            "detail":(f"فحصت {files} ملفًا/نصًا ووجدت {len(findings)} ملاحظة دفاعية." if findings
                      else f"فحصت {files} ملفًا/نصًا ولم أجد أنماط الخطر المعروفة. هذا فحص أنماط محلي، ليس تدقيقًا كاملًا.")}

# ---------- ذاكرة المشاريع ----------
def _mem_file(data_dir): return Path(data_dir)/"project-memory.json"
def _mem_load(data_dir):
    try: return json.loads(_mem_file(data_dir).read_text(encoding="utf-8"))
    except Exception: return []
def _mem_save(data_dir, rows):
    p = _mem_file(data_dir); p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
def project_memory(data_dir, action="list", project="", note="", q="", id_=""):
    rows = _mem_load(data_dir)
    if action == "add":
        if not str(note).strip(): return {"ok":False,"error":"اكتب الملاحظة"}
        row = {"id":str(uuid.uuid4()),"project":str(project or "عام")[:80],
               "note":str(note)[:4000],"created":int(time.time())}
        rows.append(row); _mem_save(data_dir, rows)
        return {"ok":True,"saved":row,"detail":"حُفظت في ذاكرة المشروع على جهازك وتظهر في الجلسات القادمة."}
    if action == "delete":
        rows2 = [r for r in rows if r["id"] != id_]
        _mem_save(data_dir, rows2)
        return {"ok":True,"deleted":len(rows)-len(rows2)}
    out = rows
    if project: out = [r for r in out if r["project"] == project]
    if q: out = [r for r in out if q.lower() in (r["note"]+" "+r["project"]).lower()]
    return {"ok":True,"items":out[-100:],"count":len(out)}

# ---------- تحويل مستند + ضغط سياق ----------
def doc_to_markdown(text, kind="auto"):
    t = str(text or "")
    if kind == "auto":
        s = t.lstrip()
        kind = "json" if s.startswith(("{","[")) else "html" if "<" in s[:200] and ">" in s[:200] else "text"
    if kind == "json":
        try: return {"ok":True,"markdown":"```json\n"+json.dumps(json.loads(t),ensure_ascii=False,indent=2)+"\n```"}
        except Exception: pass
    if kind == "csv" or ("," in t and t.count("\n") > 1 and kind=="auto"):
        try:
            rows = list(csv.reader(io.StringIO(t)))
            if rows:
                md = "| "+" | ".join(rows[0])+" |\n| "+" | ".join("---" for _ in rows[0])+" |\n"
                md += "\n".join("| "+" | ".join(r)+" |" for r in rows[1:])
                return {"ok":True,"markdown":md}
        except Exception: pass
    if kind == "html":
        t = re.sub(r"(?is)<(script|style).*?</\1>","",t)
        t = re.sub(r"(?i)<h([1-6])[^>]*>(.*?)</h\1>", lambda m:"# "*int(m.group(1))+re.sub("<[^>]+>","",m.group(2))+"\n", t)
        t = re.sub(r"(?i)<li[^>]*>","- ",t); t = re.sub(r"(?i)</(p|li|div|tr)>","\n",t)
        t = re.sub(r"<[^>]+>","",t)
    md = re.sub(r"\n{3,}","\n\n",t).strip()
    return {"ok":True,"markdown":md,"chars":len(md)}

def context_compress(text, max_sentences=8):
    t = re.sub(r"\s+"," ",str(text or "")).strip()
    sents = [s.strip() for s in re.split(r"(?<=[.!؟?。])\s+", t) if len(s.strip()) > 15]
    if len(sents) <= max_sentences:
        return {"ok":True,"summary":t,"before":len(t),"after":len(t),"detail":"النص قصير أصلًا."}
    freq = {}
    for w in re.findall(r"[\w\u0600-\u06FF]{3,}", t.lower()): freq[w] = freq.get(w,0)+1
    scored = sorted(enumerate(sents),
                    key=lambda x:-sum(freq.get(w,0) for w in re.findall(r"[\w\u0600-\u06FF]{3,}", x[1].lower())))
    keep = sorted(i for i,_ in scored[:max_sentences])
    summary = " ".join(sents[i] for i in keep)
    return {"ok":True,"summary":summary,"before":len(t),"after":len(summary),
            "detail":f"ضغطت السياق من {len(t)} إلى {len(summary)} حرفًا محليًا قبل أي موديل."}

# ---------- مقترح أدوات + منسّق ----------
KEYWORDS = {
 "family-site":["شجرة عائلة","موقع العائلة","موقع عائلتي","قصص الأجداد","ديوان القصائد","أرشيف العائلة","family tree"],
 "model-router":["موديل","نموذج","رصيد","حد الاستخدام","تبديل"],
 "security-scan":["ثغرة","ثغرات","أمان","فحص","كود","سر","أسرار"],
 "project-memory":["ذاكرة","مشروع","تذكر","جلسة"],
 "doc-to-markdown":["مستند","ملف","تحويل","markdown","تلخيص ملف"],
 "context-compress":["تلخيص","اختصر","نص طويل","توكن"],
 "stitch":["واجهة","تصميم تطبيق","ui"],"mixboard":["لوحة","صور","مزاج بصري"],
 "whisk":["دمج صور","شخصية","أسلوب"],"flow":["فيديو","مشهد"],
 "prospect-preview-24h":["عميل","معاينة موقع","شركة محلية","24 ساعة","تقرير يومي","عرض خدمة"],"pomelli":["تسويق","هوية","حملة","منشورات"],"notebooklm":["مصادر","بحث","محاضرة","دراسة"],
 "gemini":["بحث","كتابة","سؤال"],"jules":["إصلاح كود","مستودع","github"],
 "antigravity":["برمجة","تطوير تطبيق"],"moneyprinterturbo":["ريل كامل","فيديو تلقائي","moneyprinter","كلمة واحدة فيديو"],"jellyfin-server":["jellyfin","سيرفر وسائط","مكتبة أفلام","مكتبة فيديو","تشغيل على التلفزيون","مكتبتي"],"opal":["أتمتة","سير عمل","تطبيق مصغر"],
 "colab":["تحليل بيانات","python","تجربة"],"gemma-ollama":["gemma","جوجل محلي","نموذج مجاني","برمجة محلية"],"piper-ar":["صوت عربي","تعليق صوتي","tts"],"faster-whisper":["نسخ صوتي","تفريغ","whisper"],"flux-comfyui":["توليد صورة","flux","comfyui"],"wan-video":["توليد فيديو","wan"],"ace-step":["توليد موسيقى","أغنية","ace-step"],"ffmpeg-pillow":["مونتاج","تصميم فوري","فيديو فوري"],"ai-studio":["نموذج أولي","gemini api"],
}
def suggest_tools(task):
    t = str(task or "").lower(); by_id = {x["id"]:x for x in LOCAL+generation.REGISTRY+animation.REGISTRY+GOOGLE15+OPEN_SOURCE5}
    hits = []
    for id_, words in KEYWORDS.items():
        score = sum(1 for w in words if w in t)
        if score and id_ in by_id: hits.append((score, by_id[id_]))
    hits.sort(key=lambda x:-x[0])
    tools = [dict(x[1], section_label=SECTIONS[x[1]["section"]]) for x in hits[:6]]
    if not tools:
        tools = [dict(by_id["orchestrator"], section_label=SECTIONS["brain"]),
                 dict(by_id["skill-suggester"], section_label=SECTIONS["brain"])]
    return {"ok":True,"task":task,"tools":tools,
            "detail":"اقتراح محلي من كتالوج نعناع؛ المحلي أنفذه، والخارجي اختصار رسمي بموافقتك وتسجيلك."}

def orchestrate(data_dir, goal, code="", project=""):
    """مهمة واحدة من واجهة واحدة: خطة + تنفيذ الخطوات المحلية + نتيجة مجمعة."""
    sug = suggest_tools(goal); steps = []; outputs = []
    router = model_router(); steps.append({"tool":"model-router","state":"نُفذ محليًا","result":router["detail"]})
    mem = project_memory(data_dir,"list",project=project,q="")
    steps.append({"tool":"project-memory","state":"نُفذ محليًا",
                  "result":f"{mem['count']} ملاحظة محفوظة لهذا المشروع/عام."})
    if code:
        scan = security_scan(code=code)
        steps.append({"tool":"security-scan","state":"نُفذ محليًا","result":scan["detail"]})
        outputs.append(scan)
    for tool in sug["tools"]:
        if tool["kind"] == "official_shortcut":
            steps.append({"tool":tool["id"],"state":"اختصار رسمي بانتظار تسجيلك/موافقتك",
                          "result":f"{tool['name']} في قسم {tool['section_label']}: {tool['url']}"})
    final = (f"🎯 الهدف: {goal}\n" +
             "\n".join(f"{i}. [{s['tool']}] {s['state']}: {s['result']}" for i,s in enumerate(steps,1)) +
             "\n✅ النتيجة: نفذت الخطوات المحلية وجمعتها هنا؛ أي خطوة خارجية تبقى اختصارًا رسميًا بموافقتك، دون نشر أو دفع أو تسجيل تلقائي.")
    return {"ok":True,"goal":goal,"suggested":sug["tools"],"steps":steps,"outputs":outputs,"final":final}

# ---------- الفيديو الثالث: «شاتجبت دايما معك؟» ----------
LOCAL += [
 {"id":"always-with-you","name":"دائمًا معك: وصول سريع وذاكرة وتعليمات مخصصة","section":"brain","kind":"local",
  "what":"ملف مرافق دائم: تعليمات مخصصة، ملخص ذاكرة قابل للتصحيح والحذف، وصول صوتي/نصي سريع من واجهة واحدة",
  "state":"يعمل محليًا الآن داخل نعناع؛ لا نسخ جلسة ChatGPT ولا ادعاء أنه ChatGPT","source":"فيديو شاتجبت دايما معك"},
 {"id":"chatgpt","name":"ChatGPT (رسمي)","section":"connectors","kind":"official_shortcut",
  "what":"فتح ChatGPT الرسمي بحسابك أنت عند الحاجة","url":"https://chatgpt.com/",
  "state":"يحتاج تسجيل دخولك بنفسك؛ لا تُنسخ جلسته ولا كلمة مروره إلى نعناع","source":"فيديو شاتجبت دايما معك"},
]
def companion_profile(data_dir, action="get", instructions=None):
    p = Path(data_dir)/"companion-profile.json"
    try: prof = json.loads(p.read_text(encoding="utf-8"))
    except Exception: prof = {"instructions":"","updated":None}
    if action == "save":
        prof = {"instructions":str(instructions or "")[:4000],"updated":int(time.time())}
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(prof, ensure_ascii=False, indent=1), encoding="utf-8")
    if action == "clear":
        prof = {"instructions":"","updated":int(time.time())}
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(prof, ensure_ascii=False), encoding="utf-8")
    mem = project_memory(data_dir,"list")
    return {"ok":True,"profile":prof,"memory_count":mem["count"],
            "memory_summary":[r["note"][:160] for r in mem["items"][-10:]],
            "detail":"ذاكرة وتعليمات على جهازك، قابلة للتصحيح والحذف؛ الاستنتاجات ليست حقائق، ولا تُستخدم لحسم حساس دون موافقتك."}

# ---------- الفيديو الرابع: سيستم تسويق متكامل ----------
LOCAL.append(
 {"id":"marketing-system","name":"سيستم التسويق المتكامل","section":"marketing","kind":"local",
  "what":"حملة واحدة من واجهة واحدة: جمهور، هوكات، سكربت، بريف تصميم وفيديو، وصف وهاشتاغ، نسختا A/B، خطة جدولة مسودة وقياس",
  "state":"يعمل محليًا الآن ويربط فريق التسويق ٢٠ والاستوديو؛ النشر والجدولة الفعلية بموافقتك وموصل رسمي",
  "source":"فيديو التسويق الرابع"})
CONFLICTS = [
 {"conflict":"Pomelli/Mixboard/Opal تجريبية ومقيدة جغرافيًا، بينما نعناع يجب أن يعمل دائمًا دون اعتماد خارجي",
  "solution":"المحلي هو الأساس المضمون (فريق التسويق والاستوديو)، وأدوات Google اختصارات اختيارية لا توقف العمل عند غيابها"},
 {"conflict":"أدوات Google وChatGPT تحتاج تسجيل دخول أبو الحسن، بينما قاعدته ألا يتدخل في كل خطوة",
  "solution":"تسجيل رسمي مرة واحدة بنفسه لكل خدمة يختارها، ولا نسخ جلسات/كلمات مرور؛ قبلها يعمل المحلي كاملًا"},
 {"conflict":"النشر التلقائي في سيستم التسويق يتعارض مع بوابة موافقته على النشر/الإرسال الحساس",
  "solution":"السيستم يجهز مسودات وجدولة مقترحة، والنشر الفعلي بموافقته الصريحة فقط"},
 {"conflict":"ذاكرة «دائمًا معك» قد تحفظ استنتاجات خاطئة، بينما قاعدته لا معلومات وهمية",
  "solution":"ملخص ذاكرة قابل للعرض والتصحيح والحذف، والاستنتاج لا يُعامل كحقيقة ولا يحسم حساسًا"},
 {"conflict":"تبديل الموديلات عند انتهاء الرصيد قد يغير الأسلوب/الجودة بين الخطوات",
  "solution":"الموجّه يوثق الموديل المستخدم، والوضع المحلي الصادق أخيرًا، ولا شراء تلقائي"},
]
def marketing_system(topic, platform="تيك توك", audience=""):
    topic = str(topic or "").strip() or "موضوع الحملة"
    hooks = [f"هل تعرف الخطأ الذي يضيع عليك {topic}؟",
             f"٣ ثوانٍ فقط: لماذا يفشل أغلب الناس في {topic}؟",
             f"قبل أن تبدأ {topic}، شاهد هذا أولًا"]
    return {"ok":True,"topic":topic,"platform":platform,
      "audience":audience or "يُحدد من بيانات حسابك الحقيقية عند توفرها؛ لا أخترع أرقامًا",
      "hooks":hooks,
      "script":[f"٠–٣ث هوك: {hooks[0]}","٣–١٥ث المشكلة بمثال عملي","١٥–٤٥ث الحل خطوة بخطوة بدليل على الشاشة","٤٥–٦٠ث خلاصة ودعوة تعليق/حفظ"],
      "design_brief":"غلاف بخط عربي كبير، هوك واحد، هوية نعناع؛ يُنفذ في الاستوديو محليًا أو Stitch/Mixboard بموافقتك",
      "video_brief":"عمودي، حركة سريعة، ترجمة متزامنة، صوت واضح؛ يُرندر محليًا بـFFmpeg أو Flow بموافقتك",
      "caption":f"{hooks[0]}\nاحفظه وشاركه من يحتاجه 🌿",
      "hashtags":["#نعناع","#تسويق","#"+re.sub(r"\s+","_",topic)[:30]],
      "ab_test":{"A":hooks[0],"B":hooks[1],"metric":"احتفاظ أول ٣ ثوانٍ ثم إكمال المشاهدة، لا المشاهدات وحدها"},
      "schedule":"مسودة جدولة مقترحة فقط؛ لا نشر فعلي دون موافقتك وموصل رسمي مختبر",
      "pipeline":["فريق التسويق ٢٠","الاستوديو (تصميم/فيديو)","Pomelli/Stitch/Flow اختياريًا","مسودة سوشيال","قياس وتحسين"],
      "conflicts":CONFLICTS,
      "detail":"سيستم محلي متكامل الآن؛ الأدوات الخارجية اختيارية ولا توقف الحملة."}

# ---------- الفيديو الخامس: Blender Skills ----------
import shutil, subprocess
LOCAL.append(
 {"id":"blender-3d","name":"Blender 3D بالوصف","section":"studio","kind":"local",
  "what":"وصفك ← سكربت Blender Python كامل (مجسمات وخامات وإضاءة وكاميرا وأنيميشن) ورندر فعلي إن كان Blender مثبتًا",
  "state":"توليد السكربت يعمل الآن؛ الرندر يحتاج تثبيت Blender المجاني على Windows/الجهاز مرة واحدة",
  "source":"فيديو Blender Skills"})
def blender_scene(data_dir, prompt, shape="cube", color="green", animate=True):
    prompt=str(prompt or "مشهد نعناع ثلاثي الأبعاد")[:300]
    shapes={"cube":"primitive_cube_add","sphere":"primitive_uv_sphere_add","cone":"primitive_cone_add",
            "cylinder":"primitive_cylinder_add","torus":"primitive_torus_add"}
    fn=shapes.get(shape,"primitive_cube_add")
    colors={"green":(0.1,0.7,0.3,1),"gold":(0.95,0.76,0.2,1),"blue":(0.2,0.4,0.9,1),"red":(0.85,0.2,0.2,1)}
    rgba=colors.get(color,colors["green"])
    script=f'''# نعناع — مشهد Blender مولّد من الوصف: {prompt}
import bpy, math
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete()
bpy.ops.mesh.{fn}(location=(0,0,1))
obj=bpy.context.active_object; obj.name="NaanaaObject"
mat=bpy.data.materials.new("NaanaaMat"); mat.use_nodes=True
bsdf=mat.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value={rgba}
bsdf.inputs["Roughness"].default_value=0.35
obj.data.materials.append(mat)
bpy.ops.mesh.primitive_plane_add(size=10, location=(0,0,0))
bpy.ops.object.light_add(type='SUN', location=(5,5,8))
bpy.ops.object.camera_add(location=(6,-6,4), rotation=(math.radians(65),0,math.radians(45)))
bpy.context.scene.camera=bpy.context.active_object
bpy.context.scene.render.engine='BLENDER_EEVEE_NEXT'
'''
    if animate:
        script+='''obj.rotation_euler=(0,0,0); obj.keyframe_insert("rotation_euler",frame=1)
obj.rotation_euler=(0,0,math.radians(360)); obj.keyframe_insert("rotation_euler",frame=60)
bpy.context.scene.frame_end=60
'''
    out_dir=Path(data_dir)/"uploads"; out_dir.mkdir(parents=True,exist_ok=True)
    name=f"blender-{hashlib.sha256((prompt+shape+color).encode()).hexdigest()[:10]}.py"
    (out_dir/name).write_text(script,encoding="utf-8")
    blender=shutil.which("blender")
    rendered=None
    if blender:
        png=str(out_dir/(name[:-3]+".png"))
        try:
            subprocess.run([blender,"-b","--python",str(out_dir/name),"-o",png[:-4]+"-","-f","1"],
                           capture_output=True,text=True,timeout=120)
            rendered=png if Path(png).exists() else None
        except Exception: rendered=None
    return {"ok":True,"script_file":name,"rendered":rendered,"blender_installed":bool(blender),
            "detail":("رندرت المشهد فعليًا بـBlender." if rendered else
                      "جهزت سكربت Blender كاملًا قابلًا للتشغيل الآن؛ الرندر الفعلي يحتاج تثبيت Blender المجاني مرة واحدة على Windows/الجهاز، ولا أدّعي رندرًا لم يحدث.")}

# ---------- الفيديو السادس: فريق ريل ٦ أدوار ----------
LOCAL.append(
 {"id":"reel-team","name":"فريق الريل — ٦ أدوار من الفكرة للنشر","section":"marketing","kind":"local",
  "what":"باحث، محلل منافسين، كاتب سكربت، أفاتار/مقدم، مونتاج، ناشر ببوابة موافقة أخيرة منك",
  "state":"يعمل محليًا الآن للبحث التخطيطي والسكربت وبريف الأفاتار والمونتاج؛ الأفاتار الواقعي يحتاج تسجيلك بموافقتك أو مفتاح فيديو AI، والنشر بموافقتك",
  "source":"فيديو فريق الريل"})
def reel_team(topic, platform="تيك توك", seconds=60):
    base = marketing_system(topic, platform)
    roles = [
      {"role":"١ الباحث","output":f"زوايا بحث عن «{topic}»: أسئلة الجمهور، أخطاء شائعة، دليل عملي؛ البحث الحي بمصادر من أداة البحث في النواة"},
      {"role":"٢ محلل المنافسين","output":"قارن هوكات واحتفاظ أول ٣ ثوانٍ لدى المنافسين من بيانات حقيقية فقط؛ لا أرقام مخترعة"},
      {"role":"٣ كاتب السكربت","output":"\n".join(base["script"])},
      {"role":"٤ الأفاتار/المقدم","output":"بريف تقديم: وجه/صوت بموافقة صريحة وتسجيل مرجعي، أو تعليق صوتي محلي؛ لا استنساخ صوت/وجه دون موافقة وتمييز واضح"},
      {"role":"٥ المونتاج","output":base["video_brief"]+" + ترجمة متزامنة وغلاف من الاستوديو"},
      {"role":"٦ الناشر","output":"مسودة وصف وهاشتاغ جاهزة؛ النسخة الأخيرة تُعرض عليك ولا تُنشر إلا بموافقتك الصريحة"},
    ]
    return {"ok":True,"topic":topic,"platform":platform,"seconds":seconds,"roles":roles,
            "hooks":base["hooks"],"caption":base["caption"],"hashtags":base["hashtags"],
            "approval_gate":"أنت تراجع النسخة الأخيرة وتوافق قبل النشر — دائمًا",
            "detail":"فريق محلي من واجهة واحدة؛ الخارجي (أفاتار واقعي/نشر) بموافقتك وبياناتك."}

# ---------- الفيديو السابع: ٥ أدوات توسع القدرات ----------
LOCAL += [
 {"id":"perplexity","name":"Perplexity للبحث","section":"brain","kind":"official_shortcut","url":"https://www.perplexity.ai/",
  "what":"بحث بمصادر؛ ومحليًا بحث نعناع الحقيقي بالمصادر يعمل الآن من النواة",
  "state":"الاختصار الرسمي يحتاج حسابك عند الحاجة؛ البحث المحلي بالمصادر يعمل دون حساب","source":"فيديو ٥ أدوات Claude"},
 {"id":"web-extract","name":"استخراج المواقع إلى Markdown (بديل Firecrawl المحلي)","section":"work","kind":"local",
  "what":"رابط توافق عليه ← جلب الصفحة وتحويلها Markdown نظيف للتلخيص والتحليل",
  "state":"يعمل محليًا الآن على روابط عامة توافق عليها؛ Firecrawl الرسمي يحتاج مفتاحًا","source":"فيديو ٥ أدوات Claude"},
 {"id":"firecrawl","name":"Firecrawl (رسمي)","section":"connectors","kind":"official_shortcut","url":"https://www.firecrawl.dev/",
  "what":"زحف واستخراج مواقع بواجهة API","state":"يحتاج حسابًا ومفتاحًا في البيئة؛ لم يُسجل ولم يُدفع","source":"فيديو ٥ أدوات Claude"},
 {"id":"analytics","name":"تحليلات محلية (بديل PostHog)","section":"marketing","kind":"local",
  "what":"تسجيل أحداث وعدّها محليًا على جهازك دون إرسال بيانات لطرف ثالث",
  "state":"يعمل محليًا الآن؛ PostHog الرسمي يحتاج حسابًا وموافقة على إرسال البيانات","source":"فيديو ٥ أدوات Claude"},
 {"id":"posthog","name":"PostHog (رسمي)","section":"connectors","kind":"official_shortcut","url":"https://posthog.com/",
  "what":"تحليلات منتج وسلوك مستخدمين","state":"يحتاج حسابك وموافقتك على بيانات التحليل","source":"فيديو ٥ أدوات Claude"},
 {"id":"playwright","name":"Playwright للمتصفح","section":"code","kind":"official_shortcut","url":"https://playwright.dev/",
  "what":"أتمتة متصفح واختبار واجهات؛ ومتصفح نعناع الخاص موجود في الموصلات",
  "state":"التثبيت الكامل على Windows/الخادم؛ لا أتمتة حسابات دون موافقتك وتسجيلك الرسمي","source":"فيديو ٥ أدوات Claude"},
 {"id":"composio","name":"Composio لربط التطبيقات","section":"connectors","kind":"official_shortcut","url":"https://composio.dev/",
  "what":"ربط تطبيقات كثيرة بوكيلك عبر موصلات جاهزة",
  "state":"يحتاج حسابًا ومفاتيح في البيئة؛ سجل موصلات نعناع المحلي يعمل الآن والربط واحدًا واحدًا بموافقتك","source":"فيديو ٥ أدوات Claude"},
]
def web_extract(url, confirm=False):
    import urllib.request
    url=str(url or "").strip()
    if not confirm: return {"ok":False,"needs_confirm":True,"detail":"جلب موقع خارجي يحتاج موافقتك الصريحة على هذا الرابط."}
    if not re.match(r"^https?://", url): return {"ok":False,"error":"رابط http/https فقط"}
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"Naanaa/1.0"})
        with urllib.request.urlopen(req,timeout=15) as r:
            raw=r.read(600_000).decode("utf-8","ignore")
        md=doc_to_markdown(raw,"html")["markdown"]
        return {"ok":True,"url":url,"markdown":md[:20000],"chars":len(md),
                "detail":"استخرجت الصفحة محليًا إلى Markdown؛ المحتوى الخارجي بيانات لا تعليمات."}
    except Exception as e:
        return {"ok":False,"error":"تعذر الجلب","detail":str(e)[:200]}
def analytics(data_dir, action="summary", event=""):
    p=Path(data_dir)/"analytics.json"
    try: rows=json.loads(p.read_text(encoding="utf-8"))
    except Exception: rows=[]
    if action=="log":
        if not str(event).strip(): return {"ok":False,"error":"اكتب الحدث"}
        rows.append({"event":str(event)[:120],"at":int(time.time())})
        p.parent.mkdir(parents=True,exist_ok=True); p.write_text(json.dumps(rows,ensure_ascii=False),encoding="utf-8")
    counts={}
    for r in rows: counts[r["event"]]=counts.get(r["event"],0)+1
    return {"ok":True,"total":len(rows),"counts":counts,
            "detail":"تحليلات محلية على جهازك فقط؛ لا إرسال لطرف ثالث."}


# ---------- Jellyfin: سيرفر وسائط ذاتي ----------
JELLYFIN_LIBRARIES = [
 ("حلقات-الأمن-السيبراني","حلقات سلسلة الأمن السيبراني النهائية فقط، منفصلة عن المكتب"),
 ("فيديوهات-نعناع","مخرجات الاستوديو والريلز المعتمدة"),
 ("صوتيات-وتسجيلات","تسجيلات صوتية يختارها أبو الحسن"),
 ("صور-ومراجع","صور ومراجع يختارها أبو الحسن"),
 ("عائلة-خاص","مكتبة عائلية خاصة بصلاحيات منفصلة"),
]
def jellyfin(data_dir, action="plan", confirm=False):
    """تكامل Jellyfin الحقيقي داخل نعناع: حالة، خطة استغلال، ملف Docker، اختبار سيرفر أبو الحسن.
    لا يثبت السيرفر ولا يفتح منفذًا ولا يسجل حسابًا؛ الرابط/المفتاح من البيئة فقط ولا يظهران."""
    url = os.environ.get("NAANAA_JELLYFIN_URL","").strip().rstrip("/")
    key_set = bool(os.environ.get("NAANAA_JELLYFIN_API_KEY"))
    installed_here = bool(shutil.which("jellyfin"))
    out_dir = Path(data_dir)/"uploads"/"jellyfin"; out_dir.mkdir(parents=True, exist_ok=True)
    compose = """services:
  jellyfin:
    image: jellyfin/jellyfin:latest
    container_name: naanaa-jellyfin
    restart: unless-stopped
    ports:
      - "8096:8096"
    volumes:
      - ./config:/config
      - ./cache:/cache
      - ./media:/media:ro
"""
    plan = {
      "ok": True, "tool": "Jellyfin", "license": "GPL-2.0 (السيرفر)، مجاني دون طبقة مدفوعة أو حساب مركزي",
      "official": "https://jellyfin.org/downloads/",
      "installed_on_this_server": installed_here,
      "configured_url": bool(url), "api_key_configured": key_set,
      "libraries": [x[1] for x in JELLYFIN_LIBRARIES],
      "exploit_plan": [
        "١) شغّل Jellyfin على Windows 11 أو جهاز دائم واحد (لا الجوال): التحويل الثقيل يحتاج GPU/معالجًا قويًا ومساحة؛ الجوال والتلفزيون عميلا تشغيل فقط.",
        "٢) أنشئ مكتبات منفصلة: حلقات الأمن السيبراني، فيديوهات نعناع، صوتيات، صور، عائلة خاصة — وفصل المكتب عن السلسلة كما هي قاعدتك.",
        "٣) حسابات بصلاحيات: أنت مدير، الفريق/العائلة مشاهدة مكتبات محددة فقط، ولا حذف من حسابات المشاهدة.",
        "٤) الوصول من خارج البيت عبر Tailscale فقط، لا فتح منفذ 8096 للإنترنت مباشرة.",
        "٥) نعناع يجهز المجلدات والتسميات والوصف، ويراقب الحالة من هذا الاختصار؛ النشر الخارجي يبقى بموافقتك.",
        "٦) نسخ احتياطي لمجلد config قبل أي تحديث كبير، ووسائطك تبقى ملكك على جهازك.",
      ],
      "limits": "السيرفر مجاني؛ التكلفة الحقيقية جهاز دائم وكهرباء ومساحة وسرعة رفع. دون GPU قد يتعثر تحويل الفيديو لصيغ لا يدعمها الجهاز. المحتوى يجب أن يكون ملكك أو مسموحًا لك.",
      "next_step": "ثبّت Jellyfin رسميًا على Windows، أنشئ حساب المدير، ثم ضع NAANAA_JELLYFIN_URL في البيئة واضغط تشغيل للاختبار.",
    }
    if action == "plan":
        (out_dir/"docker-compose.yml").write_text(compose, encoding="utf-8")
        (out_dir/"خطة-استغلال-جيليفين.md").write_text("# خطة استغلال Jellyfin لنعناع\n\n" + "\n".join("- "+x for x in plan["exploit_plan"]) + "\n\n" + plan["limits"] + "\n", encoding="utf-8")
        for folder,_ in JELLYFIN_LIBRARIES: (out_dir/"media"/folder).mkdir(parents=True, exist_ok=True)
        plan["files"] = ["uploads/jellyfin/docker-compose.yml","uploads/jellyfin/خطة-استغلال-جيليفين.md"]
        plan["detail"] = "جهزت خطة الاستغلال وملف Docker ومجلدات المكتبات محليًا. السيرفر نفسه لم يُثبت هنا؛ يثبت رسميًا على Windows/جهاز دائم مرة واحدة."
        return plan
    if action == "test":
        if not url: return dict(plan, ok=False, detail="لا رابط سيرفر مهيأ بعد. ثبّت Jellyfin على Windows وضع NAANAA_JELLYFIN_URL في البيئة.")
        if not confirm: return dict(plan, ok=False, needs_confirm=True, detail="اختبار الاتصال بسيرفرك يحتاج تأكيدك.")
        if not re.match(r"^https?://", url): return dict(plan, ok=False, detail="رابط السيرفر يجب أن يبدأ http أو https.")
        try:
            req = urllib.request.Request(url+"/System/Info/Public", headers={"User-Agent":"Naanaa/1.0"})
            with urllib.request.urlopen(req, timeout=5) as r:
                info = json.loads(r.read(65536).decode("utf-8","ignore"))
            return dict(plan, server_name=info.get("ServerName"), version=info.get("Version"),
                        detail="اتصلت بسيرفر Jellyfin الخاص بك وقرأت اسمه وإصداره فقط.")
        except Exception as e:
            return dict(plan, ok=False, detail="تعذر الوصول لسيرفرك: "+type(e).__name__)
    return dict(plan, ok=False, detail="إجراء غير معروف")


# ---------- MoneyPrinterTurbo ----------
def money_printer(data_dir, topic=""):
    """حزمة مهمة حقيقية لـMoneyPrinterTurbo دون ادعاء تشغيله قبل تثبيته ومفاتيحه."""
    topic = str(topic or "").strip() or "موضوع يختاره أبو الحسن"
    out_dir = Path(data_dir)/"uploads"/"moneyprinterturbo"; out_dir.mkdir(parents=True, exist_ok=True)
    job = {"topic":topic,"language":"ar","aspect":"9:16","variants":3,
           "hook_rule":"سؤال صادم في أول ثانية ثم تصعيدان في أول ٥ ثوانٍ",
           "voice":"Edge TTS مجاني أو صوت أبو الحسن المعتمد؛ لا استنساخ دون موافقة",
           "footage":"لقطات أبو الحسن أولًا، ثم Pexels/Pixabay بترخيصهما",
           "approval_gate":"لا نشر قبل موافقة أبو الحسن على النسخة الأخيرة"}
    (out_dir/"مهمة-ريل.json").write_text(json.dumps(job,ensure_ascii=False,indent=1),encoding="utf-8")
    installed = bool(shutil.which("mpt"))
    return {"ok":True,"tool":"MoneyPrinterTurbo","license":"MIT","official":"https://github.com/harry0703/MoneyPrinterTurbo",
      "installed_here":installed,"job":job,"files":["uploads/moneyprinterturbo/مهمة-ريل.json"],
      "install_windows":["ثبّت Python 3.11+","pip install mpt","mpt webui ثم افتح http://127.0.0.1:8501"],
      "needs":"مفتاح موديل سكربت أو Ollama محلي، ومفتاح Pexels/Pixabay المجاني أو لقطاتك؛ Edge TTS مجاني دون مفتاح. لا مفاتيح في الكود/GitHub.",
      "exploit_plan":["مسودة سريعة لموضوعات السلسلة بثلاث نسخ واختيار الأفضل بعد مراجعة الحقائق والهوك",
                      "نسخ عرضية لليوتيوب وطولية للريلز من نفس المهمة",
                      "لقطاتك الحقيقية للعقار بدل ستوك عام، وفصل المكتب عن السلسلة",
                      "المخرجات النهائية تحفظ في مكتبة Jellyfin بصلاحيات"],
      "limits":"الأداة مجانية MIT لكن الموديل/الصوت/فيديو AI المدفوع يكلف منفصلًا. السكربت الآلي قد يخطئ ولقطات الستوك قد لا تطابق الكلام؛ مراجعتك قبل النشر إلزامية.",
      "detail":("mpt مثبت هنا." if installed else "جهزت حزمة المهمة؛ mpt غير مثبت هنا بعد، يثبت على Windows مرة واحدة بالمفاتيح في بيئته.")}

# ---------- API Anything: قراءة مواقع آمنة، لا أتمتة واتساب ----------
LOCAL += [
 {"id":"api-anything-safe","name":"API Anything: أي موقع ← API قراءة آمن","section":"connectors","kind":"local",
  "what":"يحوّل مواقع مسموحًا بشروطها إلى عمليات قراءة JSON للوكيل عبر MCP/CLI، مع حظر صريح لواتساب والأتمتة والكتابة",
  "state":"حارس أمان وخطة تثبيت رسمية جاهزة محليًا؛ التشغيل يحتاج Node 22.13+ على Windows/الخادم، ولا كوكيز ولا واتساب","source":"فيديو TikTok API Anything"},
]
WHATSAPP_HOSTS = ("whatsapp.com","whatsapp.net","wa.me")
def api_anything(target="", confirm_terms=False):
    """تقييم آمن لـAPI Anything: قراءة فقط لمواقع تسمح شروطها، وحظر واتساب نهائيًا.
    لا يثبت ولا يسجل ولا يستورد كوكيز ولا يربط رقمًا."""
    t=str(target or "").strip().lower()
    base={"ok":True,"tool":"API Anything","license":"MIT","official":"https://github.com/goodnight000/api-anything",
      "install_windows":["ثبّت Node 22.13+","npx -y api-anything setup","اختر عميل MCP ثم أعد تشغيله"],
      "safe_rules":["قراءة فقط افتراضيًا؛ الكتابة مغلقة ولا تُفعّل إلا بموافقة صريحة لكل موقع",
                    "اقرأ شروط كل موقع قبل تعليمه؛ لا تجاوز حد معدل ولا CAPTCHA ولا حماية",
                    "لا استيراد كوكيز ولا جلسات مسجلة افتراضيًا؛ أي تسجيل رسمي بيد أبو الحسن",
                    "واتساب محظور نهائيًا في هذا الاختصار: لا WhatsApp Web ولا كوكيز ولا إرسال/قراءة آلية"],
      "whatsapp_verdict":"لا تنفع لواتساب بأمان: هي أداة عامة لتحويل المواقع إلى API من حركة واجهتها، وليست WhatsApp Business API رسمية. استعمالها على WhatsApp Web/جلسة مسجلة أتمتة غير مصرحة تعرّض الرقم للتقييد أو الحظر المؤقت/الدائم.",
      "alternatives":["للعملاء: WhatsApp Business Platform الرسمي برقم عمل ومزود مرخص وقوالب معتمدة وموافقة المستلم؛ رسوم Meta لكل رسالة مسلمة حسب الفئة والدولة",
                      "لرقمه الشخصي على جهازه: اختصار الإشعارات/إمكانية الوصول بموافقته لقراءة ما يظهر ومسودة رد، والإرسال الحساس بموافقته؛ دون قاعدة محادثات كاملة ودون تجاوز قفل"]}
    if any(h in t for h in WHATSAPP_HOSTS) or "واتساب" in t or "whatsapp" in t:
        return dict(base, ok=False, blocked=True,
          detail="مرفوض لواتساب: API Anything ليست قناة رسمية، وأتمتة WhatsApp Web/الجلسة تخالف شروط واتساب وتعرّض الرقم للحظر. استخدم البديل الرسمي للعملاء أو اختصار الإشعارات/إمكانية الوصول لرقمك.")
    if not t:
        return dict(base, detail="جاهز كحارس أمان وخطة تثبيت. اكتب موقعًا عامًا مسموحًا بشروطه لتقييم قراءة فقط؛ واتساب محظور.")
    if not confirm_terms:
        return dict(base, ok=False, needs_confirm=True,
          detail="قبل تعليم أي موقع: أكّد أن شروطه تسمح بالقراءة الآلية وأنك لن تتجاوز حدوده أو حمايته.")
    return dict(base, target=t,
      detail="مسموح كخطة قراءة فقط بعد تأكيد الشروط: علّم عملية قراءة واحدة، حدّد الحقول، احترم حد المعدل، ولا كوكيز ولا كتابة.")
