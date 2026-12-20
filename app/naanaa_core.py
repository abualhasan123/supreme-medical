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

# ---------- Work-output engine: understand -> 5 ready drafts -> approve/edit ----------
OFFICE_CONTACTS = "0545888931 — 0561610748"  # approved office numbers from knowledge base
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

def _clean_num(s):
    return str(s).translate(_AR_DIGITS).replace(",", "").replace("٬", "")

def parse_request(text):
    """Extract only facts actually present. Never invent price/street/services."""
    t = (text or "").strip()
    facts = {"raw": t}
    m = re.search(r"(?:ب?مساحة\s*[:：]?\s*)(\d[\d,٬]*)", _clean_num(t)) or re.search(r"(\d[\d,٬]*)\s*(?:متر|م²|م2)", _clean_num(t))
    if m: facts["area"] = int(_clean_num(m.group(1)))
    # price only if explicitly stated with price word / riyal
    m = re.search(r"(?:السعر|بسعر|بمبلغ)\s*[:：]?\s*(\d[\d,٬]*)\s*(?:ريال|ر\.س)?", _clean_num(t))
    if m: facts["price"] = int(_clean_num(m.group(1)))
    m = re.search(r"(?:شارع|على شارع|واجهة)\s*(\d+)", _clean_num(t))
    if m: facts["street"] = int(m.group(1))
    for place in ["الرحمانية", "الخرج", "الدلم", "الهياثم", "الضبيعة", "العفجة", "الرياض"]:
        if place in t: facts["place"] = place; break
    m = re.search(r"مخطط\s+([^\s،,.]+)", t)
    if m: facts["plan"] = "مخطط " + m.group(1)
    facts["level"] = "مستوية" in t or "مستوي" in t
    facts["distinctive"] = "موقع مميز" in t or "مميز" in t
    facts["for_sale"] = "للبيع" in t or "بيع" in t
    for kind in ["أرض", "مزرعة", "استراحة", "شقة", "فيلا", "محل", "مستودع"]:
        if kind in t: facts["property"] = kind; break
    svc = [w for w in ["كهرباء", "ماء", "صرف", "أسفلت", "إنارة", "بئر"] if w in t]
    if svc: facts["services"] = svc
    cats = [("عقار", ["أرض", "مزرعة", "استراحة", "عقار", "مخطط", "للبيع"]),
            ("فيديو", ["فيديو", "مونتاج", "ريلز", "مقطع", "حلقة"]),
            ("تصميم", ["تصميم", "صورة", "غلاف", "شعار", "بوستر"]),
            ("برمجة", ["كود", "موقع", "تطبيق", "برمج", "خادم", "بوت"]),
            ("تسويق", ["تسويق", "منشور", "حملة", "إعلان", "عروض", "تيك", "إنستغرام", "يوتيوب"]),
            ("أمن سيبراني", ["اختراق", "حماية", "كلمة مرور", "ثغرة", "أمن"])]
    # Land ad request contains إعلان/عروض too; property facts win.
    if (facts.get("property") or facts.get("plan")) and (
            facts.get("for_sale") or facts.get("plan") or "عروض" in t
            or not any(w in t for w in ["صمم", "تصميم", "فيديو", "مونتاج"])):
        facts["category"] = "عقار"
    elif any(w in t for w in ["صمم", "تصميم", "غلاف", "شعار", "بوستر"]) and not any(w in t for w in ["فيديو", "مونتاج", "ريلز"]):
        facts["category"] = "تصميم"
    else:
        facts["category"] = next((n for n, ws in cats if any(w in t for w in ws)), "طلب عام")
    missing = []
    if facts["category"] == "عقار":
        if "price" not in facts: missing.append("السعر")
        if "street" not in facts: missing.append("الشارع/الواجهة")
        if "services" not in facts: missing.append("الخدمات")
    facts["missing"] = missing
    return facts

def _apply_revision(body, revision):
    """Apply a written partial edit deterministically and report what changed.
    Supports: أضف/اكتب X، احذف X، استبدل X بـ Y، بدون أرقام/تواصل، أقصر/مختصر، رسمي أكثر.
    Unknown instruction is appended as an explicit requested note line so it is
    visible for review rather than silently ignored."""
    if not revision: return body, []
    r = revision.strip(); changes = []
    m = re.search(r"استبدل\s+(.+?)\s+بـ?\s*(.+)$", r)
    if m and m.group(1).strip() in body:
        body = body.replace(m.group(1).strip(), m.group(2).strip()); changes.append(f"استبدلت «{m.group(1).strip()}» بـ«{m.group(2).strip()}»"); return body, changes
    m = re.search(r"(?:احذف|شيل|أزل)\s+(.+)$", r)
    if m:
        target = m.group(1).strip().strip("«»\"")
        if target in body:
            body = "\n".join(l for l in body.splitlines() if target not in l).strip()
            changes.append(f"حذفت ما يخص «{target}»"); return body, changes
    if any(w in r for w in ["بدون أرقام", "بدون تواصل", "احذف الأرقام", "شيل الأرقام"]):
        body = "\n".join(l for l in body.splitlines() if OFFICE_CONTACTS.split(" — ")[0] not in l).strip()
        changes.append("حذفت أرقام التواصل"); return body, changes
    if any(w in r for w in ["أقصر", "مختصر", "اختصر"]):
        lines = [l for l in body.splitlines() if l.strip()]
        body = "\n".join(lines[:3]); changes.append("اختصرت النص إلى أهم 3 أسطر"); return body, changes
    m = re.search(r"(?:أضف|اكتب|زيد|أضيف)\s+(.+)$", r)
    if m:
        add = m.group(1).strip().strip("«»\"")
        if add and add not in body:
            body = body.rstrip() + "\n" + add; changes.append(f"أضفت «{add}»"); return body, changes
    # Fallback: keep instruction visible as a review note, never pretend applied.
    body = body.rstrip() + f"\nملاحظة تعديل طلبتها: {r}"
    changes.append(f"أظهرت ملاحظة التعديل «{r}» للمراجعة (لم أجد صيغة تنفيذ مباشر لها)")
    return body, changes

def _realestate_variants(f):
    prop = f.get("property", "عقار"); place = f.get("plan") or f.get("place", "")
    area = f.get("area"); area_s = f"{area} متر" if area else ""
    traits = "، ".join([x for x in ["مستوية" if f.get("level") else "", "في موقع مميز" if f.get("distinctive") else ""] if x])
    extra = []
    if f.get("price"): extra.append(f"السعر: {f['price']:,} ريال")
    if f.get("street"): extra.append(f"على شارع {f['street']}")
    if f.get("services"): extra.append("الخدمات: " + "، ".join(f["services"]))
    extra_s = ("\n" + "\n".join(extra)) if extra else ""
    contact = f"للاستفسار والتواصل: {OFFICE_CONTACTS}"
    where = f" في {place}" if place else ""
    return [
        ("مباشر", f"🌿 {prop} للبيع{where}\nالمساحة: {area_s}\n{prop} {traits}، مناسبة لمن يبحث عن مساحة واسعة وبداية واضحة.{extra_s}\n{contact}"),
        ("تسويقي", f"فرصة{where} ✨\n{prop} {traits} بمساحة {area_s}{where}.\nمساحة تمنحك حرية التخطيط والاستثمار بهدوء وثقة.{extra_s}\nللتواصل: {OFFICE_CONTACTS}"),
        ("قصير للنشر السريع", f"للبيع: {prop} {area_s}، {place}، {traits}.{extra_s}\nللاستفسار: {OFFICE_CONTACTS.split(' — ')[0]}"),
        ("بصيغة سؤال", f"تبحث عن {prop} واسعة{' ومستوية' if f.get('level') else ''}{' في موقع مميز' if f.get('distinctive') else ''}؟\n{where.strip()}: {prop} للبيع بمساحة {area_s}.{extra_s}\nتواصل معنا للتفاصيل والمعاينة: {OFFICE_CONTACTS}"),
        ("رسمي", f"يعلن مكتب آفاق الإنجاز العقاري عن {prop} للبيع{where} بمساحة {area_s}، {prop} {traits}.{extra_s}\nللاستفسار وطلب التفاصيل: {OFFICE_CONTACTS}"),
    ]

def _generic_variants(f, revision=""):
    t = f["raw"][:300]; cat = f["category"]
    templates = {
        "تصميم": [("موجز تصميم مباشر", "الهدف: {t}\nالمقاس المقترح: عمودي 1080×1350.\nالعنوان كبير وواضح، نص قليل، هوية نعناع خضراء/ذهبية.\nلا معلومة غير مؤكدة في التصميم."),
                   ("تصميم تسويقي", "خطاف بصري قوي عن: {t}\nعنصر رئيسي واحد، تباين عالٍ، أرقام/تواصل فقط إن اعتمدتها.\nنسخة للمنشور ونسخة للستوري."),
                   ("تصميم رسمي", "تصميم هادئ موثوق: {t}\nألوان متزنة، مساحات فارغة، شعار بصمة نعناع.\nمناسب للعملاء والجهات."),
                   ("تصميم سريع", "نسخة سريعة بقالب نعناع: {t}\nعنوان + سطر واحد + دعوة تواصل.\nجاهز للمراجعة قبل أي نشر."),
                   ("تصميم بسؤال", "يبدأ بسؤال يجذب العين حول: {t}\nثم الجواب/العرض في سطرين.\nدعوة أخيرة: احفظ وشارك وتواصل.")],
        "فيديو": [("سيناريو مباشر", "الموضوع: {t}\n0-3ث خطاف سؤال صادم، ثم تصعيدان، دليل عملي، حل، درس خفيف.\nصوت واضح أبطأ من المعتاد دون فجوات."),
                  ("سيناريو تسويقي", "افتتاحية بيعية سريعة: {t}\nمشاهد متتابعة كثيرة، نص كبير، أرقام ثابتة إن اعتمدتها.\nنهاية بدعوة تواصل واضحة."),
                  ("سيناريو تعليمي", "شرح خطوة خطوة: {t}\nمثال عملي على الشاشة، ثم الخلاصة في 3 نقاط.\nتحدي تعليقات في النهاية."),
                  ("سيناريو قصير", "نسخة 30 ثانية: {t}\nخطاف، معلومة واحدة قوية، حل، دعوة حفظ ومشاركة."),
                  ("سيناريو قصصي", "قصة قصيرة تبدأ بمشكلة ثم حل: {t}\nتوتر متصاعد ثم كشف الحل في النهاية.")],
        "تسويق": [("منشور مباشر", "{t}\nشرح عملي سريع بأسلوب نعناع 🌿\nاحفظ وشارك واكتب رأيك."),
                   ("منشور بسؤال", "هل تعرف الحقيقة عن هذا؟\n{t}\nالجواب في المنشور، والتعليقات مفتوحة لرأيك."),
                   ("منشور قصير", "{t} — باختصار وبفائدة واضحة. تابع نعناع للمزيد 🌿"),
                   ("منشور رسمي", "إعلان/توضيح رسمي: {t}\nللتفاصيل تواصل معنا، والمعلومات المؤكدة فقط تُنشر."),
                   ("منشور تفاعلي", "سؤال اليوم: ما رأيك في هذا؟\n{t}\nأفضل تعليق نثبته، وشارك من يهمه الأمر.")],
        "برمجة": [("خطة تنفيذ", "المطلوب: {t}\n1) فهم وتقسيم دوال صغيرة 2) اختبار قبل/مع التنفيذ 3) معالجة أخطاء 4) تشغيل فعلي وقراءة الناتج 5) توثيق سطر واحد."),
                   ("هيكل بداية", "هيكل كود بداية للمهمة: {t}\nدالة رئيسية + معالجة مدخلات فارغة + اختبار قبول واحد.\nيُكمل بعد اعتماد النطاق."),
                   ("تنفيذ مرحلي", "المرحلة 1: الأساس والبيانات. المرحلة 2: الواجهة/الربط. المرحلة 3: اختبار وتسليم.\nالمهمة: {t}"),
                   ("نسخة آمنة", "تنفيذ مع حماية: لا أسرار في الكود، تحقق من المدخلات، سجل أخطاء، نسخة احتياطية قبل التعديل.\nالمهمة: {t}"),
                   ("نسخة سريعة", "أسرع طريق لنسخة تعمل: {t}\nأبسط حل صحيح أولًا، ثم تحسين بعد التجربة.")],
        "أمن سيبراني": [("قائمة حماية", "الموضوع: {t}\nكلمة مرور فريدة + تحقق بخطوتين + مراجعة جلسات + تحديثات + نسخ احتياطي.\nدفاعي تعليمي فقط."),
                         ("شرح مبسط", "ببساطة: {t}\nكيف يحدث الخطر، وكيف تحمي نفسك بخطوات عملية."),
                         ("حلقة قصيرة", "خطاف سؤال صادم عن: {t}\nدليل عملي آمن، ثم الحل، ثم تحدي 10 ثوانٍ."),
                         ("تحذير عملي", "انتبه: {t}\nعلامات الخطر، وما تفعله فورًا إن حدث لك."),
                         ("خطة تعلم", "تعلم الموضوع بترتيب: {t}\nمفهوم، تجربة مختبر آمنة، تطبيق دفاعي، مراجعة.")],
    }
    rows = templates.get(cat) or [
        ("تنفيذ مباشر", "سأنفذ بعد اعتمادك: {t}\nالنتيجة مسودة جاهزة للمراجعة قبل أي إجراء خارجي."),
        ("مسودة أولى", "مسودة أولى عن: {t}\nتعدّلها أو تعتمدها، ولا نشر/إرسال دون موافقتك."),
        ("تقسيم مراحل", "أقسم الطلب مراحل صغيرة: {t}\nاعتمد كل مرحلة قبل التالية."),
        ("جمع الناقص أولًا", "أجمع المعلومات الناقصة أولًا ثم أنفذ: {t}\nلا اختراع لأي معلومة غير مؤكدة."),
        ("تعديل النطاق", "أقترح صياغة/نطاقًا أوضح قبل البدء: {t}")]
    return [(style, body.format(t=t)) for style, body in rows]

def generate_outputs(text, revision="", learning=None):
    """Return (facts, [{style,title,body,changes} x5]). Local deterministic engine;
    a connected model may enrich later, but drafts exist now without inventing facts."""
    f = parse_request(text)
    rows = _realestate_variants(f) if f["category"] == "عقار" else _generic_variants(f)
    out = []
    for i, (style, body) in enumerate(rows, 1):
        body, changes = _apply_revision(body, revision)
        out.append({"variant": i, "style": style, "title": f"نسخة {i} — {style}",
                    "body": body, "changes": changes, "status": "awaiting_approval"})
    f["learning_used"] = len(learning or [])
    return f, out

def analysis_with_outputs(text, kind="text", revision="", learning=None):
    if kind == "audio" and not (text or "").strip():
        return {"summary": "تسجيل صوتي محفوظ ويمكن سماعه. العروض الجاهزة تُولّد بعد النسخ الصوتي أو إضافة شرح نصي.",
                "category": "صوت", "facts": {}, "missing": ["نص الطلب"],
                "methods": ["سماع التسجيل واعتماد تنفيذه يدويًا", "إضافة شرح نصي ثم توليد العروض",
                            "نسخ صوتي عند ربط الخدمة", "تقسيم الطلب مراحل بعد سماعه", "تعديل الطلب قبل التنفيذ"],
                "outputs": [], "honesty": "لا ادعاء فهم صوت لم يُنسخ بعد."}
    f, outputs = generate_outputs(text, revision, learning)
    summary = f"طلب {f['category']}"
    if f.get("property"): summary += f": {f['property']}"
    if f.get("area"): summary += f" {f['area']} متر"
    if f.get("plan") or f.get("place"): summary += f" في {f.get('plan') or f.get('place')}"
    if f.get("level"): summary += "، مستوية"
    if f.get("distinctive"): summary += "، موقع مميز"
    return {"summary": summary, "category": f["category"], "facts": {k: v for k, v in f.items() if k != "raw"},
            "missing": f.get("missing", []),
            "methods": [o["title"] for o in outputs], "outputs": outputs,
            "revision": revision or "",
            "honesty": "جهزت 5 نسخ محليًا من بيانات طلبك فقط؛ لم أخترع سعرًا أو شارعًا أو خدمات، ولا نشر/إرسال دون اعتمادك."}

# ---------- Tool needs / self-development (approval-gated, allowlist only) ----------
TOOL_CATALOG = {
    "ffmpeg": {"name": "FFmpeg (رندر فيديو)", "check": "ffmpeg",
               "install": {"termux": ["pkg", "install", "-y", "ffmpeg"],
                           "debian": ["apt-get", "install", "-y", "ffmpeg"]},
               "why": "رندر الفيديو محليًا على الجهاز"},
    "faster-whisper": {"name": "faster-whisper (نسخ صوتي)", "check": None,
                       "install": {"pip": ["python3", "-m", "pip", "install", "faster-whisper"]},
                       "why": "نسخ رسائلك الصوتية وتوليد العروض منها"},
    "ollama-qwen": {"name": "Ollama + Qwen (ذكاء محلي)", "check": "ollama",
                    "install": {}, "why": "ذكاء أقوى محليًا دون مفاتيح؛ التثبيت يدوي على Windows غالبًا"},
}

def tool_needs_status():
    rows = []
    for tid, spec in TOOL_CATALOG.items():
        installed = bool(shutil.which(spec["check"])) if spec["check"] else stt_status()["configured"]
        rows.append({"id": tid, "name": spec["name"], "why": spec["why"],
                     "installed": installed,
                     "state": "مثبت/يعمل" if installed else "غير مثبت — يقترح وينتظر موافقتك",
                     "installable": bool(spec["install"])})
    return rows

def install_tool(tool_id):
    """Install ONLY allowlisted tools, ONLY called after explicit approval.
    Returns honest result; never runs arbitrary commands."""
    spec = TOOL_CATALOG.get(tool_id)
    if not spec: return {"ok": False, "detail": "أداة غير معروفة في القائمة الآمنة"}
    if env("NAANAA_DISABLE_INSTALL") == "1":
        return {"ok": False, "detail": "التثبيت معطّل بمتغير البيئة NAANAA_DISABLE_INSTALL"}
    if spec["check"] and shutil.which(spec["check"]):
        return {"ok": True, "detail": "الأداة مثبتة أصلًا"}
    cmd = None
    if shutil.which("pkg") and "termux" in spec["install"]: cmd = spec["install"]["termux"]
    elif shutil.which("apt-get") and "debian" in spec["install"]: cmd = spec["install"]["debian"]
    elif "pip" in spec["install"]: cmd = spec["install"]["pip"]
    if not cmd:
        return {"ok": False, "detail": "لا أمر تثبيت آمن معروف لهذا الجهاز؛ التثبيت اليدوي مطلوب"}
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        ok = r.returncode == 0 and (not spec["check"] or bool(shutil.which(spec["check"])))
        return {"ok": ok, "detail": ("ثبتت الأداة وتحقق وجودها" if ok else
                f"حاولت التثبيت بالأمر الآمن ولم يكتمل (رمز {r.returncode})")}
    except Exception as e:
        return {"ok": False, "detail": f"تعذر التثبيت: {type(e).__name__}"}
