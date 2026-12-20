#!/usr/bin/env python3
"""أدوات نعناع القوية: بحث ويب بمصادر، تشغيل أكواد مشروعة، معالج إعداد آمن،
خيارات خادم دائم/نفق، ودعوة أجهزة/فريق. الأسرار من البيئة فقط ولا تُعاد أبدًا.
لا كود فدية أو ضار: حارس يرفض الأنماط الضارة الواضحة قبل أي تشغيل."""
import html, json, os, re, shutil, subprocess, sys, time, urllib.parse, urllib.request, uuid
from pathlib import Path

def now(): return int(time.time())
def env(name): return os.environ.get(name, "").strip()

# ---------------- بحث إنترنت بمصادر ----------------
def _fetch(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "NaanaaSearch/1.0 (personal agent; contact: owner)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(600000).decode("utf-8", "ignore")

def _clean(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()

def parse_ddg(html_text, limit=8):
    out = []
    for m in re.finditer(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', html_text, re.S):
        href, title = html.unescape(m.group(1)), _clean(m.group(2))
        if "uddg=" in href:
            href = urllib.parse.unquote(href.split("uddg=", 1)[1].split("&")[0])
        if href.startswith("//"): href = "https:" + href
        if title and href.startswith("http"):
            out.append({"title": title, "url": href, "snippet": "", "source": urllib.parse.urlparse(href).netloc})
        if len(out) >= limit: break
    snippets = [_clean(s) for s in re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', html_text, re.S)]
    for i, sn in enumerate(snippets[:len(out)]):
        out[i]["snippet"] = sn[:300]
    return out

def parse_bing_rss(xml_text, limit=8):
    out = []
    for item in re.findall(r"<item>(.*?)</item>", xml_text, re.S)[:limit]:
        def tag(n):
            m = re.search(rf"<{n}>(.*?)</{n}>", item, re.S)
            return _clean(m.group(1)) if m else ""
        url = tag("link")
        if url.startswith("http"):
            out.append({"title": tag("title"), "url": url, "snippet": tag("description")[:300],
                        "source": urllib.parse.urlparse(url).netloc})
    return out

def web_search(query, limit=8, fetcher=None):
    """بحث حقيقي بلا مفتاح: DuckDuckGo ثم Bing RSS احتياطيًا، مع روابط المصادر ووقت الجلب."""
    q = str(query or "").strip()[:300]
    if not q: return {"ok": False, "detail": "اكتب كلمة البحث أولًا.", "results": []}
    fetch = fetcher or _fetch
    errors = []
    custom = env("NAANAA_SEARCH_BASE_URL")
    if custom:
        try:
            d = json.loads(fetch(custom.rstrip("/") + "/search?q=" + urllib.parse.quote(q)))
            results = [{"title": str(x.get("title", ""))[:200], "url": str(x.get("url", "")),
                        "snippet": str(x.get("snippet", ""))[:300],
                        "source": urllib.parse.urlparse(str(x.get("url", ""))).netloc}
                       for x in d.get("results", []) if str(x.get("url", "")).startswith("http")][:limit]
            if results:
                return {"ok": True, "query": q, "engine": "مزود بحث مخصص من البيئة", "results": results,
                        "fetched_at": now(), "honesty": "نتائج حقيقية من مزودك مع روابط المصادر؛ تحقق من التاريخ في الصفحة."}
        except Exception as e: errors.append(f"custom:{type(e).__name__}")
    for engine, url, parser in [
        ("DuckDuckGo", "https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(q), parse_ddg),
        ("Bing RSS", "https://www.bing.com/search?format=rss&q=" + urllib.parse.quote(q), parse_bing_rss),
    ]:
        try:
            results = parser(fetch(url), limit)
            if results:
                return {"ok": True, "query": q, "engine": engine, "results": results, "fetched_at": now(),
                        "honesty": "نتائج بحث حقيقية وقت الجلب مع روابط المصادر؛ ليست ادعاءً بلا مصدر، وراجع تاريخ كل صفحة."}
            errors.append(engine + ":لا نتائج")
        except Exception as e:
            errors.append(f"{engine}:{type(e).__name__}")
    return {"ok": False, "query": q, "results": [], "fetched_at": now(),
            "detail": "تعذر البحث الآن (" + "، ".join(errors) + "). تحقق من الإنترنت أو ضع NAANAA_SEARCH_BASE_URL في البيئة.",
            "honesty": "لم أخترع نتائج عند فشل البحث."}

# ---------------- تشغيل أكواد مشروعة ----------------
HARMFUL = [
    r"ransomware|كود\s*فدية|برنامج\s*فدية|تشفير\s*ملفات.*فدية|encrypt.*files.*ransom",
    r"keylogger|مسجل\s*ضربات|سرقة\s*كلمات\s*المرور|credential\s*theft|steal.*password",
    r"reverse\s*shell|bind\s*shell|backdoor|باب\s*خلفي|حصان\s*طروادة|trojan",
    r"malware|برمجية\s*خبيثة|فيروس\s*حاسوب|worm\s*virus|rootkit",
    r"ddos|هجوم\s*حجب|brute\s*force.*login|كسر\s*حساب|اختراق\s*حساب",
    r"rm\s+-rf\s+/(?:\s|$)|mkfs\.|dd\s+if=.*of=/dev/",
]
def code_guard(code):
    low = str(code or "").lower()
    for pat in HARMFUL:
        if re.search(pat, low):
            return {"ok": False, "detail": "رفضت هذا الكود: يبدو ضارًا (فدية/سرقة/اختراق/تدمير). أكتب وأشغّل الأكواد المشروعة والدفاعية فقط."}
    return {"ok": True}

LANGS = {
    "python": ("main.py", lambda f: [sys.executable, str(f)]),
    "javascript": ("main.js", lambda f: [shutil.which("node") or "node", str(f)]),
    "bash": ("main.sh", lambda f: [shutil.which("bash") or "bash", str(f)]),
}
def run_code_direct(data_dir, language, code, stdin="", timeout=20, confirm=False):
    """كتابة وتشغيل واختبار كود مشروع مباشرة في مجلد عمل نعناع، بحد وقت وإخراج."""
    language = str(language or "python").lower()
    if language in ("py", "python3"): language = "python"
    if language in ("js", "node"): language = "javascript"
    if language in ("sh", "shell", "termux"): language = "bash"
    code = str(code or "")
    if language not in LANGS: return {"ok": False, "detail": "اللغات المتاحة: python، javascript، bash (Termux)."}
    if not code.strip(): return {"ok": False, "detail": "اكتب الكود أولًا."}
    if len(code.encode()) > 200_000: return {"ok": False, "detail": "الكود أكبر من 200KB؛ قسّمه مشروعًا."}
    guard = code_guard(code)
    if not guard["ok"]: return guard
    if not confirm:
        return {"ok": False, "needs_confirm": True,
                "detail": "التشغيل ينفذ الكود فعليًا على جهازك بصلاحياتك؛ أكّد مرة واحدة لهذا التشغيل."}
    if language == "javascript" and not shutil.which("node"):
        return {"ok": False, "detail": "Node غير مثبت على هذا الجهاز: pkg install nodejs في Termux."}
    run_id = uuid.uuid4().hex[:10]
    work = Path(data_dir) / "code_runs" / run_id
    work.mkdir(parents=True, exist_ok=True)
    fname, cmd_fn = LANGS[language]
    f = work / fname; f.write_text(code, encoding="utf-8")
    timeout = max(1, min(60, int(timeout or 20)))
    run_env = {"PATH": os.environ.get("PATH", ""), "HOME": str(work), "LANG": "C.UTF-8",
               "TERMUX_VERSION": os.environ.get("TERMUX_VERSION", ""), "PREFIX": os.environ.get("PREFIX", "")}
    started = time.time()
    try:
        r = subprocess.run(cmd_fn(f), cwd=work, input=str(stdin or "")[:10000], capture_output=True,
                           text=True, timeout=timeout, env={k: v for k, v in run_env.items() if v})
        return {"ok": r.returncode == 0, "run_id": run_id, "language": language, "exit_code": r.returncode,
                "stdout": r.stdout[-20000:], "stderr": r.stderr[-20000:],
                "seconds": round(time.time() - started, 2), "workdir": str(work),
                "honesty": "نُفذ فعليًا في مجلد عمل نعناع بحد وقت وإخراج؛ ليس عزل حاوية كاملًا."}
    except subprocess.TimeoutExpired as e:
        return {"ok": False, "run_id": run_id, "language": language, "exit_code": None,
                "stdout": (e.stdout or b"").decode("utf-8", "ignore")[-5000:] if isinstance(e.stdout, bytes) else (e.stdout or "")[-5000:],
                "stderr": f"تجاوز حد {timeout} ثانية وأُوقف.", "seconds": timeout, "workdir": str(work)}
    except Exception as e:
        return {"ok": False, "run_id": run_id, "detail": f"تعذر التشغيل: {type(e).__name__}: {e}"}

def termux_status():
    cmds = {}
    for name in ("python", "python3", "node", "git", "ffmpeg", "pkg", "bash", "curl", "ollama", "piper"):
        cmds[name] = shutil.which(name) or ""
    return {"is_termux": bool(os.environ.get("TERMUX_VERSION") or Path("/data/data/com.termux").exists()),
            "prefix": os.environ.get("PREFIX", ""), "commands": cmds,
            "detail": "بيئة Termux على الهاتف" if os.environ.get("TERMUX_VERSION") else
                      "ليست جلسة Termux حاليًا؛ نفس الأوامر تعمل في Termux على الهاتف بعد التثبيت."}

# ---------------- معالج إعداد آمن ----------------
def _configured(names): return all(env(n) for n in names)
SETUP = [
 ("groq", "Groq — ذكاء مجاني محدود", ["NAANAA_GROQ_KEY"], "https://console.groq.com/keys",
  ["أنشئ حسابًا بنفسك في Groq", "أنشئ مفتاح API", "ضعه في ملف البيئة على جهازك فقط (لا ترسله في الدردشة)", "أعد تشغيل نعناع واضغط اختبار Groq"]),
 ("openrouter", "OpenRouter — نماذج :free", ["NAANAA_OPENROUTER_KEY"], "https://openrouter.ai/keys",
  ["أنشئ حسابًا بنفسك", "أنشئ مفتاحًا", "ضعه في البيئة فقط", "اختر نموذج :free في NAANAA_OPENROUTER_MODEL ثم اختبر"]),
 ("ollama", "Ollama/Qwen — ذكاء محلي", [], "https://ollama.com/download",
  ["ثبّت Ollama على Windows (الأفضل) أو جهاز قوي", "نزّل نموذج Qwen: ollama pull qwen2.5:7b",
   "إن كان على جهاز آخر ضع NAANAA_OLLAMA_URL في البيئة", "اضغط اختبار Ollama"]),
 ("faster_whisper", "faster-whisper — نسخ صوتي محلي", [], "https://github.com/SYSTRAN/faster-whisper",
  ["تثبت الحزمة تلقائيًا ضمن حزم نعناع إن نجحت على الجهاز", "أو ضع NAANAA_STT_BASE_URL وNAANAA_STT_KEY لخدمة نسخ",
   "جرّب زر النسخ على رسالة صوتية"]),
 ("piper", "Piper — صوت عربي محلي", [], "https://github.com/rhasspy/piper",
  ["ثبّت Piper وصوتًا عربيًا على Windows/الخادم", "ضعه في PATH", "جرّب صوت الاستوديو؛ الهاتف قد يكون بطيئًا"]),
 ("canva", "Canva — تصميم بحسابك", ["NAANAA_CANVA_CLIENT_ID", "NAANAA_CANVA_CLIENT_SECRET", "NAANAA_CANVA_REDIRECT_URI"],
  "https://www.canva.dev/docs/connect/",
  ["أنشئ تطبيق Canva Connect بنفسك", "اضبط Redirect URI على رابط نعناع HTTPS + /api/canva/callback",
   "ضع Client ID/Secret في البيئة فقط", "اضغط ربط Canva ووافق بحسابك بالبريد؛ لا كلمة مرور في نعناع"]),
 ("aivideo", "فيديو ذكاء اصطناعي", ["NAANAA_AIVIDEO_BASE_URL", "NAANAA_AIVIDEO_KEY"], "",
  ["اختر مزودًا واحدًا أولًا (Replicate/fal/Runway/Luma أو مخصص)", "أنشئ المفتاح بنفسك وضعه في البيئة فقط",
   "وافق صراحة قبل كل توليد يستهلك رصيدًا", "البديل المحلي FFmpeg يعمل دون مفتاح"]),
 ("whatsapp", "WhatsApp Business رسمي", ["NAANAA_WHATSAPP_TOKEN", "NAANAA_WHATSAPP_PHONE_ID", "NAANAA_WHATSAPP_VERIFY_TOKEN"],
  "https://developers.facebook.com/docs/whatsapp",
  ["رقم سعودي/رسمي عبر مزود مرخص أو Meta مباشرة مع سجل تجاري عند الحاجة", "أنشئ تطبيق Meta واربط الرقم بنفسك",
   "ضع التوكن وPhone ID وVerify Token في البيئة فقط", "اضبط Webhook على رابط HTTPS + /api/whatsapp/webhook",
   "الردود مسودات لاعتمادك قبل أي إرسال"]),
]
def setup_plan():
    items = []
    for sid, name, envs, url, steps in SETUP:
        if sid == "ollama": done = bool(shutil.which("ollama"))
        elif sid == "faster_whisper":
            try:
                import faster_whisper  # noqa; done = True
            except Exception: done = _configured(["NAANAA_STT_BASE_URL", "NAANAA_STT_KEY"])
        elif sid == "piper": done = bool(shutil.which("piper"))
        else: done = _configured(envs)
        items.append({"id": sid, "name": name, "env": envs, "url": url, "steps": steps,
                      "configured": done, "state": "مهيأ — اضغط اختبار" if done else "ينتظر خطوتك"})
    return {"items": items,
            "secure_input": ["لا ترسل أي مفتاح أو كلمة مرور في الدردشة أبدًا.",
                             "ضع المفاتيح في ملف بيئة على جهازك خارج GitHub وقيّد صلاحياته (chmod 600 في Termux/Linux).",
                             "أعد تشغيل نعناع بعد التعديل ثم اضغط اختبار المكون؛ لا اتصال قبل نجاح الاختبار."],
            "env_file_example": "~/.naanaa.env  (خارج مجلد المستودع)"}

# ---------------- خادم دائم / نفق HTTPS ----------------
def hosting_options():
    return {"options": [
        {"id": "tailscale", "name": "Tailscale — شبكة خاصة بين أجهزتك وفريقك", "cost": "مجاني للاستخدام الشخصي غالبًا",
         "best_for": "الأأمن: لا رابط عام، كل جهاز يدخل بحسابه", "needs": "تثبيت Tailscale على الخادم وكل جهاز ودعوة الفريق",
         "steps": ["ثبّت Tailscale على جهاز الخادم (Windows/الهاتف) وسجل بنفسك",
                   "فعّله على بقية الأجهزة وادعُ الفريق من لوحة Tailscale",
                   "افتح نعناع بعنوان Tailscale الخاص + المنفذ 8765"]},
        {"id": "cloudflare_tunnel", "name": "Cloudflare Tunnel — رابط HTTPS عام لخادمك الحالي", "cost": "مجاني",
         "best_for": "رابط يفتح من أي مكان وWebhook واتساب/Canva", "needs": "حساب Cloudflare ونطاق أو نفق سريع تجريبي",
         "steps": ["ثبّت cloudflared على جهاز الخادم", "شغّل نفقًا إلى localhost:8765",
                   "استخدم رابط HTTPS في Webhook وRedirect URI", "لا تنشر الرابط علنًا؛ الدخول ببريدك كما اخترت"]},
        {"id": "windows_always_on", "name": "Windows دائم التشغيل في البيت/المكتب", "cost": "كهرباء الجهاز فقط",
         "best_for": "Ollama/Qwen وPiper والمتصفح الكامل", "needs": "جهاز يبقى يعمل وإنترنت ثابت",
         "steps": ["شغّل install.bat مرة واحدة", "فعّل بدء التشغيل مع Windows", "اربطه بـ Tailscale أو Cloudflare Tunnel"]},
        {"id": "oracle_free", "name": "Oracle Cloud Always Free — خادم دائم", "cost": "مجاني مشروط",
         "best_for": "خادم لا ينام دون جهازك", "needs": "حساب وبطاقة تحقق غالبًا وتوفر سعة في المنطقة",
         "steps": ["أنشئ الحساب بنفسك إن قبلت شرط البطاقة", "أنشئ خادمًا وانسخ نعناع إليه",
                   "فعّل HTTPS ونفقًا أو نطاقًا", "لا تسجيل ولا شراء من نعناع دون قرارك"]},
        {"id": "vps_paid", "name": "خادم VPS مدفوع (أمريكي أو قريب)", "cost": "شهري حسب المزود",
         "best_for": "ثبات ومتصفح دائم ودعم", "needs": "قرارك على المزود والسعر أولًا",
         "steps": ["اختر المزود والسعر بنفسك", "ثبّت نعناع وHTTPS", "انسخ البيانات المشفرة فقط"]},
        {"id": "phone_termux", "name": "الهاتف نفسه عبر Termux", "cost": "مجاني",
         "best_for": "البدء الآن دون أي حساب", "needs": "Termux يعمل ولا يغلقه أندرويد قسرًا",
         "steps": ["أمر التثبيت مرة واحدة", "ثبّت APK وامنح الصلاحيات", "التحديثات تلقائية بعدها"]},
    ], "honesty": "لا حساب ولا شراء ولا تسجيل من نعناع؛ الخيارات والخطوات فقط، والقرار والتنفيذ بحسابك."}

def invite_plan():
    return {"steps": ["من S22 Ultra القائد افتح الأجهزة والفريق واضغط إنشاء دعوة.",
                      "أرسل رمز الدعوة داخل نعناع فقط لجهازك الثاني أو عضو فريقك.",
                      "يثبّت العضو التطبيق ويدخل ببريده ورمز الدعوة مرة واحدة ويمنح الصلاحيات بنفسه.",
                      "يظهر جهازه عندك: تصفح ضمن الممنوح، فلاتر واختصارات، تقييد أو طرد في أي وقت."],
            "honesty": "لا رؤية لجهاز عضو قبل تثبيته ومنحه الصلاحيات بنفسه، والمشاركة داخل نعناع فقط."}

def power_status():
    return {"termux": termux_status(), "setup": setup_plan(), "hosting": hosting_options(),
            "invite": invite_plan(),
            "search": {"ready": True, "detail": "بحث ويب حقيقي بمصادر دون مفتاح، ومزود مخصص اختياري من البيئة."},
            "code": {"languages": ["python", "javascript", "bash"],
                     "detail": "كتابة وتشغيل واختبار أكواد مشروعة مباشرة بموافقة التشغيل؛ الضار مرفوض."}}
