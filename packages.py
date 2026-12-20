"""حزم نعناع المفتوحة المصدر."""
CATALOG = {}
import importlib.metadata, os, shutil, subprocess, sys

def _e(name, why, license_, source, **kw):
    return {"name": name, "why": why, "license": license_, "source": "GitHub: " + source, **kw}

CATALOG = {
 "python": _e("Python (نواة التشغيل)", "تشغيل خادم نعناع وأدواته", "PSF License", "python/cpython", check="python3", termux="python", debian="python3", winget="Python.Python.3.12"),
 "git": _e("Git (التحديث الذاتي)", "سحب نسخ نعناع الجديدة والتراجع عند الفشل", "GPL-2.0", "git/git", check="git", termux="git", debian="git", winget="Git.Git"),
 "ffmpeg": _e("FFmpeg (فيديو وصوت)", "رندر الفيديو وتحويل الصوت محليًا", "LGPL-2.1-or-later (وقد تكون GPL حسب البناء)", "FFmpeg/FFmpeg", check="ffmpeg", termux="ffmpeg", debian="ffmpeg", winget="Gyan.FFmpeg"),
 "termux-api": _e("Termux:API (قدرات الهاتف)", "منع النوم وإشعارات وقدرات أندرويد من Termux", "GPL-3.0", "termux/termux-api", check="termux-battery-status", termux="termux-api"),
 "curl": _e("curl (روابط وواجهات)", "فحص الروابط والاتصال بالواجهات", "curl License (MIT/X11-like)", "curl/curl", check="curl", termux="curl", debian="curl", winget="cURL.cURL"),
 "jq": _e("jq (بيانات JSON)", "قراءة وتحويل بيانات JSON بسرعة", "MIT", "jqlang/jq", check="jq", termux="jq", debian="jq", winget="jqlang.jq"),
 "ripgrep": _e("ripgrep (بحث سريع)", "بحث فوري في ملفات نعناع وذاكرته", "MIT / Unlicense", "BurntSushi/ripgrep", check="rg", termux="ripgrep", debian="ripgrep", winget="BurntSushi.ripgrep.MSVC"),
 "imagemagick": _e("ImageMagick (صور وتصميم)", "معالجة الصور والأغلفة والتصاميم محليًا", "Apache-2.0 (ImageMagick License)", "ImageMagick/ImageMagick", check="magick", termux="imagemagick", debian="imagemagick", winget="ImageMagick.ImageMagick"),
 "sqlite": _e("SQLite (قاعدة البيانات)", "فحص وصيانة ذاكرة نعناع ومهامه", "Public Domain", "sqlite/sqlite", check="sqlite3", termux="sqlite", debian="sqlite3", winget="SQLite.SQLite"),
 "pillow": _e("Pillow (صور بايثون)", "إنشاء وتعديل الصور والأغلفة من داخل نعناع", "HPND", "python-pillow/Pillow", module="PIL", pip="Pillow"),
 "yt-dlp": _e("yt-dlp (وسائط)", "جلب معلومات الوسائط العامة ومعالجتها محليًا", "Unlicense", "yt-dlp/yt-dlp", check="yt-dlp", module="yt_dlp", pip="yt-dlp"),
 "faster-whisper": _e("faster-whisper (نسخ صوتي)", "نسخ الرسائل الصوتية وتوليد العروض منها", "MIT", "SYSTRAN/faster-whisper", module="faster_whisper", pip="faster-whisper", optional=True),
 "ollama-qwen": _e("Ollama + Qwen (ذكاء محلي)", "ذكاء أقوى محليًا دون مفاتيح؛ النموذج على Windows غالبًا", "MIT (Ollama) / Apache-2.0 (Qwen)", "ollama/ollama", check="ollama", winget="Ollama.Ollama", optional=True),
}

def _pip_version(name):
    try: return importlib.metadata.version(name)
    except Exception: return ""

def _module_installed(mod):
    try:
        __import__(mod); return True
    except Exception: return False

def _cmd_version(cmd):
    path = shutil.which(cmd)
    if not path: return ""
    for args in (["--version"], ["-version"], ["version"]):
        try:
            r = subprocess.run([path, *args], capture_output=True, text=True, timeout=4)
            line = (r.stdout or r.stderr or "").strip().splitlines()
            if line: return line[0][:120]
        except Exception: pass
    return "مثبت (تعذرت قراءة النسخة)"

def status():
    rows = []
    for pid, s in CATALOG.items():
        installed = False; version = ""
        if s.get("pip"):
            version = _pip_version(s["pip"])
            installed = bool(version) or _module_installed(s.get("module", ""))
            if installed and not version: version = "مثبت"
        if s.get("check") and shutil.which(s["check"]):
            installed = True; version = version or _cmd_version(s["check"])
        rows.append({"id": pid, "name": s["name"], "why": s["why"], "license": s["license"],
                     "source": s["source"], "installed": installed, "version": version,
                     "optional": bool(s.get("optional")),
                     "installable": any(k in s for k in ("termux", "debian", "winget", "pip")),
                     "state": (f"مثبت/يعمل — {version}" if installed else
                               "اختياري غير مثبت — المحاولة لا تكسر نعناع" if s.get("optional") else
                               "غير مثبت — يثبت مع الحزمة الكاملة")})
    return rows

def platform_kind():
    if shutil.which("pkg"): return "termux"
    if os.name == "nt" or shutil.which("winget"): return "windows"
    if shutil.which("apt-get"): return "debian"
    return "unknown"

def system_packages(kind):
    return [s[kind] for s in CATALOG.values() if kind in s and not s.get("optional")]

def pip_packages(optional=False):
    return [s["pip"] for s in CATALOG.values() if s.get("pip") and bool(s.get("optional")) == optional]

def update_commands(kind=None):
    kind = kind or platform_kind(); cmds = []
    if kind == "termux":
        cmds += [["pkg", "update", "-y"], ["pkg", "upgrade", "-y"],
                 ["pkg", "install", "-y", *system_packages("termux")]]
    elif kind == "debian":
        prefix = [] if os.geteuid() == 0 else (["sudo", "-n"] if shutil.which("sudo") else [])
        cmds += [prefix + ["apt-get", "update"],
                 prefix + ["apt-get", "install", "-y", *system_packages("debian")]]
    elif kind == "windows":
        for s in CATALOG.values():
            if s.get("winget") and not s.get("optional"):
                verb = "upgrade" if s.get("check") and shutil.which(s["check"]) else "install"
                cmds.append(["winget", verb, "-e", "--id", s["winget"],
                             "--accept-source-agreements", "--accept-package-agreements"])
    cmds.append([sys.executable, "-m", "pip", "install", "--upgrade", *pip_packages(False)])
    return cmds

def optional_commands():
    return [[sys.executable, "-m", "pip", "install", "--upgrade", n] for n in pip_packages(True)]

def _run(cmd, runner, timeout=1800):
    return runner(cmd) if runner else subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)

def update_all(runner=None, log=None):
    """يحدث كل الحزم؛ فشل الاختياري لا يكسر، وعند فشل pip يتراجع للنسخ السابقة.
    حزم النظام لا تملك تراجعًا عامًا، فيسجل الفشل بصدق ويبقى الخادم يعمل."""
    log = log or (lambda kind, detail: None)
    before = {n: _pip_version(n) for n in pip_packages(False) + pip_packages(True)}
    results = []
    for cmd in update_commands():
        try:
            r = _run(cmd, runner); ok = r.returncode == 0
            results.append({"cmd": " ".join(cmd[:4]), "ok": ok})
            log("packages_updated" if ok else "packages_failed",
                f"{'اكتمل' if ok else 'تعذر'}: {' '.join(cmd[:6])} (رمز {r.returncode})")
            if not ok and "pip" in cmd:
                for name, ver in before.items():
                    if ver and name in pip_packages(False):
                        try: _run([sys.executable, "-m", "pip", "install", f"{name}=={ver}"], runner)
                        except Exception: pass
                log("packages_rollback", "تراجعت بحزم بايثون الأساسية إلى نسخها السابقة بعد فشل التحديث")
        except Exception as e:
            results.append({"cmd": " ".join(cmd[:4]), "ok": False})
            log("packages_failed", f"تعذر تشغيل {' '.join(cmd[:4])}: {type(e).__name__}")
    for cmd in optional_commands():
        try:
            r = _run(cmd, runner, timeout=900); ok = r.returncode == 0
            results.append({"cmd": " ".join(cmd[-2:]), "ok": ok, "optional": True})
            log("packages_optional", "faster-whisper: " + ("ثبت/حدث" if ok else "لم يكتمل على هذا الجهاز، نعناع يعمل بدونه"))
        except Exception:
            results.append({"cmd": "faster-whisper", "ok": False, "optional": True})
            log("packages_optional", "faster-whisper: تعذرت المحاولة، نعناع يعمل بدونه")
    return {"ok": all(r["ok"] for r in results if not r.get("optional")), "results": results,
            "before": before, "after": {n: _pip_version(n) for n in before}}

def install_one(tool_id, runner=None):
    s = CATALOG.get(tool_id)
    if not s: return {"ok": False, "detail": "أداة غير معروفة في القائمة الآمنة"}
    if os.environ.get("NAANAA_DISABLE_INSTALL") == "1":
        return {"ok": False, "detail": "التثبيت معطّل بمتغير البيئة NAANAA_DISABLE_INSTALL"}
    row = next(x for x in status() if x["id"] == tool_id)
    if row["installed"]: return {"ok": True, "detail": f"الأداة مثبتة أصلًا — {row['version']}"}
    kind = platform_kind(); cmd = None
    if kind in ("termux", "debian") and s.get(kind):
        cmd = ["pkg", "install", "-y", s[kind]] if kind == "termux" else ["apt-get", "install", "-y", s[kind]]
    elif kind == "windows" and s.get("winget"):
        cmd = ["winget", "install", "-e", "--id", s["winget"],
               "--accept-source-agreements", "--accept-package-agreements"]
    elif s.get("pip"):
        cmd = [sys.executable, "-m", "pip", "install", "--upgrade", s["pip"]]
    if not cmd: return {"ok": False, "detail": "لا أمر تثبيت آمن معروف لهذا الجهاز؛ التثبيت اليدوي مطلوب"}
    try:
        r = _run(cmd, runner, timeout=900)
        ok = r.returncode == 0 and next(x for x in status() if x["id"] == tool_id)["installed"]
        return {"ok": ok, "detail": "ثبتت الأداة وتحقق وجودها" if ok else
                f"حاولت التثبيت بالأمر الآمن ولم يكتمل (رمز {r.returncode})"}
    except Exception as e:
        return {"ok": False, "detail": f"تعذر التثبيت: {type(e).__name__}"}
