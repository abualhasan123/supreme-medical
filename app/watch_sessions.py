"""مشاهدة تيك توك/يوتيوب داخل نعناع وجلسات أدوات المساعد.
تسجيل الدخول يقوم به أبو الحسن بنفسه في المتصفح الرسمي؛ لا كلمات مرور ولا كوكيز في الكود أو GitHub.
تقليل الإعلانات بطرق مشروعة فقط داخل متصفح نعناع، دون تجاوز حماية المنصات."""
import json, os, re, shutil, time, urllib.parse
from pathlib import Path
import connectors

def now(): return int(time.time())
PLATFORMS={
 "tiktok":{"name":"تيك توك","home":"https://www.tiktok.com/","login":"https://www.tiktok.com/login",
   "embed":"https://www.tiktok.com/embed/v2/{id}","env":"NAANAA_TIKTOK_TOKEN"},
 "youtube":{"name":"يوتيوب","home":"https://www.youtube.com/","login":"https://accounts.google.com/ServiceLogin?service=youtube",
   "embed":"https://www.youtube-nocookie.com/embed/{id}","env":"NAANAA_YOUTUBE_TOKEN"},
}
AD_POLICY={
 "allowed":["استخدام اشتراك المنصة الرسمي الخالي من الإعلانات إن اخترته (مثل YouTube Premium) بحسابك",
            "تخطي/كتم الإعلان عندما تتيح المنصة ذلك رسميًا",
            "إعدادات خصوصية وتتبع المتصفح المشروعة وتقليل التتبع عبر المواقع",
            "فتح الروابط الرسمية داخل نعناع بدل التطبيق، مع بقاء إعلانات المنصة كما هي"],
 "not_claimed":"لا نلغي إعلانات تطبيقات تيك توك/يوتيوب الرسمية، ولا نتجاوز حماية المنصات أو شروطها، ولا نعد بمشاهدة خالية تمامًا من الإعلانات دون اشتراك رسمي.",
}

def _state_path(data): return Path(data)/"watch_sessions.json"
def _load(data):
    p=_state_path(data)
    if not p.exists(): return {}
    try: return json.loads(p.read_text(encoding="utf-8"))
    except Exception: return {}
def _save(data,state):
    p=_state_path(data); p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(state,ensure_ascii=False,indent=1),encoding="utf-8")
    try: os.chmod(p,0o600)
    except Exception: pass

def status(data):
    state=_load(data); browser=connectors.browser_status(); out=[]
    for pid,meta in PLATFORMS.items():
        saved=state.get(pid,{})
        profile=Path(data)/"browser-profiles"/pid
        out.append({"id":pid,"name":meta["name"],"home":meta["home"],"login_url":meta["login"],
          "profile_dir":str(profile),"profile_exists":profile.exists(),
          "signed_in_self":bool(saved.get("signed_in_self")),"marked_at":saved.get("marked_at",0),
          "api_token_configured":bool(os.environ.get(meta["env"],"").strip()),
          "state":("سجلتَ أنك سجلت دخولك بنفسك؛ الجلسة في ملف متصفح الجهاز" if saved.get("signed_in_self")
                   else "افتح تسجيل الدخول الرسمي وسجل بنفسك، ثم علّم الجلسة محفوظة")})
    return {"platforms":out,"browser":browser,"ad_policy":AD_POLICY,
            "assistant_sessions":assistant_sessions(data),
            "honesty":"الجلسات تحفظ في ملف متصفح هذا الجهاز فقط؛ لا كلمات مرور ولا كوكيز في الكود أو GitHub، ولا نسخ جلسات المساعد السرية."}

def mark_session(data,platform,signed_in=True):
    if platform not in PLATFORMS: return {"ok":False,"detail":"منصة غير معروفة."}
    state=_load(data); profile=Path(data)/"browser-profiles"/platform
    profile.mkdir(parents=True,exist_ok=True)
    state[platform]={"signed_in_self":bool(signed_in),"marked_at":now() if signed_in else 0}
    _save(data,state)
    return {"ok":True,"platform":platform,"signed_in_self":bool(signed_in),
            "detail":("حُفظت علامة الجلسة على الجهاز. تسجيل الدخول نفسه تم بيدك في المتصفح الرسمي." if signed_in
                      else "أُلغيت علامة الجلسة؛ سجل خروجك أيضًا من المنصة إن أردت.")}

def open_watch(data,platform,url=""):
    if platform not in PLATFORMS: return {"ok":False,"detail":"منصة غير معروفة."}
    meta=PLATFORMS[platform]; url=str(url or "").strip()
    embed=""
    if url:
        if not re.match(r"^https?://",url): return {"ok":False,"detail":"يلزم رابط رسمي صحيح."}
        host=urllib.parse.urlparse(url).netloc.lower()
        allowed=("tiktok.com",) if platform=="tiktok" else ("youtube.com","youtu.be")
        if not any(host==a or host.endswith("."+a) for a in allowed):
            return {"ok":False,"detail":"الرابط ليس من المنصة الرسمية المختارة."}
        if platform=="youtube":
            q=urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            vid=(q.get("v") or [""])[0] or (url.rstrip("/").split("/")[-1] if "youtu.be" in host else "")
            if re.fullmatch(r"[A-Za-z0-9_-]{6,20}",vid or ""): embed=meta["embed"].format(id=vid)
        else:
            m=re.search(r"/video/(\d+)",url)
            if m: embed=meta["embed"].format(id=m.group(1))
    return {"ok":True,"platform":platform,"url":url or meta["home"],"embed_url":embed,
            "detail":"يفتح داخل نعناع/متصفحه بجلسة الجهاز. الإعلانات تبقى حسب المنصة واشتراكك الرسمي."}

def assistant_sessions(data):
    """حالة جلسات/موصلات المساعد القابلة للعمل رسميًا، دون نسخ أي سر."""
    items=[]
    for x in connectors.registry(data):
        items.append({"id":x["id"],"name":x["name"],"category":x["category"],
          "configured":x["configured"],"state":x["state"],
          "approval":"موافقة أبو الحسن قبل إرسال/نشر/شراء/حذف"})
    canva=connectors.canva_status(data)
    return {"connectors":items,"canva_connected":canva["connected"],
            "note":"يعمل الوكيل مباشرة بالموصلات الرسمية المهيأة والمختبرة فقط؛ جلسات المساعد السرية وكلمات المرور لا تُنسخ."}
