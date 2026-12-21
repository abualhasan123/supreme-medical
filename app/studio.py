#!/usr/bin/env python3
"""Naanaa studios: design, video, code environment, unified workspace.

Real local execution only: SVG/PNG generation, FFmpeg preview renders,
sandboxed Python/JS runs inside the owner's own project folders, and git
operations gated by explicit approval. Nothing here invents facts or
publishes externally.
"""
import os, re, shutil, subprocess, sys, time, uuid
from pathlib import Path

# ---------------- Design studio ----------------
DESIGN_TEMPLATES = [
    {"id": "realestate", "name": "إعلان عقاري", "w": 1080, "h": 1350,
     "bg": ("#0b2e1c", "#3a2a08"), "accent": "#ffd978", "ink": "#ffffff",
     "hint": "عنوان العقار + سطر التفاصيل + أرقام التواصل في التذييل"},
    {"id": "episode", "name": "غلاف حلقة عمودي", "w": 1080, "h": 1920,
     "bg": ("#071a12", "#123a24"), "accent": "#7fe0a8", "ink": "#ffffff",
     "hint": "سؤال الخطاف كبيرًا في الثلث العلوي"},
    {"id": "post", "name": "منشور مربع", "w": 1080, "h": 1080,
     "bg": ("#0b2e1c", "#0e3a2a"), "accent": "#ffd978", "ink": "#ffffff",
     "hint": "منشور إنستغرام/فيسبوك"},
    {"id": "story", "name": "ستوري", "w": 1080, "h": 1920,
     "bg": ("#1a1206", "#3a2a08"), "accent": "#ffd978", "ink": "#fff6e0",
     "hint": "ستوري/حالة واتساب"},
    {"id": "wide", "name": "عرض أفقي / شاشة مكتب", "w": 1920, "h": 1080,
     "bg": ("#0b2e1c", "#2a1e06"), "accent": "#ffd978", "ink": "#ffffff",
     "hint": "شاشة المكتب أو غلاف يوتيوب"},
]
SIZES = {"1080x1350": (1080, 1350), "1080x1920": (1080, 1920),
         "1080x1080": (1080, 1080), "1920x1080": (1920, 1080), "1280x720": (1280, 720)}
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")

def _esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")

def _wrap(text, limit):
    words, lines, cur = str(text).split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > limit and cur:
            lines.append(cur); cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur: lines.append(cur)
    return lines[:6]

def design_svg(template_id, title, subtitle="", footer="🌿 بصمة نعناع",
               size=None, bg=None, accent=None, ink=None):
    tpl = next((t for t in DESIGN_TEMPLATES if t["id"] == template_id), DESIGN_TEMPLATES[0])
    w, h = SIZES.get(size or "", (tpl["w"], tpl["h"]))
    bg1, bg2 = tpl["bg"]
    if bg and _HEX.match(bg): bg1 = bg
    accent = accent if accent and _HEX.match(accent) else tpl["accent"]
    ink = ink if ink and _HEX.match(ink) else tpl["ink"]
    title = str(title or "نعناع").strip()[:160]
    subtitle = str(subtitle or "").strip()[:240]
    footer = str(footer or "").strip()[:120]
    tsize = max(44, int(w * 0.078)); ssize = max(28, int(w * 0.042)); fsize = max(24, int(w * 0.034))
    tlines = _wrap(title, max(10, int(w / (tsize * 0.62))))
    slines = _wrap(subtitle, max(16, int(w / (ssize * 0.58)))) if subtitle else []
    ty = int(h * 0.40) - (len(tlines) - 1) * int(tsize * 0.65)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" direction="rtl">',
        f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{bg1}"/><stop offset="1" stop-color="{bg2}"/></linearGradient></defs>',
        f'<rect width="{w}" height="{h}" fill="url(#g)"/>',
        f'<circle cx="{int(w*0.85)}" cy="{int(h*0.12)}" r="{int(w*0.16)}" fill="{accent}" opacity="0.14"/>',
        f'<circle cx="{int(w*0.12)}" cy="{int(h*0.88)}" r="{int(w*0.20)}" fill="{accent}" opacity="0.10"/>',
        f'<rect x="{int(w*0.04)}" y="{int(h*0.03)}" width="{int(w*0.92)}" height="{int(h*0.94)}" rx="36" fill="none" stroke="{accent}" stroke-width="4"/>',
    ]
    for i, line in enumerate(tlines):
        parts.append(f'<text x="{w//2}" y="{ty + i*int(tsize*1.3)}" text-anchor="middle" '
                     f'font-family="Tahoma, Arial" font-size="{tsize}" font-weight="bold" fill="{accent}">{_esc(line)}</text>')
    sy = ty + len(tlines) * int(tsize * 1.3) + int(ssize * 1.2)
    for i, line in enumerate(slines):
        parts.append(f'<text x="{w//2}" y="{sy + i*int(ssize*1.5)}" text-anchor="middle" '
                     f'font-family="Tahoma, Arial" font-size="{ssize}" fill="{ink}">{_esc(line)}</text>')
    if footer:
        parts.append(f'<text x="{w//2}" y="{int(h*0.93)}" text-anchor="middle" '
                     f'font-family="Tahoma, Arial" font-size="{fsize}" fill="{accent}">{_esc(footer)}</text>')
    parts.append("</svg>")
    return {"svg": "".join(parts), "width": w, "height": h, "template": tpl["id"]}

def _arabic_font():
    for pat in ("/usr/share/fonts/**/NotoNaskhArabic*.ttf", "/usr/share/fonts/**/NotoSansArabic*.ttf",
                "/usr/share/fonts/**/DejaVuSans.ttf", "/data/data/com.termux/files/usr/share/fonts/*.ttf"):
        hits = sorted(Path("/").glob(pat.lstrip("/")))
        if hits: return str(hits[0])
    return None

def design_png(svg_meta, title, subtitle, footer, out_dir, bg=None, accent=None, ink=None):
    """Rasterize the same design with Pillow. Returns (filename|None, honesty)."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        return None, "Pillow غير مثبتة على هذا الجهاز: SVG جاهز للتنزيل، وPNG يحتاج حزمة Pillow (في قائمة الحزم وتثبت تلقائيًا)."
    w, h = svg_meta["width"], svg_meta["height"]
    tpl = next(t for t in DESIGN_TEMPLATES if t["id"] == svg_meta["template"])
    def rgb(c): return tuple(int(c[i:i+2], 16) for i in (1, 3, 5))
    top = rgb(bg if bg and _HEX.match(bg) else tpl["bg"][0]); bot = rgb(tpl["bg"][1])
    img = Image.new("RGB", (w, h), top); px = img.load()
    for y in range(h):
        f = y / max(1, h - 1)
        row = tuple(int(top[i] + (bot[i] - top[i]) * f) for i in range(3))
        for x in range(0, w, 4):
            for dx in range(4):
                if x + dx < w: px[x + dx, y] = row
    d = ImageDraw.Draw(img)
    acc = rgb(accent if accent and _HEX.match(accent) else tpl["accent"])
    inkc = rgb(ink if ink and _HEX.match(ink) else tpl["ink"])
    d.rounded_rectangle([w*0.04, h*0.03, w*0.96, h*0.97], radius=36, outline=acc, width=4)
    font_path = _arabic_font()
    def font(size):
        try: return ImageFont.truetype(font_path, size) if font_path else ImageFont.load_default()
        except Exception: return ImageFont.load_default()
    # تشكيل عربي حقيقي: libraqm داخل Pillow أولًا، ثم reshaper/bidi، وإلا تنبيه صادق
    raqm = False
    try:
        from PIL import features
        raqm = bool(features.check("raqm"))
    except Exception:
        raqm = False
    shaped = raqm
    if raqm:
        shape = lambda s: s
        text_kw = {"direction": "rtl", "language": "ar"}
    else:
        text_kw = {}
        try:
            import arabic_reshaper
            from bidi.algorithm import get_display
            shape = lambda s: get_display(arabic_reshaper.reshape(s))
            shaped = True
        except Exception:
            shape = lambda s: s
    tsize = max(44, int(w * 0.078)); ssize = max(28, int(w * 0.042)); fsize = max(24, int(w * 0.034))
    tlines = _wrap(title, max(10, int(w / (tsize * 0.62))))
    slines = _wrap(subtitle, max(16, int(w / (ssize * 0.58)))) if subtitle else []
    ty = int(h * 0.40) - (len(tlines) - 1) * int(tsize * 0.65)
    for i, line in enumerate(tlines):
        d.text((w/2, ty + i*int(tsize*1.3)), shape(line), font=font(tsize), fill=acc, anchor="mm", **text_kw)
    sy = ty + len(tlines) * int(tsize * 1.3) + int(ssize * 1.2)
    for i, line in enumerate(slines):
        d.text((w/2, sy + i*int(ssize*1.5)), shape(line), font=font(ssize), fill=inkc, anchor="mm", **text_kw)
    if footer:
        d.text((w/2, int(h*0.93)), shape(footer), font=font(fsize), fill=acc, anchor="mm", **text_kw)
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    name = "design-" + uuid.uuid4().hex[:8] + ".png"
    img.save(out_dir / name)
    note = "PNG رُندر محليًا بـ Pillow." + ("" if shaped else
           " تنبيه صادق: لا libraqm ولا مكتبة تشكيل عربية على هذا الجهاز، فقد تظهر الحروف منفصلة في PNG؛ SVG سليم دائمًا.")
    return name, note

def make_design(inp, out_dir):
    title = str(inp.get("title", "")).strip()
    if not title: return {"error": "اكتب عنوان التصميم"}
    meta = design_svg(inp.get("template", "realestate"), title, inp.get("subtitle", ""),
                      inp.get("footer", "🌿 بصمة نعناع"), inp.get("size"),
                      inp.get("bg"), inp.get("accent"), inp.get("ink"))
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    svg_name = "design-" + uuid.uuid4().hex[:8] + ".svg"
    (out_dir / svg_name).write_text(meta["svg"], encoding="utf-8")
    png_name, png_note = design_png(meta, title, str(inp.get("subtitle", "")),
                                    str(inp.get("footer", "🌿 بصمة نعناع")), out_dir,
                                    inp.get("bg"), inp.get("accent"), inp.get("ink"))
    return {"result": {"svg": meta["svg"], "svg_file": svg_name, "png_file": png_name,
                       "width": meta["width"], "height": meta["height"], "template": meta["template"]},
            "honesty": "تصميم محلي حقيقي من نصك وألوانك فقط؛ لا معلومة مخترعة. " + png_note}

# ---------------- Video studio ----------------
def video_script(topic, seconds=60):
    topic = str(topic or "").strip()[:160] or "موضوع الحلقة"
    seconds = max(15, min(180, int(seconds or 60)))
    beats = [
        ("خطاف", f"هل تعرف الحقيقة عن {topic}؟", "سؤال صادم في أول ثانية، وجه/شاشة قريبة"),
        ("تصعيد 1", "المشكلة أقرب مما تظن…", "قطع سريع + مؤثر صوتي"),
        ("تصعيد 2", "وهذا ما يحدث فعلًا خلف الكواليس", "دليل بصري على الشاشة"),
        ("الدليل", f"تحليل عملي: {topic} خطوة بخطوة", "شاشة حقيقية/محاكاة معلنة بوضوح"),
        ("الحل", "الحل الدفاعي العملي في ثلاث خطوات", "قائمة مرقمة كبيرة"),
        ("الدرس", "درس خفيف: تحقق قبل أن تثق", "هدوء بصري قصير"),
        ("الخاتمة", "احفظ وشارك، واكتب رأيك — تحدي 10 ثوانٍ في التعليقات", "بصمة نعناع + دعوة تفاعل"),
    ]
    per = round(seconds / len(beats), 1)
    scenes, t = [], 0.0
    for name, line, visual in beats:
        scenes.append({"name": name, "start": round(t, 1), "end": round(t + per, 1),
                       "voice": line, "visual": visual})
        t += per
    return scenes

def _srt_time(s):
    ms = int(round((s - int(s)) * 1000)); s = int(s)
    return f"{s//3600:02d}:{(s%3600)//60:02d}:{s%60:02d},{ms:03d}"

def make_srt(scenes):
    return "\n\n".join(f"{i+1}\n{_srt_time(sc['start'])} --> {_srt_time(sc['end'])}\n{sc['voice']}"
                        for i, sc in enumerate(scenes)) + "\n"

def tts_status():
    for cmd, label in (("piper", "Piper"), ("espeak-ng", "eSpeak NG"), ("espeak", "eSpeak")):
        if shutil.which(cmd):
            return {"configured": True, "engine": label,
                    "state": f"محرك صوت {label} مثبت محليًا"}
    return {"configured": False, "engine": None,
            "state": "لا محرك صوت محلي مثبت (Piper/eSpeak)؛ المعاينة بموسيقى نغمية أو صمت معلن"}

def render_preview(scenes, orientation, out_dir, music=True):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None, "FFmpeg غير مثبت على هذا الجهاز: السكربت والترجمة جاهزان، والرندر ينتظر حزمة FFmpeg (pkg install ffmpeg)."
    w, h = (720, 1280) if orientation != "wide" else (1280, 720)
    per = 2.0  # preview pace; full timing lives in the script/SRT
    colors = ["0x0b2e1c", "0x123a24", "0x3a2a08", "0x0e3a2a", "0x1a3a12", "0x2a1e06", "0x0b2e1c"]
    inputs, filters = [], []
    for i, sc in enumerate(scenes):
        inputs += ["-f", "lavfi", "-i", f"color=c={colors[i % len(colors)]}:s={w}x{h}:d={per}:r=30"]
        label = f"{i+1} {sc['name']}"
        filters.append(f"[{i}:v]drawtext=text='{label}':fontcolor=0xffd978:fontsize={int(w*0.07)}"
                       f":x=(w-text_w)/2:y=(h-text_h)/2[v{i}]")
    total = per * len(scenes)
    if music:
        inputs += ["-f", "lavfi", "-i",
                   f"sine=frequency=196:duration={total},volume=0.08,afade=t=in:d=1,afade=t=out:st={max(0,total-1)}:d=1"]
    else:
        inputs += ["-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo:d={total}"]
    concat = "".join(f"[v{i}]" for i in range(len(scenes))) + f"concat=n={len(scenes)}:v=1:a=0[vout]"
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    name = "preview-" + uuid.uuid4().hex[:8] + ".mp4"
    cmd = [ffmpeg, "-y", *inputs, "-filter_complex", ";".join(filters + [concat]),
           "-map", "[vout]", "-map", f"{len(scenes)}:a", "-shortest",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(out_dir / name)]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    except subprocess.TimeoutExpired:
        return None, "تجاوز الرندر حد الوقت على هذا الجهاز؛ السكربت والترجمة جاهزان."
    if r.returncode != 0 or not (out_dir / name).is_file():
        return None, "FFmpeg موجود لكن رندر المعاينة فشل هنا؛ السكربت والترجمة جاهزان ولم أدّعِ نجاحًا."
    return name, (f"معاينة مرندرة فعليًا بـ FFmpeg ({w}x{h}، {int(total)} ثانية): بطاقات مشاهد مرقمة"
                  + (" وموسيقى نغمية هادئة" if music else " وصمت")
                  + ". النص العربي الكامل في ملف الترجمة SRT، والصوت البشري يحتاج محرك صوت أو تسجيلك.")

def make_video(inp, out_dir):
    topic = str(inp.get("topic", "")).strip()
    if not topic: return {"error": "اكتب موضوع الفيديو"}
    scenes = video_script(topic, inp.get("seconds", 60))
    cta = None
    try:
        import complete_tools
        scenes, cta = complete_tools.inject_cta(scenes, topic, inp.get("next_topic", ""), inp.get("next_when", ""))
    except Exception:
        cta = None
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    srt_name = "subs-" + uuid.uuid4().hex[:8] + ".srt"
    (out_dir / srt_name).write_text(make_srt(scenes), encoding="utf-8")
    script_name = "script-" + uuid.uuid4().hex[:8] + ".md"
    script_md = f"# سكربت: {topic}\n\n" + "\n".join(
        f"- **{sc['start']}–{sc['end']}ث [{sc['name']}]** صوت: «{sc['voice']}» | بصري: {sc['visual']}"
        for sc in scenes) + "\n"
    (out_dir / script_name).write_text(script_md, encoding="utf-8")
    preview, note = render_preview(scenes, inp.get("orientation", "vertical"),
                                   out_dir, music=bool(inp.get("music", True)))
    return {"result": {"scenes": scenes, "srt_file": srt_name, "script_file": script_name,
                       "preview_file": preview, "tts": tts_status(), "cta": cta},
            "honesty": note}

# ---------------- Code environment ----------------
MAX_FILE = 512 * 1024
RUN_TIMEOUT = 10
OUT_CAP = 20000

def projects_root(data_dir):
    root = Path(data_dir) / "workspace" / "projects"
    root.mkdir(parents=True, exist_ok=True)
    return root

def _slug(name):
    s = re.sub(r"[^\w\u0600-\u06FF-]+", "-", str(name or "").strip()).strip("-")[:60]
    return s or ("project-" + uuid.uuid4().hex[:6])

def _safe(root, rel):
    p = (Path(root) / str(rel or "")).resolve()
    root = Path(root).resolve()
    if p != root and root not in p.parents:
        raise ValueError("path_escape")
    return p

def list_projects(data_dir):
    root = projects_root(data_dir); out = []
    for d in sorted(root.iterdir()):
        if d.is_dir():
            files = [f for f in d.rglob("*") if f.is_file() and ".git" not in f.parts]
            out.append({"name": d.name, "files": len(files),
                        "git": (d / ".git").is_dir(),
                        "updated": int(max((f.stat().st_mtime for f in files), default=d.stat().st_mtime))})
    return out

def create_project(data_dir, name, template="python"):
    slug = _slug(name); d = projects_root(data_dir) / slug
    if d.exists(): return {"error": "المشروع موجود بهذا الاسم"}
    d.mkdir(parents=True)
    if template == "js":
        (d / "main.js").write_text("// نعناع — مشروع جديد\nconsole.log('السلام عليكم من نعناع');\n", encoding="utf-8")
        (d / "main.test.js").write_text(
            "const assert=require('assert');\nassert.strictEqual(1+1,2);\nconsole.log('ok');\n", encoding="utf-8")
    else:
        (d / "main.py").write_text('"""نعناع — مشروع جديد."""\n\n\ndef main():\n    print("السلام عليكم من نعناع")\n\n\nif __name__ == "__main__":\n    main()\n', encoding="utf-8")
        (d / "test_main.py").write_text(
            "import unittest\n\n\nclass TestMain(unittest.TestCase):\n    def test_ok(self):\n        self.assertEqual(1 + 1, 2)\n\n\nif __name__ == '__main__':\n    unittest.main()\n", encoding="utf-8")
    (d / "README.md").write_text(f"# {name}\n\nمشروع في بيئة عمل نعناع.\n", encoding="utf-8")
    return {"ok": True, "project": slug}

def list_files(data_dir, project):
    d = _safe(projects_root(data_dir), project)
    if not d.is_dir(): return {"error": "المشروع غير موجود"}
    out = []
    for f in sorted(d.rglob("*")):
        if ".git" in f.parts: continue
        out.append({"path": str(f.relative_to(d)), "dir": f.is_dir(),
                    "size": f.stat().st_size if f.is_file() else 0})
        if len(out) >= 300: break
    return {"files": out}

def read_file(data_dir, project, rel):
    d = _safe(projects_root(data_dir), project); f = _safe(d, rel)
    if not f.is_file(): return {"error": "الملف غير موجود"}
    if f.stat().st_size > MAX_FILE: return {"error": "الملف أكبر من حد المحرر (512KB)"}
    try: return {"path": rel, "content": f.read_text(encoding="utf-8")}
    except UnicodeDecodeError: return {"error": "ملف ثنائي لا يفتح في المحرر"}

def write_file(data_dir, project, rel, content):
    d = _safe(projects_root(data_dir), project)
    if not d.is_dir(): return {"error": "المشروع غير موجود"}
    f = _safe(d, rel)
    if ".git" in f.parts: return {"error": "لا تحرير داخل .git"}
    content = str(content or "")
    if len(content.encode()) > MAX_FILE: return {"error": "المحتوى أكبر من حد المحرر (512KB)"}
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(content, encoding="utf-8")
    return {"ok": True, "path": rel, "size": f.stat().st_size}

def delete_path(data_dir, project, rel):
    d = _safe(projects_root(data_dir), project); f = _safe(d, rel)
    if f == d: return {"error": "لا حذف لجذر المشروع من هنا"}
    if f.is_dir(): shutil.rmtree(f)
    elif f.is_file(): f.unlink()
    else: return {"error": "غير موجود"}
    return {"ok": True}

_FIX_HINTS = [
    ("ModuleNotFoundError", "وحدة مفقودة: ثبّتها في بيئة المشروع أو صحح اسم الاستيراد."),
    ("SyntaxError", "خطأ صياغة: راجع السطر المذكور والأقواس والنقطتين."),
    ("NameError", "اسم غير معرف: عرّفه قبل الاستخدام أو صحح إملاءه."),
    ("TypeError", "نوع غير مناسب للعملية: حوّل القيمة أو راجع وسائط الدالة."),
    ("FileNotFoundError", "ملف غير موجود: تحقق من المسار نسبة لمجلد المشروع."),
    ("ZeroDivisionError", "قسمة على صفر: احرس المقام قبل القسمة."),
    ("ReferenceError", "متغير غير معرف في JS: عرّفه بـ const/let قبل الاستخدام."),
    ("is not defined", "اسم غير معرف: عرّفه قبل الاستخدام أو صحح إملاءه."),
]

def fix_suggestion(stderr):
    tail = [l for l in str(stderr or "").strip().splitlines() if l.strip()]
    last = tail[-1][:300] if tail else ""
    for key, hint in _FIX_HINTS:
        if key in str(stderr):
            return {"error_line": last, "suggestion": hint}
    return {"error_line": last, "suggestion": "اقرأ آخر سطر في الخطأ أولًا، ثم السطر المشار إليه في ملفك."} if last else None

def _run(cmd, cwd, timeout=RUN_TIMEOUT):
    env = {k: os.environ.get(k, "") for k in ("PATH", "HOME", "LANG", "TERM")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    started = time.time()
    try:
        r = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                           timeout=timeout, env=env)
        return {"ok": r.returncode == 0, "code": r.returncode,
                "stdout": r.stdout[-OUT_CAP:], "stderr": r.stderr[-OUT_CAP:],
                "seconds": round(time.time() - started, 2)}
    except subprocess.TimeoutExpired as e:
        return {"ok": False, "code": None, "timeout": True,
                "stdout": (e.stdout or b"")[-OUT_CAP:].decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")[-OUT_CAP:],
                "stderr": f"تجاوز التشغيل حد {timeout} ثوانٍ وأُوقف.",
                "seconds": round(time.time() - started, 2)}

def run_code(data_dir, project, rel):
    d = _safe(projects_root(data_dir), project); f = _safe(d, rel)
    if not f.is_file(): return {"error": "الملف غير موجود"}
    if f.suffix == ".py":
        out = _run([sys.executable, "-I", str(f)], d)
    elif f.suffix in (".js", ".mjs"):
        node = shutil.which("node")
        if not node:
            return {"ok": False, "honesty": "Node.js غير مثبت على هذا الجهاز؛ تشغيل JS ينتظر حزمته (pkg install nodejs في Termux)."}
        out = _run([node, str(f)], d)
    else:
        return {"error": "التشغيل المباشر لملفات Python وJavaScript فقط"}
    out["fix"] = None if out["ok"] else fix_suggestion(out["stderr"])
    out["honesty"] = (f"تشغيل محلي محدود: حد {RUN_TIMEOUT} ثوانٍ، داخل مجلد المشروع، "
                      "بيئة مختصرة. ليس عزلًا كاملًا كحاوية؛ لا تشغّل كودًا لا تثق به.")
    return out

def run_tests(data_dir, project):
    d = _safe(projects_root(data_dir), project)
    if not d.is_dir(): return {"error": "المشروع غير موجود"}
    py_tests = [f for f in d.rglob("test_*.py") if ".git" not in f.parts]
    js_tests = [f for f in d.rglob("*.test.js") if ".git" not in f.parts]
    results = []
    if py_tests:
        out = _run([sys.executable, "-I", "-m", "unittest", "discover", "-s", ".", "-p", "test_*.py"], d, timeout=60)
        out["kind"] = "python-unittest"; results.append(out)
    if js_tests:
        node = shutil.which("node")
        if node:
            for f in js_tests[:10]:
                out = _run([node, str(f)], d, timeout=30)
                out["kind"] = "js:" + str(f.relative_to(d)); results.append(out)
        else:
            results.append({"kind": "js", "ok": False,
                            "stderr": "Node.js غير مثبت؛ اختبارات JS تنتظر حزمته."})
    if not results:
        return {"ok": False, "results": [],
                "honesty": "لا ملفات اختبار (test_*.py أو *.test.js) في هذا المشروع بعد."}
    return {"ok": all(r["ok"] for r in results), "results": results,
            "honesty": "اختبارات محلية فعلية بنتائجها كما هي."}

def git_op(data_dir, project, op, confirm=False, message=""):
    d = _safe(projects_root(data_dir), project)
    if not d.is_dir(): return {"error": "المشروع غير موجود"}
    if not shutil.which("git"):
        return {"ok": False, "honesty": "Git غير مثبت على هذا الجهاز (pkg install git في Termux)."}
    if op in ("pull", "push", "commit") and not confirm:
        return {"ok": False, "error": "approval_required",
                "detail": f"عملية git {op} تحتاج موافقتك الصريحة أولًا"}
    cmds = {"status": ["git", "status", "--short", "--branch"],
            "log": ["git", "log", "--oneline", "-5"],
            "pull": ["git", "pull", "--ff-only"],
            "push": ["git", "push"]}
    if op == "commit":
        add = _run(["git", "add", "-A"], d, timeout=30)
        if not add["ok"]: return {**add, "honesty": "فشل git add؛ راجع الناتج."}
        out = _run(["git", "-c", "user.name=Naanaa", "-c", "user.email=naanaa@local",
                    "commit", "-m", str(message or "تحديث من نعناع")[:200]], d, timeout=30)
    elif op in cmds:
        out = _run(cmds[op], d, timeout=60)
    else:
        return {"error": "عملية git غير معروفة"}
    out["honesty"] = ("حالة git حقيقية من مجلد المشروع." if op in ("status", "log")
                      else "نُفذت بموافقتك الصريحة؛ الناتج كما هو دون تجميل.")
    return out

def studio_status():
    return {
        "design": {"state": "يعمل محليًا: قوالب عربية RTL وSVG" +
                    (" وPNG بـ Pillow" if _has_pillow() else "؛ PNG ينتظر Pillow")},
        "video": {"state": ("يعمل محليًا: سكربت وترجمة ورندر معاينة FFmpeg"
                            if shutil.which("ffmpeg") else
                            "السكربت والترجمة يعملان؛ الرندر ينتظر FFmpeg"),
                  "tts": tts_status()},
        "code": {"state": "يعمل محليًا: مشاريع ومحرر وتشغيل Python" +
                          (" وJavaScript" if shutil.which("node") else "؛ JavaScript ينتظر Node.js") +
                          (" وGit" if shutil.which("git") else "؛ Git غير مثبت")},
    }

def _has_pillow():
    try:
        import PIL  # noqa
        return True
    except Exception:
        return False
