#!/usr/bin/env bash
set -euo pipefail
PKG=ly.pharmacyhub.editable
adb install v3/out/PharmacyPriceHub-v4.2-Editable.apk
adb logcat -c
adb shell am start -W -n "$PKG/ly.pharmacyhub.app.MainActivity"
for ((i=0;i<45;i++)); do
 adb logcat -d -s PharmacyHub:I AndroidRuntime:E > /tmp/hub-public.log
 if grep -q 'FATAL EXCEPTION' /tmp/hub-public.log; then cat /tmp/hub-public.log; exit 1; fi
 if grep -q 'HUB_EDITABLE_ONLINE products=273' /tmp/hub-public.log; then break; fi
 sleep 2
done
cat /tmp/hub-public.log
grep -q 'HUB_EDITABLE_READY products=273' /tmp/hub-public.log
grep -q 'HUB_EDITABLE_ONLINE products=273' /tmp/hub-public.log
adb shell pidof "$PKG"
adb shell uiautomator dump /sdcard/hub-ui.xml
adb shell cat /sdcard/hub-ui.xml > v3/out/ui-public.xml
grep -qi 'Find a price' v3/out/ui-public.xml
grep -qi 'Add' v3/out/ui-public.xml
if grep -qi 'Sign in' v3/out/ui-public.xml; then exit 1; fi
adb exec-out screencap -p > v3/out/screen-public.png
