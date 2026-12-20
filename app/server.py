#!/usr/bin/env python3
"""Naanaa local server: Python stdlib + SQLite. No paid dependencies."""
import base64, hashlib, hmac, json, mimetypes, os, secrets, sqlite3, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
DATA = Path(os.environ.get("NAANAA_DATA", ROOT / "data"))
DB_PATH = DATA / "naanaa.db"
UPLOADS = DATA / "uploads"
ALLOWED_EMAIL = os.environ.get("NAANAA_EMAIL", "").strip().lower()
INBOX_CODE = os.environ.get("NAANAA_INBOX_CODE", "")
MAX_BODY = 12 * 1024 * 1024

def now(): return int(time.time())
def digest(v): return hashlib.sha256(v.encode()).hexdigest()
def code_hash(code, salt=None):
    salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", code.encode(), bytes.fromhex(salt), 200_000)
    return salt, dk.hex()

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
    """)
    if INBOX_CODE:
        salt, h = code_hash(INBOX_CODE)
        c.execute("INSERT OR REPLACE INTO settings VALUES('inbox_salt',?)",(salt,))
        c.execute("INSERT OR REPLACE INTO settings VALUES('inbox_hash',?)",(h,))
    c.commit(); return c

def event(c, op_id, entity, eid, action, payload, device):
    c.execute("INSERT OR IGNORE INTO events(op_id,entity,entity_id,action,payload,device_id,created) VALUES(?,?,?,?,?,?,?)",
              (op_id or str(uuid.uuid4()), entity, eid, action, json.dumps(payload, ensure_ascii=False), device, now()))

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send_json(self, obj, status=200):
        b=json.dumps(obj,ensure_ascii=False).encode(); self.send_response(status)
        self.send_header("Content-Type","application/json; charset=utf-8"); self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b)
    def body(self):
        n=int(self.headers.get("Content-Length",0))
        if n>MAX_BODY: raise ValueError("too_large")
        return json.loads(self.rfile.read(n) or b"{}")
    def auth(self,c):
        t=self.headers.get("Authorization","").removeprefix("Bearer ").strip()
        if not t: return None
        r=c.execute("SELECT * FROM sessions WHERE token_hash=?",(digest(t),)).fetchone()
        if not r: return None
        d=c.execute("SELECT * FROM devices WHERE id=? AND deleted=0",(r["device_id"],)).fetchone()
        return (r,d) if d else None
    def require(self,c):
        a=self.auth(c)
        if not a: self.send_json({"error":"unauthorized"},401)
        return a
    def do_GET(self):
        u=urlparse(self.path); p=u.path
        if p.startswith("/api/"): return self.api_get(p,parse_qs(u.query))
        rel="index.html" if p=="/" else p.lstrip("/")
        f=(STATIC/rel).resolve()
        if STATIC.resolve() not in f.parents and f!=STATIC.resolve(): return self.send_error(404)
        if not f.is_file(): f=STATIC/"index.html"
        b=f.read_bytes(); self.send_response(200); self.send_header("Content-Type",mimetypes.guess_type(f)[0] or "application/octet-stream")
        self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b)
    def api_get(self,p,q):
        c=db()
        if p=="/api/health": return self.send_json({"ok":True,"service":"naanaa","time":now(),"email_configured":bool(ALLOWED_EMAIL),"inbox_configured":bool(c.execute("SELECT v FROM settings WHERE k='inbox_hash'").fetchone())})
        a=self.require(c)
        if not a: return
        sess,dev=a
        if p=="/api/me": return self.send_json({"email":sess["email"],"device":dict(dev),"leader":bool(dev["leader"])})
        if p=="/api/devices":
            if not dev["leader"]: return self.send_json({"error":"leader_only"},403)
            rows=[dict(r) for r in c.execute("SELECT id,name,ua,leader,deleted,created,last_seen FROM devices ORDER BY created")]
            return self.send_json({"count":len([r for r in rows if not r["deleted"]]),"devices":rows})
        if p=="/api/tasks": return self.send_json({"tasks":[dict(r) for r in c.execute("SELECT * FROM tasks ORDER BY updated DESC")]})
        if p=="/api/learning": return self.send_json({"learning":[dict(r) for r in c.execute("SELECT * FROM learning ORDER BY updated DESC")]})
        if p=="/api/messages":
            t=self.headers.get("X-Inbox-Token","")
            r=c.execute("SELECT * FROM inbox_sessions WHERE token_hash=? AND expires>?",(digest(t),now())).fetchone() if t else None
            if not r: return self.send_json({"error":"inbox_locked"},403)
            return self.send_json({"messages":[dict(x) for x in c.execute("SELECT id,kind,body,file_name,mime,device_id,created FROM messages ORDER BY created DESC")]})
        if p.startswith("/api/messages/") and p.endswith("/audio"):
            t=self.headers.get("X-Inbox-Token","")
            if not c.execute("SELECT 1 FROM inbox_sessions WHERE token_hash=? AND expires>?",(digest(t),now())).fetchone(): return self.send_json({"error":"inbox_locked"},403)
            mid=p.split("/")[3]; r=c.execute("SELECT * FROM messages WHERE id=?",(mid,)).fetchone()
            if not r or not r["file_name"]: return self.send_json({"error":"not_found"},404)
            f=UPLOADS/r["file_name"]; b=f.read_bytes(); self.send_response(200); self.send_header("Content-Type",r["mime"] or "audio/webm"); self.send_header("Content-Length",str(len(b))); self.end_headers(); return self.wfile.write(b)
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
        if p=="/api/login":
            email=str(data.get("email","")).strip().lower(); fp=str(data.get("fingerprint","")).strip(); name=str(data.get("device_name","جهاز")).strip()[:80] or "جهاز"
            if not ALLOWED_EMAIL: return self.send_json({"error":"email_not_configured"},503)
            if email!=ALLOWED_EMAIL or not fp: return self.send_json({"error":"invalid_email"},401)
            dev=c.execute("SELECT * FROM devices WHERE fingerprint=?",(fp,)).fetchone(); leader_token=None
            if not dev:
                first=c.execute("SELECT COUNT(*) n FROM devices WHERE deleted=0").fetchone()["n"]==0
                did=str(uuid.uuid4())
                if first:
                    leader_token=secrets.token_urlsafe(32)
                    c.execute("INSERT INTO devices VALUES(?,?,?,?,1,?,0,?,?)",(did,fp,name,self.headers.get("User-Agent",""),digest(leader_token),now(),now()))
                else:
                    c.execute("INSERT INTO devices VALUES(?,?,?,?,0,NULL,0,?,?)",(did,fp,name,self.headers.get("User-Agent",""),now(),now()))
                dev=c.execute("SELECT * FROM devices WHERE id=?",(did,)).fetchone()
            elif dev["deleted"]: return self.send_json({"error":"device_deleted"},403)
            else: c.execute("UPDATE devices SET name=?,last_seen=? WHERE id=?",(name,now(),dev["id"]))
            token=secrets.token_urlsafe(32); c.execute("INSERT INTO sessions VALUES(?,?,?,?)",(digest(token),email,dev["id"],now())); c.commit()
            return self.send_json({"token":token,"device_id":dev["id"],"leader":bool(dev["leader"]),"leader_token":leader_token})
        a=self.require(c)
        if not a: return
        sess,dev=a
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
                raw=base64.b64decode(data.get("audio_base64",""),validate=True)
                if len(raw)>8*1024*1024: return self.send_json({"error":"audio_too_large"},413)
                mime=data.get("mime","audio/webm"); ext=".webm" if "webm" in mime else ".ogg" if "ogg" in mime else ".bin"; fn=mid+ext; (UPLOADS/fn).write_bytes(raw)
            elif not body.strip(): return self.send_json({"error":"empty_message"},400)
            c.execute("INSERT OR IGNORE INTO messages VALUES(?,?,?,?,?,?,?,?)",(mid,kind,body,fn,mime,dev["id"],now(),now()))
            event(c,data.get("op_id"),"message",mid,"create",{"kind":kind},dev["id"]); c.commit(); return self.send_json({"ok":True,"id":mid})
        if p in ("/api/tasks","/api/learning","/api/sync/push"):
            ops=data.get("ops") if p=="/api/sync/push" else [data]
            applied=[]
            for op in ops or []:
                entity=op.get("entity") or ("task" if p=="/api/tasks" else "learning")
                eid=op.get("id") or str(uuid.uuid4()); upd=int(op.get("updated") or now())
                if entity=="task":
                    old=c.execute("SELECT updated,device_id FROM tasks WHERE id=?",(eid,)).fetchone()
                    if not old or (upd,dev["id"])>(old["updated"],old["device_id"]):
                        c.execute("INSERT INTO tasks VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET title=excluded.title,status=excluded.status,device_id=excluded.device_id,updated=excluded.updated",
                                  (eid,str(op.get("title",""))[:500],str(op.get("status","new"))[:40],dev["id"],op.get("created") or now(),upd))
                elif entity=="learning":
                    c.execute("INSERT OR IGNORE INTO learning VALUES(?,?,?,?,?)",(eid,str(op.get("body",""))[:10000],dev["id"],op.get("created") or now(),upd))
                else: continue
                event(c,op.get("op_id"),entity,eid,"upsert",op,dev["id"]); applied.append(eid)
            c.commit(); return self.send_json({"ok":True,"applied":applied})
        self.send_json({"error":"not_found"},404)

if __name__=="__main__":
    db().close(); port=int(os.environ.get("PORT","8765")); host=os.environ.get("HOST","0.0.0.0")
    print(f"Naanaa running http://{host}:{port} data={DATA}",flush=True)
    ThreadingHTTPServer((host,port),H).serve_forever()
