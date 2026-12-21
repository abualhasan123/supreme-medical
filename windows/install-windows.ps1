# نعناع على Windows دائم التشغيل + Tailscale
# تثبيت لمرة واحدة: خادم + تشغيل تلقائي عند تسجيل الدخول + عنوان للهاتف.
# لا أسرار داخل هذا الملف؛ البريد ورمز الوارد يحفظان في جهازك فقط خارج المستودع.
$ErrorActionPreference = "Continue"
$RepoUrl = "https://github.com/abualhasan123/supreme-medical.git"
$Dir = Join-Path $HOME "naanaa"
$ConfigDir = Join-Path $HOME ".naanaa"
$ConfigFile = Join-Path $ConfigDir "config.json"
$Port = 8765

function Refresh-Path {
  $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" +
              [Environment]::GetEnvironmentVariable("Path", "User")
}
function Ensure-Package($Id, $Command, $Name) {
  if (Get-Command $Command -ErrorAction SilentlyContinue) { return $true }
  if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
    Write-Host "تنبيه: winget غير موجود، ثبّت $Name يدويًا ثم أعد تشغيل المثبت."
    return $false
  }
  Write-Host "تثبيت $Name ..."
  winget install -e --id $Id --accept-source-agreements --accept-package-agreements
  Refresh-Path
  return [bool](Get-Command $Command -ErrorAction SilentlyContinue)
}
function Get-PythonExe {
  $candidates = @(
    (Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"),
    (Join-Path $env:LOCALAPPDATA "Programs\Python\Python313\python.exe"),
    (Join-Path $env:ProgramFiles "Python312\python.exe")
  )
  foreach ($c in $candidates) { if (Test-Path $c) { return $c } }
  $cmd = Get-Command python -ErrorAction SilentlyContinue
  if ($cmd -and $cmd.Source -notlike "*WindowsApps*") { return $cmd.Source }
  return $null
}

Write-Host "=== تثبيت نعناع على Windows (مرة واحدة) ==="
Ensure-Package "Python.Python.3.12" "python" "Python" | Out-Null
Ensure-Package "Git.Git" "git" "Git" | Out-Null
Ensure-Package "Tailscale.Tailscale" "tailscale" "Tailscale" | Out-Null
Refresh-Path
$Python = Get-PythonExe
if (-not $Python) { Write-Host "تعذر العثور على Python. ثبّته من python.org مع خيار Add to PATH ثم أعد التشغيل."; Read-Host "Enter للإغلاق"; exit 1 }
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { Write-Host "تعذر العثور على Git. ثبّته ثم أعد التشغيل."; Read-Host "Enter للإغلاق"; exit 1 }

# جلب أحدث نسخة أو تحديثها دون مساس بالبيانات (app\data خارج التحديث)
if (Test-Path (Join-Path $Dir ".git")) {
  git -C $Dir pull --ff-only
} elseif (Test-Path $Dir) {
  $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
  Rename-Item $Dir "$Dir-old-$stamp"
  git clone $RepoUrl $Dir
} else {
  git clone $RepoUrl $Dir
}
if (-not (Test-Path (Join-Path $Dir "supervisor.py"))) { Write-Host "لم تصل ملفات نعناع إلى $Dir"; Read-Host "Enter للإغلاق"; exit 1 }
New-Item -ItemType Directory -Force (Join-Path $Dir "app\data") | Out-Null

# استعادة نسخة بيانات الهاتف إن وجدت بجانب المثبت أو في التنزيلات
$backup = @((Join-Path $PSScriptRoot "naanaa-backup.zip"),
            (Join-Path $HOME "Downloads\naanaa-backup.zip")) |
          Where-Object { Test-Path $_ } | Select-Object -First 1
if ($backup) {
  $answer = Read-Host "وجدت نسخة بيانات: $backup — استعادتها إلى خادم Windows؟ (y/n)"
  if ($answer -eq "y") {
    $tmp = Join-Path $env:TEMP ("naanaa-restore-" + [guid]::NewGuid().ToString("N"))
    Expand-Archive -Path $backup -DestinationPath $tmp -Force
    $srcData = @((Join-Path $tmp "app\data"), (Join-Path $tmp "data")) |
               Where-Object { Test-Path $_ } | Select-Object -First 1
    if ($srcData) {
      $old = Join-Path $Dir ("app\data-before-restore-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
      if ((Get-ChildItem (Join-Path $Dir "app\data") -ErrorAction SilentlyContinue).Count -gt 0) {
        Copy-Item (Join-Path $Dir "app\data") $old -Recurse -Force
      }
      Copy-Item (Join-Path $srcData "*") (Join-Path $Dir "app\data") -Recurse -Force
      Write-Host "استعيدت البيانات. النسخة السابقة محفوظة في: $old"
    }
    $srcConfig = Join-Path $tmp "config.json"
    if (Test-Path $srcConfig) {
      $answer2 = Read-Host "النسخة تحتوي إعداد الدخول الخاص. نقله إلى هذا الجهاز فقط؟ (y/n)"
      if ($answer2 -eq "y") {
        New-Item -ItemType Directory -Force $ConfigDir | Out-Null
        Copy-Item $srcConfig $ConfigFile -Force
      }
    }
    Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
    Write-Host "تنبيه خصوصية: احذف naanaa-backup.zip بعد نجاح النقل، ولا ترفعه إلى GitHub أبدًا."
  }
}

# إعداد الدخول لمرة واحدة، يحفظ خارج المستودع في جهازك فقط
if (-not (Test-Path $ConfigFile)) {
  Write-Host "إعداد لمرة واحدة (يحفظ في جهازك فقط، لا يرسل لأحد):"
  $email = Read-Host "Email"
  $secure = Read-Host "Inbox code" -AsSecureString
  $code = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
    [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
  New-Item -ItemType Directory -Force $ConfigDir | Out-Null
  @{ email = $email; inbox_code = $code } | ConvertTo-Json |
    Set-Content -Path $ConfigFile -Encoding UTF8
}

# جدار الحماية: السماح من شبكة Tailscale فقط (100.64.0.0/10)، لا فتح للإنترنت
try {
  if (-not (Get-NetFirewallRule -DisplayName "Naanaa Tailscale only" -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule -DisplayName "Naanaa Tailscale only" -Direction Inbound `
      -Protocol TCP -LocalPort $Port -RemoteAddress "100.64.0.0/10" `
      -Action Allow -Profile Any -ErrorAction Stop | Out-Null
    Write-Host "جدار الحماية: سمحت لنعناع من شبكة Tailscale فقط."
  }
} catch {
  Write-Host "تنبيه: لم أستطع إضافة قاعدة جدار الحماية (تحتاج صلاحية مسؤول غالبًا)."
  Write-Host "إن سألك Windows عن السماح لنعناع/بايثون، اسمح للشبكات الخاصة فقط لا العامة."
}

# إبقاء الجهاز مستيقظًا وهو موصول بالكهرباء (اختياري)
$awake = Read-Host "إبقاء Windows مستيقظًا دائمًا وهو موصول بالكهرباء ليعمل نعناع 24 ساعة؟ (y/n)"
if ($awake -eq "y") {
  powercfg /change standby-timeout-ac 0 | Out-Null
  powercfg /change hibernate-timeout-ac 0 | Out-Null
  Write-Host "لن ينام الجهاز وهو موصول بالكهرباء. الشاشة تستطيع الإطفاء عاديًا."
}

# تشغيل تلقائي عند تسجيل الدخول + إعادة تشغيل عند التعطل
$taskName = "Naanaa Server"
$action = New-ScheduledTaskAction -Execute $Python `
  -Argument "supervisor.py" -WorkingDirectory $Dir
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries `
  -DontStopIfGoingOnBatteries -RestartCount 999 `
  -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit (New-TimeSpan -Hours 0)
try {
  Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger `
    -Settings $settings -Force -ErrorAction Stop | Out-Null
  Write-Host "التشغيل التلقائي: مهمة مجدولة عند تسجيل الدخول مع إعادة تشغيل عند التعطل."
} catch {
  $startup = [Environment]::GetFolderPath("Startup")
  Set-Content -Path (Join-Path $startup "naanaa.bat") -Encoding ASCII -Value `
    "@echo off`r`ncd /d `"$Dir`"`r`nstart /min `"$Python`" supervisor.py`r`n"
  Write-Host "التشغيل التلقائي: اختصار في مجلد بدء التشغيل (بديل المهمة المجدولة)."
}

# Tailscale: تسجيل الدخول بحسابك بيدك، ثم عنوان الهاتف
$tsAddress = $null
if (Get-Command tailscale -ErrorAction SilentlyContinue) {
  $status = tailscale status 2>$null
  if ($LASTEXITCODE -ne 0 -or -not $status) {
    Write-Host "سيفتح Tailscale لتسجيل الدخول بحسابك أنت (لا نسجل عنك)."
    Read-Host "Enter لبدء تسجيل دخول Tailscale"
    tailscale up
  }
  $ip = (tailscale ip -4 2>$null | Select-Object -First 1)
  if ($ip) { $tsAddress = "http://$($ip.Trim()):$Port" }
  try {
    $json = tailscale status --json 2>$null | ConvertFrom-Json
    if ($json.Self.DNSName) {
      $dns = $json.Self.DNSName.TrimEnd(".")
      Write-Host "عنوان MagicDNS البديل: http://${dns}:$Port"
    }
  } catch {}
} else {
  Write-Host "Tailscale لم يثبت بعد. ثبّته من tailscale.com وسجل دخولك، ثم أعد تشغيل هذا المثبت."
}

# بدء الخادم الآن وفحص صحته
try { Start-ScheduledTask -TaskName $taskName -ErrorAction Stop }
catch { Start-Process -FilePath $Python -ArgumentList "supervisor.py" -WorkingDirectory $Dir -WindowStyle Minimized }
$healthy = $false
foreach ($i in 1..60) {
  try {
    $r = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/api/health" -TimeoutSec 2 -UseBasicParsing
    if ($r.StatusCode -eq 200) { $healthy = $true; break }
  } catch { Start-Sleep -Seconds 1 }
}
if ($healthy) { Write-Host "خادم نعناع يعمل الآن على Windows." }
else { Write-Host "الخادم لم يرد بعد. أعد تشغيل الجهاز أو المهمة المجدولة Naanaa Server ثم جرّب." }

if ($tsAddress) {
  $note = Join-Path ([Environment]::GetFolderPath("Desktop")) "عنوان-نعناع.txt"
  Set-Content -Path $note -Encoding UTF8 -Value @"
عنوان خادم نعناع على Windows عبر Tailscale:
$tsAddress

في هاتفك: ثبّت تطبيق Tailscale وسجل بنفس الحساب وفعّله،
ثم افتح تطبيق نعناع APK واضغط تغيير عنوان الخادم والصق العنوان أعلاه.
"@
  Write-Host ""
  Write-Host "عنوان الهاتف (الصقه في تطبيق نعناع APK بعد تفعيل Tailscale في الهاتف):"
  Write-Host $tsAddress
  Write-Host "حفظته أيضًا على سطح المكتب: $note"
}
Start-Process "http://127.0.0.1:$Port"
Read-Host "انتهى. Enter للإغلاق"
