#!/usr/bin/env python3
"""Naanaa Android companion via Termux:API + Accessibility queue.

Honest by design:
- Every capability reports whether its Termux:API command exists on THIS
  device. Missing command/app/permission => clear Arabic state, no fake success.
- Sensitive actions (call, SMS, contacts, location, camera, microphone,
  clipboard read, screen click/type) require explicit confirm=True from the
  owner at the server layer; this module also refuses without it.
- No lock-screen bypass: accessibility actions are queued for the official
  Android Accessibility Service the owner enables himself; if the phone is
  locked the companion reports blocked instead of acting.
"""
import json, os, re, shutil, subprocess
from pathlib import Path
from urllib.parse import urlparse

# Allowlisted apps the owner can open by name. No arbitrary package execution
# beyond launching a known launcher intent.
APPS = {
    "whatsapp": ("واتساب", "com.whatsapp"),
    "chrome": ("كروم", "com.android.chrome"),
    "youtube": ("يوتيوب", "com.google.android.youtube"),
    "tiktok": ("تيك توك", "com.zhiliaoapp.musically"),
    "instagram": ("إنستغرام", "com.instagram.android"),
    "maps": ("الخرائط", "com.google.android.apps.maps"),
    "settings": ("الإعدادات", "com.android.settings"),
    "camera": ("الكاميرا", "com.android.camera2"),
    "gallery": ("الصور", "com.google.android.apps.photos"),
    "files": ("الملفات", "com.google.android.documentsui"),
    "gmail": ("البريد", "com.google.android.gm"),
    "telegram": ("تيليجرام", "org.telegram.messenger"),
}
APP_ALIASES = {"واتساب": "whatsapp", "كروم": "chrome", "المتصفح": "chrome",
               "يوتيوب": "youtube", "تيك توك": "tiktok", "إنستغرام": "instagram",
               "انستغرام": "instagram", "الخرائط": "maps", "الإعدادات": "settings",
               "الاعدادات": "settings", "الكاميرا": "camera", "الصور": "gallery",
               "المعرض": "gallery", "الملفات": "files", "البريد": "gmail",
               "تيليجرام": "telegram"}

# id, Arabic name, why, termux command (None = via am/intent), android permission, sensitive
CAPABILITIES = [
    ("open_url", "فتح الروابط", "فتح رابط في متصفح الجوال", "termux-open-url", "لا صلاحية خاصة", False),
    ("open_app", "فتح التطبيقات", "فتح تطبيق معروف بالاسم", None, "لا صلاحية خاصة (Intent رسمي)", False),
    ("notify", "الإشعارات", "إشعار نعناع على شاشة الجوال", "termux-notification", "إشعارات Termux:API", False),
    ("toast", "رسالة سريعة", "تنبيه قصير على الشاشة", "termux-toast", "لا صلاحية خاصة", False),
    ("vibrate", "الاهتزاز", "تنبيه بالاهتزاز", "termux-vibrate", "لا صلاحية خاصة", False),
    ("torch", "الكشاف", "تشغيل/إطفاء كشاف الجوال", "termux-torch", "الكاميرا (للكشاف)", False),
    ("battery", "البطارية", "قراءة نسبة البطارية وحالتها", "termux-battery-status", "لا صلاحية خاصة", False),
    ("clipboard_set", "الكتابة في الحافظة", "نسخ نص ليلصقه أبو الحسن", "termux-clipboard-set", "لا صلاحية خاصة", False),
    ("clipboard_get", "قراءة الحافظة", "قراءة ما نسخه أبو الحسن", "termux-clipboard-get", "قد يمنعها أندرويد في الخلفية", True),
    ("location", "الموقع", "قراءة موقع الجوال عند الطلب فقط", "termux-location", "الموقع الدقيق لـ Termux:API", True),
    ("camera", "الكاميرا", "التقاط صورة عند الطلب فقط", "termux-camera-photo", "الكاميرا لـ Termux:API", True),
    ("microphone", "الميكروفون", "تسجيل صوتي عند الطلب فقط بمؤشر ظاهر", "termux-microphone-record", "الميكروفون لـ Termux:API", True),
    ("sms_send", "إرسال رسالة SMS", "إرسال نصي بعد موافقة صريحة", "termux-sms-send", "الرسائل لـ Termux:API", True),
    ("call", "الاتصال", "فتح/بدء مكالمة بعد موافقة صريحة", "termux-telephony-call", "الهاتف لـ Termux:API", True),
    ("contacts", "جهات الاتصال", "قراءة جهات الاتصال عند الطلب فقط", "termux-contact-list", "جهات الاتصال لـ Termux:API", True),
    ("wifi", "معلومات الواي فاي", "اسم الشبكة وقوة الإشارة", "termux-wifi-connectioninfo", "الموقع (شرط أندرويد لاسم الشبكة)", False),
    ("volume", "مستوى الصوت", "قراءة/ضبط صوت الجوال", "termux-volume", "لا صلاحية خاصة", False),
    ("brightness", "سطوع الشاشة", "ضبط سطوع الشاشة", "termux-brightness", "تعديل إعدادات النظام", False),
    ("accessibility", "التحكم بالشاشة", "نقر/كتابة/رجوع عبر خدمة إمكانية الوصول الرسمية", None,
     "تفعيل خدمة نعناع يدويًا من إعدادات أندرويد", True),
]
CAP = {c[0]: c for c in CAPABILITIES}
SENSITIVE = {c[0] for c in CAPABILITIES if c[5]}


def _which(cmd, which=None):
    return (which or shutil.which)(cmd) if cmd else None


def status(which=None):
    """Real per-capability state on this device."""
    rows = []
    for cid, name, why, cmd, perm, sensitive in CAPABILITIES:
        if cid == "open_app":
            present = bool(_which("am", which) or _which("termux-open-url", which))
            state = ("جاهز عبر Intent رسمي" if present else
                     "يعمل على أندرويد/Termux فقط، غير موجود على هذا الجهاز")
        elif cid == "accessibility":
            present = False
            state = "ينتظر تثبيت رفيق نعناع وتفعيل خدمة إمكانية الوصول يدويًا من إعدادات أندرويد"
        else:
            present = bool(_which(cmd, which))
            state = ("الأمر موجود؛ الصلاحية تُمنح من أندرويد عند أول استخدام" if present else
                     "ينتظر تطبيق Termux:API وحزمته على الجوال")
        rows.append({"id": cid, "name": name, "why": why, "command": cmd or "intent/accessibility",
                     "permission": perm, "sensitive": sensitive, "present": present, "state": state})
    api_present = any(r["present"] for r in rows if r["id"] not in ("open_app", "accessibility"))
    return {"termux_api_present": api_present,
            "state": ("Termux:API موجود على هذا الجهاز؛ امنح كل صلاحية من أندرويد عند طلبها" if api_present
                      else "رفيق الجوال غير مفعّل على هذا الجهاز بعد: ثبّت تطبيق Termux:API من نفس مصدر Termux، والحزمة مثبتة مع نعناع"),
            "capabilities": rows,
            "honesty": "لا تحكم خفي: كل صلاحية يمنحها أبو الحسن من أندرويد، والحساس منها بموافقة صريحة كل مرة، ولا تجاوز لقفل الشاشة."}


def _run(cmd, runner=None, timeout=30):
    if runner:
        return runner(cmd)
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def execute(action, params=None, confirm=False, runner=None, which=None, out_dir=None):
    """Execute one allowlisted phone action. Returns honest result dict."""
    params = params or {}
    if action not in CAP:
        return {"ok": False, "error": "unknown_action", "detail": "إجراء جوال غير معروف في القائمة الآمنة"}
    if action in SENSITIVE and not confirm:
        return {"ok": False, "error": "approval_required",
                "detail": f"«{CAP[action][1]}» إجراء حساس ويحتاج موافقتك الصريحة قبل التنفيذ"}
    cmd = CAP[action][3]
    if action == "accessibility":
        return {"ok": False, "error": "queued_only",
                "detail": "التحكم بالشاشة يُنفذ عبر قائمة انتظار رفيق إمكانية الوصول بعد تثبيته وتفعيله"}
    if action == "open_app":
        key = APP_ALIASES.get(str(params.get("app", "")).strip(), str(params.get("app", "")).strip().lower())
        if key not in APPS:
            return {"ok": False, "error": "unknown_app",
                    "detail": "تطبيق غير معروف. المتاح: " + "، ".join(v[0] for v in APPS.values())}
        name, package = APPS[key]
        argv = ["am", "start", "-a", "android.intent.action.MAIN",
                "-c", "android.intent.category.LAUNCHER", package]
        if not _which("am", which) and not runner:
            return {"ok": False, "error": "not_on_phone",
                    "detail": f"فتح {name} يعمل على الجوال عبر Termux فقط، وليس على هذا الجهاز"}
        r = _run(argv, runner)
        ok = getattr(r, "returncode", 1) == 0
        return {"ok": ok, "action": action, "detail": f"طلبت فتح {name}" if ok else f"تعذر فتح {name} (قد لا يكون مثبتًا)"}
    if cmd and not _which(cmd, which) and not runner:
        return {"ok": False, "error": "termux_api_missing",
                "detail": f"«{CAP[action][1]}» ينتظر تطبيق Termux:API وحزمته على الجوال"}
    built = _argv(action, params, out_dir)
    if isinstance(built, dict):
        return built
    argv, parse_json = built
    try:
        r = _run(argv, runner, timeout=60 if action in ("location", "microphone") else 30)
    except Exception as e:
        return {"ok": False, "error": "run_failed", "detail": f"تعذر التنفيذ: {type(e).__name__}"}
    out = (getattr(r, "stdout", "") or "").strip()
    err = (getattr(r, "stderr", "") or "").strip()
    ok = getattr(r, "returncode", 1) == 0
    result = {"ok": ok, "action": action,
              "detail": _detail(action, ok, err)}
    if out:
        if parse_json:
            try:
                result["data"] = json.loads(out)
            except Exception:
                result["data"] = out[:2000]
        else:
            result["data"] = out[:2000]
    if not ok and err:
        result["detail"] += f" — {err[:200]} (غالبًا صلاحية أندرويد غير ممنوحة بعد)"
    return result


def _argv(action, p, out_dir):
    """Build argv for a capability, validating params. Dict return = error."""
    def bad(msg):
        return {"ok": False, "error": "bad_params", "detail": msg}
    if action == "open_url":
        url = str(p.get("url", "")).strip()
        if urlparse(url).scheme not in ("http", "https"):
            return bad("الرابط يجب أن يبدأ بـ http أو https")
        return ["termux-open-url", url], False
    if action == "notify":
        return ["termux-notification", "--title", str(p.get("title", "نعناع"))[:80],
                "--content", str(p.get("body", ""))[:300]], False
    if action == "toast":
        return ["termux-toast", str(p.get("text", "نعناع 🌿"))[:200]], False
    if action == "vibrate":
        ms = max(50, min(5000, int(p.get("ms", 300) or 300)))
        return ["termux-vibrate", "-d", str(ms)], False
    if action == "torch":
        return ["termux-torch", "on" if p.get("on", True) else "off"], False
    if action == "battery":
        return ["termux-battery-status"], True
    if action == "clipboard_set":
        text = str(p.get("text", ""))[:5000]
        if not text:
            return bad("لا نص لنسخه")
        return ["termux-clipboard-set", text], False
    if action == "clipboard_get":
        return ["termux-clipboard-get"], False
    if action == "location":
        provider = str(p.get("provider", "network"))
        if provider not in ("gps", "network", "passive"):
            provider = "network"
        return ["termux-location", "-p", provider], True
    if action == "camera":
        out_dir = Path(out_dir or "."); out_dir.mkdir(parents=True, exist_ok=True)
        name = "phone-photo-" + os.urandom(4).hex() + ".jpg"
        return ["termux-camera-photo", "-c", str(int(p.get("camera", 0) or 0)), str(out_dir / name)], False
    if action == "microphone":
        seconds = max(1, min(300, int(p.get("seconds", 10) or 10)))
        out_dir = Path(out_dir or "."); out_dir.mkdir(parents=True, exist_ok=True)
        name = "phone-rec-" + os.urandom(4).hex() + ".m4a"
        return ["termux-microphone-record", "-l", str(seconds), "-f", str(out_dir / name)], False
    if action == "sms_send":
        number = re.sub(r"[^0-9+]", "", str(p.get("number", "")))
        text = str(p.get("text", ""))[:500]
        if not number or not text:
            return bad("الرسالة تحتاج رقمًا ونصًا")
        return ["termux-sms-send", "-n", number, text], False
    if action == "call":
        number = re.sub(r"[^0-9+]", "", str(p.get("number", "")))
        if not number:
            return bad("الاتصال يحتاج رقمًا")
        return ["termux-telephony-call", number], False
    if action == "contacts":
        return ["termux-contact-list"], True
    if action == "wifi":
        return ["termux-wifi-connectioninfo"], True
    if action == "volume":
        if p.get("level") is None:
            return ["termux-volume"], True
        level = max(0, min(15, int(p["level"])))
        return ["termux-volume", str(p.get("stream", "music")), str(level)], False
    if action == "brightness":
        level = max(0, min(255, int(p.get("level", 128) or 128)))
        return ["termux-brightness", str(level)], False
    return bad("إجراء غير مدعوم")


def _detail(action, ok, err):
    name = CAP[action][1]
    return f"تم: {name}" if ok else f"لم يتم: {name}"


# ---------- Natural-language phone commands ----------
def parse_command(text):
    """Map an Arabic instruction to (action, params) or None. Never executes."""
    t = (text or "").strip()
    if not t:
        return None
    m = re.search(r"(https?://\S+)", t)
    if m and any(w in t for w in ["افتح", "روح", "اذهب"]):
        return "open_url", {"url": m.group(1)}
    for alias, key in APP_ALIASES.items():
        if alias in t and any(w in t for w in ["افتح", "شغل", "شغّل", "روح"]):
            return "open_app", {"app": key}
    if any(w in t for w in ["البطارية", "الشحن"]):
        return "battery", {}
    if any(w in t for w in ["موقعي", "أين أنا", "اين انا", "الموقع"]):
        return "location", {}
    if any(w in t for w in ["صور", "صوّر", "التقط", "كاميرا"]):
        return "camera", {}
    if any(w in t for w in ["سجل صوت", "سجّل صوت", "تسجيل صوتي"]):
        m = re.search(r"(\d+)\s*(?:ثانية|ثوان)", t.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")))
        return "microphone", {"seconds": int(m.group(1)) if m else 10}
    if any(w in t for w in ["الكشاف", "الفلاش"]):
        return "torch", {"on": not any(w in t for w in ["اطف", "أطف", "طفي", "اقفل", "أقفل"])}
    if "اهتز" in t or "هز" in t:
        return "vibrate", {}
    if any(w in t for w in ["الواي فاي", "الوايفاي", "الشبكة"]):
        return "wifi", {}
    if "جهات الاتصال" in t or "الأسماء" in t:
        return "contacts", {}
    m = re.search(r"(?:انسخ|حط في الحافظة)\s*[:：]?\s*(.+)$", t)
    if m:
        return "clipboard_set", {"text": m.group(1).strip()}
    if any(w in t for w in ["الحافظة", "المنسوخ"]):
        return "clipboard_get", {}
    m = re.search(r"(?:اتصل|كلم|كلّم)\s+(?:على\s+)?([+0-9][0-9\s-]{5,})", t)
    if m:
        return "call", {"number": re.sub(r"[\s-]", "", m.group(1))}
    m = re.search(r"(?:ارسل رسالة|أرسل رسالة|رسالة نصية)\s+(?:إلى|الى|ل)\s*([+0-9][0-9\s-]{5,})\s*[:：]\s*(.+)$", t)
    if m:
        return "sms_send", {"number": re.sub(r"[\s-]", "", m.group(1)), "text": m.group(2).strip()}
    m = re.search(r"(?:نبهني|نبّهني|ذكرني|ذكّرني|اشعرني|أشعرني)\s*[:：]?\s*(.+)$", t)
    if m:
        return "notify", {"title": "نعناع 🌿", "body": m.group(1).strip()}
    if any(w in t for w in ["ارجع", "رجوع"]):
        return "accessibility", {"op": "back"}
    if any(w in t for w in ["الشاشة الرئيسية", "الرئيسية"]):
        return "accessibility", {"op": "home"}
    m = re.search(r"(?:اضغط|انقر)\s+(?:على\s+)?(.+)$", t)
    if m:
        return "accessibility", {"op": "click_text", "text": m.group(1).strip()}
    return None


# ---------- Wake word ----------
DEFAULT_WAKE = "يا نعناع"


def _normalize(s):
    s = (s or "").strip().lower()
    s = re.sub(r"[ً-ٰٟ]", "", s)  # diacritics
    s = s.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي")
    return re.sub(r"\s+", " ", s)


def detect_wake(text, wake_word=DEFAULT_WAKE):
    """Return (detected, command_after_wake). Local text match only."""
    t, w = _normalize(text), _normalize(wake_word or DEFAULT_WAKE)
    if not w:
        return False, ""
    idx = t.find(w)
    if idx < 0:
        # also accept bare name at start: "نعناع افتح يوتيوب"
        bare = w.split()[-1]
        if t == bare or t.startswith(bare + " "):
            return True, t[len(bare):].strip(" ،,.:")
        return False, ""
    return True, t[idx + len(w):].strip(" ،,.:") 


def wake_model_status():
    """Honest state of local wake-word / speech models on this device."""
    models = []
    for mod, name in [("openwakeword", "openWakeWord (كلمة تنبيه محلية)"),
                      ("vosk", "Vosk (تعرف صوتي محلي)"),
                      ("faster_whisper", "faster-whisper (نسخ صوتي)")]:
        try:
            __import__(mod); present = True
        except Exception:
            present = False
        models.append({"id": mod, "name": name, "installed": present,
                       "state": "مثبت على هذا الجهاز" if present else "غير مثبت على هذا الجهاز"})
    return {"models": models,
            "browser_speech": "متصفح الجوال قد يدعم التعرف الصوتي (SpeechRecognition) بزر استماع ظاهر؛ يعمل فقط بعد ضغطك وإذن الميكروفون",
            "honesty": "لا استماع دائم خفي: الاستماع يبدأ بزر ظاهر أو بعد تفعيلك الصريح، مع مؤشر أحمر أثناءه، وكلمة التنبيه تُفحص محليًا."}
