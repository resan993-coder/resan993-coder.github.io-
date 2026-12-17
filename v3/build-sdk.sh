#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
SDK="${ANDROID_HOME:?ANDROID_HOME missing}"
TOOLS="$SDK/build-tools/35.0.0"
JAR="$SDK/platforms/android-35/android.jar"
for p in "$TOOLS/aapt2" "$TOOLS/d8" "$TOOLS/zipalign" "$TOOLS/apksigner" "$JAR"; do test -e "$p"; done
rm -rf out
mkdir -p out/classes out/dex
python3 - <<'PY'
import json,re,pathlib
d=json.loads(pathlib.Path('release.json').read_text())
v=d['versionCode'];n=d['versionName']
assert type(v) is int and 0<v<2100000000
assert re.fullmatch(r'[0-9]+\.[0-9]+(?:\.[0-9]+)?',n)
s=pathlib.Path('app/src/main/AndroidManifest.xml').read_text().replace('<manifest xmlns:android=',f'<manifest package="ly.pharmacyhub.release" android:versionCode="{v}" android:versionName="{n}" xmlns:android=',1)
pathlib.Path('out/AndroidManifest.xml').write_text(s)
PY
"$TOOLS/aapt2" compile --dir app/src/main/res -o out/res.zip
"$TOOLS/aapt2" link -I "$JAR" --manifest out/AndroidManifest.xml --min-sdk-version 26 --target-sdk-version 34 -A app/src/main/assets -o out/unsigned.apk out/res.zip
# Bundle the decoder. No Play services, model download or remote scanning.
ZXING=out/zxing-core-3.5.4.jar
curl --proto '=https' --fail --silent --show-error --retry 3 --max-time 90 \
  https://repo.maven.apache.org/maven2/com/google/zxing/core/3.5.4/core-3.5.4.jar -o "$ZXING"
echo "71de5d89341b5fcf5dd89da7f44e84d825d0e084cdf3ec77c9abe26b0f0ceb13  $ZXING" | sha256sum --check -
mkdir -p out/test
javac --release 8 -cp "$ZXING" -d out/test app/src/main/java/ly/pharmacyhub/app/PackDecoder.java tests/DecoderTest.java
java -cp "out/test:$ZXING" ly.pharmacyhub.app.DecoderTest
javac -cp "$ZXING" -encoding UTF-8 -source 8 -target 8 -bootclasspath "$JAR" -d out/classes $(find app/src/main/java -name '*.java')
"$TOOLS/d8" --release --min-api 26 --lib "$JAR" --output out/dex "$ZXING" $(find out/classes -name '*.class')
(cd out/dex && zip -q ../unsigned.apk classes*.dex)
"$TOOLS/zipalign" -f 4 out/unsigned.apk out/aligned.apk
KS=$(mktemp)
chmod 600 "$KS"
trap 'rm -f "$KS"' EXIT
if [[ -n "${PHUB_KEYSTORE_B64:-}" && -n "${PHUB_KEYSTORE_PASSWORD:-}" ]]; then
  printf '%s' "$PHUB_KEYSTORE_B64" | base64 -d > "$KS"
  export KS_PASSWORD="$PHUB_KEYSTORE_PASSWORD"
  SIGNING=production
else
  if [[ "${ALLOW_TEST_SIGNING:-false}" != "true" ]]; then echo 'Permanent signing key not configured. Refusing to build a production release.' >&2;exit 1;fi
  rm -f "$KS"
  export KS_PASSWORD=android
  keytool -genkeypair -storetype PKCS12 -keystore "$KS" -storepass:env KS_PASSWORD -keypass:env KS_PASSWORD -alias pharmacyhub -keyalg RSA -keysize 3072 -validity 10000 -dname 'CN=Pharmacy Hub Test,O=Development,C=LY' -noprompt
  SIGNING=test
fi
"$TOOLS/apksigner" sign --ks "$KS" --ks-key-alias pharmacyhub --ks-pass env:KS_PASSWORD --key-pass env:KS_PASSWORD --out out/PharmacyPriceHub.apk out/aligned.apk
"$TOOLS/apksigner" verify --verbose --print-certs out/PharmacyPriceHub.apk | tee out/signing.txt
"$TOOLS/zipalign" -c 4 out/PharmacyPriceHub.apk
"$TOOLS/aapt2" dump badging out/PharmacyPriceHub.apk
unzip -t out/PharmacyPriceHub.apk
echo "$SIGNING" > out/signing-mode.txt
python3 - <<'PY'
import json,pathlib,hashlib,re
p=pathlib.Path('out/PharmacyPriceHub.apk');d=json.loads(pathlib.Path('release.json').read_text())
cert=re.search(r'Signer #1 certificate SHA-256 digest: ([0-9a-fA-F]+)',pathlib.Path('out/signing.txt').read_text())
assert cert
manifest={k:d[k] for k in ['versionCode','versionName','notes']}
manifest.update(tag='phub-v'+d['versionName'],sha256=hashlib.sha256(p.read_bytes()).hexdigest(),size=p.stat().st_size,signerSha256=cert[1].lower())
pathlib.Path('out/update.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
PY
(cd out && zip -q PharmacyPriceHub.zip PharmacyPriceHub.apk)
