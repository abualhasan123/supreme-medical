# تثبيت أدوات أنيميشن نعناع والظل المجانية على Windows — دون شراء أو حساب مدفوع
$ErrorActionPreference = "Continue"
$apps = @(
  "Blender.Blender","Krita.Krita","Inkscape.Inkscape","KDE.Kdenlive",
  "Audacity.Audacity","OBSProject.OBSStudio","Gyan.FFmpeg","Python.Python.3.12","Git.Git"
)
foreach ($a in $apps) {
  Write-Host "تثبيت $a ..."
  winget install --id $a -e --accept-source-agreements --accept-package-agreements
}
# Synfig وOpenToonz وNatron: نزّلها من مواقعها الرسمية إن لم تظهر في winget
Write-Host "يدويًا من المواقع الرسمية: synfig.org | opentoonz.github.io | natrongithub.github.io | github.com/DanielSWolf/rhubarb-lip-sync"
python -m pip install --upgrade manim lottie arabic-reshaper python-bidi faster-whisper piper-tts mediapipe rembg
Write-Host "اختياري GPU: ComfyUI + ControlNet/IP-Adapter + Wan/LTX + RIFE + Real-ESRGAN + ACE-Step"
Write-Host "عيّن NAANAA_COMFYUI_URL و NAANAA_ACE_STEP_URL في بيئة نعناع بعد تشغيلهما محليًا."
