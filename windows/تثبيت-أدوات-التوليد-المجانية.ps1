# تثبيت أدوات التوليد المجانية لنعناع على Windows — دون شراء أو تسجيل مدفوع
$ErrorActionPreference = "Continue"
Write-Host "1) Ollama + Google Gemma 4 E2B (Apache-2.0)"
if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
  irm https://ollama.com/install.ps1 | iex
}
ollama pull gemma4:e2b
Write-Host "اختياري بحسب الذاكرة: ollama pull gemma4:12b أو qwen3:4b"
Write-Host "2) Piper + faster-whisper داخل بيئة نعناع"
python -m venv .venv-gen
.\.venv-gen\Scripts\pip install --upgrade pip
.\.venv-gen\Scripts\pip install piper-tts "faster-whisper" "av<14" pillow numpy
Write-Host "3) ComfyUI للصور FLUX والفيديو Wan — يحتاج GPU وذاكرة كبيرة"
if (-not (Test-Path "ComfyUI")) { git clone https://github.com/comfyanonymous/ComfyUI.git }
Write-Host "ثبّت متطلبات ComfyUI بحسب بطاقة الرسوميات، ثم نزّل FLUX.1 schnell أو FLUX.2 klein 4B وWan 2.1 1.3B من روابطهما الرسمية."
Write-Host "4) ACE-Step للموسيقى — GPU مفضل"
if (-not (Test-Path "ACE-Step")) { git clone https://github.com/ace-step/ACE-Step.git }
Write-Host "عيّن في بيئة نعناع فقط: OLLAMA_HOST=http://127.0.0.1:11434 وNAANAA_COMFYUI_URL وNAANAA_ACE_STEP_URL عند تشغيلهما."
Write-Host "لا مفاتيح ولا بيانات في GitHub. تحقق من رخصة كل نموذج قبل الاستخدام التجاري."
