# حزمة نعناع الكاملة لمرة واحدة (Windows): تثبيت + إعداد + تشغيل تلقائي + تحديث ذاتي
$ErrorActionPreference = "Continue"
$Dir = Join-Path $HOME "naanaa"
Write-Host "تثبيت نعناع الكامل لمرة واحدة..."
# تحديث كل الحزم السابقة + تثبيت الجديدة المفتوحة المصدر (قائمة ثابتة في packages.py)
if (Get-Command winget -ErrorAction SilentlyContinue) {
  foreach ($id in @("Python.Python.3.12","Git.Git","Gyan.FFmpeg","cURL.cURL","jqlang.jq","BurntSushi.ripgrep.MSVC","ImageMagick.ImageMagick","SQLite.SQLite")) {
    winget upgrade -e --id $id --accept-source-agreements --accept-package-agreements
    if ($LASTEXITCODE -ne 0) { winget install -e --id $id --accept-source-agreements --accept-package-agreements }
  }
}
if (Get-Command python -ErrorAction SilentlyContinue) {
  python -m pip install --upgrade Pillow yt-dlp
  # faster-whisper اختياري: فشله لا يكسر التثبيت
  python -m pip install --upgrade faster-whisper
  if ($LASTEXITCODE -ne 0) { Write-Host "تنبيه: faster-whisper لم يثبت، نعناع يعمل بدونه وسيعيد المحاولة دوريًا" }
}
if (Test-Path (Join-Path $Dir ".git")) { git -C $Dir pull --ff-only } else { git clone https://github.com/abualhasan123/supreme-medical.git $Dir }
# تشغيل تلقائي مع دخول Windows
$Startup = [Environment]::GetFolderPath("Startup")
Set-Content -Path (Join-Path $Startup "naanaa.bat") -Value "@echo off`r`ncd /d `"$Dir`"`r`nstart /min python supervisor.py`r`n" -Encoding ASCII
Write-Host "اكتمل التثبيت وتحديث كل الحزم. بعد اليوم لا تحديث يدوي: الكود كل 3 دقائق والحزم أسبوعيًا تلقائيًا."
Set-Location $Dir
python supervisor.py
