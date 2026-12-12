#!/usr/bin/env bash
set -euo pipefail
PKG=ly.pharmacyhub.online
adb install v3/out/PharmacyPriceHub-v4-pilot.apk
adb logcat -c
adb shell am start -W -n "$PKG/ly.pharmacyhub.app.MainActivity"
for ((i=0;i<30;i++)); do
 adb logcat -d -s PharmacyHub:I AndroidRuntime:E > /tmp/hub-login.log
 if grep -q 'FATAL EXCEPTION' /tmp/hub-login.log; then cat /tmp/hub-login.log; exit 1; fi
 if grep -q 'HUB_LOGIN_READY' /tmp/hub-login.log; then break; fi
 sleep 2
done
cat /tmp/hub-login.log
grep -q 'HUB_LOGIN_READY' /tmp/hub-login.log
adb shell pidof "$PKG"
adb shell uiautomator dump /sdcard/hub-ui.xml
adb shell cat /sdcard/hub-ui.xml > v3/out/ui-login.xml
grep -qi 'Sign in' v3/out/ui-login.xml
adb exec-out screencap -p > v3/out/screen-login.png
