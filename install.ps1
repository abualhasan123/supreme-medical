# حزمة نعناع الكاملة لمرة واحدة (Windows): تثبيت + إعداد + تشغيل تلقائي + تحديث ذاتي
$ErrorActionPreference = "Continue"
$Dir = Join-Path $HOME "naanaa"
Write-Host "تثبيت نعناع الكامل لمرة واحدة..."
if (Get-Command winget -ErrorAction SilentlyContinue) {
  if (-not (Get-Command python -ErrorAction SilentlyContinue)) { winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements }
  if (-not (Get-Command git -ErrorAction SilentlyContinue)) { winget install -e --id Git.Git --accept-source-agreements --accept-package-agreements }
  if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) { winget install -e --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements }
}
if (Test-Path (Join-Path $Dir ".git")) { git -C $Dir pull --ff-only } else { git clone https://github.com/abualhasan123/supreme-medical.git $Dir }
# تشغيل تلقائي مع دخول Windows
$Startup = [Environment]::GetFolderPath("Startup")
Set-Content -Path (Join-Path $Startup "naanaa.bat") -Value "@echo off`r`ncd /d `"$Dir`"`r`nstart /min python supervisor.py`r`n" -Encoding ASCII
Write-Host "اكتمل التثبيت. بعد اليوم لا تحديث يدوي: نعناع يفحص GitHub كل 3 دقائق ويحدث نفسه."
Set-Location $Dir
python supervisor.py
