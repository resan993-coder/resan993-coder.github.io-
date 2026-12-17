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
# WebView accessibility nodes can be absent on some emulator images. Capture evidence
# and exercise actual taps, verifying the app's own render markers via logcat.
adb shell input keyevent KEYCODE_WAKEUP
adb shell wm dismiss-keyguard
sleep 4
adb exec-out screencap -p > v3/out/screen-public.png
adb shell uiautomator dump /sdcard/hub-ui.xml
adb shell cat /sdcard/hub-ui.xml > v3/out/ui-public.xml
grep -q 'HUB_COUNTER_STORAGE_READY' /tmp/hub-public.log
# Use the real WebView bounds (in pixels) plus density to find the bottom nav.
tap_nav() {
  python3 - "$1" <<'PYTAP'
import re,sys,subprocess,xml.etree.ElementTree as ET
root=ET.parse('v3/out/ui-public.xml').getroot()
views=[n for n in root.iter('node') if n.get('class')=='android.webkit.WebView']
assert views,'WebView missing from foreground hierarchy'
x1,y1,x2,y2=map(int,re.findall(r'\d+',views[0].get('bounds')))
density=subprocess.check_output(['adb','shell','wm','density'],text=True)
dpi=int(re.findall(r'(?:Override|Physical) density: (\d+)',density)[-1])
# Menu has five equal-width buttons, Search/Review/Counter/Edit/More.
i=int(sys.argv[1]); x=round(x1+(x2-x1)*(i+0.5)/5)
y=round(y2-28*dpi/160)
subprocess.check_call(['adb','shell','input','tap',str(x),str(y)])
PYTAP
}
wait_screen() {
  for ((n=0;n<12;n++)); do
    adb logcat -d -s PharmacyHub:I AndroidRuntime:E > /tmp/hub-screen.log
    if grep -q "$1" /tmp/hub-screen.log; then return 0; fi
    sleep 1
  done
  cat /tmp/hub-screen.log;return 1
}
adb logcat -c
tap_nav 2
wait_screen 'HUB_SCREEN tab=sales unlocked=false'
adb exec-out screencap -p > v3/out/screen-counter.png
adb shell uiautomator dump /sdcard/hub-counter.xml
adb shell cat /sdcard/hub-counter.xml > v3/out/ui-counter.xml
adb logcat -c
tap_nav 3
wait_screen 'HUB_SCREEN tab=edit unlocked=false'
adb exec-out screencap -p > v3/out/screen-edit.png
adb shell uiautomator dump /sdcard/hub-edit.xml
adb shell cat /sdcard/hub-edit.xml > v3/out/ui-edit.xml
# The app must contact the actual release channel without showing a login.
for ((i=0;i<25;i++)); do
 adb logcat -d -s PharmacyHub:I > /tmp/hub-update.log
 if grep -q 'HUB_UPDATE_CURRENT installed=' /tmp/hub-public.log /tmp/hub-update.log; then break; fi
 sleep 2
done
grep 'HUB_UPDATE_CURRENT installed=' /tmp/hub-public.log || grep 'HUB_UPDATE_CURRENT installed=' /tmp/hub-update.log

# Exercise real Android camera preview, manual fallback, and returning to the same WebView.
tap_nav 0
wait_screen 'HUB_SCREEN tab=search unlocked=false'
adb shell pm grant "$PKG" android.permission.CAMERA
adb logcat -c
python3 - <<'PYTAP'
import re,subprocess,xml.etree.ElementTree as ET
root=ET.parse('v3/out/ui-public.xml').getroot()
v=next(n for n in root.iter('node') if n.get('class')=='android.webkit.WebView')
x1,y1,x2,y2=map(int,re.findall(r'\d+',v.get('bounds')))
d=int(re.findall(r'(?:Override|Physical) density: (\d+)',subprocess.check_output(['adb','shell','wm','density'],text=True))[-1])/160
x=round(x2-38*d)
y=round(y1+108*d)
for n in root.iter('node'):
 if 'Scan barcode' in [n.get('content-desc'),n.get('text')]:
  a,b,c,e=map(int,re.findall(r'\d+',n.get('bounds')))
  x,y=(a+c)//2,(b+e)//2
  break
subprocess.check_call(['adb','shell','input','tap',str(x),str(y)])
PYTAP
sleep 3
adb exec-out screencap -p > v3/out/screen-scanner.png
wait_screen 'HUB_CAMERA_FRAME'
adb shell uiautomator dump /sdcard/hub-scanner.xml
adb shell cat /sdcard/hub-scanner.xml > v3/out/ui-scanner.xml
python3 - <<'PYTYPE'
import re,subprocess,xml.etree.ElementTree as ET
root=ET.parse('v3/out/ui-scanner.xml').getroot()
n=next(n for n in root.iter('node') if n.get('text','').lower()=='type code')
a,b,c,d=map(int,re.findall(r'\d+',n.get('bounds')))
subprocess.check_call(['adb','shell','input','tap',str((a+c)//2),str((b+d)//2)])
PYTYPE
sleep 1
adb shell input text 4006381333931
adb shell input keyevent KEYCODE_ENTER
wait_screen 'HUB_SCAN_LOOKUP'
sleep 1
adb exec-out screencap -p > v3/out/screen-lookup.png
adb shell pidof "$PKG"
if adb logcat -d -s AndroidRuntime:E | grep -q 'FATAL EXCEPTION'; then exit 1; fi
echo 'PASS camera frame, type barcode, bridge callback'
