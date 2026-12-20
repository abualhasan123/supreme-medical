#!/usr/bin/env bash
# تشغيل نعناع: المشرف يحدث ذاتيًا من GitHub ويعيد تشغيل الخادم، لا تحديث يدوي بعد اليوم
cd "$(dirname "$0")" || exit 1
mkdir -p app/data
command -v termux-wake-lock >/dev/null 2>&1 && termux-wake-lock
exec python3 supervisor.py 2>/dev/null || exec python supervisor.py
