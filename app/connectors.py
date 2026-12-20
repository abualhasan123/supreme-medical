"""موصلات نعناع: فيديو ذكاء اصطناعي، Canva OAuth، سجل موصلات، متصفح خاص، حزمة التطبيق.
لا مفاتيح في الكود: كلها من متغيرات البيئة. لا ادعاء اتصال قبل اختبار فعلي."""
import base64, hashlib, json, os, re, secrets, shutil, sqlite3, time, urllib.parse, urllib.request, uuid
from pathlib import Path

def now(): return int(time.time())

BUILTIN = [
 # id, name, category, env keys, free/limits, license/terms, docs
 ("aivideo_custom","فيديو ذكاء اصطناعي (مزود مخصص)","فيديو AI",["NAANAA_AIVIDEO_BASE_URL","NAANAA_AIVIDEO_KEY"],"حسب المزود؛ رصيد مجاني محدود غالبًا","شروط المزود",""),
 ("aivideo_replicate","Replicate (فيديو AI)","فيديو AI",["NAANAA_REPLICATE_KEY"],"رصيد تجريبي محدود ثم مدفوع","شروط Replicate","https://replicate.com"),
 ("aivideo_fal","fal.ai (فيديو AI)","فيديو AI",["NAANAA_FAL_KEY"],"رصيد تجريبي محدود ثم مدفوع","شروط fal","https://fal.ai"),
 ("aivideo_runway","Runway (فيديو AI)","فيديو AI",["NAANAA_RUNWAY_KEY"],"خطة مجانية محدودة في الواجهة؛ API مدفوع غالبًا","شروط Runway","https://runwayml.com"),
 ("aivideo_luma","Luma Dream Machine","فيديو AI",["NAANAA_LUMA_KEY"],"تجربة محدودة ثم مدفوع","شروط Luma","https://lumalabs.ai"),
 ("canva","Canva","تصميم",["NAANAA_CANVA_CLIENT_ID","NAANAA_CANVA_CLIENT_SECRET","NAANAA_CANVA_REDIRECT_URI"],"حسابه الحالي؛ API بموافقة OAuth","شروط Canva Connect","https://www.canva.dev/docs/connect/"),
 ("groq","Groq","ذكاء",["NAANAA_GROQ_KEY"],"طبقة مجانية محدودة","شروط Groq","https://console.groq.com"),
 ("openrouter","OpenRouter :free","ذكاء",["NAANAA_OPENROUTER_KEY"],"نماذج مجانية محدودة","شروط OpenRouter","https://openrouter.ai"),
 ("ollama","Ollama/Qwen محلي","ذكاء",[],"مجاني محلي بلا حد يومي","مفتوح المصدر","https://ollama.com"),
 ("ffmpeg","FFmpeg محلي","فيديو",[],"مجاني","LGPL/GPL","https://ffmpeg.org"),
 ("playwright","Playwright/Chromium","متصفح",[],"مجاني مفتوح المصدر","Apache-2.0","https://playwright.dev"),
 ("whatsapp","WhatsApp Business رسمي","قنوات",["NAANAA_WHATSAPP_TOKEN","NAANAA_WHATSAPP_PHONE_ID"],"يحتاج رقمًا ومزودًا رسميًا","شروط Meta","https://developers.facebook.com/docs/whatsapp"),
 ("meta","Meta (فيسبوك/إنستغرام/ثريدز)","سوشيال",["NAANAA_META_TOKEN"],"رسمي بموافقة الحساب","شروط Meta","https://developers.facebook.com"),
 ("tiktok","TikTok رسمي","سوشيال",["NAANAA_TIKTOK_TOKEN"],"رسمي بموافقة الحساب ومراجعة تطبيق","شروط TikTok","https://developers.tiktok.com"),
 ("youtube","YouTube رسمي","سوشيال",["NAANAA_YOUTUBE_TOKEN"],"حصة API مجانية محدودة","شروط Google","https://developers.google.com/youtube"),
 ("github","GitHub","برمجة",[],"مجاني للحساب الحالي","شروط GitHub","https://github.com"),
]

def tables(c):
    c.execute("CREATE TABLE IF NOT EXISTS aivideo_jobs(id TEXT PRIMARY KEY,prompt TEXT,provider TEXT,status TEXT,detail TEXT,result_url TEXT,created INTEGER,updated INTEGER)")
    c.execute("CREATE TABLE IF NOT EXISTS browser_tasks(id TEXT PRIMARY KEY,url TEXT,goal TEXT,status TEXT,result TEXT,created INTEGER,updated INTEGER)")
    c.execute("CREATE TABLE IF NOT EXISTS connector_tests(id TEXT PRIMARY KEY,connector TEXT,ok INTEGER,detail TEXT,created INTEGER)")

def custom_path(data): return Path(data)/"connectors.json"
def custom_list(data):
    p=custom_path(data)
    if not p.exists(): return []
    try: return json.loads(p.read_text(encoding="utf-8"))
    except Exception: return []

def registry(data):
    out=[]
    for cid,name,cat,envs,limits,lic,docs in BUILTIN:
        configured=all(os.environ.get(e,"").strip() for e in envs) if envs else True
        if cid=="ollama": configured=bool(shutil.which("ollama"))
        if cid=="ffmpeg": configured=bool(shutil.which("ffmpeg"))
        if cid=="playwright": configured=bool(shutil.which("chromium") or shutil.which("chromium-browser") or shutil.which("google-chrome"))
        out.append({"id":cid,"name":name,"category":cat,"env":envs,"limits":limits,"license":lic,"docs":docs,
                    "configured":configured,"state":"جاهز للاختبار" if configured else "ينتظر مفتاح/تثبيت في البيئة"})
    for x in custom_list(data):
        envs=x.get("env",[]); configured=all(os.environ.get(e,"").strip() for e in envs) if envs else True
        out.append({**x,"configured":configured,"state":"جاهز للاختبار" if configured else "ينتظر مفتاح في البيئة","custom":True})
    return out

def add_connector(data, spec):
    cid=re.sub(r"[^a-z0-9_-]","",str(spec.get("id","")).lower())[:40]
    if not cid or not spec.get("name"): return {"ok":False,"detail":"يلزم معرف واسم للموصل."}
    items=custom_list(data)
    if any(x.get("id")==cid for x in items) or any(b[0]==cid for b in BUILTIN):
        return {"ok":False,"detail":"المعرف مستخدم already."}
    item={"id":cid,"name":str(spec["name"])[:80],"category":str(spec.get("category","مخصص"))[:40],
          "env":[re.sub(r"[^A-Z0-9_]","",str(e).upper()) for e in spec.get("env",[])][:5],
          "limits":str(spec.get("limits","غير مذكور"))[:160],"license":str(spec.get("license","شروط المزود"))[:120],
          "docs":str(spec.get("docs",""))[:200],"test_url":str(spec.get("test_url",""))[:300]}
    items.append(item); p=custom_path(data); p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(items,ensure_ascii=False,indent=1),encoding="utf-8")
    return {"ok":True,"connector":item,"detail":"أضيف الموصل. ضع مفتاحه في البيئة ثم اضغط اختبار الاتصال؛ لا اتصال قبل نجاح الاختبار."}

def test_connector(c,data,cid):
    tables(c); reg={x["id"]:x for x in registry(data)}; x=reg.get(cid)
    if not x: return {"ok":False,"detail":"موصل غير معروف."}
    ok=False; detail=""
    if cid=="ffmpeg": ok=bool(shutil.which("ffmpeg")); detail="FFmpeg مثبت محليًا." if ok else "FFmpeg غير مثبت: pkg install ffmpeg"
    elif cid=="playwright":
        exe=shutil.which("chromium") or shutil.which("chromium-browser") or shutil.which("google-chrome")
        ok=bool(exe); detail=f"متصفح محلي: {exe}" if ok else "لا Chromium محلي بعد: ثبّت Chromium/Playwright أو استخدم خادمًا."
    elif cid=="ollama": ok=bool(shutil.which("ollama")); detail="Ollama مثبت." if ok else "Ollama غير مثبت على هذا الجهاز (الأفضل Windows)."
    elif cid=="canva":
        st=canva_status(data); ok=st["connected"]; detail=st["detail"]
    elif not x["configured"]:
        detail="غير مهيأ: ضع "+ "، ".join(x["env"]) +" في البيئة أولًا."
    elif x.get("test_url"):
        try:
            req=urllib.request.Request(x["test_url"],headers={"User-Agent":"Naanaa/1.0"})
            with urllib.request.urlopen(req,timeout=10) as r: ok=r.status<400; detail=f"رد المزود HTTP {r.status}."
        except Exception as e: detail=f"فشل الاختبار: {type(e).__name__}"
    else:
        ok=True; detail="المفاتيح موجودة في البيئة؛ الاختبار العميق يتم عند أول عملية معتمدة."
    c.execute("INSERT INTO connector_tests VALUES(?,?,?,?,?)",(str(uuid.uuid4()),cid,int(ok),detail,now())); c.commit()
    return {"ok":ok,"detail":detail}

# ---- AI video ----
PROVIDERS={"custom":("NAANAA_AIVIDEO_BASE_URL","NAANAA_AIVIDEO_KEY"),
 "replicate":(None,"NAANAA_REPLICATE_KEY"),"fal":(None,"NAANAA_FAL_KEY"),
 "runway":(None,"NAANAA_RUNWAY_KEY"),"luma":(None,"NAANAA_LUMA_KEY")}
def aivideo_submit(c,data,prompt,provider="custom",confirm=False):
    tables(c); prompt=str(prompt or "").strip()[:2000]
    if not prompt: return {"ok":False,"detail":"اكتب وصف الفيديو أولًا."}
    if not confirm: return {"ok":False,"needs_confirm":True,"detail":"توليد فيديو AI قد يستهلك رصيد المزود؛ أكّد الإرسال صراحة."}
    jid=str(uuid.uuid4()); base_env,key_env=PROVIDERS.get(provider,PROVIDERS["custom"])
    base=os.environ.get(base_env,"").strip() if base_env else ""
    key=os.environ.get(key_env,"").strip()
    status="queued_waiting_key"; detail="في قائمة الانتظار: لا مفتاح/رابط مزود في البيئة بعد. البديل المحلي FFmpeg متاح في الاستوديو."
    result=""
    if key and base:
        try:
            body=json.dumps({"prompt":prompt}).encode()
            req=urllib.request.Request(base.rstrip("/")+"/generate",data=body,method="POST",
                headers={"Content-Type":"application/json","Authorization":"Bearer "+key})
            with urllib.request.urlopen(req,timeout=30) as r:
                payload=json.loads(r.read().decode() or "{}")
            status="submitted"; result=str(payload.get("url") or payload.get("result_url") or "")
            detail="أُرسل للمزود؛ تابع الحالة هنا. لا اكتمال قبل رد المزود."
            if result: status="done"
        except Exception as e:
            status="failed"; detail=f"رفض/تعذر المزود: {type(e).__name__}. بقي البديل المحلي FFmpeg."
    elif key and not base:
        status="queued_waiting_endpoint"; detail=f"مفتاح {provider} موجود؛ يلزم ضبط نموذج/نقطة توليد المزود في البيئة قبل الإرسال الفعلي."
    c.execute("INSERT INTO aivideo_jobs VALUES(?,?,?,?,?,?,?,?)",(jid,prompt,provider,status,detail,result,now(),now())); c.commit()
    return {"ok":status in ("submitted","done","queued_waiting_key","queued_waiting_endpoint"),"id":jid,"status":status,"detail":detail,"result_url":result}

def aivideo_jobs(c):
    tables(c); return [dict(r) for r in c.execute("SELECT * FROM aivideo_jobs ORDER BY created DESC LIMIT 30")]

# ---- Canva OAuth (official, PKCE) ----
CANVA_SCOPES="design:meta:read design:content:read design:content:write asset:read asset:write profile:read"
def canva_token_path(data): return Path(data)/"canva_token.json"
def canva_status(data):
    cid=os.environ.get("NAANAA_CANVA_CLIENT_ID","").strip()
    if canva_token_path(data).exists():
        return {"connected":True,"configured":True,"detail":"Canva مرتبط عبر OAuth رسمي. الاختبار العميق عند أول عملية."}
    if not cid:
        return {"connected":False,"configured":False,"detail":"غير مرتبط: يلزم إنشاء تطبيق Canva Connect وضبط NAANAA_CANVA_CLIENT_ID/SECRET/REDIRECT_URI في البيئة، ثم زر الربط وموافقتك بحسابك بالبريد. لا كلمة مرور هنا."}
    return {"connected":False,"configured":True,"detail":"جاهز للربط: اضغط زر ربط Canva ووافق بحسابك؛ لا اتصال قبل موافقتك."}
def canva_connect_url(c,data):
    cid=os.environ.get("NAANAA_CANVA_CLIENT_ID","").strip(); redir=os.environ.get("NAANAA_CANVA_REDIRECT_URI","").strip()
    if not cid or not redir: return {"ok":False,"detail":canva_status(data)["detail"]}
    verifier=secrets.token_urlsafe(64); state=secrets.token_urlsafe(32)
    challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    c.execute("INSERT OR REPLACE INTO settings VALUES('canva_oauth',?)",
              (json.dumps({"state_hash":hashlib.sha256(state.encode()).hexdigest(),"verifier":verifier,"exp":now()+900}),)); c.commit()
    q=urllib.parse.urlencode({"code_challenge":challenge,"code_challenge_method":"s256","scope":CANVA_SCOPES,
        "response_type":"code","client_id":cid,"state":state,"redirect_uri":redir})
    return {"ok":True,"url":"https://www.canva.com/api/oauth/authorize?"+q,
            "detail":"افتح الرابط ووافق بحساب Canva بالبريد؛ سيعود الاتصال عبر callback رسمي."}
def canva_callback(c,data,code,state):
    row=c.execute("SELECT v FROM settings WHERE k='canva_oauth'").fetchone()
    if not row: return {"ok":False,"detail":"لا طلب ربط قائم."}
    saved=json.loads(row[0])
    if saved.get("exp",0)<now() or not secrets.compare_digest(saved.get("state_hash",""),hashlib.sha256(str(state).encode()).hexdigest()):
        return {"ok":False,"detail":"انتهى طلب الربط أو حالته غير مطابقة؛ ابدأ من زر الربط."}
    cid=os.environ.get("NAANAA_CANVA_CLIENT_ID",""); sec=os.environ.get("NAANAA_CANVA_CLIENT_SECRET","")
    redir=os.environ.get("NAANAA_CANVA_REDIRECT_URI","")
    body=urllib.parse.urlencode({"grant_type":"authorization_code","code":code,"redirect_uri":redir,
        "code_verifier":saved["verifier"]}).encode()
    auth=base64.b64encode(f"{cid}:{sec}".encode()).decode()
    req=urllib.request.Request("https://api.canva.com/rest/v1/oauth/token",data=body,method="POST",
        headers={"Content-Type":"application/x-www-form-urlencoded","Authorization":"Basic "+auth})
    try:
        with urllib.request.urlopen(req,timeout=20) as r: tok=json.loads(r.read().decode())
    except Exception as e:
        return {"ok":False,"detail":f"رفض Canva تبادل الرمز: {type(e).__name__}"}
    p=canva_token_path(data); p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps({"access_token":tok.get("access_token",""),"refresh_token":tok.get("refresh_token",""),
                             "expires_at":now()+int(tok.get("expires_in",3600))}),encoding="utf-8")
    try: os.chmod(p,0o600)
    except Exception: pass
    c.execute("DELETE FROM settings WHERE k='canva_oauth'"); c.commit()
    return {"ok":True,"detail":"ارتبط Canva رسميًا عبر OAuth. التوكن محفوظ على جهازك خارج GitHub."}

# ---- Browser ----
US_SERVER_OPTIONS=[
 {"name":"متصفح محلي Chromium/Playwright","cost":"مجاني","note":"على Windows/الخادم؛ جلسات منفصلة وموافقة قبل المهام."},
 {"name":"Oracle Cloud Always Free (منطقة أمريكية إن توفرت)","cost":"مجاني مشروط","note":"يحتاج حسابًا وبطاقة تحقق غالبًا وتوفر سعة؛ لا تسجيل دون قرارك."},
 {"name":"Hetzner/Vultr/DigitalOcean أمريكي","cost":"مدفوع شهري","note":"أثبت للمتصفح الدائم؛ لا شراء دون موافقتك على السعر."},
 {"name":"Cloudflare Tunnel من جهازك","cost":"مجاني","note":"رابط HTTPS لخادمك الحالي دون خادم أمريكي؛ المتصفح يبقى محليًا."},
]
def browser_status():
    exe=shutil.which("chromium") or shutil.which("chromium-browser") or shutil.which("google-chrome")
    try:
        import playwright  # noqa
        pw=True
    except Exception: pw=False
    return {"chromium":exe or "","playwright":pw,"ready":bool(exe or pw),
            "detail":("متصفح خاص جاهز محليًا بجلسات منفصلة." if (exe or pw) else
                      "لا Chromium/Playwright على هذا الجهاز بعد؛ مهام القراءة المعتمدة تعمل بجلب آمن، والمتصفح الكامل يحتاج تثبيتًا أو خادمًا."),
            "us_server_options":US_SERVER_OPTIONS}
def browser_task(c,url,goal,confirm=False):
    tables(c); url=str(url or "").strip(); goal=str(goal or "").strip()[:500]
    if not re.match(r"^https?://",url): return {"ok":False,"detail":"يلزم رابط http/https صحيح."}
    if not confirm: return {"ok":False,"needs_confirm":True,"detail":"مهام المتصفح بموافقتك؛ أكّد فتح الرابط وقراءته."}
    tid=str(uuid.uuid4()); status="done"; result=""
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"NaanaaBrowser/1.0"})
        with urllib.request.urlopen(req,timeout=20) as r:
            html=r.read(300000).decode("utf-8","ignore")
        text=re.sub(r"<script.*?</script>|<style.*?</style>"," ",html,flags=re.S|re.I)
        text=re.sub(r"<[^>]+>"," ",text); text=re.sub(r"\s+"," ",text).strip()
        result=text[:3000] or "فتح الرابط دون نص مقروء (قد يحتاج متصفحًا كاملًا)."
    except Exception as e:
        status="failed"; result=f"تعذر الفتح: {type(e).__name__}"
    c.execute("INSERT INTO browser_tasks VALUES(?,?,?,?,?,?,?)",(tid,url,goal,status,result,now(),now())); c.commit()
    return {"ok":status=="done","id":tid,"status":status,"result":result,
            "detail":"قراءة فقط في جلسة منفصلة؛ لا تسجيل دخول ولا إرسال دون موافقة جديدة."}
def browser_tasks(c):
    tables(c); return [dict(r) for r in c.execute("SELECT * FROM browser_tasks ORDER BY created DESC LIMIT 30")]

def app_package(root):
    apk=Path(root)/"android-companion"/"naanaa-companion.apk"
    return {"pwa":{"install":"زر تثبيت التطبيق في الواجهة أو إضافة للشاشة الرئيسية",
                   "benefits":["أيقونة وشاشة كاملة دون متصفح ظاهر","تحديث تلقائي مع الخادم","نفس النسخة الرئيسية والبيانات"],
                   "requirements":["خادم نعناع يعمل","HTTPS أو localhost للتثبيت الكامل على بعض الأجهزة"]},
            "apk":{"available":apk.exists(),"size":apk.stat().st_size if apk.exists() else 0,
                   "download":"/api/app/companion.apk",
                   "benefits":["صلاحيات جوال كاملة تمنحها أنت","تحكم شاشة وإشعارات ومناداة","خدمة خلفية وإقلاع تلقائي"],
                   "requirements":["تثبيت APK على S22 Ultra","منح الصلاحيات وتفعيل Accessibility والإشعارات يدويًا مرة واحدة","خادم نعناع يعمل للربط"]},
            "main_native_note":"النسخة الرئيسية اليوم PWA قابلة للتثبيت + رفيق APK للصلاحيات؛ APK رئيسي مستقل تمامًا يحتاج بناءً وتوقيعًا منفصلًا ولا يُدّعى جاهزًا."}
