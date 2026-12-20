#!/usr/bin/env bash
# حزمة نعناع الكاملة لمرة واحدة (Termux): تثبيت + إعداد + تشغيل تلقائي + تحديث ذاتي
set -u
REPO_URL="https://github.com/abualhasan123/supreme-medical.git"
DIR="$HOME/naanaa"
echo "🌿 تثبيت نعناع الكامل لمرة واحدة…"
# تحديث كل الحزم السابقة + تثبيت الحزم المفتوحة المصدر الجديدة (قائمة ثابتة في packages.py)
if command -v pkg >/dev/null 2>&1; then
  pkg update -y || true
  pkg upgrade -y || echo "تنبيه: تعذر تحديث بعض حزم Termux، أكمل بما هو موجود"
  pkg install -y python git termux-api ffmpeg curl jq ripgrep imagemagick sqlite || echo "تنبيه: تعذر تثبيت بعض الحزم، نعناع يعمل بما ثبت"
elif command -v apt-get >/dev/null 2>&1; then
  sudo apt-get update -y && sudo apt-get install -y python3 git ffmpeg curl jq ripgrep imagemagick sqlite3 || true
fi
PYBIN="$(command -v python3 || command -v python)"
if [ -n "$PYBIN" ]; then
  "$PYBIN" -m pip install --upgrade Pillow yt-dlp || echo "تنبيه: تعذر Pillow/yt-dlp الآن، سيعاد في التحديث الدوري"
  # faster-whisper اختياري: محاولة بمهلة لا تكسر التثبيت أبدًا
  timeout 900 "$PYBIN" -m pip install --upgrade faster-whisper || echo "تنبيه: faster-whisper لم يثبت على هذا الجهاز، نعناع يعمل بدونه وسيعيد المحاولة دوريًا"
fi
if [ -d "$DIR/.git" ]; then git -C "$DIR" pull --ff-only || echo "تعذر السحب الآن، أكمل بالنسخة الموجودة"
else git clone "$REPO_URL" "$DIR"; fi
cd "$DIR" || exit 1
# تشغيل تلقائي عند فتح Termux (مرة واحدة، دون تكرار) + عند إقلاع الجهاز إن ثبت Termux:Boot
if [ -d "$HOME/.termux" ] || command -v pkg >/dev/null 2>&1; then
  mkdir -p "$HOME/.termux/boot"
  printf '#!/data/data/com.termux/files/usr/bin/sh\ntermux-wake-lock 2>/dev/null\ncd %s && nohup bash start.sh >> app/data/boot.log 2>&1 &\n' "$DIR" > "$HOME/.termux/boot/naanaa"
  chmod +x "$HOME/.termux/boot/naanaa"
  touch "$HOME/.bashrc"
  grep -q "naanaa-autostart" "$HOME/.bashrc" || cat >> "$HOME/.bashrc" <<EOF
# naanaa-autostart: تشغيل نعناع تلقائيًا عند فتح Termux إن لم يكن يعمل
if [ -f "$DIR/app/data/supervisor.pid" ] && kill -0 "\$(cat "$DIR/app/data/supervisor.pid" 2>/dev/null)" 2>/dev/null; then :; else (cd "$DIR" && nohup bash start.sh >> app/data/boot.log 2>&1 &); fi
EOF
fi
command -v termux-wake-lock >/dev/null 2>&1 && termux-wake-lock
echo "✅ اكتمل التثبيت وتحديث كل الحزم. بعد اليوم: لا تحديث يدوي؛ الكود كل 3 دقائق والحزم أسبوعيًا تلقائيًا مع تسجيل وتراجع."
echo "اترك Termux يعمل وافتح: http://localhost:8765"
exec bash start.sh
