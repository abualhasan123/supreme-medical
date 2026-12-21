#!/usr/bin/env bash
# بناء APK نعناع الرئيسي يدويًا بأدوات مفتوحة المصدر دون Gradle:
# aapt2 (موارد) + kotlinc (Kotlin) + d8 (dex) + zipalign + apksigner.
# يحتاج: ANDROID_HOME وKOTLINC_HOME (أو kotlinc في PATH) وJAVA_HOME.
set -euo pipefail
cd "$(dirname "$0")"
: "${ANDROID_HOME:?اضبط ANDROID_HOME على مجلد Android SDK}"
BT="$ANDROID_HOME/build-tools/34.0.0"
AJAR="$ANDROID_HOME/platforms/android-34/android.jar"
KOTLINC="${KOTLINC_HOME:-}/bin/kotlinc"
[ -x "$KOTLINC" ] || KOTLINC="$(command -v kotlinc)"
STDLIB="$(dirname "$(dirname "$KOTLINC")")/lib/kotlin-stdlib.jar"
OUT=build-manual; rm -rf "$OUT"; mkdir -p "$OUT/res" "$OUT/classes" "$OUT/dex"
"$BT/aapt2" compile --dir app/src/main/res -o "$OUT/res.zip"
"$BT/aapt2" link -o "$OUT/unsigned.apk" -I "$AJAR" \
  --manifest app/src/main/AndroidManifest.xml "$OUT/res.zip" \
  --min-sdk-version 26 --target-sdk-version 34
"$KOTLINC" app/src/main/java/com/naanaa/app/*.kt \
  -classpath "$AJAR" -d "$OUT/classes.jar" -jvm-target 17
"$BT/d8" --lib "$AJAR" --min-api 26 --output "$OUT/dex" "$OUT/classes.jar" "$STDLIB"
(cd "$OUT/dex" && zip -q ../unsigned.apk classes.dex)
"$BT/zipalign" -f 4 "$OUT/unsigned.apk" "$OUT/aligned.apk"
# نفس مفتاح التوقيع الثابت لرفيق نعناع حتى تبقى التحديثات فوق النسخة نفسها.
KS="../android-companion/naanaa-signing.keystore"
if [ ! -f "$KS" ]; then
  KS="naanaa-signing.keystore"
  keytool -genkeypair -keystore "$KS" -storepass android \
    -keypass android -alias naanaa -keyalg RSA -keysize 2048 -validity 10000 \
    -dname "CN=Naanaa,O=AbuAlhassan" >/dev/null 2>&1
fi
"$BT/apksigner" sign --ks "$KS" --ks-pass pass:android \
  --key-pass pass:android --out naanaa.apk "$OUT/aligned.apk"
"$BT/apksigner" verify --verbose naanaa.apk
echo "APK جاهز: $(pwd)/naanaa.apk"
