#!/usr/bin/env python3
"""Naanaa local server: Python stdlib + SQLite. No paid dependencies."""
import base64, hashlib, re, hmac, json, mimetypes, os, secrets, sqlite3, struct, subprocess, time, uuid, zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import naanaa_core as core
import phone_companion as phone
import studio
import connectors
import vault
import marketing_team
import watch_sessions
import power_tools
import toolbox
import family_site
import generation
import prospect_preview
import complete_tools

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
DATA = Path(os.environ.get("NAANAA_DATA", ROOT / "data"))
DB_PATH = DATA / "naanaa.db"
UPLOADS = DATA / "uploads"
ALLOWED_EMAIL = os.environ.get("NAANAA_EMAIL", "").strip().lower()
INBOX_CODE = os.environ.get("NAANAA_INBOX_CODE", "")
MAX_BODY = 24 * 1024 * 1024


UI_VERSION = "2026.12.21-5"
def _png_icon(size):
    """Deterministic PNG icon (stdlib only): dark-green field, gold ring, mint leaf.
    Generated in code because binary assets cannot ride the GitHub snapshot push;
    a missing icon file silently breaks Chrome installability."""
    rows=[]
    c=size/2
    for y in range(size):
        row=bytearray([0])
        for x in range(size):
            dx,dy=(x-c)/c,(y-c)/c
            d=(dx*dx+dy*dy)**0.5
            # leaf: rotated ellipse
            u=(dx+dy)*0.7071; v=(dx-dy)*0.7071
            leaf=((u/0.62)**2+(v/0.30)**2)<1 and u>-0.62
            vein=leaf and abs(v)<0.035
            if vein: r,g,b=11,46,28
            elif leaf: r,g,b=57,255,136
            elif 0.80<d<0.92: r,g,b=242,201,76
            else: r,g,b=11,46,28
            row+=bytes((r,g,b,255))
        rows.append(bytes(row))
    raw=b"".join(rows)
    def chunk(t,data):
        return struct.pack(">I",len(data))+t+data+struct.pack(">I",zlib.crc32(t+data)&0xffffffff)
    ihdr=struct.pack(">IIBBBBB",size,size,8,6,0,0,0)
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",ihdr)+chunk(b"IDAT",zlib.compress(raw,6))+chunk(b"IEND",b"")
_ICON_CACHE={}
def icon_png(size):
    if size not in _ICON_CACHE: _ICON_CACHE[size]=_png_icon(size)
    return _ICON_CACHE[size]

def now(): return int(time.time())
def app_version():
    try: return subprocess.run(["git","-C",str(ROOT.parent),"rev-parse","--short","HEAD"],capture_output=True,text=True,timeout=3).stdout.strip() or "local"
    except Exception: return "local"
def update_log():
    try: return json.loads((DATA/"update-log.json").read_text(encoding="utf-8"))[-30:]
    except Exception: return []
def digest(v): return hashlib.sha256(v.encode()).hexdigest()
def code_hash(code, salt=None):
    salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", code.encode(), bytes.fromhex(salt), 200_000)
    return salt, dk.hex()

def analyze(text, kind="text", revision="", learning=None):
    return core.analysis_with_outputs(text, kind, revision, learning)

def learning_list(c):
    try: return [r["body"] for r in c.execute("SELECT body FROM learning WHERE COALESCE(status,'saved')='saved' ORDER BY updated DESC LIMIT 20")]
    except Exception: return []

def remember(c, body, device="agent"):
    body=str(body).strip()[:2000]
    if not body: return
    if c.execute("SELECT 1 FROM learning WHERE body=?",(body,)).fetchone(): return
    c.execute("INSERT INTO learning(id,body,device_id,created,updated,status) VALUES(?,?,?,?,?,'saved')",
              (str(uuid.uuid4()),body,device,now(),now()))

def devlog(c, kind, detail):
    detail=str(detail or "").strip()
    if not detail: return
    c.execute("INSERT INTO dev_log(id,kind,detail,created) VALUES(?,?,?,?)",
              (str(uuid.uuid4()),kind,detail[:2000],now()))

def phone_log(c, action, detail, ok):
    c.execute("INSERT INTO phone_log(id,action,detail,ok,created) VALUES(?,?,?,?,?)",
              (str(uuid.uuid4()),action,str(detail)[:1000],1 if ok else 0,now()))

def leader_log(c,action,detail):
    c.execute("INSERT INTO leader_log(id,action,detail,created) VALUES(?,?,?,?)",(str(uuid.uuid4()),action,str(detail)[:1000],now()))
def device_public(r):
    d=dict(r); d.pop("leader_hash",None); d.pop("fingerprint",None)
    try: d["permissions"]=json.loads(d.get("permissions") or "{}")
    except Exception: d["permissions"]={}
    d["online"]=bool(d.get("last_seen") and now()-d["last_seen"]<120)
    return d
def ingest_content(c,device_id,items):
    n=0
    for it in (items or [])[:200]:
        if not isinstance(it,dict): continue
        kind=str(it.get("kind","media"))[:30]
        if kind not in ("photo","video","media","call","notification","whatsapp","file","shortcut"): kind="media"
        title=str(it.get("title",""))[:300]; uri=str(it.get("uri",""))[:1000]
        if not title and not uri: continue
        c.execute("INSERT INTO device_content(id,device_id,kind,title,detail,uri,created,updated) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(device_id,kind,uri,title) DO UPDATE SET detail=excluded.detail,updated=excluded.updated",
                  (str(uuid.uuid4()),device_id,kind,title,str(it.get("detail",""))[:1000],uri,now(),now())); n+=1
    return n
def wake_word(c):
    r=c.execute("SELECT v FROM settings WHERE k='wake_word'").fetchone()
    return (r[0] if r and r[0] else os.environ.get("NAANAA_WAKE_WORD","").strip() or phone.DEFAULT_WAKE)

APK_URL="https://github.com/abualhasan123/supreme-medical/releases/download/naanaa-companion/naanaa-companion.apk"
def companion_status(c):
    r=c.execute("SELECT v FROM settings WHERE k='companion_last_seen'").fetchone()
    last=int(r[0]) if r and r[0] else 0
    connected=bool(last and now()-last<30)
    pr=c.execute("SELECT v FROM settings WHERE k='companion_permissions'").fetchone()
    try: perms=json.loads(pr[0]) if pr and pr[0] else {}
    except Exception: perms={}
    return {"connected":connected,"last_seen":last or None,"permissions":perms,
            "apk_url":APK_URL,
            "pending":c.execute("SELECT COUNT(*) FROM phone_actions WHERE status='pending'").fetchone()[0],
            "state":("رفيق إمكانية الوصول متصل وينفذ الإجراءات المعتمدة" if connected else
                     "ينتظر تثبيت رفيق نعناع (APK) وتفعيل خدمته يدويًا من إعدادات أندرويد ← إمكانية الوصول"),
            "honesty":"تحكم رسمي بموافقتك فقط، ولا تجاوز لقفل الشاشة؛ إن كان الجوال مقفلًا يعود الإجراء محجوبًا."}

def queue_accessibility(c, op, text, confirm):
    if op not in ("back","home","recents","scroll","click_text","type_text","read_screen"):
        return {"ok":False,"error":"bad_op","detail":"إجراء شاشة غير معروف"}
    if not confirm:
        return {"ok":False,"error":"approval_required","detail":"التحكم بالشاشة يحتاج موافقتك الصريحة قبل إدخاله قائمة التنفيذ"}
    aid=str(uuid.uuid4())
    c.execute("INSERT INTO phone_actions(id,op,text,status,created,updated) VALUES(?,?,?,'pending',?,?)",
              (aid,op,str(text or "")[:500],now(),now()))
    phone_log(c,"accessibility:"+op,f"أُدخل قائمة التنفيذ بموافقة أبو الحسن: {op} {str(text or '')[:120]}",True)
    return {"ok":True,"id":aid,"status":"pending",
            "detail":"في قائمة تنفيذ الرفيق؛ ينفذ عند اتصاله والجوال مفتوح، وإلا يبقى معلقًا بصدق"}

def run_phone_command(c, text, confirm):
    parsed=phone.parse_command(text)
    if not parsed:
        return {"ok":False,"error":"not_understood","detail":"لم أفهمه كأمر جوال. جرّب: افتح يوتيوب / البطارية / موقعي / نبهني بكذا"}
    action,params=parsed
    if action=="accessibility":
        out=queue_accessibility(c,params.get("op"),params.get("text",""),confirm)
        out["action"]=action; return out
    out=phone.execute(action,params,confirm=confirm,out_dir=UPLOADS)
    phone_log(c,action,out.get("detail",""),bool(out.get("ok")))
    return out

def propose_tools(c, category):
    wanted={"فيديو":["ffmpeg"],"صوت":["faster-whisper"],"طلب عام":["ollama-qwen"]}
    for tid in wanted.get(category,[]):
        spec=core.TOOL_CATALOG.get(tid)
        if not spec: continue
        if c.execute("SELECT 1 FROM tool_proposals WHERE tool_id=? AND status IN ('proposed','approved','installed')",(tid,)).fetchone(): continue
        installed=any(x["installed"] for x in core.tool_needs_status() if x["id"]==tid)
        if installed: continue
        c.execute("INSERT INTO tool_proposals(id,tool_id,name,why,status,created,updated) VALUES(?,?,?,?,?,?,?)",
                  (str(uuid.uuid4()),tid,spec["name"],spec["why"],"proposed",now(),now()))
        devlog(c,"tool_proposed",f"اقترحت تثبيت {spec['name']}: {spec['why']} — بانتظار موافقة أبو الحسن")

def attach_output_states(c, rows):
    out=[]
    for r in rows:
        d=dict(r)
        try: a=json.loads(d.get("analysis") or "{}")
        except Exception: a={}
        # Regenerate outputs for legacy rows that only had methods.
        if not a.get("outputs"):
            text=d.get("title") or d.get("body") or d.get("transcript") or ""
            if text and d.get("kind")!="audio":
                a=analyze(text,"text",learning=learning_list(c))
        states={}
        entity="task" if "title" in d else "message"
        for st in c.execute("SELECT variant,status,saved,version FROM work_outputs WHERE entity=? AND entity_id=?",(entity,d["id"])):
            states[str(st["variant"])]=dict(st)
        a["output_states"]=states
        d["analysis"]=json.dumps(a,ensure_ascii=False)
        out.append(d)
    return out

def db():
    DATA.mkdir(parents=True, exist_ok=True); UPLOADS.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB_PATH); c.row_factory = sqlite3.Row
    c.executescript("""
    CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT);
    CREATE TABLE IF NOT EXISTS devices(id TEXT PRIMARY KEY,fingerprint TEXT UNIQUE,name TEXT,ua TEXT,leader INTEGER DEFAULT 0,leader_hash TEXT,deleted INTEGER DEFAULT 0,created INTEGER,last_seen INTEGER);
    CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY,email TEXT,device_id TEXT,created INTEGER);
    CREATE TABLE IF NOT EXISTS messages(id TEXT PRIMARY KEY,kind TEXT,body TEXT,file_name TEXT,mime TEXT,device_id TEXT,created INTEGER,updated INTEGER);
    CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY,title TEXT,status TEXT,device_id TEXT,created INTEGER,updated INTEGER);
    CREATE TABLE IF NOT EXISTS learning(id TEXT PRIMARY KEY,body TEXT,device_id TEXT,created INTEGER,updated INTEGER);
    CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT,op_id TEXT UNIQUE,entity TEXT,entity_id TEXT,action TEXT,payload TEXT,device_id TEXT,created INTEGER);
    CREATE TABLE IF NOT EXISTS inbox_sessions(token_hash TEXT PRIMARY KEY,expires INTEGER);
    CREATE TABLE IF NOT EXISTS drafts(id TEXT PRIMARY KEY,platform TEXT,title TEXT,body TEXT,scheduled_at TEXT,status TEXT,created INTEGER,updated INTEGER);
    CREATE TABLE IF NOT EXISTS work_outputs(entity TEXT,entity_id TEXT,variant INTEGER,status TEXT,saved INTEGER DEFAULT 0,version INTEGER DEFAULT 1,updated INTEGER,PRIMARY KEY(entity,entity_id,variant));
    CREATE TABLE IF NOT EXISTS saved_outputs(id TEXT PRIMARY KEY,title TEXT,body TEXT,source TEXT,created INTEGER);
    CREATE TABLE IF NOT EXISTS dev_log(id TEXT PRIMARY KEY,kind TEXT,detail TEXT,created INTEGER);
    CREATE TABLE IF NOT EXISTS tool_proposals(id TEXT PRIMARY KEY,tool_id TEXT,name TEXT,why TEXT,status TEXT,result TEXT,created INTEGER,updated INTEGER);
    CREATE TABLE IF NOT EXISTS phone_actions(id TEXT PRIMARY KEY,op TEXT,text TEXT,status TEXT,detail TEXT,screen_text TEXT,created INTEGER,updated INTEGER);
    CREATE TABLE IF NOT EXISTS phone_log(id TEXT PRIMARY KEY,action TEXT,detail TEXT,ok INTEGER,created INTEGER);
    CREATE TABLE IF NOT EXISTS code_runs(id TEXT PRIMARY KEY,project TEXT,path TEXT,kind TEXT,ok INTEGER,detail TEXT,created INTEGER);
    CREATE TABLE IF NOT EXISTS invites(id TEXT PRIMARY KEY,code_hash TEXT UNIQUE,label TEXT,role TEXT DEFAULT 'team',expires INTEGER,used_by TEXT,created INTEGER);
    CREATE TABLE IF NOT EXISTS device_content(id TEXT PRIMARY KEY,device_id TEXT,kind TEXT,title TEXT,detail TEXT,uri TEXT,created INTEGER,updated INTEGER,UNIQUE(device_id,kind,uri,title));
    CREATE TABLE IF NOT EXISTS leader_log(id TEXT PRIMARY KEY,action TEXT,detail TEXT,created INTEGER);
    CREATE TABLE IF NOT EXISTS device_shortcuts(id TEXT PRIMARY KEY,device_id TEXT,label TEXT,url TEXT,kind TEXT,created INTEGER);
    """)
    for table,cols in {"messages":{"transcript":"TEXT","source":"TEXT","status":"TEXT DEFAULT 'awaiting_approval'","analysis":"TEXT","approved_method":"INTEGER","task_id":"TEXT","duration":"REAL"},"tasks":{"source":"TEXT","result":"TEXT","kind":"TEXT DEFAULT 'text'","message_id":"TEXT","analysis":"TEXT","approved_method":"INTEGER"},"learning":{"status":"TEXT DEFAULT 'saved'"},"devices":{"role":"TEXT DEFAULT 'owner'","restricted":"INTEGER DEFAULT 0","permissions":"TEXT","perms_saved_at":"INTEGER","invite_id":"TEXT","key_hash":"TEXT"}}.items():
        have={r[1] for r in c.execute(f"PRAGMA table_info({table})")}
        for col,typ in cols.items():
            if col not in have: c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")
    for r in c.execute("SELECT id,kind,body FROM messages WHERE analysis IS NULL OR analysis=''").fetchall():
        c.execute("UPDATE messages SET analysis=?,status=COALESCE(status,'awaiting_approval') WHERE id=?",(json.dumps(analyze(r["body"] if r["kind"]=="text" else "",r["kind"]),ensure_ascii=False),r["id"]))
    for r in c.execute("SELECT id,title,kind FROM tasks WHERE analysis IS NULL OR analysis=''").fetchall():
        c.execute("UPDATE tasks SET analysis=?,status=CASE WHEN status IS NULL OR status='new' THEN 'awaiting_approval' ELSE status END WHERE id=?",(json.dumps(analyze(r["title"] if r["kind"]!="audio" else "",r["kind"] or "text"),ensure_ascii=False),r["id"]))
    if INBOX_CODE:
        salt, h = code_hash(INBOX_CODE)
        c.execute("INSERT OR REPLACE INTO settings VALUES('inbox_salt',?)",(salt,))
        c.execute("INSERT OR REPLACE INTO settings VALUES('inbox_hash',?)",(h,))
    c.commit(); return c

def event(c, op_id, entity, eid, action, payload, device):
    c.execute("INSERT OR IGNORE INTO events(op_id,entity,entity_id,action,payload,device_id,created) VALUES(?,?,?,?,?,?,?)",
              (op_id or str(uuid.uuid4()), entity, eid, action, json.dumps(payload, ensure_ascii=False), device, now()))


def direct_chat(c,dev,msg,confirm):
    """Direct text/voice command execution from chat; sensitive only with confirm."""
    t=msg.strip(); low=t
    def out(reply,page=None,action=None,needs=False):
        return {"reply":reply,"provider":"direct","attempts":[],"executed":not needs,
                "needs_approval":needs,"shortcut":{"page":page,"label":action} if page else None,
                "honesty":"نُفذ مباشرة من الدردشة" if not needs else "خطوة حساسة بانتظار موافقتك الصريحة"}
    if t.startswith(("ابحث ","ابحث عن ","بحث ")):
        q=t.split(" ",2)[-1].strip() if t.startswith("ابحث عن") else t.split(" ",1)[-1].strip()
        res=power_tools.web_search(q)
        if not res.get("ok"): return out("تعذر البحث: "+str(res.get("detail","")),"brain","البحث")
        lines=["🔎 نتائج حقيقية من "+res["engine"]+":"]
        for i,x in enumerate(res["results"][:5],1): lines.append(f"{i}. {x['title']}\n{x['url']}\n{x['snippet']}")
        return out("\n".join(lines),"brain","البحث والمصادر")
    if "```" in t and any(w in low for w in ("شغّل","شغل","نفّذ","نفذ","اختبر")):
        m=re.search(r"```(\w*)\n(.*?)```",t,re.S)
        if m:
            lang=m.group(1) or "python"
            res=power_tools.run_code_direct(DATA,lang,m.group(2),confirm=confirm)
            if res.get("needs_confirm"): return out(res["detail"]+" اضغط «موافق ونفّذ».","code","البرمجة",True)
            return out(("✅ نجح التشغيل\n" if res.get("ok") else "تعذر/فشل التشغيل\n")+str(res.get("stdout") or "")+str(res.get("stderr") or res.get("detail") or ""),"code","البرمجة")
    if any(w in low for w in ("تصميم","صمم","إعلان","اعلان")):
        title=re.sub(r"^(نسّق|نسق|استخدم كل الأدوات)[:： ]*","",t)
        title=re.sub(r"^(صمم|صمّم|اعمل|أنشئ|انشئ)\s+(لي\s+)?(تصميم\s+)?(إعلان|اعلان)?\s*","",title).strip() or t
        if "قهوة" in title and len(title)>24: title="إعلان قهوة"
        res=studio.make_design({"title":title[:80],"subtitle":"تصميم محلي من نعناع","footer":"🌿 بصمة نعناع"},UPLOADS)
        r=res.get("result") or {}
        o=out("✅ صممت الإعلان فعليًا محليًا، وهذه النتيجة أمامك في المحادثة. "+str(res.get("honesty") or ""),"studio","الاستوديو")
        o["artifact"]=r; return o
    if low.startswith(("تذكر","احفظ معلومة","تعلم")):
        body=t.split(":",1)[-1].strip() or t
        remember(c,body,dev["id"]); c.commit()
        return out("✅ حفظتها في ذاكرتي المعتمدة، ويمكنك حذفها من التعلم.","learn","التعلم")
    if any(w in low for w in ("الأجهزة","الفريق","النسخ")):
        if not dev["leader"]: return out("الأجهزة والفريق يظهران للقائد فقط.","devices","الأجهزة")
        rows=c.execute("SELECT name,leader,restricted,deleted FROM devices ORDER BY leader DESC,created").fetchall()
        return out("النسخ داخل نعناع:\n"+"\n".join(("👑 " if x["leader"] else "• ")+x["name"]+(" (مقيد)" if x["restricted"] else "")+(" (مطرود)" if x["deleted"] else "") for x in rows),"devices","الأجهزة والفريق")
    if any(w in low for w in ("مهامي","المهام")):
        rows=c.execute("SELECT title,status FROM tasks ORDER BY updated DESC LIMIT 10").fetchall()
        return out("مهامك:\n"+("\n".join("• "+x["title"]+" — "+x["status"] for x in rows) or "لا مهام بعد."),"tasks","المهام")
    if any(w in low for w in ("مسودة","منشور")):
        did=str(uuid.uuid4()); c.execute("INSERT INTO drafts VALUES(?,?,?,?,?,?,?,?)",(did,"tiktok",t[:80],t,"","draft",now(),now())); c.commit()
        return out("✅ حفظت مسودة سوشيال، ولا نشر دون موافقتك.","brain","المسودات")
    if any(w in low for w in ("فيديو","مقطع","ريلز","مونتاج")):
        topic=re.sub(r"^(اصنع|اعمل|أنشئ|انشئ|جهز|صمم)\s+(لي\s+)?(فيديو|مقطع|ريلز)\s*(قصير\s*)?(عن\s+)?","",t).strip() or t
        res=studio.make_video({"topic":topic[:120],"title":topic[:80],"orientation":"vertical"},UPLOADS)
        r=res.get("result") or {}
        o=out("✅ جهزت الفيديو محليًا، وهذه المعاينة والملفات أمامك في المحادثة. "+str(res.get("honesty") or ""),"studio","الاستوديو")
        o["artifact"]=r; return o
    sensitive_words=("ادفع","حوّل مال","حول مال","احذف نهائي","انشر الآن","أرسل للعميل","وقع العقد")
    if any(w in low for w in sensitive_words) and not confirm:
        return out("هذه خطوة حساسة، لم أنفذها بعد. اضغط «موافق ونفّذ» إن أردتها.",None,None,True)
    # default: create analyzed task with 5 outputs, ready in chat/tasks
    tid=str(uuid.uuid4()); analysis_obj=analyze(t,learning=learning_list(c)); aj=json.dumps(analysis_obj,ensure_ascii=False)
    c.execute("INSERT INTO tasks(id,title,status,device_id,created,updated,kind,analysis,source) VALUES(?,?,?,?,?,?,?,?,?)",(tid,t[:500],"awaiting_approval",dev["id"],now(),now(),"text",aj,"chat"))
    propose_tools(c,analysis_obj["category"]); c.commit()
    outs=analysis_obj.get("outputs") or []
    return {"reply":"فهمت وحللت وجهزت "+str(len(outs))+" عروض/طرق جاهزة في الدردشة والمهام.\n"+str(analysis_obj.get("summary","")),
            "provider":"direct","attempts":[],"executed":True,"needs_approval":False,
            "shortcut":{"page":"tasks","label":"المهام والعروض"},"task_id":tid,"analysis":analysis_obj,
            "honesty":"تحليل وتجهيز مباشر؛ التنفيذ الخارجي/الحساس بموافقتك"}

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send_json(self, obj, status=200):
        b=json.dumps(obj,ensure_ascii=False).encode(); self.send_response(status)
        self.send_header("Content-Type","application/json; charset=utf-8"); self.send_header("Content-Length",str(len(b))); self.send_header("Cache-Control","no-cache"); self.end_headers(); self.wfile.write(b)
    def body(self):
        n=int(self.headers.get("Content-Length",0))
        if n>MAX_BODY: raise ValueError("too_large")
        self._raw=self.rfile.read(n) or b"{}"
        return json.loads(self._raw)
    def auth(self,c):
        t=self.headers.get("Authorization","").removeprefix("Bearer ").strip()
        if not t: return None
        r=c.execute("SELECT * FROM sessions WHERE token_hash=?",(digest(t),)).fetchone()
        if not r: return None
        d=c.execute("SELECT * FROM devices WHERE id=? AND deleted=0",(r["device_id"],)).fetchone()
        return (r,d) if d else None
    def require(self,c):
        a=self.auth(c)
        if not a: self.send_json({"error":"unauthorized","message":"انتهت جلسة الدخول. أعد الدخول ببريدك ثم جرّب مجددًا."},401)
        return a
    def do_HEAD(self):
        self.do_GET()
    def do_GET(self):
        u=urlparse(self.path); p=u.path
        if p.startswith("/api/"): return self.api_get(p,parse_qs(u.query))
        if p in ("/assets/icon-192.png","/assets/icon-512.png","/assets/identity.png"):
            b=icon_png(192 if "192" in p else 512)
            self.send_response(200); self.send_header("Content-Type","image/png")
            self.send_header("Content-Length",str(len(b))); self.send_header("Cache-Control","public, max-age=86400")
            self.end_headers(); return self.wfile.write(b)
        rel="index.html" if p=="/" else p.lstrip("/")
        f=(STATIC/rel).resolve()
        if STATIC.resolve() not in f.parents and f!=STATIC.resolve(): return self.send_error(404)
        if not f.is_file(): f=STATIC/"index.html"
        b=f.read_bytes(); self.send_response(200); self.send_header("Content-Type",mimetypes.guess_type(f)[0] or "application/octet-stream")
        self.send_header("Content-Length",str(len(b)))
        # Never let a phone keep serving yesterday's UI from HTTP cache.
        self.send_header("Cache-Control","no-cache, no-store, must-revalidate" if f.suffix in (".html",".js",".webmanifest") else "public, max-age=3600")
        self.end_headers(); self.wfile.write(b)
    def bridge_ok(self):
        t=os.environ.get("NAANAA_BRIDGE_TOKEN","").strip()
        return bool(t) and hmac.compare_digest(self.headers.get("X-Bridge-Token",""),t)
    def api_get(self,p,q):
        c=db()
        if p=="/api/whatsapp/webhook":
            vt=os.environ.get("NAANAA_WHATSAPP_VERIFY_TOKEN","").strip()
            if vt and q.get("hub.verify_token",[""])[0]==vt:
                b=q.get("hub.challenge",[""])[0].encode(); self.send_response(200)
                self.send_header("Content-Type","text/plain"); self.send_header("Content-Length",str(len(b))); self.end_headers(); return self.wfile.write(b)
            return self.send_json({"error":"verify_failed"},403)
        if p.startswith("/api/bridge/"):
            if not self.bridge_ok(): return self.send_json({"error":"bridge_unauthorized"},401)
            if p=="/api/bridge/status":
                return self.send_json({"ok":True,"service":"naanaa-agent","tasks":c.execute("SELECT COUNT(*) FROM tasks").fetchone()[0],"awaiting_approval":c.execute("SELECT COUNT(*) FROM tasks WHERE status='awaiting_approval'").fetchone()[0],"system":core.system_status((c.execute("SELECT v FROM settings WHERE k='whatsapp_number'").fetchone() or [None])[0],True)})
            if p=="/api/bridge/tasks":
                return self.send_json({"tasks":[dict(r) for r in c.execute("SELECT * FROM tasks ORDER BY updated DESC LIMIT 100")]})
            return self.send_json({"error":"not_found"},404)
        if p=="/api/canva/callback":
            out=connectors.canva_callback(c,DATA,q.get("code",[""])[0],q.get("state",[""])[0])
            return self.send_json(out,200 if out.get("ok") else 400)
        if p=="/api/health": return self.send_json({"ok":True,"service":"naanaa","version":app_version(),"time":now(),"email_configured":bool(ALLOWED_EMAIL),"inbox_configured":bool(c.execute("SELECT v FROM settings WHERE k='inbox_hash'").fetchone())})
        a=self.require(c)
        if not a: return
        sess,dev=a
        if p=="/api/updates": return self.send_json({"version":app_version(),"ui_version":UI_VERSION,"auto_update":True,"interval_seconds":int(os.environ.get("NAANAA_UPDATE_INTERVAL","180")),"log":update_log(),"honesty":"أفحص GitHub تلقائيًا، أحدث وأعيد تشغيل الخادم، وأتراجع عند الفشل. البيانات والجلسات محفوظة. لا تثبيت أدوات خارجية ولا نشر أو إرسال أو شراء دون موافقتك."})
        if p=="/api/me": return self.send_json({"email":sess["email"],"device":dict(dev),"leader":bool(dev["leader"])})
        if p=="/api/devices":
            if not dev["leader"]: return self.send_json({"error":"leader_only"},403)
            rows=[device_public(r) for r in c.execute("SELECT * FROM devices ORDER BY leader DESC,created")]
            for r in rows:
                r["content_count"]=c.execute("SELECT COUNT(*) FROM device_content WHERE device_id=?",(r["id"],)).fetchone()[0]
                r["shortcuts"]=[dict(x) for x in c.execute("SELECT * FROM device_shortcuts WHERE device_id=? ORDER BY created",(r["id"],))]
            return self.send_json({"count":len([r for r in rows if not r["deleted"]]),"devices":rows,
              "invites":[dict(r) for r in c.execute("SELECT id,label,role,expires,used_by,created FROM invites ORDER BY created DESC LIMIT 20")],
              "leader_log":[dict(r) for r in c.execute("SELECT * FROM leader_log ORDER BY created DESC LIMIT 50")],
              "honesty":"المشاركة داخل نعناع فقط. تصفح عضوية جهاز آخر يعرض فقط ما زامنه الرفيق ضمن الصلاحيات الممنوحة على ذلك الجهاز؛ لا تجاوز لقفل الشاشة."})
        if p=="/api/devices/content":
            if not dev["leader"]: return self.send_json({"error":"leader_only"},403)
            did=q.get("device_id",[""])[0]; kind=q.get("kind",[""])[0]; qq=q.get("q",[""])[0]
            sql="SELECT * FROM device_content WHERE device_id=?"; args=[did]
            if kind: sql+=" AND kind=?"; args.append(kind)
            if qq: sql+=" AND (title LIKE ? OR detail LIKE ?)"; args += ["%"+qq+"%","%"+qq+"%"]
            sql+=" ORDER BY updated DESC LIMIT 200"
            leader_log(c,"browse_device",f"تصفح القائد محتوى جهاز {did} نوع={kind or 'الكل'}"); c.commit()
            return self.send_json({"items":[dict(r) for r in c.execute(sql,args)]})
        if p=="/api/devices/shortcuts":
            did=q.get("device_id",[dev["id"]])[0]
            if did!=dev["id"] and not dev["leader"]: return self.send_json({"error":"leader_only"},403)
            return self.send_json({"shortcuts":[dict(r) for r in c.execute("SELECT * FROM device_shortcuts WHERE device_id=? ORDER BY created",(did,))]})
        if p=="/api/stats": return self.send_json({"tasks":c.execute("SELECT COUNT(*) FROM tasks").fetchone()[0],"learning":c.execute("SELECT COUNT(*) FROM learning").fetchone()[0],"messages":c.execute("SELECT COUNT(*) FROM messages").fetchone()[0],"devices":c.execute("SELECT COUNT(*) FROM devices WHERE deleted=0").fetchone()[0],"saved":c.execute("SELECT COUNT(*) FROM saved_outputs").fetchone()[0],"tool_proposals":c.execute("SELECT COUNT(*) FROM tool_proposals WHERE status='proposed'").fetchone()[0]})
        if p=="/api/tasks": return self.send_json({"tasks":attach_output_states(c,c.execute("SELECT * FROM tasks ORDER BY updated DESC").fetchall())})
        if p=="/api/learning": return self.send_json({"learning":[dict(r) for r in c.execute("SELECT * FROM learning ORDER BY updated DESC")]})
        if p=="/api/messages":
            t=self.headers.get("X-Inbox-Token","")
            r=c.execute("SELECT * FROM inbox_sessions WHERE token_hash=? AND expires>?",(digest(t),now())).fetchone() if t else None
            if not r: return self.send_json({"error":"inbox_locked"},403)
            return self.send_json({"messages":attach_output_states(c,c.execute("SELECT id,kind,body,file_name,mime,device_id,created,updated,status,analysis,approved_method,task_id,duration,transcript,source FROM messages ORDER BY created DESC").fetchall())})
        if p.startswith("/api/messages/") and p.endswith("/audio"):
            t=self.headers.get("X-Inbox-Token","")
            inbox_ok=t and c.execute("SELECT 1 FROM inbox_sessions WHERE token_hash=? AND expires>?",(digest(t),now())).fetchone()
            if not inbox_ok and not a: return self.send_json({"error":"inbox_locked"},403)
            mid=p.split("/")[3]; r=c.execute("SELECT * FROM messages WHERE id=?",(mid,)).fetchone()
            if not r or not r["file_name"]: return self.send_json({"error":"not_found"},404)
            f=UPLOADS/r["file_name"]; b=f.read_bytes(); self.send_response(200); self.send_header("Content-Type",r["mime"] or "audio/webm"); self.send_header("Content-Length",str(len(b))); self.end_headers(); return self.wfile.write(b)
        if p=="/api/system/status":
            num=(c.execute("SELECT v FROM settings WHERE k='whatsapp_number'").fetchone() or [None])[0]
            st=core.system_status(num,bool(os.environ.get("NAANAA_BRIDGE_TOKEN","").strip()))
            st["phone"]=phone.status(); st["accessibility"]=companion_status(c)
            st["wake"]={"word":wake_word(c),**phone.wake_model_status()}
            st["whatsapp"]["replies_pending"]=c.execute("SELECT COUNT(*) FROM drafts WHERE platform='whatsapp' AND status IN ('draft','approved')").fetchone()[0]
            st["whatsapp"]["webhook_path"]="/api/whatsapp/webhook"
            st["whatsapp"]["verify_configured"]=bool(os.environ.get("NAANAA_WHATSAPP_VERIFY_TOKEN","").strip())
            st["whatsapp"]["signature_configured"]=bool(os.environ.get("NAANAA_WHATSAPP_APP_SECRET","").strip())
            return self.send_json(st)
        if p=="/api/phone/status":
            return self.send_json({"phone":phone.status(),"accessibility":companion_status(c),
                "wake":{"word":wake_word(c),**phone.wake_model_status()},
                "actions":[dict(r) for r in c.execute("SELECT * FROM phone_actions ORDER BY created DESC LIMIT 30")],
                "log":[dict(r) for r in c.execute("SELECT * FROM phone_log ORDER BY created DESC LIMIT 30")]})
        if p=="/api/phone/actions/pending":
            return self.send_json({"actions":[dict(r) for r in c.execute("SELECT id,op,text,status,created FROM phone_actions WHERE status='pending' ORDER BY created LIMIT 20")]})
        if p=="/api/whatsapp/replies":
            return self.send_json({"replies":[dict(r) for r in c.execute("SELECT * FROM drafts WHERE platform='whatsapp' ORDER BY updated DESC")]})
        if p=="/api/social/drafts":
            return self.send_json({"drafts":[dict(r) for r in c.execute("SELECT * FROM drafts ORDER BY updated DESC")]})
        if p.startswith("/api/files/"):
            name=Path(p.split("/")[-1]).name; f=UPLOADS/name
            if not f.is_file(): return self.send_json({"error":"not_found"},404)
            b=f.read_bytes(); self.send_response(200); self.send_header("Content-Type",mimetypes.guess_type(f)[0] or "application/octet-stream"); self.send_header("Content-Length",str(len(b))); self.end_headers(); return self.wfile.write(b)
        if p=="/api/outputs/saved":
            return self.send_json({"saved":[dict(r) for r in c.execute("SELECT * FROM saved_outputs ORDER BY created DESC")]})
        if p=="/api/dev/status":
            return self.send_json({"tools":core.tool_needs_status(),
                "proposals":[dict(r) for r in c.execute("SELECT * FROM tool_proposals ORDER BY created DESC")],
                "log":[dict(r) for r in c.execute("SELECT * FROM dev_log WHERE TRIM(COALESCE(detail,''))<>'' ORDER BY created DESC LIMIT 50")],
                "honesty":"حزم مفتوحة المصدر من قائمة ثابتة، بحالة وترخيص ومصدر حقيقي. التثبيت الكامل والتحديث الأسبوعي تلقائي بعد موافقتك، والاختياري فشله لا يكسر نعناع."})
        if p=="/api/studio/status":
            return self.send_json({"templates":studio.DESIGN_TEMPLATES,"sizes":list(studio.SIZES),**studio.studio_status()})
        if p=="/api/marketing":
            return self.send_json({"tools":marketing_team.catalog(),"runs":marketing_team.runs(c),
                "honesty":"20 أداة تسويق بحالة حقيقية؛ النشر/الجدولة مسودة حتى موصل رسمي مختبر وموافقتك."})
        if p=="/api/watch":
            return self.send_json(watch_sessions.status(DATA))
        if p=="/api/toolbox": return self.send_json(toolbox.catalog())
        if p=="/api/prospect/status": return self.send_json(prospect_preview.status(DATA))
        if p=="/api/prospect/report": return self.send_json(prospect_preview.daily_report(DATA,force=q.get("force",[""])[0]=="1"))
        if p=="/api/toolbox/router": return self.send_json(toolbox.model_router())
        if p=="/api/complete/status": return self.send_json(complete_tools.health_audit(DATA))
        if p=="/api/complete/push/public-key": return self.send_json({"ok":True,"public_key":complete_tools.vapid_keys(DATA)["public"]})
        if p=="/api/complete/jobs": return self.send_json(complete_tools.local_jobs(DATA,"list"))
        if p=="/api/toolbox/memory": return self.send_json(toolbox.project_memory(DATA,"list",q.get("project",[""])[0],"",q.get("q",[""])[0]))
        if p=="/api/toolbox/companion": return self.send_json(toolbox.companion_profile(DATA))
        if p=="/api/power/status":
            return self.send_json(power_tools.power_status())
        if p=="/api/connectors":
            return self.send_json({"connectors":connectors.registry(DATA),"canva":connectors.canva_status(DATA),
                "browser":connectors.browser_status(),"aivideo_jobs":connectors.aivideo_jobs(c),
                "browser_tasks":connectors.browser_tasks(c),"app":connectors.app_package(ROOT.parent),
                "honesty":"لا اتصال يُدّعى قبل اختبار فعلي؛ المفاتيح في البيئة فقط، وCanva عبر OAuth رسمي بموافقتك."})
        if p=="/api/app/companion.apk":
            f=ROOT.parent/"android-companion"/"naanaa-companion.apk"
            if not f.is_file(): return self.send_json({"error":"apk_not_built","detail":"APK غير موجود على هذا الخادم بعد."},404)
            b=f.read_bytes(); self.send_response(200); self.send_header("Content-Type","application/vnd.android.package-archive")
            self.send_header("Content-Disposition","attachment; filename=naanaa-companion.apk")
            self.send_header("Content-Length",str(len(b))); self.end_headers(); return self.wfile.write(b)
        if p=="/api/code/projects":
            return self.send_json({"projects":studio.list_projects(DATA)})
        if p=="/api/code/files":
            out=studio.list_files(DATA,q.get("project",[""])[0])
            return self.send_json(out,400 if "error" in out else 200)
        if p=="/api/code/file":
            out=studio.read_file(DATA,q.get("project",[""])[0],q.get("path",[""])[0])
            return self.send_json(out,400 if "error" in out else 200)
        if p=="/api/workspace":
            num=(c.execute("SELECT v FROM settings WHERE k='whatsapp_number'").fetchone() or [None])[0]
            return self.send_json({
              "counts":{"tasks":c.execute("SELECT COUNT(*) FROM tasks").fetchone()[0],
                        "messages":c.execute("SELECT COUNT(*) FROM messages").fetchone()[0],
                        "learning":c.execute("SELECT COUNT(*) FROM learning").fetchone()[0],
                        "saved":c.execute("SELECT COUNT(*) FROM saved_outputs").fetchone()[0],
                        "drafts":c.execute("SELECT COUNT(*) FROM drafts").fetchone()[0],
                        "devices":c.execute("SELECT COUNT(*) FROM devices WHERE deleted=0").fetchone()[0]},
              "projects":studio.list_projects(DATA),
              "recent_tasks":[dict(r) for r in c.execute("SELECT id,title,status,updated FROM tasks ORDER BY updated DESC LIMIT 8")],
              "recent_runs":[dict(r) for r in c.execute("SELECT * FROM code_runs ORDER BY created DESC LIMIT 10")],
              "tools":core.tools_status(),"studio":studio.studio_status(),
              "companion":companion_status(c),
              "honesty":"لوحة حالة حقيقية من قاعدة نعناع وملفات المشاريع على هذا الجهاز؛ لا أرقام تجميلية."})
        if p=="/api/vault/status": return self.send_json({**vault.vault_status(DATA),"items_list":vault.vault_list(DATA)["items"]})
        if p=="/api/cache/status": return self.send_json(vault.cache_status(DATA,DB_PATH))
        if p=="/api/cache/search": return self.send_json(vault.cache_search(DATA,q.get("q",[""])[0],DB_PATH))
        if p=="/api/extensions": return self.send_json({"extensions":vault.extensions_list(c),
            "honesty":"أمر واحد منك = موافقة؛ يبقى فحص الترخيص والكود والحجم والاختبار المعزول والتراجع عند الفشل."})
        if p=="/api/sync":
            since=int(q.get("since",["0"])[0]); rows=[]
            for r in c.execute("SELECT * FROM events WHERE seq>? ORDER BY seq LIMIT 500",(since,)):
                d=dict(r); d["payload"]=json.loads(d["payload"]); rows.append(d)
            return self.send_json({"events":rows,"cursor":rows[-1]["seq"] if rows else since})
        self.send_json({"error":"not_found"},404)
    def do_POST(self):
        p=urlparse(self.path).path; c=db()
        try: data=self.body()
        except Exception: return self.send_json({"error":"bad_json_or_too_large"},400)
        if p=="/api/whatsapp/webhook":
            # Official-provider incoming webhook: store to inbox with analysis,
            # draft a reply for approval, never auto-reply.
            secret=os.environ.get("NAANAA_WHATSAPP_APP_SECRET","").strip()
            if secret and os.environ.get("NAANAA_WHATSAPP_PROVIDER","meta")=="meta":
                sig=self.headers.get("X-Hub-Signature-256","")
                expect="sha256="+hmac.new(secret.encode(),getattr(self,"_raw",b""),hashlib.sha256).hexdigest()
                if not hmac.compare_digest(sig,expect):
                    return self.send_json({"error":"bad_signature"},403)
            texts=[]
            try:
                for entry in data.get("entry",[]):
                    for ch in entry.get("changes",[]):
                        for m in ch.get("value",{}).get("messages",[]):
                            texts.append((m.get("from",""),(m.get("text") or {}).get("body","")))
            except Exception: pass
            if not texts and data.get("Body"): texts=[(data.get("From",""),data.get("Body",""))]
            for sender,body in texts:
                if not body: continue
                mid=str(uuid.uuid4()); tid=str(uuid.uuid4())
                analysis=analyze(body,learning=learning_list(c)); aj=json.dumps(analysis,ensure_ascii=False)
                c.execute("INSERT INTO messages(id,kind,body,device_id,created,updated,status,analysis,source,task_id) VALUES(?,?,?,?,?,?,?,?,?,?)",(mid,"text",body,sender,now(),now(),"awaiting_approval",aj,"whatsapp",tid))
                c.execute("INSERT INTO tasks(id,title,status,device_id,created,updated,kind,message_id,analysis,source) VALUES(?,?,?,?,?,?,?,?,?,?)",(tid,body[:500],"awaiting_approval",sender,now(),now(),"text",mid,aj,"whatsapp"))
                propose_tools(c,analysis["category"])
                draft_body=("وعليكم السلام ورحمة الله، حياك الله. وصلنا طلبك: «"+body[:200]+"»\n"
                            "نراجعه ونرد عليك بالتفاصيل المؤكدة قريبًا بإذن الله.")
                c.execute("INSERT INTO drafts VALUES(?,?,?,?,?,?,?,?)",
                          (str(uuid.uuid4()),"whatsapp",sender,draft_body,"","draft",now(),now()))
                devlog(c,"whatsapp_incoming",f"وصلت رسالة واتساب وجهزت مسودة رد بانتظار موافقة أبو الحسن (لا رد تلقائي)")
                event(c,None,"message",mid,"create",{"source":"whatsapp","task_id":tid},sender)
            c.commit(); return self.send_json({"ok":True,"stored":len(texts)})
        if p.startswith("/api/bridge/"):
            if not self.bridge_ok(): return self.send_json({"error":"bridge_unauthorized"},401)
            if p=="/api/bridge/tasks":
                title=str(data.get("title","")).strip()[:500]
                if not title: return self.send_json({"error":"empty_title"},400)
                tid=str(uuid.uuid4()); analysis_obj=analyze(title,learning=learning_list(c)); analysis=json.dumps(analysis_obj,ensure_ascii=False); propose_tools(c,analysis_obj["category"])
                c.execute("INSERT INTO tasks(id,title,status,device_id,created,updated,kind,analysis,source) VALUES(?,?,?,?,?,?,?,?,?)",(tid,title,"awaiting_approval","assistant",now(),now(),"text",analysis,"assistant"))
                event(c,None,"task",tid,"create",{"title":title,"source":"assistant"},"assistant"); c.commit()
                return self.send_json({"ok":True,"id":tid,"status":"awaiting_approval","analysis":json.loads(analysis)})
            if p=="/api/bridge/memory":
                body=str(data.get("body","")).strip()[:2000]
                if not body: return self.send_json({"error":"empty_memory"},400)
                lid=str(uuid.uuid4())
                c.execute("INSERT INTO learning(id,body,device_id,created,updated,status) VALUES(?,?,?,?,?,'proposed')",(lid,body,"assistant",now(),now()))
                c.commit(); return self.send_json({"ok":True,"id":lid,"status":"proposed","detail":"اقتراح ذاكرة من نعناع المساعد بانتظار موافقة أبو الحسن؛ لا أثر له قبل الاعتماد."})
            if p.startswith("/api/bridge/tasks/") and p.endswith("/result"):
                tid=p.split("/")[4]; st=str(data.get("status","in_progress"))[:40]
                c.execute("UPDATE tasks SET status=?,result=?,updated=? WHERE id=?",(st,str(data.get("result",""))[:10000],now(),tid)); c.commit()
                return self.send_json({"ok":True,"id":tid,"status":st})
            return self.send_json({"error":"not_found"},404)
        if p=="/api/device-login":
            # تعرف تلقائي على جهاز APK بمفتاح محفوظ على الجهاز نفسه؛ لا بريد ولا اسم يُكتب.
            # أول جهاز يثبت عليه نعناع يصبح القائد، وبعد ربط مفتاحه لا ينتحله جهاز آخر.
            fp=str(data.get("fingerprint","")).strip(); dkey=str(data.get("device_key","")).strip()
            name=str(data.get("device_name","جهاز نعناع")).strip()[:80] or "جهاز نعناع"
            if not fp or len(dkey)<24:
                return self.send_json({"error":"device_key_missing","message":"مفتاح الجهاز غير موجود. حدّث تطبيق نعناع ثم جرّب مجددًا."},401)
            dev=c.execute("SELECT * FROM devices WHERE fingerprint=?",(fp,)).fetchone()
            leader_token=None
            if dev and dev["deleted"]:
                return self.send_json({"error":"device_deleted","message":"هذا الجهاز محذوف من نعناع بقرار القائد."},403)
            if dev:
                if dev["key_hash"] and not hmac.compare_digest(dev["key_hash"],digest(dkey)):
                    return self.send_json({"error":"device_key_mismatch","message":"مفتاح هذا الجهاز لا يطابق القائد المسجل. لا يمكن انتحال القائد."},401)
                if not dev["key_hash"]:
                    c.execute("UPDATE devices SET key_hash=? WHERE id=?",(digest(dkey),dev["id"]))
                c.execute("UPDATE devices SET name=?,last_seen=? WHERE id=?",(name,now(),dev["id"]))
            else:
                leader=c.execute("SELECT * FROM devices WHERE leader=1 AND deleted=0").fetchone()
                total=c.execute("SELECT COUNT(*) n FROM devices WHERE deleted=0").fetchone()["n"]
                if total==0:
                    did=str(uuid.uuid4()); leader_token=secrets.token_urlsafe(32)
                    c.execute("INSERT INTO devices(id,fingerprint,name,ua,leader,leader_hash,deleted,created,last_seen,role,key_hash) VALUES(?,?,?,?,1,?,0,?,?,?,?)",
                              (did,fp,name,self.headers.get("User-Agent",""),digest(leader_token),now(),now(),"leader",digest(dkey)))
                    dev=c.execute("SELECT * FROM devices WHERE id=?",(did,)).fetchone()
                elif leader and not leader["key_hash"]:
                    # ترحيل مرة واحدة: قائد مسجل من المتصفح قبل APK، يُربط بأول تطبيق يثبت عليه.
                    leader_token=secrets.token_urlsafe(32)
                    c.execute("UPDATE devices SET fingerprint=?,name=?,key_hash=?,leader_hash=?,last_seen=? WHERE id=?",
                              (fp,name,digest(dkey),digest(leader_token),now(),leader["id"]))
                    dev=c.execute("SELECT * FROM devices WHERE id=?",(leader["id"],)).fetchone()
                else:
                    return self.send_json({"error":"device_not_registered","message":"هذا الجهاز غير مسجل بعد. ادخل برمز دعوة الفريق أو بريد القائد مرة واحدة."},403)
            token=secrets.token_urlsafe(32)
            c.execute("INSERT INTO sessions VALUES(?,?,?,?)",(digest(token),ALLOWED_EMAIL or "leader@naanaa.local",dev["id"],now())); c.commit()
            return self.send_json({"token":token,"device_id":dev["id"],"leader":bool(dev["leader"]),
                                   "leader_token":leader_token,"device_name":dev["name"],"auto":True})
        if p=="/api/login":
            email=str(data.get("email","")).strip().lower(); fp=str(data.get("fingerprint","")).strip(); name=str(data.get("device_name","جهاز")).strip()[:80] or "جهاز"
            if not ALLOWED_EMAIL: return self.send_json({"error":"email_not_configured"},503)
            invite=None; icode=str(data.get("invite_code","")).strip()
            if icode:
                invite=c.execute("SELECT * FROM invites WHERE code_hash=? AND expires>? AND used_by IS NULL",(digest(icode),now())).fetchone()
                if not invite: return self.send_json({"error":"invalid_invite"},401)
            if (email!=ALLOWED_EMAIL and not invite) or not fp: return self.send_json({"error":"invalid_email"},401)
            dev=c.execute("SELECT * FROM devices WHERE fingerprint=?",(fp,)).fetchone(); leader_token=None
            if not dev:
                first=c.execute("SELECT COUNT(*) n FROM devices WHERE deleted=0").fetchone()["n"]==0
                did=str(uuid.uuid4())
                if first:
                    leader_token=secrets.token_urlsafe(32)
                    c.execute("INSERT INTO devices(id,fingerprint,name,ua,leader,leader_hash,deleted,created,last_seen,role) VALUES(?,?,?,?,1,?,0,?,?,?)",(did,fp,name,self.headers.get("User-Agent",""),digest(leader_token),now(),now(),"leader"))
                else:
                    c.execute("INSERT INTO devices(id,fingerprint,name,ua,leader,leader_hash,deleted,created,last_seen,role,invite_id) VALUES(?,?,?,?,0,NULL,0,?,?,?,?)",(did,fp,name,self.headers.get("User-Agent",""),now(),now(),(invite["role"] if invite else "owner"),(invite["id"] if invite else None)))
                    if invite:
                        c.execute("UPDATE invites SET used_by=? WHERE id=?",(did,invite["id"]))
                        leader_log(c,"invite_joined",f"انضم جهاز {name} بدعوة {invite['label']}")
                dev=c.execute("SELECT * FROM devices WHERE id=?",(did,)).fetchone()
            elif dev["deleted"]: return self.send_json({"error":"device_deleted"},403)
            else: c.execute("UPDATE devices SET name=?,last_seen=? WHERE id=?",(name,now(),dev["id"]))
            token=secrets.token_urlsafe(32); c.execute("INSERT INTO sessions VALUES(?,?,?,?)",(digest(token),email,dev["id"],now())); c.commit()
            return self.send_json({"token":token,"device_id":dev["id"],"leader":bool(dev["leader"]),"leader_token":leader_token})
        a=self.require(c)
        if not a: return
        sess,dev=a
        if dev["restricted"] and not dev["leader"] and p not in ("/api/phone/companion/heartbeat","/api/phone/notifications","/api/devices/content/ingest"):
            return self.send_json({"error":"device_restricted","detail":"هذا الجهاز مقيد من القائد داخل نعناع"},403)
        if p=="/api/devices/invite":
            if not dev["leader"]: return self.send_json({"error":"leader_only"},403)
            code=secrets.token_urlsafe(9); iid=str(uuid.uuid4())
            c.execute("INSERT INTO invites(id,code_hash,label,role,expires,created) VALUES(?,?,?,?,?,?)",(iid,digest(code),str(data.get("label","عضو فريق"))[:80],str(data.get("role","team"))[:20],now()+7*86400,now()))
            leader_log(c,"invite_created",f"دعوة داخل نعناع: {str(data.get('label','عضو فريق'))[:80]}"); c.commit()
            return self.send_json({"ok":True,"invite_code":code,"expires_in":7*86400,"detail":"شارك الرمز داخل نعناع/مع فريقك فقط؛ صالح 7 أيام ولمرة واحدة."})
        if p=="/api/devices/restrict":
            if not dev["leader"]: return self.send_json({"error":"leader_only"},403)
            target=data.get("device_id")
            if target==dev["id"]: return self.send_json({"error":"cannot_restrict_leader"},400)
            val=1 if data.get("restricted") else 0
            c.execute("UPDATE devices SET restricted=? WHERE id=?",(val,target))
            leader_log(c,"restrict" if val else "unrestrict",f"جهاز {target}"); c.commit()
            return self.send_json({"ok":True,"restricted":bool(val)})
        if p=="/api/devices/shortcuts":
            did=str(data.get("device_id") or dev["id"])
            if did!=dev["id"] and not dev["leader"]: return self.send_json({"error":"leader_only"},403)
            if data.get("action")=="delete":
                c.execute("DELETE FROM device_shortcuts WHERE id=? AND device_id=?",(data.get("id"),did)); c.commit(); return self.send_json({"ok":True})
            label=str(data.get("label","")).strip()[:80]; url=str(data.get("url","")).strip()[:1000]
            if not label or not url.startswith(("https://","http://")): return self.send_json({"error":"bad_shortcut"},400)
            sid=str(uuid.uuid4()); c.execute("INSERT INTO device_shortcuts VALUES(?,?,?,?,?,?)",(sid,did,label,url,str(data.get("kind","social"))[:30],now()))
            if dev["leader"]: leader_log(c,"shortcut_added",f"{label} على جهاز {did}")
            c.commit(); return self.send_json({"ok":True,"id":sid})
        if p=="/api/devices/content/ingest":
            n=ingest_content(c,dev["id"],data.get("items")); c.execute("UPDATE devices SET last_seen=? WHERE id=?",(now(),dev["id"])); c.commit()
            return self.send_json({"ok":True,"ingested":n})
        if p=="/api/devices/delete":
            if not dev["leader"]: return self.send_json({"error":"leader_only"},403)
            lt=str(data.get("leader_token",""))
            if not dev["leader_hash"] or not hmac.compare_digest(digest(lt),dev["leader_hash"]): return self.send_json({"error":"leader_key_required"},403)
            target=data.get("device_id")
            if target==dev["id"]: return self.send_json({"error":"cannot_delete_leader"},400)
            c.execute("UPDATE devices SET deleted=1 WHERE id=?",(target,)); c.execute("DELETE FROM sessions WHERE device_id=?",(target,))
            event(c,data.get("op_id"),"device",target,"delete",{},dev["id"]); c.commit(); return self.send_json({"ok":True})
        if p=="/api/inbox/unlock":
            salt=c.execute("SELECT v FROM settings WHERE k='inbox_salt'").fetchone(); h=c.execute("SELECT v FROM settings WHERE k='inbox_hash'").fetchone()
            if not salt or not h: return self.send_json({"error":"inbox_not_configured"},503)
            _,calc=code_hash(str(data.get("code","")),salt["v"])
            if not hmac.compare_digest(calc,h["v"]): return self.send_json({"error":"wrong_code"},401)
            t=secrets.token_urlsafe(32); c.execute("INSERT INTO inbox_sessions VALUES(?,?)",(digest(t),now()+900)); c.commit(); return self.send_json({"inbox_token":t,"expires_in":900})
        if p=="/api/messages":
            kind=data.get("kind","text"); mid=data.get("id") or str(uuid.uuid4()); body=str(data.get("body",""))[:10000]; fn=None; mime=None
            if kind=="audio":
                try: raw=base64.b64decode(data.get("audio_base64",""),validate=True)
                except Exception: return self.send_json({"error":"bad_audio"},400)
                if not raw or len(raw)>16*1024*1024: return self.send_json({"error":"audio_too_large"},413)
                mime=data.get("mime","audio/webm"); ext=".webm" if "webm" in mime else ".ogg" if "ogg" in mime else ".m4a" if "mp4" in mime or "m4a" in mime else ".bin"; fn=mid+ext; (UPLOADS/fn).write_bytes(raw)
            elif not body.strip(): return self.send_json({"error":"empty_message"},400)
            as_task=bool(data.get("as_task")) or kind=="text"; task_id=str(uuid.uuid4()) if as_task else None
            title=body.strip()[:500] or "مهمة صوتية"
            analysis_obj=analyze(body if kind=="text" else "",kind,learning=learning_list(c))
            analysis=json.dumps(analysis_obj,ensure_ascii=False); propose_tools(c,analysis_obj["category"])
            c.execute("INSERT OR IGNORE INTO messages(id,kind,body,file_name,mime,device_id,created,updated,status,analysis,task_id,duration) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",(mid,kind,body,fn,mime,dev["id"],now(),now(),"awaiting_approval",analysis,task_id,data.get("duration")))
            if as_task:
                c.execute("INSERT OR IGNORE INTO tasks(id,title,status,device_id,created,updated,kind,message_id,analysis) VALUES(?,?,?,?,?,?,?,?,?)",(task_id,title,"awaiting_approval",dev["id"],now(),now(),kind,mid,analysis))
                event(c,None,"task",task_id,"create",{"title":title,"kind":kind,"message_id":mid},dev["id"])
            event(c,data.get("op_id"),"message",mid,"create",{"kind":kind,"task_id":task_id},dev["id"]); c.commit(); return self.send_json({"ok":True,"id":mid,"task_id":task_id,"analysis":json.loads(analysis),"status":"awaiting_approval"})
        if p=="/api/phone/test":
            cap=str(data.get("capability",""))
            row=next((x for x in phone.status()["capabilities"] if x["id"]==cap),None)
            if not row: return self.send_json({"error":"unknown_capability"},400)
            if cap=="accessibility":
                cs=companion_status(c); return self.send_json({"component":cap,"ok":cs["connected"],"detail":cs["state"]})
            if cap in ("battery","wifi","volume"):
                out=phone.execute(cap,{},confirm=True,out_dir=UPLOADS)
                phone_log(c,"test:"+cap,out.get("detail",""),bool(out.get("ok"))); c.commit()
                return self.send_json({"component":cap,"ok":bool(out.get("ok")),"detail":out.get("detail",""),"data":out.get("data")})
            return self.send_json({"component":cap,"ok":row["present"],
                "detail":row["state"]+" | الصلاحية: "+row["permission"]+
                         (" | حساس: يحتاج موافقتك كل مرة" if row["sensitive"] else "")})
        if p=="/api/phone/run":
            action=str(data.get("action","")); confirm=bool(data.get("confirm"))
            if action=="accessibility":
                out=queue_accessibility(c,str(data.get("op","")),data.get("text",""),confirm)
            else:
                out=phone.execute(action,data.get("params") or {},confirm=confirm,out_dir=UPLOADS)
                phone_log(c,action,out.get("detail",""),bool(out.get("ok")))
            c.commit()
            return self.send_json(out,200 if out.get("ok") else 403 if out.get("error")=="approval_required" else 400)
        if p=="/api/phone/command":
            out=run_phone_command(c,str(data.get("text","")),bool(data.get("confirm"))); c.commit()
            return self.send_json(out,200 if out.get("ok") else 403 if out.get("error")=="approval_required" else 400)
        if p=="/api/phone/wake/settings":
            word=str(data.get("word","")).strip()[:40]
            if not word: return self.send_json({"error":"empty_word"},400)
            c.execute("INSERT OR REPLACE INTO settings VALUES('wake_word',?)",(word,)); c.commit()
            return self.send_json({"ok":True,"word":word,"honesty":phone.wake_model_status()["honesty"]})
        if p=="/api/phone/wake/check":
            detected,command=phone.detect_wake(str(data.get("text","")),wake_word(c))
            if not detected: return self.send_json({"detected":False,"word":wake_word(c)})
            out={"detected":True,"word":wake_word(c),"command":command}
            if command:
                out["result"]=run_phone_command(c,command,bool(data.get("confirm"))); c.commit()
            return self.send_json(out)
        if p=="/api/phone/companion/heartbeat":
            c.execute("INSERT OR REPLACE INTO settings VALUES('companion_last_seen',?)",(str(now()),))
            perms=data.get("permissions")
            if isinstance(perms,dict):
                c.execute("INSERT OR REPLACE INTO settings VALUES('companion_permissions',?)",
                          (json.dumps(perms,ensure_ascii=False),))
                # الصلاحيات تُطلب مرة واحدة أول مرة وتُحفظ حالتها مع الجهاز ويُعمل عليها.
                c.execute("UPDATE devices SET permissions=?,perms_saved_at=COALESCE(perms_saved_at,?),last_seen=? WHERE id=?",
                          (json.dumps(perms,ensure_ascii=False),now(),now(),dev["id"]))
            n=ingest_content(c,dev["id"],data.get("content"))
            c.commit()
            return self.send_json({"ok":True,"ingested":n,"restricted":bool(dev["restricted"]),"accessibility":companion_status(c)})
        if p=="/api/phone/notifications":
            app=str(data.get("app",""))[:120]; title=str(data.get("title",""))[:200]
            text=str(data.get("text",""))[:1000]
            phone_log(c,"notification",f"{app}: {title} {text}"[:500],True)
            ingest_content(c,dev["id"],[{"kind":"whatsapp" if "whatsapp" in app.lower() else "notification","title":title or app,"detail":text,"uri":app+":"+title}])
            c.commit()
            return self.send_json({"ok":True,"detail":"سُجل الإشعار في نعناع؛ لا رد تلقائي"})
        if p.startswith("/api/phone/actions/") and p.endswith("/complete"):
            aid=p.split("/")[4]
            st=str(data.get("status","done"))[:40]
            if st not in ("done","failed","blocked_locked"): st="failed"
            c.execute("UPDATE phone_actions SET status=?,detail=?,screen_text=?,updated=? WHERE id=?",
                      (st,str(data.get("detail",""))[:1000],str(data.get("screen_text",""))[:4000],now(),aid))
            phone_log(c,"accessibility_result",f"{st}: {str(data.get('detail',''))[:200]}",st=="done")
            c.commit(); return self.send_json({"ok":True,"id":aid,"status":st})
        if p=="/api/whatsapp/replies":
            action=str(data.get("action","")); did=data.get("id")
            row=c.execute("SELECT * FROM drafts WHERE id=? AND platform='whatsapp'",(did,)).fetchone()
            if not row: return self.send_json({"error":"not_found"},404)
            if action=="delete":
                c.execute("DELETE FROM drafts WHERE id=?",(did,)); c.commit(); return self.send_json({"ok":True})
            if action=="edit":
                c.execute("UPDATE drafts SET body=?,status='draft',updated=? WHERE id=?",
                          (str(data.get("body",""))[:4000],now(),did)); c.commit()
                return self.send_json({"ok":True,"status":"draft"})
            if action=="approve":
                c.execute("UPDATE drafts SET status='approved',updated=? WHERE id=?",(now(),did)); c.commit()
                return self.send_json({"ok":True,"status":"approved","honesty":"اعتماد فقط؛ لم يُرسل شيء بعد."})
            if action=="send":
                if row["status"]!="approved": return self.send_json({"error":"approval_required","detail":"اعتمد مسودة الرد أولًا"},403)
                if not data.get("confirm"): return self.send_json({"error":"confirm_required","detail":"إرسال واتساب يحتاج تأكيدك الصريح"},403)
                try: res=core.whatsapp_send(row["title"],row["body"])
                except RuntimeError as e: return self.send_json({"error":"not_connected","detail":str(e)},503)
                c.execute("UPDATE drafts SET status='sent',updated=? WHERE id=?",(now(),did)); c.commit()
                return self.send_json({"ok":True,"status":"sent","result":res})
            return self.send_json({"error":"bad_action"},400)
        if p=="/api/chat":
            msg=str(data.get("message","")).strip()[:8000]
            if not msg: return self.send_json({"error":"empty_message"},400)
            if data.get("direct",True):
                return self.send_json(direct_chat(c,dev,msg,bool(data.get("confirm"))))
            memory=[r["body"] for r in c.execute("SELECT body FROM learning WHERE COALESCE(status,'saved')='saved' ORDER BY updated DESC LIMIT 20")]
            reply,provider,attempts=core.chat(msg,memory)
            return self.send_json({"reply":reply,"provider":provider,"attempts":attempts,
                "honesty":"رد نموذج فعلي" if provider!="local" else "وضع محلي دون نموذج مرتبط: تجهيز وطرق، لا تنفيذ مدّعى"})
        if p=="/api/system/test":
            comp=str(data.get("component",""))
            if comp.startswith("ai:"):
                prov=next((x for x in core.ai_providers() if x["id"]==comp[3:]),None)
                if not prov: return self.send_json({"error":"unknown_provider"},400)
                return self.send_json({"component":comp,**core.test_provider(prov)})
            if comp=="stt": return self.send_json({"component":comp,"ok":core.stt_status()["configured"],"detail":core.stt_status()["detail"]})
            if comp=="whatsapp":
                num=(c.execute("SELECT v FROM settings WHERE k='whatsapp_number'").fetchone() or [None])[0]
                st=core.whatsapp_status(num); return self.send_json({"component":comp,"ok":st["provider_configured"] and st["number_saved"],"detail":st["state"]})
            if comp=="bridge": return self.send_json({"component":comp,"ok":bool(os.environ.get("NAANAA_BRIDGE_TOKEN","").strip()),"detail":"توكن الجسر مضبوط في البيئة" if os.environ.get("NAANAA_BRIDGE_TOKEN","").strip() else "ينتظر NAANAA_BRIDGE_TOKEN في البيئة"})
            if comp.startswith("social:"):
                st=next((x for x in core.social_status() if x["id"]==comp[7:]),None)
                if not st: return self.send_json({"error":"unknown_platform"},400)
                return self.send_json({"component":comp,"ok":st["configured"],"detail":st["state"]})
            return self.send_json({"error":"unknown_component"},400)
        if p=="/api/tools/run":
            out=core.run_tool(str(data.get("tool","")),data.get("input") or {},UPLOADS)
            return self.send_json(out,400 if "error" in out else 200)
        if p.startswith("/api/messages/") and p.endswith("/transcribe"):
            mid=p.split("/")[3]; r=c.execute("SELECT * FROM messages WHERE id=?",(mid,)).fetchone()
            if not r or not r["file_name"]: return self.send_json({"error":"not_found"},404)
            try: text=core.transcribe(UPLOADS/r["file_name"])
            except RuntimeError as e: return self.send_json({"error":"stt_not_ready","detail":str(e)},503)
            analysis_obj=analyze(text,learning=learning_list(c)); analysis=json.dumps(analysis_obj,ensure_ascii=False); propose_tools(c,analysis_obj["category"])
            c.execute("UPDATE messages SET transcript=?,analysis=?,updated=? WHERE id=?",(text,analysis,now(),mid))
            if r["task_id"]: c.execute("UPDATE tasks SET title=?,analysis=?,updated=? WHERE id=?",(text[:500],analysis,now(),r["task_id"]))
            c.commit(); return self.send_json({"ok":True,"transcript":text,"analysis":json.loads(analysis)})
        if p=="/api/social/drafts":
            action=str(data.get("action","create"))
            if action=="create":
                did=str(uuid.uuid4())
                c.execute("INSERT INTO drafts VALUES(?,?,?,?,?,?,?,?)",(did,str(data.get("platform","tiktok"))[:30],str(data.get("title",""))[:200],str(data.get("body",""))[:8000],str(data.get("scheduled_at",""))[:40],"draft",now(),now())); c.commit()
                return self.send_json({"ok":True,"id":did,"status":"draft"})
            did=data.get("id"); row=c.execute("SELECT * FROM drafts WHERE id=?",(did,)).fetchone()
            if not row: return self.send_json({"error":"not_found"},404)
            if action=="delete": c.execute("DELETE FROM drafts WHERE id=?",(did,)); c.commit(); return self.send_json({"ok":True})
            if action=="approve": c.execute("UPDATE drafts SET status='approved',updated=? WHERE id=?",(now(),did)); c.commit(); return self.send_json({"ok":True,"status":"approved"})
            if action=="schedule":
                c.execute("UPDATE drafts SET scheduled_at=?,status='scheduled',updated=? WHERE id=?",(str(data.get("scheduled_at",""))[:40],now(),did)); c.commit(); return self.send_json({"ok":True,"status":"scheduled"})
            if action=="publish":
                if row["status"] not in ("approved","scheduled"): return self.send_json({"error":"approval_required","detail":"اعتمد المسودة أولًا قبل أي نشر"},403)
                if not data.get("confirm"): return self.send_json({"error":"confirm_required","detail":"النشر يحتاج تأكيدًا صريحًا"},403)
                try: res=core.social_publish(row["platform"],dict(row))
                except RuntimeError as e: return self.send_json({"error":"not_connected","detail":str(e)},503)
                c.execute("UPDATE drafts SET status='published',updated=? WHERE id=?",(now(),did)); c.commit()
                return self.send_json({"ok":True,"status":"published","result":res})
            return self.send_json({"error":"bad_action"},400)
        if p=="/api/whatsapp/settings":
            num=re.sub(r"[^0-9+]","",str(data.get("number","")))[:20]
            c.execute("INSERT OR REPLACE INTO settings VALUES('whatsapp_number',?)",(num,)); c.commit()
            return self.send_json({"ok":True,**core.whatsapp_status(num)})
        if p=="/api/whatsapp/send":
            if not data.get("confirm"): return self.send_json({"error":"confirm_required","detail":"الإرسال يحتاج تأكيدًا صريحًا"},403)
            try: res=core.whatsapp_send(str(data.get("to","")),str(data.get("text",""))[:4000])
            except RuntimeError as e: return self.send_json({"error":"not_connected","detail":str(e)},503)
            return self.send_json({"ok":True,"result":res})
        if p=="/api/items/update":
            entity=data.get("entity"); eid=data.get("id"); action=data.get("action")
            table={"task":"tasks","message":"messages","learning":"learning"}.get(entity)
            if not table or not eid: return self.send_json({"error":"bad_item"},400)
            row=c.execute(f"SELECT * FROM {table} WHERE id=?",(eid,)).fetchone()
            if action=="delete":
                if row:
                    if entity=="message" and row["file_name"]:
                        try:(UPLOADS/row["file_name"]).unlink(missing_ok=True)
                        except Exception:pass
                    if entity=="task" and row["message_id"]: c.execute("UPDATE messages SET task_id=NULL WHERE id=?",(row["message_id"],))
                    if entity=="message" and row["task_id"]: c.execute("UPDATE tasks SET message_id=NULL WHERE id=?",(row["task_id"],))
                c.execute(f"DELETE FROM {table} WHERE id=?",(eid,))
                c.execute("DELETE FROM work_outputs WHERE entity=? AND entity_id=?",(entity,eid))
                event(c,None,entity,eid,"delete",{},dev["id"]); c.commit(); return self.send_json({"ok":True})
            if entity=="learning":
                if action=="approve":
                    c.execute("UPDATE learning SET status='saved',updated=? WHERE id=?",(now(),eid)); c.commit()
                    return self.send_json({"ok":True,"status":"saved"})
                return self.send_json({"error":"unsupported"},400)
            if not row: return self.send_json({"error":"not_found"},404)
            def current_outputs():
                try: a=json.loads(row["analysis"] or "{}")
                except Exception: a={}
                if not a.get("outputs"):
                    text=row["title"] if entity=="task" else (row["body"] or row["transcript"] or "")
                    a=analyze(text,learning=learning_list(c))
                return a
            if action in ("approve_output","save_output","social_output","reject_output"):
                variant=int(data.get("variant",0)); a=current_outputs()
                outs=a.get("outputs") or []
                if variant<1 or variant>len(outs): return self.send_json({"error":"bad_variant"},400)
                o=outs[variant-1]
                if action=="reject_output":
                    c.execute("INSERT INTO work_outputs(entity,entity_id,variant,status,saved,version,updated) VALUES(?,?,?,'rejected',0,1,?) ON CONFLICT(entity,entity_id,variant) DO UPDATE SET status='rejected',updated=excluded.updated",(entity,eid,variant,now()))
                    remember(c,f"رفض أبو الحسن نسخة «{o['style']}» من طلب: {(row['title'] if entity=='task' else row['body'] or '')[:160]}",dev["id"])
                    c.commit(); return self.send_json({"ok":True,"status":"rejected","variant":variant})
                if action=="approve_output":
                    c.execute("INSERT INTO work_outputs(entity,entity_id,variant,status,saved,version,updated) VALUES(?,?,?,'approved',0,1,?) ON CONFLICT(entity,entity_id,variant) DO UPDATE SET status='approved',updated=excluded.updated",(entity,eid,variant,now()))
                    c.execute(f"UPDATE {table} SET status='approved',approved_method=?,updated=? WHERE id=?",(variant-1,now(),eid))
                    remember(c,f"اعتمد أبو الحسن نمط «{o['style']}» لطلب {a.get('category','')}: {o['body'][:240]}",dev["id"])
                    devlog(c,"output_approved",f"اعتمد أبو الحسن النسخة {variant} ({o['style']})")
                    c.commit(); return self.send_json({"ok":True,"status":"approved","variant":variant,
                        "honesty":"اعتماد وحفظ محلي فقط؛ لا نشر خارجي حدث."})
                if action=="save_output":
                    sid=str(uuid.uuid4())
                    c.execute("INSERT INTO saved_outputs VALUES(?,?,?,?,?)",(sid,o["title"],o["body"],f"{entity}:{eid}:v{variant}",now()))
                    c.execute("INSERT INTO work_outputs(entity,entity_id,variant,status,saved,version,updated) VALUES(?,?,?,'saved',1,1,?) ON CONFLICT(entity,entity_id,variant) DO UPDATE SET saved=1,updated=excluded.updated",(entity,eid,variant,now()))
                    remember(c,f"حفظ أبو الحسن نسخة «{o['style']}» لطلب {a.get('category','')} لاستخدامها لاحقًا.",dev["id"])
                    c.commit(); return self.send_json({"ok":True,"status":"saved","id":sid,"variant":variant})
                if action=="social_output":
                    platform=str(data.get("platform","tiktok"))[:30]
                    if platform not in ("tiktok","instagram","youtube","facebook","threads"): return self.send_json({"error":"bad_platform"},400)
                    did=str(uuid.uuid4())
                    c.execute("INSERT INTO drafts VALUES(?,?,?,?,?,?,?,?)",(did,platform,o["title"],o["body"],"","draft",now(),now()))
                    c.commit(); return self.send_json({"ok":True,"status":"draft","id":did,"platform":platform,
                        "honesty":"حولتها لمسودة سوشيال فقط؛ لا نشر دون اعتمادك وتأكيدك وبيانات المنصة."})
            if action=="approve":
                method=int(data.get("method",0)); c.execute(f"UPDATE {table} SET status='in_progress',approved_method=?,updated=? WHERE id=?",(method,now(),eid))
            elif action in ("edit","revise"):
                revision=str(data.get("revision") or data.get("text") or "").strip()[:2000]
                if not revision: return self.send_json({"error":"empty_revision"},400)
                original=row["title"] if entity=="task" else (row["body"] or row["transcript"] or "")
                # If the user rewrote the whole request, treat long text as new request;
                # short instruction = partial edit applied to generated outputs.
                # action=edit: user rewrote the request. action=revise: partial instruction.
                new_request=revision if (action=="edit" or len(revision)>120) else original
                a=analyze(new_request,revision="" if new_request==revision else revision,learning=learning_list(c))
                aj=json.dumps(a,ensure_ascii=False)
                if entity=="task": c.execute("UPDATE tasks SET title=?,analysis=?,status='awaiting_approval',approved_method=NULL,updated=? WHERE id=?",(new_request[:500],aj,now(),eid))
                else: c.execute("UPDATE messages SET body=?,analysis=?,status='awaiting_approval',approved_method=NULL,updated=? WHERE id=?",(new_request,aj,now(),eid))
                # Mirror revision to linked task/message so inbox and tasks stay identical.
                linked=row["message_id"] if entity=="task" else row["task_id"]
                if linked:
                    if entity=="task": c.execute("UPDATE messages SET body=?,analysis=?,status='awaiting_approval',approved_method=NULL,updated=? WHERE id=?",(new_request,aj,now(),linked))
                    else: c.execute("UPDATE tasks SET title=?,analysis=?,status='awaiting_approval',approved_method=NULL,updated=? WHERE id=?",(new_request[:500],aj,now(),linked))
                c.execute("DELETE FROM work_outputs WHERE entity=? AND entity_id=?",(entity,eid))
                if linked: c.execute("DELETE FROM work_outputs WHERE entity=? AND entity_id=?",("message" if entity=="task" else "task",linked))
                remember(c,f"تعديل أبو الحسن على طلب {a.get('category','')}: {revision[:300]}",dev["id"])
                propose_tools(c,a["category"])
                event(c,None,entity,eid,"revise",{"revision":revision},dev["id"]); c.commit()
                return self.send_json({"ok":True,"analysis":a,"changes":[o.get("changes",[]) for o in a.get("outputs",[])]})
            else: return self.send_json({"error":"bad_action"},400)
            event(c,None,entity,eid,action,{"method":data.get("method")},dev["id"]); c.commit(); return self.send_json({"ok":True})
        if p=="/api/dev/tools":
            action=str(data.get("action","")); pid=data.get("id")
            row=c.execute("SELECT * FROM tool_proposals WHERE id=?",(pid,)).fetchone() if pid else None
            if action=="propose":
                tid=str(data.get("tool_id",""))
                if tid not in core.TOOL_CATALOG: return self.send_json({"error":"unknown_tool"},400)
                propose_tools(c,"صوت" if tid=="faster-whisper" else "فيديو" if tid=="ffmpeg" else "طلب عام"); c.commit()
                return self.send_json({"ok":True,"proposals":[dict(r) for r in c.execute("SELECT * FROM tool_proposals ORDER BY created DESC")]})
            if not row: return self.send_json({"error":"not_found"},404)
            if action=="reject":
                c.execute("UPDATE tool_proposals SET status='rejected',updated=? WHERE id=?",(now(),pid))
                devlog(c,"tool_rejected",f"رفض أبو الحسن تثبيت {row['name']}"); c.commit()
                return self.send_json({"ok":True,"status":"rejected"})
            if action=="approve_install":
                if not data.get("confirm"): return self.send_json({"error":"confirm_required","detail":"التثبيت يحتاج موافقتك الصريحة"},403)
                c.execute("UPDATE tool_proposals SET status='approved',updated=? WHERE id=?",(now(),pid)); c.commit()
                res=core.install_tool(row["tool_id"])
                st="installed" if res["ok"] else "approved_not_installed"
                c.execute("UPDATE tool_proposals SET status=?,result=?,updated=? WHERE id=?",(st,res["detail"],now(),pid))
                devlog(c,"tool_install",f"{row['name']}: {res['detail']}"); c.commit()
                return self.send_json({"ok":res["ok"],"status":st,"detail":res["detail"]})
            return self.send_json({"error":"bad_action"},400)
        if p.startswith("/api/toolbox/"):
            act=p.rsplit("/",1)[-1]
            if act=="suggest": out=toolbox.suggest_tools(data.get("task",""))
            elif act=="orchestrate": out=toolbox.orchestrate(DATA,data.get("goal",""),data.get("code",""),data.get("project",""))
            elif act=="scan":
                proj=str(data.get("project","")); pd=None
                if proj:
                    cand=(DATA/"workspace"/"projects"/proj).resolve()
                    if str(cand).startswith(str((DATA/"workspace"/"projects").resolve())): pd=cand
                out=toolbox.security_scan(data.get("code",""),pd)
            elif act=="memory": out=toolbox.project_memory(DATA,data.get("action","list"),data.get("project",""),data.get("note",""),data.get("q",""),data.get("id",""))
            elif act=="convert": out=toolbox.doc_to_markdown(data.get("text",""),data.get("kind","auto"))
            elif act=="compress": out=toolbox.context_compress(data.get("text",""))
            elif act=="marketing-system": out=toolbox.marketing_system(data.get("topic",""),data.get("platform","تيك توك"),data.get("audience",""))
            elif act=="blender": out=toolbox.blender_scene(DATA,data.get("prompt",""),data.get("shape","cube"),data.get("color","green"),bool(data.get("animate",True)))
            elif act=="reel-team": out=toolbox.reel_team(data.get("topic",""),data.get("platform","تيك توك"))
            elif act=="extract": out=toolbox.web_extract(data.get("url",""),bool(data.get("confirm")))
            elif act=="analytics": out=toolbox.analytics(DATA,data.get("action","summary"),data.get("event",""))
            elif act=="companion": out=toolbox.companion_profile(DATA,data.get("action","get"),data.get("instructions"))
            elif act=="moneyprinter": out=toolbox.money_printer(DATA,data.get("topic",""))
            elif act=="jellyfin": out=toolbox.jellyfin(DATA,data.get("action","plan"),bool(data.get("confirm")))
            elif act=="api-anything": out=toolbox.api_anything(data.get("target",""),bool(data.get("confirm_terms")))
            elif act=="family-site": out=family_site.run(DATA,data.get("action","status"),**{k:v for k,v in data.items() if k!="action"})
            elif act=="generate": out=generation.generate(DATA,data.get("kind","status"),data.get("prompt",""),**{k:v for k,v in data.items() if k not in ("kind","prompt")})
            else: out={"ok":False,"error":"not_found"}
            devlog(c,"toolbox:"+act,str(data.get("goal") or data.get("task") or "")[:120]); c.commit()
            return self.send_json(out,200 if out.get("ok") else 400)
        if p.startswith("/api/prospect/"):
            act=p.rsplit("/",1)[-1]
            if act=="add": out=prospect_preview.create_prospect(DATA,data)
            elif act=="run": out=prospect_preview.run_due_jobs(DATA)
            elif act=="pause": out=prospect_preview.set_paused(DATA,True)
            elif act=="resume": out=prospect_preview.set_paused(DATA,False)
            elif act=="approve-send":
                if not data.get("confirm"): return self.send_json({"error":"approval_required","detail":"اعتماد الإرسال يحتاج موافقتك الصريحة"},403)
                out=prospect_preview.approve_send(DATA,str(data.get("id","")))
            elif act=="report": out=prospect_preview.daily_report(DATA,force=True)
            else: out={"ok":False,"error":"not_found"}
            devlog(c,"prospect:"+act,str(data.get("name") or data.get("id") or "")[:100]); c.commit()
            return self.send_json(out,200 if out.get("ok") else 400)
        if p.startswith("/api/complete/"):
            act=p.rsplit("/",1)[-1]
            if act=="cta": out=complete_tools.cta_plan(data.get("topic",""),data.get("next_topic",""),data.get("next_when",""),data.get("platform","يوتيوب"))
            elif act=="obs": out=complete_tools.obs_scene_collection(DATA,data.get("name","نعناع"))
            elif act=="image-scripts": out=complete_tools.image_batch_scripts(DATA,data.get("title","نعناع"))
            elif act=="libreoffice": out=complete_tools.libreoffice_convert(DATA,data.get("title","مستند نعناع"),data.get("content",""),data.get("format","pdf"))
            elif act=="ytdlp": out=complete_tools.ytdlp(DATA,data.get("url",""),data.get("action","info"),bool(data.get("confirm")),bool(data.get("allowed")))
            elif act=="install-all": out=complete_tools.install_all_scripts(DATA)
            elif act=="backup": out=complete_tools.backup_full(DATA,bool(data.get("confirm")))
            elif act=="push-subscribe": out=complete_tools.push_subscribe(DATA,data.get("subscription") or {})
            elif act=="push-send": out=complete_tools.push_send(DATA,data.get("title","نعناع"),data.get("body",""),data.get("url","/"),bool(data.get("confirm")))
            elif act=="jobs": out=complete_tools.local_jobs(DATA,data.get("action","list"),data)
            elif act=="health": out=complete_tools.health_audit(DATA)
            else: out={"ok":False,"error":"not_found"}
            devlog(c,"complete:"+act,str(data.get("topic") or data.get("title") or "")[:100]); c.commit()
            return self.send_json(out,403 if out.get("needs_confirm") else 200 if out.get("ok") else 400)
        if p=="/api/marketing/run":
            out=marketing_team.run(c,str(data.get("tool","")),data.get("topic",""),data.get("platform",""),bool(data.get("confirm")))
            devlog(c,"marketing",str(data.get("tool",""))[:80]); c.commit()
            return self.send_json(out,403 if out.get("needs_confirm") else 200 if out.get("ok") else 400)
        if p=="/api/watch/session":
            out=watch_sessions.mark_session(DATA,str(data.get("platform","")),bool(data.get("signed_in",True)))
            return self.send_json(out,200 if out.get("ok") else 400)
        if p=="/api/watch/open":
            out=watch_sessions.open_watch(DATA,str(data.get("platform","")),data.get("url",""))
            return self.send_json(out,200 if out.get("ok") else 400)
        if p=="/api/search":
            return self.send_json(power_tools.web_search(data.get("q",""),int(data.get("limit",8) or 8)))
        if p=="/api/code/run-direct":
            out=power_tools.run_code_direct(DATA,data.get("language","python"),data.get("code",""),data.get("stdin",""),data.get("timeout",20),bool(data.get("confirm")))
            devlog(c,"code:direct",str(data.get("language","python"))+" -> "+("نجح" if out.get("ok") else "لم ينجح")); c.commit()
            return self.send_json(out,200 if out.get("ok") or out.get("needs_confirm") else 400)
        if p=="/api/connectors/test":
            return self.send_json(connectors.test_connector(c,DATA,str(data.get("id",""))))
        if p=="/api/connectors/add":
            if not data.get("confirm"): return self.send_json({"error":"approval_required","detail":"إضافة موصل تحتاج موافقتك الصريحة"},403)
            out=connectors.add_connector(DATA,data); devlog(c,"connector_add",str(data.get("name",""))[:80]); c.commit()
            return self.send_json(out,200 if out.get("ok") else 400)
        if p=="/api/aivideo":
            out=connectors.aivideo_submit(c,DATA,data.get("prompt",""),str(data.get("provider","custom")),bool(data.get("confirm")))
            devlog(c,"aivideo",out.get("detail","")[:160]); c.commit()
            return self.send_json(out,403 if out.get("needs_confirm") else 200 if out.get("ok") else 400)
        if p=="/api/canva/connect":
            return self.send_json(connectors.canva_connect_url(c,DATA))
        if p=="/api/browser/task":
            out=connectors.browser_task(c,data.get("url",""),data.get("goal",""),bool(data.get("confirm")))
            devlog(c,"browser",str(data.get("url",""))[:160]); c.commit()
            return self.send_json(out,403 if out.get("needs_confirm") else 200 if out.get("ok") else 400)
        if p=="/api/studio/design":
            out=studio.make_design(data,UPLOADS)
            if "error" not in out: devlog(c,"design","صممت تصميمًا محليًا: "+str(data.get("title",""))[:80]); c.commit()
            return self.send_json(out,400 if "error" in out else 200)
        if p=="/api/studio/video":
            out=studio.make_video(data,UPLOADS)
            if "error" not in out: devlog(c,"video","جهزت فيديو: سكربت وترجمة"+(" ومعاينة مرندرة" if out["result"]["preview_file"] else " دون رندر")); c.commit()
            return self.send_json(out,400 if "error" in out else 200)
        if p.startswith("/api/code/"):
            proj=str(data.get("project","")); rel=str(data.get("path",""))
            try:
                if p=="/api/code/projects": out=studio.create_project(DATA,data.get("name",""),data.get("template","python"))
                elif p=="/api/code/file": out=studio.write_file(DATA,proj,rel,data.get("content",""))
                elif p=="/api/code/delete":
                    if not data.get("confirm"): return self.send_json({"error":"approval_required","detail":"الحذف يحتاج موافقتك الصريحة"},403)
                    out=studio.delete_path(DATA,proj,rel)
                elif p=="/api/code/run": out=studio.run_code(DATA,proj,rel)
                elif p=="/api/code/tests": out=studio.run_tests(DATA,proj)
                elif p=="/api/code/git": out=studio.git_op(DATA,proj,str(data.get("op","status")),bool(data.get("confirm")),data.get("message",""))
                else: return self.send_json({"error":"not_found"},404)
            except ValueError:
                return self.send_json({"error":"path_escape","detail":"مسار خارج مجلد المشروع مرفوض"},400)
            if p in ("/api/code/run","/api/code/tests","/api/code/git"):
                detail=str(out.get("stderr") or out.get("stdout") or out.get("honesty") or "")[-1000:]
                c.execute("INSERT INTO code_runs VALUES(?,?,?,?,?,?,?)",
                          (str(uuid.uuid4()),proj,rel,p.split("/")[-1],1 if out.get("ok") else 0,detail,now()))
                devlog(c,"code:"+p.split("/")[-1],f"{proj}/{rel} -> {'نجح' if out.get('ok') else 'فشل'}")
                c.commit()
            return self.send_json(out,400 if "error" in out and out.get("error")!="approval_required" else 403 if out.get("error")=="approval_required" else 200)
        if p=="/api/workspace/search":
            term=str(data.get("q","")).strip()[:120]
            if not term: return self.send_json({"error":"اكتب كلمة البحث"},400)
            like="%"+term+"%"
            hits={"tasks":[dict(r) for r in c.execute("SELECT id,title,status FROM tasks WHERE title LIKE ? LIMIT 10",(like,))],
                  "messages":[dict(r) for r in c.execute("SELECT id,body FROM messages WHERE body LIKE ? LIMIT 10",(like,))],
                  "learning":[dict(r) for r in c.execute("SELECT id,body FROM learning WHERE body LIKE ? LIMIT 10",(like,))],
                  "projects":[p2 for p2 in studio.list_projects(DATA) if term.lower() in p2["name"].lower()]}
            return self.send_json({"q":term,"hits":hits})
        if p.startswith("/api/vault/") or p.startswith("/api/cache/") or p.startswith("/api/extensions"):
            a=self.require(c)
            if not a: return
            try:
                if p=="/api/vault/put": out=vault.vault_put(DATA,data.get("name",""),data.get("body",""))
                elif p=="/api/vault/read": out=vault.vault_read(DATA,data.get("id",""))
                elif p=="/api/vault/delete": out=vault.vault_delete(DATA,data.get("id",""))
                elif p=="/api/vault/backup": out=vault.vault_backup(DATA,DB_PATH)
                elif p=="/api/vault/restore": out=vault.vault_restore(DATA,data.get("backup_id",""),DB_PATH)
                elif p=="/api/vault/wipe": out=vault.vault_wipe(DATA,bool(data.get("confirm")))
                elif p=="/api/cache/rebuild": out=vault.cache_rebuild(DATA,DB_PATH)
                elif p=="/api/extensions/install": out=vault.install_extension(c,DATA,data.get("source",""))
                elif p=="/api/extensions/run": out=vault.run_extension(c,DATA,data.get("id",""),data.get("args",""))
                elif p=="/api/extensions/delete": out=vault.delete_extension(c,DATA,data.get("id",""))
                else: out={"ok":False,"error":"not_found"}
            except Exception as e: out={"ok":False,"error":"vault_ext_error","detail":str(e)[:300]}
            if p.startswith("/api/extensions") and out.get("ok"):
                devlog(c,"extension",f"{p}: {out.get('name') or out.get('deleted') or ''} {out.get('status','')}"); c.commit()
            return self.send_json(out,200 if out.get("ok") else 400)
        if p in ("/api/tasks","/api/learning","/api/sync/push"):
            ops=data.get("ops") if p=="/api/sync/push" else [data]
            applied=[]
            for op in ops or []:
                entity=op.get("entity") or ("task" if p=="/api/tasks" else "learning")
                eid=op.get("id") or str(uuid.uuid4()); upd=int(op.get("updated") or now())
                if entity=="task":
                    old=c.execute("SELECT updated,device_id FROM tasks WHERE id=?",(eid,)).fetchone()
                    if not old or (upd,dev["id"])>(old["updated"],old["device_id"]):
                        title=str(op.get("title",""))[:500]; st=str(op.get("status","awaiting_approval"))[:40]
                        if st=="new": st="awaiting_approval"
                        c.execute("INSERT INTO tasks(id,title,status,device_id,created,updated,kind,message_id,analysis) VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET title=excluded.title,status=excluded.status,device_id=excluded.device_id,updated=excluded.updated,analysis=excluded.analysis",
                                  (eid,title,st,dev["id"],op.get("created") or now(),upd,op.get("kind","text"),op.get("message_id"),json.dumps(analyze(title,learning=learning_list(c)),ensure_ascii=False)))
                elif entity=="learning":
                    if op.get("action")=="delete": c.execute("DELETE FROM learning WHERE id=?",(eid,))
                    else: c.execute("INSERT OR IGNORE INTO learning(id,body,device_id,created,updated) VALUES(?,?,?,?,?)",(eid,str(op.get("body",""))[:10000],dev["id"],op.get("created") or now(),upd))
                else: continue
                event(c,op.get("op_id"),entity,eid,"upsert",op,dev["id"]); applied.append(eid)
            c.commit(); return self.send_json({"ok":True,"applied":applied})
        self.send_json({"error":"not_found"},404)

if __name__=="__main__":
    db().close(); prospect_preview.start_worker(DATA); complete_tools.start_worker(DATA); port=int(os.environ.get("PORT","8765")); host=os.environ.get("HOST","0.0.0.0")
    print(f"Naanaa running http://{host}:{port} data={DATA}",flush=True)
    ThreadingHTTPServer((host,port),H).serve_forever()
