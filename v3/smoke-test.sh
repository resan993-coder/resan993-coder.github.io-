#!/usr/bin/env bash
set -euo pipefail
PKG=ly.pharmacyhub.local
APK=v3/out/PharmacyPriceHub-v3.1-test.apk
adb install "$APK"
adb shell svc wifi disable
adb shell svc data disable
for launch in 1 2; do
  adb shell am force-stop "$PKG"
  adb logcat -c
  adb shell am start -W -n "$PKG/ly.pharmacyhub.app.MainActivity"
  READY=0
  for ((i=0; i<45; i++)); do
    adb logcat -d -s PharmacyHub:I AndroidRuntime:E > /tmp/hub-launch.log
    if grep -q 'HUB_READY products=273' /tmp/hub-launch.log; then READY=1; break; fi
    if grep -q 'FATAL EXCEPTION' /tmp/hub-launch.log; then cat /tmp/hub-launch.log; exit 1; fi
    sleep 2
  done
  cat /tmp/hub-launch.log
  test "$READY" = 1
  adb shell pidof "$PKG"
  adb shell uiautomator dump /sdcard/hub-ui.xml
  adb shell cat /sdcard/hub-ui.xml > "v3/out/ui-$launch.xml"
  grep -qi 'Find a price' "v3/out/ui-$launch.xml"
  adb exec-out screencap -p > "v3/out/screen-$launch.png"
done
