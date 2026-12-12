#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
SDK="${ANDROID_HOME:?ANDROID_HOME missing}"
TOOLS="$SDK/build-tools/35.0.0"
JAR="$SDK/platforms/android-35/android.jar"
for p in "$TOOLS/aapt2" "$TOOLS/d8" "$TOOLS/zipalign" "$TOOLS/apksigner" "$JAR"; do test -e "$p"; done
rm -rf out
mkdir -p out/classes out/dex
# Manifest attributes normally injected by Gradle.
sed 's/<manifest xmlns:android=/<manifest package="ly.pharmacyhub.editable" android:versionCode="7" android:versionName="4.2-editable" xmlns:android=/' app/src/main/AndroidManifest.xml > out/AndroidManifest.xml
"$TOOLS/aapt2" compile --dir app/src/main/res -o out/res.zip
"$TOOLS/aapt2" link -I "$JAR" --manifest out/AndroidManifest.xml --min-sdk-version 26 --target-sdk-version 34 -A app/src/main/assets -o out/unsigned.apk out/res.zip
javac -encoding UTF-8 -source 8 -target 8 -bootclasspath "$JAR" -d out/classes $(find app/src/main/java -name '*.java')
"$TOOLS/d8" --release --min-api 26 --lib "$JAR" --output out/dex $(find out/classes -name '*.class')
(cd out/dex && zip -q ../unsigned.apk classes*.dex)
"$TOOLS/zipalign" -f 4 out/unsigned.apk out/aligned.apk
keytool -genkeypair -keystore out/test.jks -storepass android -keypass android -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 10000 -dname 'CN=Pharmacy Hub Test,O=Development,C=LY' -noprompt
"$TOOLS/apksigner" sign --ks out/test.jks --ks-pass pass:android --key-pass pass:android --out out/PharmacyPriceHub-v4.2-Editable.apk out/aligned.apk
"$TOOLS/apksigner" verify --verbose --print-certs out/PharmacyPriceHub-v4.2-Editable.apk
"$TOOLS/zipalign" -c 4 out/PharmacyPriceHub-v4.2-Editable.apk
"$TOOLS/aapt2" dump badging out/PharmacyPriceHub-v4.2-Editable.apk
unzip -t out/PharmacyPriceHub-v4.2-Editable.apk
