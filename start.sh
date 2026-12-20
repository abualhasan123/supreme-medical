#!/usr/bin/env bash
# تشغيل نعناع وتحديثه بأمر واحد: bash start.sh
cd "$(dirname "$0")" || exit 1
git pull --ff-only || echo "تعذر التحديث، سأشغل النسخة الموجودة"
command -v termux-wake-lock >/dev/null 2>&1 && termux-wake-lock
[ -z "$NAANAA_EMAIL" ] && read -r -p "Email: " NAANAA_EMAIL
[ -z "$NAANAA_INBOX_CODE" ] && { read -r -s -p "Inbox code: " NAANAA_INBOX_CODE; echo; }
export NAANAA_EMAIL NAANAA_INBOX_CODE
echo "اترك Termux يعمل وافتح: http://localhost:8765"
exec python app/server.py
