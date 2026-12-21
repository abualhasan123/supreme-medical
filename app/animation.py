#!/usr/bin/env python3
"""استوديو أنيميشن نعناع والظل — أدوات مجانية مفتوحة المصدر.

يعمل هنا فعليًا: محرك شخصيات 2D إجرائي (هيكل مفاصل، إطارات مفتاحية،
تخفيف حركة easing، رمش، مزامنة شفاه بسعة الصوت أو توقيت المقاطع،
بارالاكس وكاميرا وترجمة عربية) عبر Pillow+FFmpeg، وManim للموشن
جرافيك، وLottie للحركة المتجهة، وتشكيل عربي. الأدوات الثقيلة
(Blender/OpenToonz/Synfig/Krita/ComfyUI/Wan/RIFE...) مسجلة بمحولات
وخطة تثبيت Windows دون ادعاء تشغيلها هنا.
"""
import importlib.util, json, math, os, shutil, subprocess, time, wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV_PY = ROOT / ".venv-gen" / "bin" / "python"

# id, name, category, why, license, needs, url, free_alternative
_ROWS = [
 ("naanaa-rig","محرك نعناع والظل 2D (هيكل مفاصل إجرائي)","حركة شخصيات","شخصية ثابتة تتحرك وتتكلم وترمش بلا رسم كل إطار؛ قلب السلسلة اليومي","كود نعناع؛ Pillow HPND وFFmpeg LGPL/GPL","يعمل هنا الآن على CPU","https://ffmpeg.org/","—"),
 ("manim","Manim Community","موشن جرافيك","رسوم وشرح متحرك دقيق بالكود: أسهم، مخططات، كشف ثغرة خطوة بخطوة","MIT","مثبت هنا في بيئة التوليد","https://www.manim.community/","Motion Canvas"),
 ("motion-canvas","Motion Canvas","موشن جرافيك","موشن جرافيك برمجي بمعاينة حية وصوت متزامن","MIT","Node على Windows","https://motioncanvas.io/","Manim"),
 ("lottie","Lottie / python-lottie","حركة متجهة","أنيميشن خفيف قابل لإعادة الاستخدام في التطبيق والويب والفيديو","MIT/Apache-2.0 بحسب المكتبة","مثبت هنا؛ المشغل في الواجهة","https://airbnb.io/lottie/","Rive runtime"),
 ("synfig","Synfig Studio","أنيميشن 2D","تحريك متجهي بعظام وتشويه دون رسم كل إطار، بديل Spine المجاني","GPL-3.0","تثبيت Windows مرة واحدة","https://www.synfig.org/","DragonBones"),
 ("opentoonz","OpenToonz","أنيميشن 2D","أنيميشن إطار بإطار احترافي بمستوى الاستوديوهات","BSD-3-Clause","تثبيت Windows؛ رسم يدوي/لوحي","https://opentoonz.github.io/e/","Krita Animation"),
 ("krita-anim","Krita Animation","رسم وأنيميشن","رسم الشخصيات والخلفيات وتحريكها إطارًا بإطار بفرش قوية","GPL-3.0","تثبيت Windows مرة واحدة","https://krita.org/","GIMP"),
 ("inkscape","Inkscape","أصول متجهة","شخصيات وأيقونات SVG قابلة للتحريك والتكبير بلا فقد جودة","GPL-3.0","تثبيت Windows مرة واحدة","https://inkscape.org/","Illustrator مدفوع"),
 ("blender","Blender + Grease Pencil","3D/2D","شخصيات 3D و2D، عظام، محاكاة، إضاءة ورندر سينمائي","GPL-3.0","Windows؛ GPU يسرّع الرندر كثيرًا","https://www.blender.org/","—"),
 ("dragonbones","DragonBones","هيكل عظمي 2D","تحريك شخصيات لعبة/قصة بعظام وشبكات تشويه","مجاني؛ تحقق من شروط الإصدار","تثبيت Windows","https://dragonbones.com/","Synfig"),
 ("rhubarb","Rhubarb Lip Sync","مزامنة شفاه","صوت ← أشكال فم موقوتة تلقائيًا لشخصية 2D","MIT","ثنائي Windows/Linux؛ يعمل على CPU","https://github.com/DanielSWolf/rhubarb-lip-sync","سعة الصوت في محرك نعناع"),
 ("mediapipe","Google MediaPipe","تتبع حركة","تتبع وجه ويدين ووضعية من كاميرا الجوال لتحريك الشخصية بأدائك","Apache-2.0","Python/Windows؛ كاميرا اختيارية","https://developers.google.com/mediapipe","MMPose"),
 ("mmpose","MMPose / DWPose","تتبع حركة","نقاط هيكل دقيقة لتوجيه ControlNet وحركة الشخصيات","Apache-2.0","GPU مفضل","https://github.com/open-mmlab/mmpose","MediaPipe"),
 ("comfyui","ComfyUI + ControlNet/IP-Adapter","توليد موجه","ثبات شكل الشخصية ووضعيتها عبر اللقطات بسير عمل قابل للحفظ","GPL-3.0؛ النماذج برخصها","Windows + GPU وذاكرة كبيرة","https://github.com/comfyanonymous/ComfyUI","محرك نعناع الإجرائي"),
 ("wan","Wan 2.1/2.2","فيديو توليدي","مشاهد فيديو واقعية/رسومية من نص أو صورة","Apache-2.0","GPU؛ الأحجام الكبيرة VRAM كبيرة","https://github.com/Wan-Video/Wan2.1","LTX-Video"),
 ("ltx","LTX-Video","فيديو توليدي","فيديو سريع أخف من Wan للتجربة والمسودات","Apache-2.0","GPU","https://github.com/Lightricks/LTX-Video","Wan 1.3B"),
 ("animatediff","AnimateDiff","فيديو توليدي","تحويل صور ثابتة إلى حركة متسقة عبر ComfyUI","Apache-2.0","GPU","https://github.com/guoyww/AnimateDiff","Wan صورة←فيديو"),
 ("rife","RIFE","تنعيم حركة","استيفاء إطارات: 12/24 إطارًا ← 48/60 بسلاسة","MIT","GPU مفضل؛ CPU بطيء","https://github.com/hzwer/ECCV2022-RIFE","FFmpeg minterpolate"),
 ("realesrgan","Real-ESRGAN","ترقية جودة","تكبير وتنظيف لقطات منخفضة الدقة قبل المونتاج","BSD-3-Clause","GPU مفضل","https://github.com/xinntao/Real-ESRGAN","FFmpeg scale/lanczos"),
 ("rembg","rembg","قص خلفية","فصل الشخصية عن الخلفية تلقائيًا للتركيب والبارالاكس","MIT","CPU ممكن؛ نموذج يُنزّل مرة","https://github.com/danielgatis/rembg","قناع يدوي في Krita"),
 ("rvm","Robust Video Matting","قص خلفية فيديو","قص شخص من فيديو بحواف شعر نظيفة دون شاشة خضراء","GPL-3.0","GPU مفضل","https://github.com/PeterL1n/RobustVideoMatting","rembg إطارًا بإطار"),
 ("piper","Piper Arabic","صوت","تعليق عربي محلي دون رصيد، صوت ثابت للسلسلة","GPL-3.0؛ الصوت CC BY 4.0","مثبت هنا ومختبر","https://github.com/OHF-Voice/piper1-gpl","Kokoro"),
 ("kokoro","Kokoro TTS","صوت","صوت طبيعي خفيف متعدد اللغات محليًا","Apache-2.0","CPU/GPU؛ تحقق من دعم العربية بالإصدار","https://github.com/hexgrad/kokoro","Piper"),
 ("whisper","faster-whisper","ترجمة وتوقيت","نسخ عربي وتوقيت كلمات للترجمة ومزامنة الشفاه","MIT","مثبت هنا ومختبر","https://github.com/SYSTRAN/faster-whisper","WhisperX"),
 ("demucs","Demucs","صوت وموسيقى","فصل الموسيقى عن الكلام لتنظيف المقاطع وإعادة المزج","MIT","GPU مفضل","https://github.com/facebookresearch/demucs","Audacity"),
 ("audacity","Audacity","تحرير صوت","تنظيف وضغط ومزج الصوت والموسيقى والمؤثرات","GPL-3.0","تثبيت Windows مرة واحدة","https://www.audacityteam.org/","FFmpeg filters"),
 ("ace-step","ACE-Step","موسيقى","موسيقى تشويق أصلية محلية دون حقوق","MIT/Apache-2.0 بحسب الإصدار","GPU مفضل","https://github.com/ace-step/ACE-Step","موسيقى إجرائية في نعناع"),
 ("ffmpeg","FFmpeg + libass","مونتاج وترجمة","قص وتركيب وترجمة عربية محروقة وتصدير كل المنصات","LGPL/GPL بحسب البناء","مثبت هنا ومختبر","https://ffmpeg.org/","Kdenlive"),
 ("kdenlive","Kdenlive","مونتاج","مونتاج بصري متعدد المسارات وتأثيرات وترجمة","GPL-3.0","تثبيت Windows مرة واحدة","https://kdenlive.org/","Shotcut/Olive"),
 ("natron","Natron","تركيب مؤثرات","تركيب عقدي: توهج، ظل، إخفاء، تتبع كاميرا","GPL-2.0","تثبيت Windows","https://natrongithub.github.io/","Blender Compositor"),
 ("obs","OBS Studio","تسجيل","تسجيل أداء/شاشة ومشاهد جاهزة للبث والمراجعة","GPL-2.0","تثبيت Windows مرة واحدة","https://obsproject.com/","—"),
 ("arabic-text","arabic-reshaper + python-bidi + libraqm","نص عربي","تشكيل العربية واتجاهها صحيحًا في الصور والترجمة","MIT/LGPL بحسب المكتبة","مثبت هنا","https://github.com/mpcabd/python-arabic-reshaper","Pillow libraqm"),
]
REGISTRY = [{"id":r[0],"name":r[1],"section":"studio","kind":"local","category":r[2],
             "what":r[3],"license":r[4],"needs":r[5],"url":r[6],"free_alternative":r[7],
             "source":"سوبر ماركت أدوات الأنيميشن — اختيار نعناع"} for r in _ROWS]

_BIN = {"ffmpeg":"ffmpeg","blender":"blender","synfig":"synfig","opentoonz":"opentoonz",
        "krita-anim":"krita","inkscape":"inkscape","kdenlive":"kdenlive","natron":"natron",
        "obs":"obs","audacity":"audacity","rhubarb":"rhubarb"}
_PKG = {"manim":"manim","lottie":"lottie","arabic-text":"arabic_reshaper",
        "piper":"piper_tts","whisper":"faster_whisper","mediapipe":"mediapipe","rembg":"rembg"}

def _pkg_ok(name):
    if not VENV_PY.exists(): return False
    r = subprocess.run([str(VENV_PY),"-c",f"import {name}"],capture_output=True,timeout=60)
    return r.returncode == 0

def status():
    rows=[]
    for t in REGISTRY:
        x=dict(t)
        if t["id"] in ("naanaa-rig",): ok = bool(shutil.which("ffmpeg"))
        elif t["id"] in _BIN: ok = bool(shutil.which(_BIN[t["id"]]))
        elif t["id"] in _PKG: ok = _pkg_ok(_PKG[t["id"]])
        elif t["id"] in ("comfyui","wan","ltx","animatediff"): ok = bool(os.environ.get("NAANAA_COMFYUI_URL"))
        elif t["id"] == "ace-step": ok = bool(os.environ.get("NAANAA_ACE_STEP_URL"))
        else: ok = False
        x["installed_here"]=ok
        x["state"]=("مثبت/يعمل هنا فعليًا" if ok else "محول وخطة تثبيت جاهزة؛ يحتاج جهازه كما في الاحتياج")
        rows.append(x)
    return {"ok":True,"tools":rows,"installed_here":[r["id"] for r in rows if r["installed_here"]],
            "detail":"القلب اليومي يعمل هنا على CPU؛ الرسوم الكاملة والفيديو التوليدي على Windows/GPU. لا شراء ولا حساب مدفوع."}

def _ease(t): return t*t*(3-2*t)
def _lerp(a,b,t): return a+(b-a)*t

def _font(size,bold=True):
    from PIL import ImageFont
    for p in ("/usr/share/fonts/truetype/noto/NotoKufiArabic-Bold.ttf",
              "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if Path(p).exists():
            try: return ImageFont.truetype(p,size)
            except Exception: pass
    return ImageFont.load_default()

def _mouth_open(audio_path, t, fps):
    """سعة الصوت عند الزمن t من WAV، أو نبض مقاطع عند غياب الصوت."""
    if audio_path and Path(audio_path).exists():
        try:
            with wave.open(str(audio_path)) as w:
                sr, n, ch, sw = w.getframerate(), w.getnframes(), w.getnchannels(), w.getsampwidth()
                start = int(t*sr); w.setpos(min(start, max(0,n-1)))
                raw = w.readframes(int(sr/fps))
            if sw == 2 and raw:
                vals=[int.from_bytes(raw[i:i+2],"little",signed=True) for i in range(0,len(raw)-1,2*ch)]
                return min(1.0, (sum(abs(v) for v in vals)/max(1,len(vals)))/6000.0)
        except Exception: pass
    return 0.35+0.35*abs(math.sin(t*9.0))

def _draw_character(d, cx, cy, s, t, talk, shadow=False, point=0.0):
    """شخصية نعناع (أخضر/ذهبي) أو الظل (داكن) بهيكل مفاصل بسيط."""
    bob = math.sin(t*2.2)*6*s
    cy += bob
    body = (18,18,28) if shadow else (16,92,52)
    accent = (120,60,160) if shadow else (212,175,55)
    skin = (40,40,55) if shadow else (240,205,170)
    # أرجل وذراعان بمفاصل
    swing = math.sin(t*3.0)*18*s
    for dx,ph in ((-26,swing),(26,-swing)):
        d.line([cx+dx*s,cy+120*s,cx+(dx+ph*0.4)*s,cy+185*s],fill=body,width=max(3,int(16*s)))
    arm_l = (cx-95*s, cy+55*s+math.sin(t*2.6)*14*s)
    arm_r = (cx+95*s+point*55*s, cy+55*s-point*70*s+math.cos(t*2.6)*10*s)
    d.line([cx-55*s,cy+10*s,*arm_l],fill=body,width=max(3,int(15*s)))
    d.line([cx+55*s,cy+10*s,*arm_r],fill=body,width=max(3,int(15*s)))
    d.ellipse([arm_l[0]-13*s,arm_l[1]-13*s,arm_l[0]+13*s,arm_l[1]+13*s],fill=skin)
    d.ellipse([arm_r[0]-13*s,arm_r[1]-13*s,arm_r[0]+13*s,arm_r[1]+13*s],fill=skin)
    # جذع
    d.rounded_rectangle([cx-62*s,cy-45*s,cx+62*s,cy+130*s],radius=int(34*s),fill=body,outline=accent,width=max(2,int(4*s)))
    if not shadow:  # ورقة نعناع على الصدر
        d.ellipse([cx-22*s,cy+5*s,cx+22*s,cy+62*s],fill=(46,204,113))
        d.line([cx,cy+8*s,cx,cy+60*s],fill=(16,92,52),width=max(2,int(4*s)))
    # رأس
    hy = cy-118*s
    d.ellipse([cx-58*s,hy-58*s,cx+58*s,hy+58*s],fill=skin,outline=accent,width=max(2,int(4*s)))
    if shadow:
        d.pieslice([cx-62*s,hy-70*s,cx+62*s,hy+30*s],180,360,fill=(10,10,16))
    else:
        d.pieslice([cx-60*s,hy-68*s,cx+60*s,hy+18*s],180,360,fill=(30,30,30))
        for i,ang in enumerate((-0.6,0,0.6)):  # أوراق فوق الرأس
            lx,ly = cx+math.sin(ang)*34*s, hy-72*s-abs(math.cos(ang))*16*s
            d.ellipse([lx-15*s,ly-26*s,lx+15*s,ly+10*s],fill=(46,204,113))
    blink = (t % 3.7) > 3.55
    for dx in (-24,24):
        if blink: d.line([cx+(dx-11)*s,hy-6*s,cx+(dx+11)*s,hy-6*s],fill=(20,20,20),width=max(2,int(4*s)))
        else:
            d.ellipse([cx+(dx-11)*s,hy-17*s,cx+(dx+11)*s,hy+5*s],fill=(255,255,255))
            d.ellipse([cx+(dx-5)*s,hy-11*s,cx+(dx+5)*s,hy-1*s],fill=(180,40,40) if shadow else (20,60,35))
    mo = 4+talk*20
    d.ellipse([cx-17*s,hy+(24-mo/2)*s,cx+17*s,hy+(24+mo/2)*s],fill=(90,30,30))

def render_scene(data_dir, scenes=None, seconds=6, fps=24, audio_path=None, title="نعناع والظل"):
    """يرندر مشهدًا عموديًا 720x1280 بشخصيتين وترجمة عربية إلى MP4."""
    from PIL import Image, ImageDraw
    seconds=max(2,min(int(seconds or 6),30)); fps=max(12,min(int(fps or 24),30))
    scenes = scenes or [{"text":"هل يستطيع الظل سرقة حسابك برسالة واحدة؟","speaker":"naanaa"},
                        {"text":"اضغط الرابط الآن قبل إغلاق حسابك!","speaker":"shadow"},
                        {"text":"توقف. تحقق من الرابط، ولا تشارك رمز التحقق أبدًا.","speaker":"naanaa"}]
    out = Path(data_dir)/"generated"; out.mkdir(parents=True,exist_ok=True)
    stamp=int(time.time()); frames=out/f"anim-{stamp}"; frames.mkdir(exist_ok=True)
    W,H=720,1280; total=int(seconds*fps); per=total/max(1,len(scenes))
    for f in range(total):
        t=f/fps; idx=min(len(scenes)-1,int(f//per)); sc=scenes[idx]
        local=(f-idx*per)/per; enter=_ease(min(1,local*3))
        img=Image.new("RGB",(W,H),(7,32,22)); d=ImageDraw.Draw(img,"RGBA")
        for i in range(26):  # نجوم/جسيمات بارالاكس
            x=(i*173+int(t*14*(1+i%3)))%W; y=(i*97)%760
            d.ellipse([x,y,x+5,y+5],fill=(255,225,140,120))
        d.ellipse([-220,860,940,1420],fill=(10,58,36))       # أرض
        d.ellipse([470,90,640,260],fill=(245,220,150))       # قمر
        for x in (60,610):                                    # نخيل مبسط
            d.line([x,900,x+18,650],fill=(90,60,35),width=16)
            for a in range(6):
                ang=math.radians(200+a*28)
                d.line([x+18,650,x+18+math.cos(ang)*120,650+math.sin(ang)*70],fill=(34,150,80),width=9)
        talk=_mouth_open(audio_path,t,fps)
        spk=sc.get("speaker","naanaa")
        _draw_character(d,_lerp(-160,225,enter),760,1.05,t,talk if spk=="naanaa" else 0.05,
                        shadow=False,point=1.0 if spk=="naanaa" and local>0.45 else 0.0)
        _draw_character(d,_lerp(880,505,enter),760,1.05,t+1.3,talk if spk=="shadow" else 0.05,
                        shadow=True,point=1.0 if spk=="shadow" else 0.0)
        d.text((W//2,86),title,font=_font(52),fill=(255,215,90),anchor="mm",direction="rtl",language="ar")
        # شريط ترجمة
        d.rounded_rectangle([36,H-250,W-36,H-70],radius=28,fill=(0,0,0,185),outline=(212,175,55),width=3)
        words=str(sc.get("text","")).replace("!","").replace("؟","؟").split(); lines=[]; line=""
        for w in words:
            if len(line)+len(w)>30: lines.append(line); line=w
            else: line=(line+" "+w).strip()
        if line: lines.append(line)
        y=H-205
        for ln in lines[:3]:
            d.text((W//2,y),ln,font=_font(40),fill=(255,255,255),anchor="mm",direction="rtl",language="ar"); y+=56
        img.save(frames/f"{f:05d}.png")
    p=out/f"naanaa-shadow-{stamp}.mp4"
    cmd=["ffmpeg","-y","-framerate",str(fps),"-i",str(frames/"%05d.png")]
    if audio_path and Path(audio_path).exists(): cmd+=["-i",str(audio_path)]
    cmd+=["-c:v","libx264","-pix_fmt","yuv420p","-r",str(fps)]
    if audio_path and Path(audio_path).exists(): cmd+=["-c:a","aac","-shortest"]
    cmd+=[str(p)]
    r=subprocess.run(cmd,capture_output=True,text=True,timeout=300)
    shutil.rmtree(frames,ignore_errors=True)
    if r.returncode or not p.exists():
        return {"ok":False,"error":"ffmpeg_failed","detail":r.stderr[-800:]}
    return {"ok":True,"tool":"naanaa-rig","file":str(p),"bytes":p.stat().st_size,
            "seconds":seconds,"fps":fps,"scenes":len(scenes),
            "detail":"مشهد نعناع والظل مرندر محليًا: هيكل مفاصل، رمش، مزامنة شفاه، بارالاكس وترجمة عربية. رسوم كاملة بمزامنة شفاه دقيقة تحتاج OpenToonz/Blender على Windows."}

def install_plan():
    return {"ok":True,
      "here_now":["محرك نعناع والظل الإجرائي","Manim","python-lottie","arabic-reshaper/python-bidi","Piper Arabic","faster-whisper","FFmpeg/Pillow"],
      "windows_once":["Synfig Studio","OpenToonz","Krita","Inkscape","Blender","Kdenlive","Natron","Audacity","OBS Studio","Rhubarb Lip Sync"],
      "gpu":["ComfyUI + ControlNet/IP-Adapter","Wan 2.1/2.2 أو LTX-Video","AnimateDiff","RIFE","Real-ESRGAN","ACE-Step"],
      "account_only":["Mixamo لتحريك 3D جاهز بحساب مجاني","Canva للأغلفة والقوالب بحسابك وموافقتك — لا يحتاج قبل البدء"],
      "paid_not_needed":["Spine بديله Synfig/DragonBones","After Effects بديله Natron/Blender","Toon Boom بديله OpenToonz","ElevenLabs بديله Piper/Kokoro"]}
