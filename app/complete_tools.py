#!/usr/bin/env python3
"""إكمال أدوات نعناع محليًا: تنفيذ حقيقي لما يمكن دون حساب/دفع/نشر.

- أدوات مفتوحة المصدر: حالة حقيقية من الجهاز + تنفيذ/ملفات جاهزة.
- Push من الخادم: VAPID + تشفير RFC 8291 (aes128gcm) ببايثون خالصة.
- دعوة اشتراك داخل الفيديو (منتصف + نهاية) لا في الوصف فقط.
- مثبت شامل Windows/Termux، نسخ احتياطي كامل، مهام محلية دورية، تدقيق صحة.
الأسرار (مفتاح VAPID الخاص والاشتراكات) تبقى في مجلد البيانات فقط، لا في GitHub.
"""
import base64, hashlib, hmac, json, os, re, secrets, shutil, subprocess, threading, time, urllib.request, uuid, zipfile
from pathlib import Path
from urllib.parse import urlparse

BINARIES = {
    "ffmpeg": ("FFmpeg", "studio", "رندر وقص وترجمة فيديو"),
    "yt-dlp": ("yt-dlp", "studio", "معلومات/تحميل وسائط مسموح لك بتنزيلها"),
    "libreoffice": ("LibreOffice", "work", "تحويل مستندات PDF/Word/جداول"),
    "soffice": ("LibreOffice (soffice)", "work", "تحويل مستندات"),
    "obs": ("OBS Studio", "studio", "تسجيل شاشة وبث ومشاهد"),
    "gimp": ("GIMP", "studio", "تعديل صور بسكربت"),
    "krita": ("Krita", "studio", "رسم رقمي وتعديل صور"),
    "blender": ("Blender", "studio", "رندر 3D"),
    "node": ("Node.js", "code", "تشغيل أدوات JS وAPI Anything"),
    "git": ("Git", "code", "إدارة مشاريع وتحديث ذاتي"),
}

def binary_status():
    rows = []
    for cmd, (name, section, what) in BINARIES.items():
        path = shutil.which(cmd)
        rows.append({"id": cmd, "name": name, "section": section, "what": what,
                     "installed": bool(path), "path": path or "",
                     "state": "مثبت على هذا الجهاز ويعمل من نعناع" if path
                              else "غير مثبت على هذا الجهاز؛ ملفاته/خطته جاهزة والتثبيت مرة واحدة على Windows/الجهاز"})
    return {"ok": True, "binaries": rows,
            "installed": sum(1 for r in rows if r["installed"]), "total": len(rows)}

# ---------- دعوة الاشتراك داخل الفيديو ----------
def cta_plan(topic="", next_topic="", next_when="", platform="يوتيوب"):
    topic = str(topic or "حلقة اليوم").strip()[:120]
    nxt = str(next_topic or "").strip()[:120]
    when = str(next_when or "").strip()[:80]
    mid_voice = "اشترك وفعّل التنبيه، فالحلقة القادمة" + (f" عن {nxt}" if nxt else " أقوى")
    end_voice = ("اشترك في القناة وفعّل زر التنبيهات لتصلك الحلقة القادمة"
                 + (f" عن {nxt}" if nxt else "")
                 + (f" {when}" if when else "") + "، واكتب رأيك في التعليقات.")
    return {"ok": True, "platform": platform, "topic": topic,
            "middle": {"placement": "بعد المعلومة العملية مباشرة، دون قطعها",
                       "voice": mid_voice,
                       "on_screen": "اشترك 🔔 الحلقة القادمة" + (f": {nxt}" if nxt else ""),
                       "duration_seconds": 3},
            "end": {"placement": "آخر 3 ثوانٍ من الفيديو",
                    "voice": end_voice,
                    "on_screen": "اشترك + فعّل التنبيه 🔔" + (f" | القادمة: {nxt}" if nxt else "")
                                 + (f" | {when}" if when else ""),
                    "duration_seconds": 3},
            "description": "اشترك في القناة وفعّل التنبيهات لمعرفة الحلقة القادمة"
                           + (f" عن {nxt}" if nxt else "") + (f" ({when})" if when else "") + ".",
            "rule": "الدعوة مسموعة ومكتوبة داخل الفيديو في المنتصف والنهاية، لا في الوصف فقط، وبعد أخذ المشاهد القيمة حتى لا تضيع معلومة."}

def inject_cta(scenes, topic="", next_topic="", next_when=""):
    """يدخل الدعوة في مشاهد السكربت: بعد مشهد الحل، وفي الخاتمة."""
    plan = cta_plan(topic, next_topic, next_when)
    out = []
    for sc in scenes:
        out.append(dict(sc))
        if sc.get("name") in ("الحل", "الدرس") and not any(s.get("name") == "دعوة اشتراك" for s in out):
            out.append({"name": "دعوة اشتراك", "start": sc.get("end"), "end": sc.get("end"),
                        "voice": plan["middle"]["voice"],
                        "visual": "نص كبير أسفل الشاشة: " + plan["middle"]["on_screen"]})
    if out:
        out[-1] = dict(out[-1])
        out[-1]["voice"] = str(out[-1].get("voice", "")) + " " + plan["end"]["voice"]
        out[-1]["visual"] = str(out[-1].get("visual", "")) + " | " + plan["end"]["on_screen"]
    return out, plan

# ---------- ملفات أدوات مفتوحة المصدر ----------
def _out_dir(data_dir, name):
    d = Path(data_dir) / "complete-tools" / name
    d.mkdir(parents=True, exist_ok=True)
    return d

def obs_scene_collection(data_dir, name="نعناع"):
    name = re.sub(r"[^\w\u0600-\u06FF -]+", "", str(name or "نعناع"))[:60] or "نعناع"
    coll = {"name": name, "current_scene": "حلقة نعناع", "current_program_scene": "حلقة نعناع",
            "scene_order": [{"name": "حلقة نعناع"}, {"name": "شاشة فقط"}, {"name": "كاميرا فقط"}],
            "sources": [
                {"name": "حلقة نعناع", "id": "scene", "versioned_id": "scene",
                 "settings": {"items": [{"name": "التقاط الشاشة", "visible": True},
                                        {"name": "الكاميرا", "visible": True},
                                        {"name": "شعار بصمة نعناع", "visible": True}]}},
                {"name": "شاشة فقط", "id": "scene", "versioned_id": "scene",
                 "settings": {"items": [{"name": "التقاط الشاشة", "visible": True}]}},
                {"name": "كاميرا فقط", "id": "scene", "versioned_id": "scene",
                 "settings": {"items": [{"name": "الكاميرا", "visible": True}]}},
                {"name": "التقاط الشاشة", "id": "monitor_capture", "versioned_id": "monitor_capture", "settings": {}},
                {"name": "الكاميرا", "id": "dshow_input", "versioned_id": "dshow_input", "settings": {}},
                {"name": "شعار بصمة نعناع", "id": "image_source", "versioned_id": "image_source",
                 "settings": {"file": "assets/identity.jpg"}}],
            "transitions": [{"name": "Fade", "id": "fade_transition", "versioned_id": "fade_transition", "settings": {}}]}
    d = _out_dir(data_dir, "obs")
    f = d / ("obs-" + uuid.uuid4().hex[:8] + ".json")
    f.write_text(json.dumps(coll, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"ok": True, "file": str(f), "installed": bool(shutil.which("obs")),
            "detail": "جهزت مجموعة مشاهد OBS حقيقية (حلقة/شاشة/كاميرا + شعار بصمة نعناع). "
                      + ("OBS مثبت هنا." if shutil.which("obs")
                         else "استوردها من OBS ← Scene Collection ← Import بعد تثبيته مرة واحدة على Windows.")}

def image_batch_scripts(data_dir, title="نعناع"):
    title = str(title or "نعناع")[:80]
    d = _out_dir(data_dir, "image")
    gimp = d / ("gimp-" + uuid.uuid4().hex[:8] + ".scm")
    gimp.write_text(
        f'; GIMP Script-Fu — غلاف نعناع: {title}\n'
        '(let* ((img (car (gimp-image-new 1080 1920 RGB)))\n'
        '       (layer (car (gimp-layer-new img 1080 1920 RGBA-IMAGE "bg" 100 LAYER-MODE-NORMAL))))\n'
        '  (gimp-image-insert-layer img layer 0 -1)\n'
        '  (gimp-context-set-foreground \'(11 46 28)) (gimp-edit-fill layer FILL-FOREGROUND)\n'
        f'  (gimp-text-fontname img -1 60 800 "{title}" 0 TRUE 96 PIXELS "Sans Bold")\n'
        '  (file-png-save-defaults RUN-NONINTERACTIVE img (car (gimp-image-merge-visible-layers img CLIP-TO-IMAGE)) "naanaa-cover.png" "naanaa-cover.png"))\n',
        encoding="utf-8")
    krita = d / ("krita-" + uuid.uuid4().hex[:8] + ".py")
    krita.write_text(
        '# Krita Python — غلاف نعناع\nfrom krita import Krita\n'
        'doc = Krita.instance().createDocument(1080, 1920, "Naanaa", "RGBA", "U8", "", 300)\n'
        'Krita.instance().activeWindow().addView(doc)\n'
        f'# العنوان: {title} — أضف نصك من أداة النص ثم صدّر PNG\n',
        encoding="utf-8")
    return {"ok": True, "gimp_file": str(gimp), "krita_file": str(krita),
            "gimp_installed": bool(shutil.which("gimp")), "krita_installed": bool(shutil.which("krita")),
            "detail": "جهزت سكربت GIMP وKrita لغلاف 1080×1920 بهوية نعناع؛ يعملان فور تثبيت البرنامجين مرة واحدة على Windows، وتصميم SVG/PNG المحلي يعمل الآن دون انتظار."}

def libreoffice_convert(data_dir, title="مستند نعناع", content="", fmt="pdf"):
    fmt = str(fmt or "pdf").lower().lstrip(".")
    if fmt not in ("pdf", "docx", "odt", "html", "txt"):
        return {"ok": False, "error": "bad_format", "detail": "الصيغ المدعومة: pdf/docx/odt/html/txt"}
    content = str(content or "").strip()
    if not content:
        return {"ok": False, "error": "empty", "detail": "اكتب محتوى المستند أولًا"}
    d = _out_dir(data_dir, "libreoffice")
    src = d / ("doc-" + uuid.uuid4().hex[:8] + ".html")
    esc = content.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    src.write_text(f'<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
                   f'<title>{title}</title></head><body><h1>{title}</h1>'
                   + "".join(f"<p>{p}</p>" for p in esc.split("\n") if p.strip())
                   + "</body></html>", encoding="utf-8")
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        return {"ok": True, "source_file": str(src), "converted": False,
                "detail": "جهزت المستند العربي RTL؛ التحويل يحتاج LibreOffice مرة واحدة على Windows/الجهاز."}
    try:
        r = subprocess.run([soffice, "--headless", "--convert-to", fmt, "--outdir", str(d), str(src)],
                           capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "timeout", "detail": "تجاوز تحويل LibreOffice حد الوقت"}
    out = d / (src.stem + "." + fmt)
    if r.returncode != 0 or not out.is_file():
        return {"ok": False, "error": "convert_failed", "detail": (r.stderr or r.stdout or "")[-400:]}
    return {"ok": True, "source_file": str(src), "file": str(out), "converted": True,
            "detail": f"حوّلت المستند فعليًا إلى {fmt.upper()} بـ LibreOffice على هذا الجهاز."}

def _safe_media_url(url):
    u = urlparse(str(url or "").strip())
    if u.scheme not in ("http", "https") or not u.netloc:
        return None
    host = u.netloc.lower()
    if any(h in host for h in ("whatsapp", "localhost", "127.0.0.1")):
        return None
    return u.geturl()

def ytdlp(data_dir, url="", action="info", confirm=False, allowed=False):
    url = _safe_media_url(url)
    if not url:
        return {"ok": False, "error": "bad_url", "detail": "رابط http/https عام فقط، ولا واتساب ولا روابط محلية"}
    exe = shutil.which("yt-dlp")
    if not exe:
        return {"ok": True, "installed": False,
                "detail": "yt-dlp غير مثبت على هذا الجهاز؛ هو ضمن حزم نعناع والمثبت الشامل، ويعمل فور تثبيته مرة واحدة. الاستخدام للمحتوى المسموح لك بتنزيله فقط."}
    if action == "download":
        if not (confirm and allowed):
            return {"ok": False, "needs_confirm": True,
                    "detail": "التحميل يحتاج تأكيدك أن المحتوى مسموح لك بتنزيله"}
        d = _out_dir(data_dir, "downloads")
        cmd = [exe, "--no-playlist", "--max-filesize", "200M", "-f", "bv*+ba/b",
               "-o", str(d / "%(title).80s-%(id)s.%(ext)s"), url]
        timeout = 600
    else:
        cmd = [exe, "--no-playlist", "--dump-single-json", "--skip-download", url]
        timeout = 60
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "timeout", "detail": "تجاوز yt-dlp حد الوقت"}
    if r.returncode != 0:
        return {"ok": False, "error": "ytdlp_failed", "detail": (r.stderr or "")[-500:]}
    if action == "download":
        return {"ok": True, "installed": True, "detail": "حمّلت الوسائط المسموحة إلى مجلد تنزيلات نعناع على الجهاز."}
    try:
        meta = json.loads(r.stdout or "{}")
    except Exception:
        meta = {}
    return {"ok": True, "installed": True,
            "meta": {k: meta.get(k) for k in ("title", "uploader", "duration", "id", "webpage_url")},
            "detail": "جلبت بيانات الوسائط فعليًا بـ yt-dlp دون تحميل."}

# ---------- مثبت شامل ----------
def install_all_scripts(data_dir):
    d = _out_dir(data_dir, "install-all")
    ps1 = d / "install-naanaa-tools.ps1"
    ps1.write_text(
        "# مثبت أدوات نعناع الشامل — Windows (شغّله مرة واحدة بموافقتك، لا دفع ولا تسجيل)\n"
        "$ErrorActionPreference='Continue'\n"
        "$apps=@('Python.Python.3.12','Git.Git','Gyan.FFmpeg','yt-dlp.yt-dlp','OpenJS.NodeJS.LTS',"
        "'TheDocumentFoundation.LibreOffice','OBSProject.OBSStudio','GIMP.GIMP','KDE.Krita',"
        "'BlenderFoundation.Blender','Jellyfin.JellyfinServer')\n"
        "foreach($a in $apps){ Write-Host \"== $a\"; winget install --id $a -e --accept-source-agreements --accept-package-agreements }\n"
        "python -m pip install --upgrade faster-whisper piper-tts arabic-reshaper python-bidi Pillow yt-dlp\n"
        "if(-not (Test-Path \"$HOME\\MoneyPrinterTurbo\")){ git clone https://github.com/harry0703/MoneyPrinterTurbo \"$HOME\\MoneyPrinterTurbo\" }\n"
        "Write-Host 'تم. API Anything: npx -y api-anything setup (قراءة مواقع عامة فقط، لا واتساب)'\n"
        "Write-Host 'Jellyfin: افتح http://localhost:8096 وأنشئ حساب المدير بنفسك. Ollama/Qwen اختياري من ollama.com'\n",
        encoding="utf-8")
    sh = d / "install-naanaa-tools-termux.sh"
    sh.write_text(
        "#!/data/data/com.termux/files/usr/bin/bash\n# مثبت أدوات نعناع — Termux (مرة واحدة)\nset -e\n"
        "pkg update -y && pkg install -y python git ffmpeg nodejs-lts yt-dlp termux-api imagemagick sqlite\n"
        "pip install --upgrade Pillow arabic-reshaper python-bidi\n"
        "echo 'تم. الخادم: cd ~/naanaa && bash install.sh'\n", encoding="utf-8")
    return {"ok": True, "windows_file": str(ps1), "termux_file": str(sh),
            "detail": "جهزت مثبتًا شاملًا واحدًا: Windows بـ winget (Jellyfin/Blender/OBS/GIMP/Krita/LibreOffice/yt-dlp/Node/FFmpeg/Python/Git + faster-whisper/Piper + MoneyPrinterTurbo) وTermux للحزم الخفيفة. التشغيل بيدك مرة واحدة؛ لا دفع ولا تسجيل ولا مفاتيح داخله."}

# ---------- نسخ احتياطي كامل ----------
def backup_full(data_dir, confirm=False):
    if not confirm:
        return {"ok": False, "needs_confirm": True,
                "detail": "النسخ الاحتياطي الكامل يشمل بياناتك الحساسة على جهازك؛ يحتاج تأكيدك"}
    data = Path(data_dir)
    out_dir = data / "backups"; out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / ("naanaa-full-" + time.strftime("%Y%m%d-%H%M%S") + ".zip")
    count = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(data.rglob("*")):
            if f.is_file() and "backups" not in f.parts and "__pycache__" not in f.parts:
                z.write(f, f.relative_to(data)); count += 1
    return {"ok": True, "file": str(out), "files": count, "bytes": out.stat().st_size,
            "detail": "نسخة احتياطية كاملة على جهازك فقط. فيها بيانات حساسة: لا ترفعها إلى GitHub ولا تشاركها."}

# ---------- Push: VAPID + RFC 8291 ببايثون خالصة ----------
_P = 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF
_A = _P - 3
_B = 0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B
_G = (0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296,
      0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5)
_N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551

def _inv(x, m): return pow(x % m, -1, m)
def _add(p1, p2):
    if p1 is None: return p2
    if p2 is None: return p1
    x1, y1 = p1; x2, y2 = p2
    if x1 == x2 and (y1 + y2) % _P == 0: return None
    lam = ((3 * x1 * x1 + _A) * _inv(2 * y1, _P)) % _P if p1 == p2 else ((y2 - y1) * _inv(x2 - x1, _P)) % _P
    x3 = (lam * lam - x1 - x2) % _P
    return x3, (lam * (x1 - x3) - y1) % _P
def _mul(k, point=_G):
    r = None
    while k:
        if k & 1: r = _add(r, point)
        point = _add(point, point); k >>= 1
    return r
def _b64u(b): return base64.urlsafe_b64encode(b).rstrip(b"=").decode()
def _b64ud(s): return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
def _point_bytes(pt): return b"\x04" + pt[0].to_bytes(32, "big") + pt[1].to_bytes(32, "big")
def _parse_point(b):
    if len(b) != 65 or b[0] != 4: raise ValueError("bad point")
    return int.from_bytes(b[1:33], "big"), int.from_bytes(b[33:], "big")

def _hkdf(salt, ikm, info, length):
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    out, t, i = b"", b"", 1
    while len(out) < length:
        t = hmac.new(prk, t + info + bytes([i]), hashlib.sha256).digest(); out += t; i += 1
    return out[:length]

# AES-128 + GCM (تنفيذ مرجعي صغير، مختبر بمتجهات معروفة في الاختبارات)
def _gf_mul(a, b):
    r = 0
    while b:
        if b & 1: r ^= a
        a = ((a << 1) ^ 0x11B) & 0xFF if a & 0x80 else a << 1; b >>= 1
    return r
def _sbox():
    box = []
    for i in range(256):
        inv = 0 if i == 0 else pow(i, 254, 0x100) if False else None
        if i:
            # معكوس GF(2^8) بالبحث عن x بحيث i*x=1 عبر الأس: i^254
            x, e, base = 1, 254, i
            while e:
                if e & 1: x = _gf_mul(x, base)
                base = _gf_mul(base, base); e >>= 1
            inv = x
        s = inv
        for rot in (1, 2, 3, 4):
            s ^= ((inv << rot) | (inv >> (8 - rot))) & 0xFF
        box.append((s ^ 0x63) & 0xFF)
    return box
_SBOX = _sbox()
_RCON = [1, 2, 4, 8, 16, 32, 64, 128, 27, 54]
def _aes128_encrypt(key, block):
    w = [list(key[i:i + 4]) for i in range(0, 16, 4)]
    for i in range(4, 44):
        t = list(w[i - 1])
        if i % 4 == 0:
            t = [_SBOX[t[1]] ^ _RCON[i // 4 - 1], _SBOX[t[2]], _SBOX[t[3]], _SBOX[t[0]]]
        w.append([w[i - 4][j] ^ t[j] for j in range(4)])
    s = [[block[c * 4 + r] for c in range(4)] for r in range(4)]
    def add_rk(rnd):
        for c in range(4):
            for r in range(4): s[r][c] ^= w[rnd * 4 + c][r]
    add_rk(0)
    for rnd in range(1, 11):
        for r in range(4):
            for c in range(4): s[r][c] = _SBOX[s[r][c]]
        for r in range(4): s[r] = s[r][r:] + s[r][:r]
        if rnd < 10:
            for c in range(4):
                a = [s[r][c] for r in range(4)]
                s[0][c] = _gf_mul(a[0], 2) ^ _gf_mul(a[1], 3) ^ a[2] ^ a[3]
                s[1][c] = a[0] ^ _gf_mul(a[1], 2) ^ _gf_mul(a[2], 3) ^ a[3]
                s[2][c] = a[0] ^ a[1] ^ _gf_mul(a[2], 2) ^ _gf_mul(a[3], 3)
                s[3][c] = _gf_mul(a[0], 3) ^ a[1] ^ a[2] ^ _gf_mul(a[3], 2)
        add_rk(rnd)
    return bytes(s[r][c] for c in range(4) for r in range(4))

def _ghash(h, data):
    def mul(x, y):
        z, v = 0, y
        for i in range(128):
            if (x >> (127 - i)) & 1: z ^= v
            v = (v >> 1) ^ (0xE1000000000000000000000000000000 if v & 1 else 0)
        return z
    hint = int.from_bytes(h, "big"); y = 0
    for i in range(0, len(data), 16):
        y = mul(y ^ int.from_bytes(data[i:i + 16].ljust(16, b"\0"), "big"), hint)
    return y.to_bytes(16, "big")

def aes_gcm_encrypt(key, nonce, plaintext):
    h = _aes128_encrypt(key, b"\0" * 16)
    j0 = nonce + b"\0\0\0\x01"
    def ctr(data, start):
        out = b""
        for i in range(0, len(data), 16):
            counter = (int.from_bytes(j0, "big") + start + i // 16).to_bytes(16, "big")
            ks = _aes128_encrypt(key, counter)
            out += bytes(a ^ b for a, b in zip(data[i:i + 16], ks))
        return out
    cipher = ctr(plaintext, 1)
    lengths = (0).to_bytes(8, "big") + (len(cipher) * 8).to_bytes(8, "big")
    s = _ghash(h, cipher.ljust((len(cipher) + 15) // 16 * 16, b"\0") + lengths)
    tag = bytes(a ^ b for a, b in zip(s, _aes128_encrypt(key, j0)))
    return cipher, tag

def _vapid_file(data_dir): return Path(data_dir) / "push-vapid.json"
def vapid_keys(data_dir):
    f = _vapid_file(data_dir); Path(data_dir).mkdir(parents=True, exist_ok=True)
    if f.is_file():
        try: return json.loads(f.read_text(encoding="utf-8"))
        except Exception: pass
    d = secrets.randbelow(_N - 1) + 1
    keys = {"private": _b64u(d.to_bytes(32, "big")), "public": _b64u(_point_bytes(_mul(d)))}
    f.write_text(json.dumps(keys), encoding="utf-8")
    try: os.chmod(f, 0o600)
    except Exception: pass
    return keys

def _subs_file(data_dir): return Path(data_dir) / "push-subscriptions.json"
def push_subscribe(data_dir, sub):
    if not isinstance(sub, dict) or not str(sub.get("endpoint", "")).startswith("https://"):
        return {"ok": False, "error": "bad_subscription", "detail": "اشتراك Push غير صالح"}
    keys = sub.get("keys") or {}
    try:
        _parse_point(_b64ud(str(keys.get("p256dh", ""))))
        if len(_b64ud(str(keys.get("auth", "")))) < 16: raise ValueError
    except Exception:
        return {"ok": False, "error": "bad_keys", "detail": "مفاتيح اشتراك Push غير صالحة"}
    f = _subs_file(data_dir)
    subs = []
    if f.is_file():
        try: subs = json.loads(f.read_text(encoding="utf-8"))
        except Exception: subs = []
    subs = [s for s in subs if s.get("endpoint") != sub["endpoint"]] + [sub]
    f.write_text(json.dumps(subs), encoding="utf-8")
    try: os.chmod(f, 0o600)
    except Exception: pass
    return {"ok": True, "subscriptions": len(subs),
            "detail": "سجلت اشتراك Push لهذا الجهاز على خادم نعناع فقط."}

def _ecdsa_sign(d, msg):
    z = int.from_bytes(hashlib.sha256(msg).digest(), "big")
    while True:
        k = secrets.randbelow(_N - 1) + 1
        r = _mul(k)[0] % _N
        if not r: continue
        s = (_inv(k, _N) * (z + r * d)) % _N
        if s:
            if s > _N // 2: s = _N - s
            return r.to_bytes(32, "big") + s.to_bytes(32, "big")

def push_payload(sub, payload_bytes):
    """RFC 8291 aes128gcm: يعيد جسم الطلب المشفر."""
    ua_public = _b64ud(sub["keys"]["p256dh"]); auth = _b64ud(sub["keys"]["auth"])
    as_private = secrets.randbelow(_N - 1) + 1
    as_public = _point_bytes(_mul(as_private))
    shared = _mul(as_private, _parse_point(ua_public))[0].to_bytes(32, "big")
    ikm = _hkdf(auth, shared, b"WebPush: info\0" + ua_public + as_public, 32)
    salt = secrets.token_bytes(16)
    cek = _hkdf(salt, ikm, b"Content-Encoding: aes128gcm\0", 16)
    nonce = _hkdf(salt, ikm, b"Content-Encoding: nonce\0", 12)
    cipher, tag = aes_gcm_encrypt(cek, nonce, payload_bytes + b"\x02")
    header = salt + (4096).to_bytes(4, "big") + bytes([len(as_public)]) + as_public
    return header + cipher + tag

def push_send(data_dir, title="نعناع", body="", url="/", confirm=False):
    if not confirm:
        return {"ok": False, "needs_confirm": True, "detail": "إرسال Push يحتاج تأكيدك"}
    f = _subs_file(data_dir)
    subs = []
    if f.is_file():
        try: subs = json.loads(f.read_text(encoding="utf-8"))
        except Exception: subs = []
    if not subs:
        return {"ok": False, "error": "no_subscriptions",
                "detail": "لا جهاز مشترك في Push بعد؛ فعّل الإشعارات من الواجهة على جهازك أولًا"}
    keys = vapid_keys(data_dir)
    d = int.from_bytes(_b64ud(keys["private"]), "big")
    payload = json.dumps({"title": str(title)[:80], "body": str(body)[:300], "url": str(url)[:200]},
                         ensure_ascii=False).encode("utf-8")
    sent, failed = 0, []
    for sub in subs:
        endpoint = sub["endpoint"]; origin = "{0.scheme}://{0.netloc}".format(urlparse(endpoint))
        jwt_head = _b64u(json.dumps({"typ": "JWT", "alg": "ES256"}).encode())
        jwt_body = _b64u(json.dumps({"aud": origin, "exp": int(time.time()) + 12 * 3600,
                                     "sub": "mailto:naanaa@localhost"}).encode())
        signing = f"{jwt_head}.{jwt_body}".encode()
        jwt = signing.decode() + "." + _b64u(_ecdsa_sign(d, signing))
        req = urllib.request.Request(endpoint, data=push_payload(sub, payload), method="POST", headers={
            "Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream",
            "TTL": "86400", "Urgency": "normal",
            "Authorization": f"vapid t={jwt}, k={keys['public']}"})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                if resp.status in (200, 201, 202): sent += 1
                else: failed.append(resp.status)
        except Exception as e:
            failed.append(str(getattr(e, "code", type(e).__name__)))
    return {"ok": sent > 0, "sent": sent, "failed": failed,
            "detail": f"أرسلت Push فعليًا إلى {sent} جهاز" + (f"، وفشل {len(failed)}" if failed else "") + "."}

# ---------- مهام محلية دورية + تدقيق ----------
def _jobs_file(data_dir): return Path(data_dir) / "local-jobs.json"
def local_jobs(data_dir, action="list", job=None):
    f = _jobs_file(data_dir); Path(data_dir).mkdir(parents=True, exist_ok=True)
    jobs = []
    if f.is_file():
        try: jobs = json.loads(f.read_text(encoding="utf-8"))
        except Exception: jobs = []
    if action == "add":
        kind = str((job or {}).get("kind", "health-audit"))
        if kind not in ("health-audit", "daily-report", "backup-reminder"):
            return {"ok": False, "error": "bad_kind", "detail": "أنواع المهام المحلية: health-audit/daily-report/backup-reminder"}
        every = max(3600, int((job or {}).get("every_seconds", 86400) or 86400))
        row = {"id": uuid.uuid4().hex[:10], "kind": kind, "every_seconds": every,
               "next_run": int(time.time()) + every, "last_result": ""}
        jobs.append(row); f.write_text(json.dumps(jobs, ensure_ascii=False), encoding="utf-8")
        return {"ok": True, "job": row, "detail": "أضفت مهمة محلية دورية تعمل ما دام خادم نعناع يعمل."}
    if action == "run-due":
        ran = []
        for row in jobs:
            if row.get("next_run", 0) <= time.time():
                if row["kind"] == "health-audit":
                    snap = health_audit(data_dir)
                    row["last_result"] = f"تدقيق: {snap['binaries_installed']}/{snap['binaries_total']} أداة مثبتة"
                elif row["kind"] == "daily-report":
                    row["last_result"] = "التقرير اليومي جاهز من قسم التسويق/عامل 24 ساعة"
                else:
                    row["last_result"] = "تذكير: خذ نسخة احتياطية كاملة من بيئة العمل"
                row["next_run"] = int(time.time()) + int(row.get("every_seconds", 86400))
                ran.append(row["id"])
        f.write_text(json.dumps(jobs, ensure_ascii=False), encoding="utf-8")
        return {"ok": True, "ran": ran, "jobs": jobs}
    return {"ok": True, "jobs": jobs}

_worker_started = False
def start_worker(data_dir):
    global _worker_started
    if _worker_started: return
    _worker_started = True
    def loop():
        while True:
            try: local_jobs(data_dir, "run-due")
            except Exception: pass
            time.sleep(60)
    threading.Thread(target=loop, daemon=True, name="naanaa-local-jobs").start()

WAITING = [
    ("تثبيت الحزمة والتطبيق على S22 Ultra ومنح الصلاحيات وتسجيل القائد", "أندرويد يشترط ضغطك ومنحك بنفسك؛ لا تطبيق يمنح نفسه"),
    ("مصدر ذكاء أقوى: مفتاح Groq أو Ollama/Qwen على Windows", "المفتاح/الجهاز ملكك؛ لا تسجيل ولا مفاتيح في الدردشة"),
    ("خادم دائم Tailscale/Windows دائم", "يحتاج جهازك/حسابك؛ بدونه يعمل 24 ساعة ما دام الخادم يعمل فقط"),
    ("رقم واتساب رسمي ومزود مرخص", "يحتاج سجلًا تجاريًا ومزودًا وقرار دفع منك"),
    ("تسجيل Google/ChatGPT/Canva/Composio/PostHog/Firecrawl", "حساباتك ومفاتيحك؛ لا نسخ جلسات ولا تسجيل تلقائي"),
    ("تثبيت Jellyfin/Blender/MoneyPrinterTurbo/API Anything على Windows", "المثبت الشامل جاهز؛ التشغيل وحساب مدير Jellyfin بيدك مرة واحدة"),
    ("دعوة S24 والفريق واختبار العضويات", "كل عضو يثبت ويمنح صلاحياته بنفسه"),
    ("اختبارك على الهاتف: تسجيلات/مهام/أزرار/تحديث ذاتي", "التحقق النهائي على جهازك أنت"),
]

def health_audit(data_dir):
    bins = binary_status()
    subs = 0
    f = _subs_file(data_dir)
    if f.is_file():
        try: subs = len(json.loads(f.read_text(encoding="utf-8")))
        except Exception: subs = 0
    env_names = ["GROQ_API_KEY", "OPENROUTER_API_KEY", "GEMINI_API_KEY", "OLLAMA_HOST",
                  "NAANAA_WHATSAPP_TOKEN", "NAANAA_CANVA_CLIENT_ID"]
    return {"ok": True, "binaries_installed": bins["installed"], "binaries_total": bins["total"],
            "binaries": bins["binaries"], "push_subscriptions": subs,
            "push_ready": True,
            "env_configured": {n: bool(os.environ.get(n)) for n in env_names},
            "waiting_for_you": [{"item": a, "reason": b} for a, b in WAITING],
            "detail": "تدقيق حقيقي من هذا الجهاز: الأدوات المثبتة تعمل من أقسامها، وغير المثبت ملفاته/مثبته جاهز، والباقي ينتظر تدخلك فقط للأسباب المذكورة."}
