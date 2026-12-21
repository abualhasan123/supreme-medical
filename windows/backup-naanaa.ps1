# نسخة احتياطية خاصة من بيانات نعناع على Windows.
# تحتوي إعداد الدخول: لا ترفعها إلى GitHub ولا تشاركها، انقلها بنفسك فقط.
$Dir = Join-Path $HOME "naanaa"
$destDir = Join-Path ([Environment]::GetFolderPath("MyDocuments")) "NaanaaBackups"
New-Item -ItemType Directory -Force $destDir | Out-Null
$stamp = Get-Date -Format "yyyyMMdd-HHmm"
$zip = Join-Path $destDir "naanaa-backup-$stamp.zip"
$stage = Join-Path $env:TEMP ("naanaa-backup-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Force (Join-Path $stage "app") | Out-Null
Copy-Item (Join-Path $Dir "app\data") (Join-Path $stage "app\data") -Recurse -Force
$config = Join-Path $HOME ".naanaa\config.json"
if (Test-Path $config) { Copy-Item $config (Join-Path $stage "config.json") -Force }
Compress-Archive -Path (Join-Path $stage "*") -DestinationPath $zip -Force
Remove-Item $stage -Recurse -Force -ErrorAction SilentlyContinue
Write-Host "حفظت النسخة الخاصة في: $zip"
Write-Host "تنبيه: فيها إعداد دخولك، احفظها في مكان خاص ولا ترفعها إلى GitHub."
Read-Host "Enter للإغلاق"
