#!/usr/bin/env bash
set -euo pipefail
PKG=ly.pharmacyhub.release
adb install v3/out/PharmacyPriceHub.apk
adb logcat -c
adb shell am start -W -n "$PKG/ly.pharmacyhub.app.MainActivity"
for ((i=0;i<45;i++)); do
 adb logcat -d -s PharmacyHub:I AndroidRuntime:E > /tmp/hub-public.log
 if grep -q 'FATAL EXCEPTION' /tmp/hub-public.log; then cat /tmp/hub-public.log; exit 1; fi
 if grep -q 'HUB_V52_ONLINE products=' /tmp/hub-public.log; then break; fi
 sleep 2
done
cat /tmp/hub-public.log
grep -q 'HUB_V52_READY products=273' /tmp/hub-public.log
grep -q 'HUB_V52_ONLINE products=' /tmp/hub-public.log
adb shell pidof "$PKG"
adb shell uiautomator dump /sdcard/hub-ui.xml
adb shell cat /sdcard/hub-ui.xml > v3/out/ui-public.xml
grep -qi 'Find a price' v3/out/ui-public.xml
grep -qi 'Browse by letter' v3/out/ui-public.xml
if grep -qi '＋ Add' v3/out/ui-public.xml; then exit 1; fi
if grep -qi 'Sign in' v3/out/ui-public.xml; then exit 1; fi
adb exec-out screencap -p > v3/out/screen-public.png

python3 - <<'PY'
import xml.etree.ElementTree as ET,re,subprocess
root=ET.parse('v3/out/ui-public.xml').getroot()
for n in root.iter('node'):
 t=' '.join([n.get('text',''),n.get('content-desc','')]).strip()
 if re.search(r'\bEdit\b',t,re.I) and len(t)<25:
  v=list(map(int,re.findall(r'\d+',n.get('bounds',''))))
  if len(v)==4 and v[2]>v[0] and v[3]>v[1]:
   subprocess.check_call(['adb','shell','input','tap',str((v[0]+v[2])//2),str((v[1]+v[3])//2)])
   break
else:
 raise SystemExit('Edit tab not found')
PY
sleep 2
adb shell uiautomator dump /sdcard/hub-edit.xml
adb shell cat /sdcard/hub-edit.xml > v3/out/ui-edit.xml
grep -qi 'Editing password' v3/out/ui-edit.xml
grep -qi 'Unlock editing' v3/out/ui-edit.xml
adb exec-out screencap -p > v3/out/screen-edit.png

# The app must contact the actual release channel without showing a login.
for ((i=0;i<25;i++)); do
 adb logcat -d -s PharmacyHub:I > /tmp/hub-update.log
 if grep -q 'HUB_UPDATE_CURRENT installed=' /tmp/hub-update.log; then break; fi
 sleep 2
done
grep 'HUB_UPDATE_CURRENT installed=' /tmp/hub-update.log
