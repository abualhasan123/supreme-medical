#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
command -v flyctl >/dev/null || { echo "ثبّت flyctl أولًا: https://fly.io/docs/flyctl/install/"; exit 1; }
flyctl auth whoami >/dev/null
# ينشئ التطبيق والقرص الثابت إن لم يوجد، ثم ينشر. الأسرار لا تُكتب هنا.
flyctl apps list | grep -q '^naanaa-abualhassan' || flyctl apps create naanaa-abualhassan
flyctl volumes list -a naanaa-abualhassan | grep -q naanaa_data || \
  flyctl volumes create naanaa_data --region fra --size 1 -a naanaa-abualhassan --yes
echo "ضع الأسرار بنفسك (لا ترسلها في المحادثة):"
echo "flyctl secrets set NAANAA_EMAIL=بريدك NAANAA_INBOX_CODE=رمزك -a naanaa-abualhassan"
flyctl deploy --config cloud/fly.toml --dockerfile cloud/Dockerfile
flyctl status -a naanaa-abualhassan
echo "العنوان: https://naanaa-abualhassan.fly.dev — الصقه في تطبيق نعناع عبر تغيير عنوان الخادم."
