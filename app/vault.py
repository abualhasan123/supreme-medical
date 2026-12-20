#!/usr/bin/env python3
"""Naanaa secure vault + fast compressed cache + GitHub extensions.

Stdlib only. Encryption: XChaCha20 stream (pure python) + HMAC-SHA256
encrypt-then-MAC, key derived with PBKDF2 from NAANAA_VAULT_SECRET
(or NAANAA_INBOX_CODE) env secret. No secret is ever stored in code/GitHub.
Extensions: one-command install from a GitHub URL or owner/repo (or local
git path for tests), safety scan, isolated dir, performance test, rollback
on failure, chat shortcut registration in SQLite.
"""
import hashlib, hmac, json, os, re, secrets, shutil, sqlite3, struct
import subprocess, sys, time, uuid, zlib
from pathlib import Path

# ---------- XChaCha20 (pure python, RFC 8439 + HChaCha20) ----------
def _rotl(v, n): return ((v << n) | (v >> (32 - n))) & 0xFFFFFFFF
def _qr(s, a, b, c, d):
    s[a] = (s[a] + s[b]) & 0xFFFFFFFF; s[d] ^= s[a]; s[d] = _rotl(s[d], 16)
    s[c] = (s[c] + s[d]) & 0xFFFFFFFF; s[b] ^= s[c]; s[b] = _rotl(s[b], 12)
    s[a] = (s[a] + s[b]) & 0xFFFFFFFF; s[d] ^= s[a]; s[d] = _rotl(s[d], 8)
    s[c] = (s[c] + s[d]) & 0xFFFFFFFF; s[b] ^= s[c]; s[b] = _rotl(s[b], 7)
def _chacha_block(key, nonce, counter):
    consts = [0x61707865, 0x3320646E, 0x79622D32, 0x6B206574]
    st = consts + list(struct.unpack("<8I", key)) + [counter] + list(struct.unpack("<3I", nonce))
    w = st[:]
    for _ in range(10):
        _qr(w,0,4,8,12); _qr(w,1,5,9,13); _qr(w,2,6,10,14); _qr(w,3,7,11,15)
        _qr(w,0,5,10,15); _qr(w,1,6,11,12); _qr(w,2,7,8,13); _qr(w,3,4,9,14)
    return struct.pack("<16I", *[((w[i] + st[i]) & 0xFFFFFFFF) for i in range(16)])
def _hchacha(key, nonce16):
    consts = [0x61707865, 0x3320646E, 0x79622D32, 0x6B206574]
    st = consts + list(struct.unpack("<8I", key)) + list(struct.unpack("<4I", nonce16))
    for _ in range(10):
        _qr(st,0,4,8,12); _qr(st,1,5,9,13); _qr(st,2,6,10,14); _qr(st,3,7,11,15)
        _qr(st,0,5,10,15); _qr(st,1,6,11,12); _qr(st,2,7,8,13); _qr(st,3,4,9,14)
    return struct.pack("<4I", st[0], st[1], st[2], st[3]) + struct.pack("<4I", st[12], st[13], st[14], st[15])
def xchacha20_xor(key, nonce24, data):
    sub = _hchacha(key, nonce24[:16])
    nonce = b"\x00\x00\x00\x00" + nonce24[16:]
    out = bytearray(); counter = 0
    for i in range(0, len(data), 64):
        block = _chacha_block(sub, nonce, counter); counter += 1
        chunk = data[i:i+64]
        out += bytes(a ^ b for a, b in zip(chunk, block))
    return bytes(out)

def vault_secret():
    return (os.environ.get("NAANAA_VAULT_SECRET", "").strip()
            or os.environ.get("NAANAA_INBOX_CODE", "").strip())

def _derive(secret, salt):
    dk = hashlib.pbkdf2_hmac("sha256", secret.encode(), salt, 200_000, dklen=64)
    return dk[:32], dk[32:]  # enc key, mac key

def encrypt_blob(secret, plaintext: bytes) -> dict:
    salt, nonce = secrets.token_bytes(16), secrets.token_bytes(24)
    ek, mk = _derive(secret, salt)
    ct = xchacha20_xor(ek, nonce, plaintext)
    mac = hmac.new(mk, salt + nonce + ct, hashlib.sha256).hexdigest()
    return {"v": 1, "alg": "XChaCha20+HMAC-SHA256+PBKDF2",
            "salt": salt.hex(), "nonce": nonce.hex(), "ct": ct.hex(), "mac": mac}

def decrypt_blob(secret, env: dict) -> bytes:
    salt, nonce, ct = bytes.fromhex(env["salt"]), bytes.fromhex(env["nonce"]), bytes.fromhex(env["ct"])
    ek, mk = _derive(secret, salt)
    expect = hmac.new(mk, salt + nonce + ct, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expect, env.get("mac", "")):
        raise ValueError("vault_mac_mismatch")
    return xchacha20_xor(ek, nonce, ct)

# ---------- Vault store ----------
def _vdir(data): d = Path(data) / "vault"; d.mkdir(parents=True, exist_ok=True); return d
def vault_status(data):
    d = _vdir(data)
    items = list(d.glob("*.enc")); backups = list((Path(data) / "backups").glob("*.enc")) if (Path(data)/"backups").exists() else []
    return {"configured": bool(vault_secret()), "items": len(items),
            "bytes": sum(f.stat().st_size for f in items), "backups": len(backups),
            "alg": "XChaCha20 + HMAC-SHA256، مفتاح PBKDF2 من سر البيئة",
            "honesty": "المحتوى مشفر على الجهاز؛ فقدان سر البيئة يعني تعذر فك التشفير. لا أسرار في GitHub."}
def vault_put(data, name, body):
    secret = vault_secret()
    if not secret: return {"ok": False, "error": "vault_not_configured", "detail": "اضبط NAANAA_VAULT_SECRET أو رمز الوارد في البيئة أولًا"}
    vid = str(uuid.uuid4())
    payload = json.dumps({"name": str(name)[:200], "body": str(body)[:200000], "created": int(time.time())}, ensure_ascii=False).encode()
    env = encrypt_blob(secret, payload); env["id"] = vid; env["name"] = str(name)[:200]; env["created"] = int(time.time())
    (_vdir(data) / f"{vid}.enc").write_text(json.dumps(env), encoding="utf-8")
    return {"ok": True, "id": vid, "name": env["name"]}
def vault_list(data):
    out = []
    for f in sorted(_vdir(data).glob("*.enc")):
        try:
            e = json.loads(f.read_text(encoding="utf-8"))
            out.append({"id": e["id"], "name": e.get("name", ""), "created": e.get("created"), "bytes": f.stat().st_size})
        except Exception: pass
    return {"items": out}
def vault_read(data, vid):
    secret = vault_secret(); f = _vdir(data) / f"{Path(str(vid)).name}.enc"
    if not secret or not f.is_file(): return {"ok": False, "error": "not_found_or_not_configured"}
    try:
        plain = decrypt_blob(secret, json.loads(f.read_text(encoding="utf-8")))
        return {"ok": True, **json.loads(plain)}
    except Exception:
        return {"ok": False, "error": "decrypt_failed", "detail": "السر غير صحيح أو الملف تالف"}
def vault_delete(data, vid):
    f = _vdir(data) / f"{Path(str(vid)).name}.enc"
    if f.is_file(): f.unlink(); return {"ok": True, "deleted": vid}
    return {"ok": False, "error": "not_found"}
def vault_backup(data, db_path=None):
    secret = vault_secret()
    if not secret: return {"ok": False, "error": "vault_not_configured"}
    items = []
    for f in _vdir(data).glob("*.enc"):
        try: items.append(json.loads(f.read_text(encoding="utf-8")))
        except Exception: pass
    snapshot = {"created": int(time.time()), "vault_items": items}
    if db_path and Path(db_path).is_file():
        c = sqlite3.connect(db_path); c.row_factory = sqlite3.Row
        for t in ("tasks", "messages", "learning", "saved_outputs"):
            try: snapshot[t] = [dict(r) for r in c.execute(f"SELECT * FROM {t}")]
            except Exception: snapshot[t] = []
        c.close()
    bdir = Path(data) / "backups"; bdir.mkdir(parents=True, exist_ok=True)
    bid = time.strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(3)
    env = encrypt_blob(secret, json.dumps(snapshot, ensure_ascii=False).encode())
    (bdir / f"{bid}.enc").write_text(json.dumps(env), encoding="utf-8")
    return {"ok": True, "backup_id": bid, "vault_items": len(items),
            "rows": {t: len(snapshot.get(t, [])) for t in ("tasks", "messages", "learning", "saved_outputs")}}
def vault_restore(data, backup_id, db_path=None):
    secret = vault_secret(); f = Path(data) / "backups" / f"{Path(str(backup_id)).name}.enc"
    if not secret or not f.is_file(): return {"ok": False, "error": "backup_not_found"}
    try:
        snap = json.loads(decrypt_blob(secret, json.loads(f.read_text(encoding="utf-8"))))
    except Exception:
        return {"ok": False, "error": "decrypt_failed"}
    restored = 0
    for e in snap.get("vault_items", []):
        (_vdir(data) / f"{e['id']}.enc").write_text(json.dumps(e), encoding="utf-8"); restored += 1
    rows = {}
    if db_path:
        c = sqlite3.connect(db_path)
        for t in ("tasks", "messages", "learning", "saved_outputs"):
            n = 0
            for r in snap.get(t, []):
                cols = [k for k in r if k in {x[1] for x in c.execute(f"PRAGMA table_info({t})")}]
                if not cols: continue
                try:
                    c.execute(f"INSERT OR IGNORE INTO {t}({','.join(cols)}) VALUES({','.join('?'*len(cols))})",
                              [r[k] for k in cols]); n += c.rowcount
                except Exception: pass
            rows[t] = n
        c.commit(); c.close()
    return {"ok": True, "vault_items_restored": restored, "rows_restored": rows}
def vault_wipe(data, confirm):
    if not confirm: return {"ok": False, "error": "confirm_required"}
    n = 0
    for f in _vdir(data).glob("*.enc"): f.unlink(); n += 1
    return {"ok": True, "wiped": n}

# ---------- Fast compressed cache + search index ----------
def _tokens(text):
    return [t for t in re.split(r"[^\w\u0600-\u06FF]+", str(text).lower()) if len(t) > 1]
def cache_rebuild(data, db_path):
    t0 = time.time()
    c = sqlite3.connect(db_path); c.row_factory = sqlite3.Row
    docs = []
    for kind, sql, field in (("task", "SELECT id,title AS body,updated FROM tasks", "body"),
                             ("message", "SELECT id,body,created AS updated FROM messages WHERE kind='text'", "body"),
                             ("learning", "SELECT id,body,updated FROM learning", "body")):
        try:
            for r in c.execute(sql):
                docs.append({"kind": kind, "id": r["id"], "body": str(r["body"] or "")[:2000], "updated": r["updated"]})
        except Exception: pass
    c.close()
    uploads = Path(data) / "uploads"
    files = [{"kind": "file", "id": f.name, "body": f.name, "updated": int(f.stat().st_mtime)}
             for f in uploads.glob("*") if f.is_file()] if uploads.exists() else []
    docs += files
    index = {}
    for i, d in enumerate(docs):
        for tok in set(_tokens(d["body"])):
            index.setdefault(tok, []).append(i)
    raw = json.dumps({"docs": docs, "index": index, "built": int(time.time())}, ensure_ascii=False).encode()
    comp = zlib.compress(raw, 9)
    cdir = Path(data) / "cache"; cdir.mkdir(parents=True, exist_ok=True)
    (cdir / "fast-cache.zlib").write_bytes(comp)
    meta = {"docs": len(docs), "tokens": len(index), "raw_bytes": len(raw),
            "compressed_bytes": len(comp),
            "ratio": round(len(comp) / len(raw), 3) if raw else 0,
            "build_ms": round((time.time() - t0) * 1000, 1), "built": int(time.time())}
    (cdir / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    return {"ok": True, **meta}
def _cache_load(data):
    f = Path(data) / "cache" / "fast-cache.zlib"
    if not f.is_file(): return None
    return json.loads(zlib.decompress(f.read_bytes()))
def cache_status(data, db_path):
    meta_f = Path(data) / "cache" / "meta.json"
    if not meta_f.is_file():
        return {"built": False, "detail": "لم تُبنَ الذاكرة السريعة بعد؛ اضغط إعادة البناء"}
    meta = json.loads(meta_f.read_text(encoding="utf-8"))
    stale = Path(db_path).is_file() and Path(db_path).stat().st_mtime > meta.get("built", 0)
    return {"built": True, "stale": bool(stale), **meta,
            "honesty": "أحجام وأزمنة مقاسة فعليًا على هذا الجهاز؛ المزامنة بإعادة البناء عند تغير قاعدة البيانات."}
def cache_search(data, query, db_path=None):
    t0 = time.time(); cache = _cache_load(data)
    if cache is None and db_path:
        cache_rebuild(data, db_path); cache = _cache_load(data)
    if cache is None: return {"ok": False, "error": "cache_not_built", "results": []}
    toks = _tokens(query); hits = None
    for tok in toks:
        ids = set(cache["index"].get(tok, []))
        hits = ids if hits is None else hits & ids
    results = [cache["docs"][i] for i in sorted(hits or [])][:50]
    return {"ok": True, "results": results, "count": len(results),
            "search_ms": round((time.time() - t0) * 1000, 2)}

# ---------- GitHub extensions: one-command install ----------
DANGEROUS = [r"\beval\s*\(", r"\bexec\s*\(", r"os\.system", r"subprocess\.(?:Popen|run|call)",
             r"socket\.socket", r"urllib\.request\.urlopen", r"requests\.(?:get|post)",
             r"shutil\.rmtree", r"os\.remove", r"__import__", r"base64\.b64decode"]
PERMISSIVE = ("mit", "apache", "bsd", "isc", "unlicense", "mpl", "lgpl", "gpl", "cc0")
MAX_EXT_BYTES = 50 * 1024 * 1024

def parse_ext_source(src):
    src = str(src).strip()
    m = re.match(r"^(?:https?://github\.com/|git@github\.com:)([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", src)
    if m: return {"owner": m.group(1), "repo": m.group(2), "url": f"https://github.com/{m.group(1)}/{m.group(2)}.git"}
    m = re.match(r"^([\w.-]+)/([\w.-]+)$", src)
    if m: return {"owner": m.group(1), "repo": m.group(2), "url": f"https://github.com/{m.group(1)}/{m.group(2)}.git"}
    if src.startswith(("file://", "/", "./", "../")) or Path(src).exists():
        return {"owner": "local", "repo": Path(src.rstrip("/")).name, "url": src}
    return None

def _ext_table(c):
    c.execute("""CREATE TABLE IF NOT EXISTS extensions(
        id TEXT PRIMARY KEY,name TEXT,source TEXT,owner TEXT,status TEXT,shortcut TEXT,
        entry TEXT,license TEXT,size_bytes INTEGER,scan TEXT,perf_ms REAL,detail TEXT,
        created INTEGER,updated INTEGER)""")

def extensions_list(c):
    _ext_table(c)
    return [dict(r) for r in c.execute("SELECT * FROM extensions ORDER BY created DESC")]

def _scan_ext(path):
    findings, total = [], 0
    for f in Path(path).rglob("*"):
        if ".git" in f.parts or not f.is_file(): continue
        total += f.stat().st_size
        if f.suffix in (".py", ".js", ".sh") and f.stat().st_size < 512_000:
            try: text = f.read_text(encoding="utf-8", errors="ignore")
            except Exception: continue
            for pat in DANGEROUS:
                if re.search(pat, text):
                    findings.append({"file": str(f.relative_to(path)), "pattern": pat})
    lic = ""
    for name in ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING"):
        lf = Path(path) / name
        if lf.is_file():
            head = lf.read_text(encoding="utf-8", errors="ignore")[:2000].lower()
            lic = next((p for p in PERMISSIVE if p in head), "غير معروف")
            break
    return {"size_bytes": total, "findings": findings, "license": lic or "لا ملف ترخيص"}

def install_extension(c, data, source):
    """One command from AbuAlhassan = his approval. Safety gates still apply:
    allowlist env (optional), size, license, dangerous-code scan, isolated
    test run; any failure rolls back (directory removed)."""
    _ext_table(c)
    parsed = parse_ext_source(source)
    if not parsed:
        return {"ok": False, "error": "bad_source", "detail": "الصق رابط GitHub أو owner/repo"}
    allow = [a.strip().lower() for a in os.environ.get("NAANAA_EXT_ALLOW", "").split(",") if a.strip()]
    if allow and parsed["owner"].lower() not in allow and parsed["owner"] != "local":
        return {"ok": False, "error": "not_allowlisted",
                "detail": f"المالك {parsed['owner']} خارج قائمة السماح NAANAA_EXT_ALLOW"}
    eid = str(uuid.uuid4()); name = parsed["repo"]
    ext_root = Path(data) / "extensions"; ext_root.mkdir(parents=True, exist_ok=True)
    dest = ext_root / f"{name}-{eid[:8]}"
    def fail(stage, detail, scan=None):
        shutil.rmtree(dest, ignore_errors=True)  # rollback
        c.execute("INSERT INTO extensions VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (eid, name, str(source), parsed["owner"], "failed_rolled_back", "", "",
                   (scan or {}).get("license", ""), (scan or {}).get("size_bytes", 0),
                   json.dumps(scan or {}, ensure_ascii=False), 0, f"{stage}: {detail}",
                   int(time.time()), int(time.time()))); c.commit()
        return {"ok": False, "error": stage, "detail": detail, "rolled_back": True}
    t0 = time.time()
    r = subprocess.run(["git", "clone", "--depth", "1", parsed["url"], str(dest)],
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        return fail("clone_failed", (r.stderr or "تعذر الاستنساخ")[-300:])
    scan = _scan_ext(dest)
    if scan["size_bytes"] > MAX_EXT_BYTES:
        return fail("too_large", f"الحجم {scan['size_bytes']} يتجاوز حد 50MB", scan)
    if scan["license"] in ("لا ملف ترخيص", "غير معروف"):
        return fail("license_check", f"الترخيص: {scan['license']} — لا تثبيت دون ترخيص واضح", scan)
    if scan["findings"]:
        return fail("dangerous_code",
                    "أنماط خطرة: " + "، ".join(f"{x['file']}:{x['pattern']}" for x in scan["findings"][:5]), scan)
    manifest = {}
    mf = dest / "naanaa.json"
    if mf.is_file():
        try: manifest = json.loads(mf.read_text(encoding="utf-8"))
        except Exception: pass
    entry = manifest.get("entry") or next((n for n in ("main.py", "app.py", "index.py", "extension.py")
                                           if (dest / n).is_file()), "")
    shortcut = str(manifest.get("shortcut") or manifest.get("name") or name)[:60]
    perf_ms, test_detail = 0, "لا نقطة دخول؛ اختصار يفتح معلومات الإضافة"
    if entry:
        env = {"PATH": os.environ.get("PATH", ""), "HOME": str(dest), "PYTHONDONTWRITEBYTECODE": "1"}
        t1 = time.time()
        try:
            tr = subprocess.run([sys.executable, entry, "--naanaa-test"], cwd=dest, env=env,
                                capture_output=True, text=True, timeout=15)
            perf_ms = round((time.time() - t1) * 1000, 1)
            if tr.returncode != 0:
                return fail("test_failed", (tr.stderr or tr.stdout or "فشل اختبار التشغيل")[-300:], scan)
            test_detail = (tr.stdout or "نجح اختبار التشغيل المعزول").strip()[:300]
        except subprocess.TimeoutExpired:
            return fail("test_timeout", "تجاوز اختبار الأداء 15 ثانية", scan)
    c.execute("INSERT INTO extensions VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
              (eid, name, str(source), parsed["owner"], "installed", shortcut, entry,
               scan["license"], scan["size_bytes"], json.dumps(scan, ensure_ascii=False),
               perf_ms, test_detail, int(time.time()), int(time.time()))); c.commit()
    return {"ok": True, "id": eid, "name": name, "shortcut": shortcut, "status": "installed",
            "license": scan["license"], "size_bytes": scan["size_bytes"], "perf_ms": perf_ms,
            "install_ms": round((time.time() - t0) * 1000, 1), "detail": test_detail,
            "honesty": "ثُبتت بعد فحص ترخيص وكود وحجم واختبار معزول؛ صلاحيات أندرويد تبقى بمنحك ولا تجاوز لها."}

def run_extension(c, data, eid, args=""):
    _ext_table(c)
    r = c.execute("SELECT * FROM extensions WHERE id=? AND status='installed'", (eid,)).fetchone()
    if not r: return {"ok": False, "error": "not_installed"}
    dest = next((Path(data) / "extensions").glob(f"{r['name']}-{eid[:8]}"), None)
    if not dest or not r["entry"]:
        return {"ok": True, "detail": r["detail"], "shortcut": r["shortcut"], "status": r["status"]}
    env = {"PATH": os.environ.get("PATH", ""), "HOME": str(dest), "PYTHONDONTWRITEBYTECODE": "1"}
    t0 = time.time()
    try:
        tr = subprocess.run([sys.executable, r["entry"]] + ([str(args)[:200]] if args else []),
                            cwd=dest, env=env, capture_output=True, text=True, timeout=30)
        return {"ok": tr.returncode == 0, "output": (tr.stdout or tr.stderr).strip()[:2000],
                "perf_ms": round((time.time() - t0) * 1000, 1)}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "timeout", "detail": "تجاوزت الإضافة 30 ثانية فأوقفت"}

def delete_extension(c, data, eid):
    _ext_table(c)
    r = c.execute("SELECT * FROM extensions WHERE id=?", (eid,)).fetchone()
    if not r: return {"ok": False, "error": "not_found"}
    for d in (Path(data) / "extensions").glob(f"{r['name']}-{eid[:8]}"):
        shutil.rmtree(d, ignore_errors=True)
    c.execute("DELETE FROM extensions WHERE id=?", (eid,)); c.commit()
    return {"ok": True, "deleted": r["name"]}
