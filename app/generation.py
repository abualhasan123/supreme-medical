#!/usr/bin/env python3
"""منسّق التوليد المجاني المحلي لنعناع.

لا رصيد ولا حساب: الأدوات الخفيفة تعمل هنا فعليًا (Piper عربي،
faster-whisper، Pillow، FFmpeg، موسيقى إجرائية)، والنماذج الثقيلة
(Gemma/Qwen عبر Ollama، FLUX/Wan/ACE-Step عبر ComfyUI) محوّلات
رسمية تُفعَّل على Windows/جهاز بذاكرة أو GPU مناسب دون ادعاء تشغيلها هنا.
"""
import hashlib, json
import animation, math, os, shutil, struct, subprocess, sys, time, urllib.request, wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV_PY = ROOT / ".venv-gen" / "bin" / "python"
PIPER_VOICE = ROOT / "models" / "piper" / "ar_JO-clartts-medium.onnx"
OLLAMA_BIN = ROOT / "tools" / "ollama" / "bin" / "ollama"

REGISTRY = [
 {"id":"gemma-ollama","name":"Google Gemma 4 عبر Ollama","section":"brain","kind":"local",
  "what":"نص وبرمجة وفهم صورة/صوت محليًا دون حساب أو رصيد؛ E2B للأجهزة الصغيرة و12B/26B/31B للأقوى",
  "license":"Apache-2.0","needs":"Ollama + تنزيل النموذج مرة واحدة؛ E2B نحو 4.6–7.5GB وذاكرة 8GB فأكثر عمليًا",
  "url":"https://ollama.com/library/gemma4"},
 {"id":"qwen-ollama","name":"Qwen عبر Ollama","section":"brain","kind":"local",
  "what":"بديل نص/برمجة عربي قوي محليًا بأحجام متدرجة","license":"Apache-2.0 لأغلب إصدارات Qwen المفتوحة؛ تحقق من بطاقة الإصدار",
  "needs":"Ollama + نموذج بحجم يناسب ذاكرة الجهاز","url":"https://ollama.com/library/qwen3"},
 {"id":"piper-ar","name":"Piper — صوت عربي محلي","section":"studio","kind":"local",
  "what":"نص عربي ← صوت WAV محليًا دون رصيد","license":"المحرك GPL-3.0؛ صوت clartts ببيانات CC BY 4.0 مع النسبة",
  "needs":"مثبت فعليًا في بيئة نعناع مع صوت ar_JO-clartts-medium","url":"https://github.com/OHF-Voice/piper1-gpl"},
 {"id":"faster-whisper","name":"faster-whisper — نسخ صوتي محلي","section":"studio","kind":"local",
  "what":"صوت/فيديو ← نص عربي محليًا؛ tiny للسرعة وsmall/medium للدقة","license":"MIT؛ أوزان Whisper MIT",
  "needs":"مثبت فعليًا؛ نموذج tiny منزّل ومختبر","url":"https://github.com/SYSTRAN/faster-whisper"},
 {"id":"flux-comfyui","name":"FLUX.1 schnell / FLUX.2 klein 4B عبر ComfyUI","section":"studio","kind":"local",
  "what":"توليد صور قوي محليًا بسير عمل عقدي قابل للحفظ وإعادة الاستخدام","license":"Apache-2.0 لهذين الإصدارين فقط؛ تجنب dev غير التجاري",
  "needs":"Windows/GPU وذاكرة كبيرة وتنزيل أوزان؛ لا يعمل بجودة عملية على هاتف أو CPU صغير",
  "url":"https://github.com/comfyanonymous/ComfyUI"},
 {"id":"wan-video","name":"Wan 2.1/2.2 — فيديو محلي","section":"studio","kind":"local",
  "what":"نص/صورة ← فيديو قصير محليًا عبر ComfyUI","license":"Apache-2.0",
  "needs":"GPU؛ 1.3B أخف، والأحجام الكبيرة تحتاج VRAM كبيرة ووقتًا طويلًا على CPU",
  "url":"https://github.com/Wan-Video/Wan2.1"},
 {"id":"ace-step","name":"ACE-Step — موسيقى محلية","section":"studio","kind":"local",
  "what":"وصف ← موسيقى/أغنية محليًا دون رصيد","license":"MIT/Apache-2.0 بحسب الإصدار؛ تحقق من بطاقة النموذج قبل التجاري",
  "needs":"GPU مفضل؛ على CPU بطيء جدًا","url":"https://github.com/ace-step/ACE-Step"},
 {"id":"ffmpeg-pillow","name":"FFmpeg + Pillow — توليد ومونتاج فوري","section":"studio","kind":"local",
  "what":"صور وتصاميم وفيديو وترجمة وموسيقى إجرائية ومونتاج فعلي على CPU دون نموذج ثقيل",
  "license":"FFmpeg LGPL/GPL بحسب البناء؛ Pillow HPND","needs":"مثبت فعليًا ومختبر","url":"https://ffmpeg.org/"},
 {"id":"diffusers-js","name":"Diffusers.js — توليد في المتصفح","section":"connectors","kind":"local",
  "what":"صور وفيديو وموسيقى محليًا في متصفح بجهاز WebGPU دون خادم توليد",
  "license":"المكتبة Apache-2.0؛ رخصة كل نموذج منفصلة","needs":"متصفح WebGPU وGPU؛ مكتبة معاينة قد تتغير",
  "url":"https://github.com/huggingface/diffusers.js"},
]

def _exists(p): return Path(p).exists()
def status():
    rows=[]
    checks={
      "gemma-ollama": _exists(OLLAMA_BIN) or bool(shutil.which("ollama")),
      "qwen-ollama": _exists(OLLAMA_BIN) or bool(shutil.which("ollama")),
      "piper-ar": _exists(VENV_PY) and _exists(PIPER_VOICE),
      "faster-whisper": _exists(VENV_PY) and _exists(ROOT/"models"/"whisper"),
      "flux-comfyui": bool(os.environ.get("NAANAA_COMFYUI_URL")),
      "wan-video": bool(os.environ.get("NAANAA_COMFYUI_URL")),
      "ace-step": bool(os.environ.get("NAANAA_ACE_STEP_URL")),
      "ffmpeg-pillow": bool(shutil.which("ffmpeg")),
      "diffusers-js": False,
    }
    for r in REGISTRY:
        x=dict(r); x["installed_here"]=bool(checks.get(r["id"]))
        x["state"]=("مثبت/مهيأ هنا فعليًا" if x["installed_here"] else
                    "محوّل جاهز؛ يحتاج جهازه/خادمه المحلي كما في الاحتياج")
        rows.append(x)
    return {"ok":True,"tools":rows,
            "detail":"المنسق يختار المحلي الخفيف أولًا، ثم Ollama/ComfyUI على جهاز مناسب، ولا يستهلك رصيدًا ولا يسجل حسابًا."}

def _out_dir(data_dir):
    p=Path(data_dir)/"generated"; p.mkdir(parents=True,exist_ok=True); return p

def _seed(text): return int(hashlib.sha256(str(text).encode()).hexdigest()[:8],16)

def make_image(data_dir,prompt):
    """تصميم/صورة إجرائية فورية بـPillow؛ ليست FLUX ولا تُقدَّم كذلك."""
    from PIL import Image,ImageDraw,ImageFont
    s=_seed(prompt); W,H=1080,1350
    img=Image.new("RGB",(W,H),(8,45,28)); d=ImageDraw.Draw(img,"RGBA")
    for i in range(90):
        x=(s*(i+7))%W; y=(s*(i+13))%H; r=30+(s>>i%12)%170
        d.ellipse([x-r,y-r,x+r,y+r],fill=((i*37)%80,120+(i*19)%100,60,28))
    d.rounded_rectangle([70,120,W-70,H-180],radius=48,fill=(0,0,0,105),outline=(212,175,55,255),width=5)
    try: font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",64)
    except Exception: font=ImageFont.load_default()
    d.text((W//2,300),"NAANAA",font=font,fill=(255,215,90),anchor="mm")
    words=str(prompt or "تصميم نعناع")[:180].split(); lines=[]; line=""
    for w in words:
        if len(line)+len(w)>28: lines.append(line); line=w
        else: line=(line+" "+w).strip()
    if line: lines.append(line)
    y=470
    for ln in lines[:8]:
        d.text((W//2,y),ln[::-1],font=font,fill=(255,255,255),anchor="mm"); y+=92
    p=_out_dir(data_dir)/f"image-{int(time.time())}.png"; img.save(p)
    return {"ok":True,"tool":"ffmpeg-pillow","file":str(p),"bytes":p.stat().st_size,
            "detail":"صورة/تصميم إجرائي محلي فوري بـPillow. للصورة الفوتوغرافية بالذكاء الاصطناعي استخدم FLUX عبر ComfyUI على GPU."}

def make_music(data_dir,prompt,seconds=12):
    seconds=max(3,min(int(seconds or 12),60)); sr=22050; s=_seed(prompt)
    scale=[261.63,293.66,329.63,392.0,440.0,523.25,587.33,659.25]
    p=_out_dir(data_dir)/f"music-{int(time.time())}.wav"
    with wave.open(str(p),"wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        frames=bytearray()
        for i in range(sr*seconds):
            beat=i//(sr//2); f=scale[(s+beat*3)%len(scale)]
            env=min(1,(i%(sr//2))/(sr*0.03))*max(0,1-((i%(sr//2))/(sr//2))*0.35)
            v=int(9000*env*(math.sin(2*math.pi*f*i/sr)+0.35*math.sin(2*math.pi*f*2*i/sr)))
            frames+=struct.pack("<h",max(-32767,min(32767,v)))
        w.writeframes(bytes(frames))
    return {"ok":True,"tool":"ffmpeg-pillow","file":str(p),"bytes":p.stat().st_size,
            "detail":"موسيقى إجرائية محلية فورية. للموسيقى الغنائية بالذكاء الاصطناعي استخدم ACE-Step على GPU."}

def make_video(data_dir,prompt,seconds=6):
    img=make_image(data_dir,prompt); music=make_music(data_dir,prompt,seconds)
    p=_out_dir(data_dir)/f"video-{int(time.time())}.mp4"
    cmd=["ffmpeg","-y","-loop","1","-i",img["file"],"-i",music["file"],
         "-vf","scale=720:900,zoompan=z='min(zoom+0.0015,1.12)':d=150:s=720x900",
         "-t",str(max(3,min(int(seconds or 6),30))),"-c:v","libx264","-pix_fmt","yuv420p",
         "-c:a","aac","-shortest",str(p)]
    r=subprocess.run(cmd,capture_output=True,text=True,timeout=120)
    if r.returncode or not p.exists(): return {"ok":False,"error":"ffmpeg_failed","detail":r.stderr[-800:]}
    return {"ok":True,"tool":"ffmpeg-pillow","file":str(p),"bytes":p.stat().st_size,
            "detail":"فيديو محلي فوري بصورة متحركة وموسيقى إجرائية. لفيديو توليدي واقعي استخدم Wan عبر ComfyUI على GPU."}

def speak_ar(data_dir,text):
    if not (_exists(VENV_PY) and _exists(PIPER_VOICE)):
        return {"ok":False,"error":"piper_not_installed","detail":"Piper أو الصوت العربي غير مثبت على هذا الجهاز."}
    p=_out_dir(data_dir)/f"voice-{int(time.time())}.wav"
    r=subprocess.run([str(VENV_PY),"-m","piper_tts","-m",str(PIPER_VOICE),"-f",str(p)],
                     input=str(text or "مرحبا"),text=True,capture_output=True,timeout=120)
    if r.returncode or not p.exists(): return {"ok":False,"error":"piper_failed","detail":r.stderr[-800:]}
    return {"ok":True,"tool":"piper-ar","file":str(p),"bytes":p.stat().st_size,
            "detail":"صوت عربي محلي بـPiper دون رصيد. نسبة الصوت: ClArTTS CC BY 4.0."}

def transcribe(data_dir,audio_path,model="tiny"):
    if not _exists(VENV_PY): return {"ok":False,"error":"whisper_not_installed"}
    code=("from faster_whisper import WhisperModel;import sys,json;"
          "m=WhisperModel(sys.argv[2],device='cpu',compute_type='int8',download_root=sys.argv[3]);"
          "segs,info=m.transcribe(sys.argv[1],language='ar');"
          "print(json.dumps({'language':info.language,'text':''.join(s.text for s in segs)},ensure_ascii=False))")
    r=subprocess.run([str(VENV_PY),"-c",code,str(audio_path),str(model),str(ROOT/"models"/"whisper")],
                     capture_output=True,text=True,timeout=600)
    if r.returncode: return {"ok":False,"error":"whisper_failed","detail":r.stderr[-800:]}
    return {"ok":True,"tool":"faster-whisper",**json.loads(r.stdout.strip().splitlines()[-1])}

def ollama_generate(prompt,model=None):
    model=model or os.environ.get("NAANAA_LOCAL_MODEL","gemma4:e2b")
    host=os.environ.get("OLLAMA_HOST","http://127.0.0.1:11434").rstrip("/")
    body=json.dumps({"model":model,"prompt":str(prompt),"stream":False}).encode()
    req=urllib.request.Request(host+"/api/generate",data=body,headers={"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req,timeout=180) as r: d=json.loads(r.read())
        return {"ok":True,"tool":"gemma-ollama","model":model,"text":d.get("response","")}
    except Exception as e:
        return {"ok":False,"error":"ollama_unavailable","model":model,
                "detail":f"Ollama/النموذج غير متاح الآن على {host}: {e}. ثبّت Ollama واسحب {model} على جهاز بذاكرة مناسبة؛ لا رصيد بعد التنزيل."}

def generate(data_dir,kind,prompt="",**kw):
    kind=str(kind or "status").lower()
    if kind in ("status","tools","catalog"): return status()
    if kind in ("image","design","صورة","تصميم"): return make_image(data_dir,prompt)
    if kind in ("music","موسيقى"): return make_music(data_dir,prompt,kw.get("seconds",12))
    if kind in ("video","فيديو"): return make_video(data_dir,prompt,kw.get("seconds",6))
    if kind in ("animation","anime","أنيميشن","رسوم"): return animation.render_scene(data_dir,kw.get("scenes"),kw.get("seconds",6),kw.get("fps",24),kw.get("audio_path"))
    if kind in ("animation-tools","أدوات الأنيميشن"): return animation.status()
    if kind in ("voice","tts","صوت"): return speak_ar(data_dir,prompt)
    if kind in ("transcribe","stt","نسخ"): return transcribe(data_dir,kw.get("audio_path",""),kw.get("model","tiny"))
    if kind in ("text","code","نص","برمجة"): return ollama_generate(prompt,kw.get("model"))
    return {"ok":False,"error":"unknown_kind","detail":"اختر image أو video أو music أو voice أو transcribe أو text أو code."}

def install_plan():
    return {"ok":True,"windows":[
      "ثبّت Ollama من ollama.com ثم: ollama pull gemma4:e2b (أو 12b/26b بحسب الذاكرة)",
      "ثبّت ComfyUI ثم نماذج FLUX.1 schnell أو FLUX.2 klein 4B للصور وWan 2.1 1.3B للفيديو",
      "ثبّت ACE-Step للموسيقى على GPU، وPiper/faster-whisper للصوت العربي والنسخ",
      "عيّن NAANAA_COMFYUI_URL وNAANAA_ACE_STEP_URL وOLLAMA_HOST في بيئة نعناع فقط"],
     "here":"Piper العربي وfaster-whisper وPillow/FFmpeg مثبتة ومختبرة؛ النماذج الثقيلة تحتاج GPU/ذاكرة جهازك ولا تُدّعى عاملة هنا."}
