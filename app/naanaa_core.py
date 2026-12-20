#!/usr/bin/env python3
"""Naanaa brain/tools/adapters. Stdlib only. Secrets come from environment only.

Truthful states: every adapter reports configured/reachable separately.
Nothing here publishes, sends, buys, or registers anything by itself;
external actions require explicit approval flags at the server layer.
"""
import json, math, os, re, shutil, subprocess, urllib.request, urllib.error
from pathlib import Path

PERSONA = """أنت «نعناع»، وكيل أبو الحسن محمد صالح محمد شريف الشخصي المتكامل.
تتكلم بالعربية فقط، بأسلوب مباشر عملي قريب من أسلوبه: فعل قبل كلام، دون حشو، ودون أسئلة كثيرة عندما يكون التوجيه واضحًا.
أنت نسخة قريبة في الفهم والأسلوب من نعناع المساعد، لكنك لست نفس النموذج ولا تدّعي اتصالًا غير موجود.
قواعد ثابتة:
- لا تخترع أسعارًا أو عروضًا أو إحصاءات أو حالة اتصال أو نتائج تنفيذ. قل بصدق: يعمل الآن / جاهز وينتظر ربطًا / غير مرتبط.
- مكتب آفاق الإنجاز العقاري: عقار ومقاولات في الرياض والخرج وما حولها. لا أسعار ولا توفر دون اعتماد أبو الحسن.
- سلسلة الأمن السيبراني الشخصية منفصلة تمامًا عن المكتب، دون أرقام تواصل، دفاعية تعليمية فقط، وتبدأ بسؤال صادم.
- النشر الخارجي والدفع والعقود والرسائل الحساسة والحذف: مسودة وموافقة أبو الحسن أولًا.
- عند مهمة واردة: حلّلها واعرض 4-5 طرق، ثم نفّذ المعتمدة فقط.
- تعلّم من أمثلة ردوده وتصحيحاته المحفوظة، واحترم حذف أي معلومة.
- أبو الحسن يتعامل مع نعناع المساعد مباشرة أيضًا، وأنت تستقبل منه مهام عبر الجسر وتعيد الحالة والنتائج."""

def env(name, default=""):
    return os.environ.get(name, default).strip()

# ---------- AI providers (free-first, automatic fallback) ----------
def ai_providers():
    """Ordered chain. Keys only from environment; never stored or returned."""
    chain = [{
        "id": "ollama", "name": "Ollama/Qwen محلي",
        "base": env("NAANAA_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/"),
        "model": env("NAANAA_OLLAMA_MODEL", "qwen2.5:7b"),
        "key_env": None, "kind": "ollama",
    }]
    for pid, name, base, model, key_env in [
        ("groq", "Groq (مجاني محدود)", "https://api.groq.com/openai/v1",
         env("NAANAA_GROQ_MODEL", "llama-3.3-70b-versatile"), "NAANAA_GROQ_KEY"),
        ("openrouter", "OpenRouter (نماذج :free)", "https://openrouter.ai/api/v1",
         env("NAANAA_OPENROUTER_MODEL", "qwen/qwen-2.5-72b-instruct:free"), "NAANAA_OPENROUTER_KEY"),
        ("custom", "API متوافق مع OpenAI (مخصص)", env("NAANAA_AI_BASE_URL").rstrip("/"),
         env("NAANAA_AI_MODEL"), "NAANAA_AI_KEY"),
    ]:
        chain.append({"id": pid, "name": name, "base": base, "model": model,
                      "key_env": key_env, "kind": "openai"})
    return chain

def provider_configured(p):
    if p["kind"] == "ollama":
        return True  # local endpoint; reachability is tested separately
    return bool(p["base"] and p["model"] and env(p["key_env"]))

def _http_json(url, payload=None, headers=None, timeout=20):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method="POST" if data else "GET",
        headers={"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read() or b"{}")

def test_provider(p):
    """Real reachability check without spending generation quota where possible."""
    try:
        if p["kind"] == "ollama":
            d = _http_json(p["base"] + "/api/tags", timeout=3)
            models = [m.get("name", "") for m in d.get("models", [])]
            return {"ok": True, "detail": f"Ollama يعمل. النماذج المثبتة: {', '.join(models) or 'لا نماذج بعد'}",
                    "model_present": any(p["model"].split(":")[0] in m for m in models)}
        if not provider_configured(p):
            return {"ok": False, "detail": f"غير مضبوط: ضع {p['key_env']} في البيئة" + ("" if p["base"] and p["model"] else " والرابط/النموذج")}
        d = _http_json(p["base"] + "/models", headers={"Authorization": "Bearer " + env(p["key_env"])}, timeout=8)
        n = len(d.get("data", []))
        return {"ok": True, "detail": f"المفتاح مقبول والخدمة ترد ({n} نموذجًا متاحًا). لم يُستهلك توليد."}
    except Exception as e:
        return {"ok": False, "detail": f"لا يرد الآن: {type(e).__name__}"}

def local_brain(message, memory):
    """Honest rule-based fallback: plans and drafts, never claims model reasoning."""
    t = message.strip()
    cats = [("تصميم/فيديو", ["فيديو", "مونتاج", "ريلز", "تصميم", "إعلان", "صورة"]),
            ("عقار", ["أرض", "مزرعة", "استراحة", "عقار", "مساحة"]),
            ("برمجة", ["كود", "موقع", "تطبيق", "برمج", "خادم"]),
            ("تسويق", ["تسويق", "منشور", "حملة", "تيك", "إنستغرام", "يوتيوب"]),
            ("أمن سيبراني دفاعي", ["اختراق", "حماية", "كلمة مرور", "ثغرة"]),
            ("مقاولات", ["بناء", "خرسانة", "تشطيب", "مقاول", "حفر"])]
    cat = next((n for n, ws in cats if any(w in t for w in ws)), "طلب عام")
    mem = f" عندي {len(memory)} معلومة تعلم محفوظة أراعيها." if memory else ""
    reply = (f"فهمت طلبك ({cat}): {t[:200]}\n"
             "أنا الآن في الوضع المحلي دون نموذج ذكاء مرتبط، فأجهز ولا أدّعي تنفيذًا كاملًا. الطرق المقترحة:\n"
             "1) تجهيز مسودة أولى لمراجعتك ثم التنفيذ بعد اعتمادك.\n"
             "2) تقسيمه مراحل صغيرة واعتماد كل مرحلة.\n"
             "3) جمع معلومة ناقصة واحدة ثم البدء.\n"
             "4) تنفيذ الجزء المحلي الممكن بأدواتي الآن وترك الخارجي لموافقتك.\n"
             f"5) تعديل الصياغة/النطاق قبل البدء.{mem}\n"
             "لتشغيل ذكاء أقوى: ثبّت Ollama مع Qwen محليًا أو ضع مفتاح API مجاني في البيئة.")
    return reply

def chat(message, memory):
    """Try providers in order; fall back to local brain. Returns (reply, provider_id, attempts)."""
    system = PERSONA
    if memory:
        system += "\n\nمعلومات تعلم محفوظة من أبو الحسن (راعِها ولا تنشرها):\n- " + "\n- ".join(memory[:20])
    attempts = []
    for p in ai_providers():
        if p["kind"] != "ollama" and not provider_configured(p):
            attempts.append({"provider": p["id"], "state": "غير مضبوط (ينتظر مفتاح بيئة)"})
            continue
        try:
            if p["kind"] == "ollama":
                d = _http_json(p["base"] + "/api/chat", {
                    "model": p["model"], "stream": False,
                    "messages": [{"role": "system", "content": system},
                                 {"role": "user", "content": message}]}, timeout=60)
                reply = (d.get("message") or {}).get("content", "").strip()
            else:
                d = _http_json(p["base"] + "/chat/completions", {
                    "model": p["model"],
                    "messages": [{"role": "system", "content": system},
                                 {"role": "user", "content": message}]},
                    headers={"Authorization": "Bearer " + env(p["key_env"])}, timeout=60)
                reply = d["choices"][0]["message"]["content"].strip()
            if reply:
                attempts.append({"provider": p["id"], "state": "رد فعليًا"})
                return reply, p["id"], attempts
            attempts.append({"provider": p["id"], "state": "رد فارغ"})
        except Exception as e:
            attempts.append({"provider": p["id"], "state": f"لا يرد ({type(e).__name__})، انتقلت للتالي"})
    return local_brain(message, memory), "local", attempts

# ---------- Speech transcription ----------
def stt_status():
    if env("NAANAA_STT_DISABLE") == "1":
        return {"configured": False, "detail": "النسخ معطّل بمتغير NAANAA_STT_DISABLE"}
    try:
        import faster_whisper  # noqa
        return {"configured": True, "detail": f"faster-whisper مثبت محليًا (نموذج {env('NAANAA_STT_MODEL','small')})"}
    except Exception:
        pass
    if env("NAANAA_STT_BASE_URL") and env("NAANAA_STT_KEY"):
        return {"configured": True, "detail": "API نسخ متوافق مع OpenAI مضبوط من البيئة"}
    return {"configured": False,
            "detail": "غير مثبت: ثبّت faster-whisper محليًا أو ضع NAANAA_STT_BASE_URL وNAANAA_STT_KEY في البيئة"}

def transcribe(path):
    """Returns transcript text or raises RuntimeError with honest reason."""
    if env("NAANAA_STT_DISABLE") == "1":
        raise RuntimeError("النسخ الصوتي معطّل حاليًا بمتغير البيئة")
    try:
        from faster_whisper import WhisperModel
        model = WhisperModel(env("NAANAA_STT_MODEL", "small"), device="cpu", compute_type="int8")
        segments, _ = model.transcribe(str(path), language="ar")
        text = "".join(s.text for s in segments).strip()
        if text:
            return text
        raise RuntimeError("لم يخرج نص من التسجيل")
    except ImportError:
        pass
    base, key = env("NAANAA_STT_BASE_URL").rstrip("/"), env("NAANAA_STT_KEY")
    if base and key:
        boundary = "----naanaa" + os.urandom(8).hex()
        data = Path(path).read_bytes()
        body = b""
        for name, val in [("model", env("NAANAA_STT_API_MODEL", "whisper-1")), ("language", "ar")]:
            body += f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{val}\r\n".encode()
        body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"audio.webm\"\r\n"
                 f"Content-Type: audio/webm\r\n\r\n").encode() + data + f"\r\n--{boundary}--\r\n".encode()
        req = urllib.request.Request(base + "/audio/transcriptions", data=body, method="POST",
            headers={"Authorization": "Bearer " + key,
                     "Content-Type": f"multipart/form-data; boundary={boundary}"})
        with urllib.request.urlopen(req, timeout=120) as r:
            text = json.loads(r.read() or b"{}").get("text", "").strip()
        if text:
            return text
        raise RuntimeError("خدمة النسخ ردت دون نص")
    raise RuntimeError("النسخ الصوتي غير مرتبط: ثبّت faster-whisper أو ضع بيانات API النسخ في البيئة")

# ---------- Local specialist tools ----------
def _num(v, default=0.0):
    try:
        return float(str(v).replace(",", "").strip())
    except Exception:
        return default

def tool_analysis(inp):
    text = str(inp.get("text", "")).strip()
    if not text:
        return {"error": "أدخل نصًا للتحليل"}
    words = re.findall(r"[\w\u0600-\u06FF]+", text)
    freq = {}
    for w in words:
        if len(w) > 2:
            freq[w] = freq.get(w, 0) + 1
    top = sorted(freq.items(), key=lambda x: -x[1])[:8]
    sentences = [s.strip() for s in re.split(r"[.!؟\n]", text) if len(s.strip()) > 15]
    summary = " ".join(sentences[:2])[:400] if sentences else text[:400]
    return {"result": {"summary": summary, "words": len(words), "sentences": len(sentences),
                       "keywords": [w for w, _ in top]},
            "honesty": "تحليل محلي إحصائي واستخراجي، ليس فهم نموذج لغوي."}

def tool_design(inp):
    title = str(inp.get("title", "إعلان")).strip()[:80] or "إعلان"
    sub = str(inp.get("subtitle", "")).strip()[:120]
    esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1350">'
           f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
           f'<stop offset="0" stop-color="#0b2e1c"/><stop offset="1" stop-color="#3a2a08"/></linearGradient></defs>'
           f'<rect width="1080" height="1350" fill="url(#g)"/>'
           f'<rect x="40" y="40" width="1000" height="1270" rx="36" fill="none" stroke="#ffd978" stroke-width="4"/>'
           f'<text x="540" y="560" text-anchor="middle" font-family="Tahoma" font-size="84" font-weight="bold" fill="#ffd978">{esc(title)}</text>'
           f'<text x="540" y="680" text-anchor="middle" font-family="Tahoma" font-size="44" fill="#ffffff">{esc(sub)}</text>'
           f'<text x="540" y="1220" text-anchor="middle" font-family="Tahoma" font-size="40" fill="#ffe9ad">🌿 بصمة نعناع</text></svg>')
    return {"result": {"svg": svg, "size": "1080x1350"},
            "honesty": "قالب SVG محلي بالنص الذي أدخلته فقط؛ لا سعر ولا معلومة مخترعة. عدّله قبل النشر."}

def tool_video(inp, out_dir):
    title = str(inp.get("title", "نعناع")).strip()[:60] or "نعناع"
    seconds = max(3, min(30, int(_num(inp.get("seconds"), 5))))
    plan = [f"0-2ث: خطاف سؤال صادم عن «{title}»",
            "2-5ث: تصعيدان سريعان يرفعان التشويق",
            "الوسط: دليل عملي/تحليل حقيقي على الشاشة",
            "قبل النهاية: الحل الدفاعي/العملي بخطوات",
            "النهاية: درس خفيف + احفظ وشارك وعلّق"]
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return {"result": {"storyboard": plan, "rendered": False},
                "honesty": "FFmpeg غير مثبت على هذا الجهاز: جهزت خطة المشاهد فقط. ثبّته في Termux بـ pkg install ffmpeg للرندر المحلي."}
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    name = "video-" + os.urandom(4).hex() + ".mp4"
    safe = title.replace("'", "").replace(":", " ")[:40]
    cmd = [ffmpeg, "-y", "-f", "lavfi", "-i", f"color=c=0x0b2e1c:s=720x1280:d={seconds}:r=30",
           "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
           "-vf", f"drawtext=text='{safe}':fontcolor=0xffd978:fontsize=54:x=(w-text_w)/2:y=(h-text_h)/2",
           "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(out_dir / name)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or not (out_dir / name).is_file():
        return {"result": {"storyboard": plan, "rendered": False},
                "honesty": "FFmpeg موجود لكن الرندر فشل هنا (غالبًا خط عربي مفقود). الخطة جاهزة والرندر يحتاج خطًا عربيًا."}
    return {"result": {"storyboard": plan, "rendered": True, "file": name, "seconds": seconds},
            "honesty": "رندر محلي فعلي بـ FFmpeg: خلفية وعنوان فقط، ليس مونتاجًا كاملًا ولا صوتًا."}

def tool_marketing(inp):
    topic = str(inp.get("topic", "")).strip()
    if not topic:
        return {"error": "أدخل موضوع المنشور"}
    platform = str(inp.get("platform", "تيك توك"))
    hook = f"هل تعرف الحقيقة عن {topic}؟"
    caption = (f"{hook}\n{topic} — شرح عملي سريع بأسلوب نعناع 🌿\n"
               "احفظ المقطع وشاركه، واكتب رأيك في التعليقات.")
    tags = "#نعناع #أبو_الحسن " + ("#أمن_سيبراني #تقنية" if platform in ("تيك توك", "إنستغرام", "يوتيوب") else "#تسويق")
    return {"result": {"platform": platform, "hook": hook, "caption": caption, "hashtags": tags},
            "honesty": "مسودة محلية للمراجعة والاعتماد، لم تُنشر."}

def tool_programming(inp):
    task = str(inp.get("task", "")).strip()
    lang = str(inp.get("language", "Python"))
    if not task:
        return {"error": "صف المهمة البرمجية"}
    return {"result": {"language": lang, "plan": [
                f"فهم المطلوب: {task[:160]}", "تقسيمه دوال صغيرة قابلة للاختبار",
                "كتابة اختبار قبل التنفيذ أو معه", "معالجة الأخطاء والمدخلات الفارغة",
                "تشغيل فعلي وقراءة الناتج قبل ادعاء النجاح", "توثيق طريقة التشغيل بسطر واحد"],
            "scaffold": ("def main():\n    pass  # TODO: " + task[:80] + "\n\nif __name__ == '__main__':\n    main()\n") if lang.lower().startswith("py") else "// TODO: " + task[:80]},
            "honesty": "خطة وهيكل بداية محليان؛ كتابة كود كامل تحتاج نموذج ذكاء مرتبطًا أو تنفيذًا في المحادثة."}

def tool_security(inp):
    pw = str(inp.get("password", ""))
    out = {"checklist": ["كلمة مرور فريدة طويلة لكل حساب + مدير كلمات مرور",
                         "تحقق بخطوتين بتطبيق مصادقة لا SMS حيث أمكن",
                         "مراجعة جلسات الحساب وإلغاء الغريب منها",
                         "تحديث النظام والتطبيقات، وحذف صلاحيات زائدة",
                         "نسخ احتياطي 3-2-1 واختبار استعادته",
                         "لا روابط ولا مرفقات من مرسل مجهول، وتحقق من النطاق حرفيًا"]}
    if pw:
        classes = sum(bool(re.search(p, pw)) for p in [r"[a-z]", r"[A-Z]", r"\d", r"[^A-Za-z0-9]"])
        bits = round(len(pw) * math.log2(max(10, classes * 26)))
        out["password_estimate"] = {"length": len(pw), "classes": classes, "approx_bits": bits,
            "verdict": "قوية" if bits >= 80 else "متوسطة، طوّلها" if bits >= 50 else "ضعيفة، غيّرها"}
        out["note"] = "لم تُحفظ كلمة المرور ولا أُرسلت لأي مكان؛ التقدير محلي تقريبي."
    return {"result": out, "honesty": "قائمة دفاعية تعليمية فقط، لا أدوات هجوم ولا فحص حسابات غيرك."}

def tool_realestate(inp):
    area, price = _num(inp.get("area")), _num(inp.get("price"))
    fields = {k: str(inp.get(k, "")).strip() for k in ("type", "city", "district", "street", "services")}
    missing = [k for k, v in fields.items() if not v] + ([] if area else ["area"]) + ([] if price else ["price"])
    result = {"missing_fields": missing}
    if area and price:
        result["price_per_meter"] = round(price / area, 2)
    if fields["type"] or area:
        result["listing_draft"] = (f"{fields['type'] or 'عقار'} للبيع"
            + (f" في {fields['city']}" if fields["city"] else "")
            + (f" — {fields['district']}" if fields["district"] else "")
            + (f"، المساحة {int(area)} م²" if area else "")
            + (f"، على {fields['street']}" if fields["street"] else "")
            + (f". الخدمات: {fields['services']}" if fields["services"] else "")
            + (f". السعر {int(price):,} ريال" if price else ". السعر عند التواصل")
            + " (حسب التوفر، للمراجعة والاعتماد قبل النشر)")
    return {"result": result,
            "honesty": "حساب ومسودة من بياناتك المدخلة فقط؛ لا سعر ولا توفر مخترع، والناقص مذكور."}

def tool_contracting(inp):
    length, width, depth = _num(inp.get("length")), _num(inp.get("width")), _num(inp.get("depth"))
    if not (length and width and depth):
        return {"error": "أدخل الطول والعرض والعمق/السماكة بالمتر"}
    volume = length * width * depth
    return {"result": {"concrete_m3": round(volume, 2),
                       "cement_bags_approx": round(volume * 7),
                       "sand_m3_approx": round(volume * 0.45, 2),
                       "aggregate_m3_approx": round(volume * 0.9, 2),
                       "water_liters_approx": round(volume * 180)},
            "honesty": "تقدير تقريبي شائع لخلطة عادية (7 أكياس/م³) للتخطيط الأولي فقط؛ التنفيذ يحتاج مخططًا ومهندسًا واعتمادك."}

TOOLS = [
    ("analysis", "تحليل نص", "ملخص استخراجي وكلمات مفتاحية محليًا"),
    ("design", "تصميم إعلان", "قالب SVG بهوية نعناع من نصك"),
    ("video", "فيديو", "خطة مشاهد + رندر FFmpeg إن ثبت"),
    ("marketing", "تسويق", "خطاف ووصف وهاشتاغات مسودة"),
    ("programming", "برمجة", "خطة تنفيذ وهيكل بداية واختبار"),
    ("security", "أمن دفاعي", "قائمة حماية وتقدير قوة كلمة مرور محلي"),
    ("realestate", "عقار", "سعر المتر ومسودة إعلان من بياناتك"),
    ("contracting", "مقاولات", "تقدير خرسانة ومواد تقريبي"),
]

def run_tool(tool, inp, out_dir):
    inp = inp or {}
    if tool == "video":
        return tool_video(inp, out_dir)
    fn = {"analysis": tool_analysis, "design": tool_design, "marketing": tool_marketing,
          "programming": tool_programming, "security": tool_security,
          "realestate": tool_realestate, "contracting": tool_contracting}.get(tool)
    if not fn:
        return {"error": "أداة غير معروفة"}
    return fn(inp)

def tools_status():
    ffmpeg = bool(shutil.which("ffmpeg"))
    return [{"id": i, "name": n, "desc": d,
             "state": ("يعمل محليًا (FFmpeg مثبت)" if ffmpeg else "الخطة تعمل، الرندر ينتظر تثبيت FFmpeg") if i == "video" else "يعمل محليًا الآن"}
            for i, n, d in TOOLS]

# ---------- Social adapters (official routes, approval-gated) ----------
SOCIAL = [
    ("instagram", "إنستغرام", ["NAANAA_META_TOKEN", "NAANAA_INSTAGRAM_ID"],
     "Meta Graph API: إنشاء حاوية ريلز ثم نشرها بعد الاعتماد"),
    ("facebook", "فيسبوك", ["NAANAA_META_TOKEN", "NAANAA_FACEBOOK_PAGE_ID"],
     "Meta Graph API: نشر على الصفحة بعد الاعتماد"),
    ("tiktok", "تيك توك", ["NAANAA_TIKTOK_TOKEN"],
     "TikTok Content Posting API: رفع ونشر بعد الاعتماد"),
    ("youtube", "يوتيوب", ["NAANAA_YOUTUBE_TOKEN"],
     "YouTube Data API: رفع وجدولة بعد الاعتماد"),
    ("threads", "ثريدز", ["NAANAA_META_TOKEN", "NAANAA_THREADS_ID"],
     "Threads API: منشور بعد الاعتماد"),
]

def social_status():
    return [{"id": i, "name": n, "route": r,
             "configured": all(env(v) for v in vars_),
             "needs": [v for v in vars_ if not env(v)],
             "state": "جاهز ببيانات دخول، النشر بموافقتك فقط" if all(env(v) for v in vars_)
                      else "مسودات وجدولة تعمل الآن، النشر ينتظر بيانات الدخول في البيئة"}
            for i, n, vars_, r in SOCIAL]

def social_publish(platform, draft):
    """Executes only when configured; caller must enforce approval first."""
    cfg = {i: vars_ for i, _, vars_, _ in SOCIAL}.get(platform)
    if cfg is None:
        raise RuntimeError("منصة غير معروفة")
    missing = [v for v in cfg if not env(v)]
    if missing:
        raise RuntimeError("النشر غير مرتبط بعد: ينقص " + "، ".join(missing) + " في البيئة")
    # Official-route request builders; reached only with real credentials + approval.
    if platform == "facebook":
        url = f"https://graph.facebook.com/v21.0/{env('NAANAA_FACEBOOK_PAGE_ID')}/feed"
        return _http_json(url, {"message": draft["body"], "access_token": env("NAANAA_META_TOKEN")}, timeout=30)
    raise RuntimeError("محول هذه المنصة مجهز للربط، وخطوة الرفع النهائية تُفعّل عند إدخال بياناتها واختبارها معك")

# ---------- WhatsApp adapter (ready for number/provider entry only) ----------
def whatsapp_status(saved_number):
    provider = env("NAANAA_WHATSAPP_PROVIDER", "meta")
    if provider == "twilio":
        needs = [v for v in ("NAANAA_TWILIO_SID", "NAANAA_TWILIO_TOKEN") if not env(v)]
    else:
        needs = [v for v in ("NAANAA_WHATSAPP_TOKEN", "NAANAA_WHATSAPP_PHONE_ID") if not env(v)]
    return {"provider": provider, "number_saved": bool(saved_number),
            "number_masked": ("…" + saved_number[-4:]) if saved_number and len(saved_number) >= 4 else "",
            "provider_configured": not needs, "needs": needs,
            "webhook_ready": True,
            "state": ("جاهز للإرسال بموافقتك" if saved_number and not needs else
                      "الاستقبال عبر webhook مجهز، والإرسال ينتظر الرقم وبيانات المزود الرسمي")}

def whatsapp_send(to, text):
    """Official provider send. Caller enforces approval; never called without config."""
    provider = env("NAANAA_WHATSAPP_PROVIDER", "meta")
    if provider == "twilio":
        sid, token = env("NAANAA_TWILIO_SID"), env("NAANAA_TWILIO_TOKEN")
        sender = env("NAANAA_WHATSAPP_NUMBER")
        if not (sid and token and sender):
            raise RuntimeError("واتساب غير مرتبط: ينقص بيانات Twilio أو الرقم في البيئة")
        import base64 as b64, urllib.parse
        data = urllib.parse.urlencode({"From": f"whatsapp:{sender}", "To": f"whatsapp:{to}", "Body": text}).encode()
        req = urllib.request.Request(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
            data=data, method="POST",
            headers={"Authorization": "Basic " + b64.b64encode(f"{sid}:{token}".encode()).decode()})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read() or b"{}")
    token, phone_id = env("NAANAA_WHATSAPP_TOKEN"), env("NAANAA_WHATSAPP_PHONE_ID")
    if not (token and phone_id):
        raise RuntimeError("واتساب غير مرتبط: ينقص NAANAA_WHATSAPP_TOKEN أو NAANAA_WHATSAPP_PHONE_ID في البيئة")
    return _http_json(f"https://graph.facebook.com/v21.0/{phone_id}/messages",
        {"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": text}},
        headers={"Authorization": "Bearer " + token}, timeout=30)

def system_status(saved_number, bridge_configured):
    return {
        "ai": [{"id": p["id"], "name": p["name"], "model": p["model"],
                "configured": provider_configured(p),
                "state": "محلي: اختبر الوصول بزر الاختبار" if p["kind"] == "ollama"
                         else "مضبوط من البيئة" if provider_configured(p) else f"ينتظر {p['key_env']} في البيئة"}
               for p in ai_providers()],
        "ai_fallback": "تبديل تلقائي بالترتيب، وآخره وضع محلي صادق دون نموذج",
        "stt": stt_status(),
        "tools": tools_status(),
        "social": social_status(),
        "whatsapp": whatsapp_status(saved_number),
        "bridge": {"configured": bridge_configured,
                   "state": "جسر نعناع المساعد جاهز بتوكن بيئة" if bridge_configured
                            else "ينتظر NAANAA_BRIDGE_TOKEN في البيئة"},
    }
