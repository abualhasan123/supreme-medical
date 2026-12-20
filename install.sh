#!/usr/bin/env bash
# حزمة نعناع الكاملة لمرة واحدة (Termux): تثبيت + إعداد + تشغيل تلقائي + تحديث ذاتي
set -u
REPO_URL="https://github.com/abualhasan123/supreme-medical.git"
DIR="$HOME/naanaa"
echo "🌿 تثبيت نعناع الكامل لمرة واحدة…"
if command -v pkg >/dev/null 2>&1; then
  pkg update -y >/dev/null 2>&1 || true
  pkg install -y python git termux-api || echo "تنبيه: تعذر تثبيت بعض الأساسيات، أكمل بما هو موجود"
  command -v ffmpeg >/dev/null 2>&1 || pkg install -y ffmpeg || echo "تنبيه: FFmpeg لم يثبت، نعناع يعمل بدونه"
elif command -v apt-get >/dev/null 2>&1; then
  sudo apt-get update -y && sudo apt-get install -y python3 git ffmpeg || true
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
echo "✅ اكتمل التثبيت. بعد اليوم: لا تحديث يدوي، نعناع يفحص GitHub كل 3 دقائق ويحدث ويعيد تشغيل نفسه."
echo "اترك Termux يعمل وافتح: http://localhost:8765"
exec bash start.sh
