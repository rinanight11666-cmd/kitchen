#!/bin/sh
# Сборка без Android Studio: apt install aapt apksigner zipalign dalvik-exchange libandroid-23-java
# KEYSTORE — файл ключа подписи (в репозиторий не кладём), KEYPASS — пароль к нему.
set -e
cd "$(dirname "$0")"
JAR=${ANDROID_JAR:-/usr/lib/android-sdk/platforms/android-23/android.jar}
rm -rf build; mkdir -p build/gen build/cls
aapt package -f -m -J build/gen -M AndroidManifest.xml -S res -A assets -I "$JAR" -F build/app.unaligned.apk
javac -nowarn -source 8 -target 8 -bootclasspath "$JAR:/usr/lib/android-sdk/platforms/android-23/core-lambda-stubs.jar" -d build/cls $(find src build/gen -name '*.java')
dalvik-exchange --dex --min-sdk-version=23 --output=build/classes.dex build/cls
(cd build && aapt add app.unaligned.apk classes.dex >/dev/null)
zipalign -f 4 build/app.unaligned.apk build/app.apk
apksigner sign --ks "$KEYSTORE" --ks-pass env:KEYPASS --out build/kitchen-tv.apk build/app.apk
apksigner verify --verbose build/kitchen-tv.apk | head -4
