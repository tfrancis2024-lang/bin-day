#!/usr/bin/env bash
# Installs the app on a virtual Android 10 phone, sets it up, adds the widget and takes pictures.
set -uo pipefail
cd "$(dirname "$0")"
PATH="$ANDROID_HOME/platform-tools:$ANDROID_HOME/emulator:$PATH"
SDK=$(ls "$ANDROID_HOME"/cmdline-tools/*/bin/sdkmanager | tail -1)
IMAGE="system-images;android-${API:-29};google_apis;x86_64"
mkdir -p out/shots out/avd
export ANDROID_AVD_HOME="$PWD/out/avd"
"$SDK" --install "$IMAGE" emulator platform-tools > out/sdk.log 2>&1 < <(yes) || { tail -c 300 out/sdk.log; exit 1; }
echo no | "$(dirname "$SDK")/avdmanager" create avd -f -n phone -k "$IMAGE" -d pixel > /dev/null || exit 1
emulator -avd phone -no-window -no-audio -no-boot-anim -no-snapshot -gpu swiftshader_indirect > out/emulator.log 2>&1 &
timeout 300 adb wait-for-device shell 'while [ -z "$(getprop sys.boot_completed)" ]; do sleep 2; done' || { echo "phone did not start"; tail -20 out/emulator.log; exit 1; }
sleep 20
PKG=io.github.tfrancis2024lang.binday
shot() { sleep "${2:-2}"; adb exec-out screencap -p > "out/shots/$1.png"; echo "picture: $1"
  if command -v convert > /dev/null; then echo "::group::image $1"; convert "out/shots/$1.png" -resize 420x -quality 72 jpg:- | base64 -w 200 | sed 's/^/IMG /'; echo "::endgroup::"; fi; }
# Tap the first thing on screen whose text matches.
tap() {
  for _ in 1 2 3 4 5 6; do
    adb shell uiautomator dump /sdcard/ui.xml > /dev/null 2>&1
    spot=$(adb shell cat /sdcard/ui.xml | tr '>' '\n' | grep -iE "(text|content-desc)=\"($1)\"" | head -1 | sed -E 's/.*bounds="\[([0-9]+),([0-9]+)\]\[([0-9]+),([0-9]+)\]".*/\1 \2 \3 \4/')
    if [ -n "$spot" ]; then set -- $spot; adb shell input tap $((($1 + $3) / 2)) $((($2 + $4) / 2)); return 0; fi
    sleep 3
  done
  echo "FAIL: could not find '$1'. On screen:"; adb shell cat /sdcard/ui.xml | tr '>' '\n' | grep -oE 'text="[^"]+"' | head -20; return 1
}
home=$(basename "$(ls ../data/*.json | head -1)" .json)
result=0
adb shell getprop ro.build.version.release
adb install out/bin-day.apk || exit 1
adb logcat -c
adb shell am start -W -n $PKG/.MainActivity > /dev/null
shot 1-setup 4
adb shell am start -a android.intent.action.VIEW -d "binday://home/$home" > /dev/null
shot 2-bins 15
# The page inside the app must really show bins, not a blank screen.
seen=no
for _ in 1 2 3 4 5; do
  adb shell uiautomator dump /sdcard/ui.xml > /dev/null 2>&1
  adb shell cat /sdcard/ui.xml | grep -qE "No bins tonight|Put these bins out|Bins collected today" && { seen=yes; break; }
  sleep 3
done
echo "bins shown in the app: $seen"
[ $seen = yes ] || { echo "FAIL: the bin page is blank"; result=1; }
tap "Add to my Home Screen" || result=1
shot 2b-asking 4
# Not "Add to Home screen": that is only the title of Android's question.
tap "Add automatically|Add" || result=1
sleep 6
adb shell input keyevent HOME
shot 3-widget 5
# The app must list as a placed widget (not just an available one), with its refresh job set.
placed=$(adb shell dumpsys appwidget | sed -n '/^Widgets:/,/^Hosts:/p' | grep -c "$PKG")
jobs=$(adb shell dumpsys jobscheduler | grep -c "$PKG/.RefreshJob")
echo "widgets placed: $placed, refresh job lines: $jobs"
[ "$placed" -gt 0 ] || { echo "FAIL: no widget on the Home Screen"; result=1; }
[ "$jobs" -gt 0 ] || { echo "FAIL: no refresh job"; result=1; }
# Offline: the widget must still work from saved dates.
adb shell svc wifi disable; adb shell svc data disable
adb shell am broadcast -a android.intent.action.TIME_SET -p $PKG > /dev/null 2>&1
shot 4-offline 5
adb shell svc wifi enable; adb shell svc data enable
# Shrink the widget to the small size: hold it, then drag its right-hand handle.
adb shell input swipe 440 330 440 330 1200; sleep 2
adb shell input swipe 822 330 500 330 1200; sleep 1
adb shell input tap 540 1250
shot 5-small 4
# Pretend it is the night before collection.
night=$(python3 -c "import json,datetime as d;c=json.load(open('../data/$home.json'))['collections'][0]['date'];print((d.date.fromisoformat(c)-d.timedelta(1)).strftime('%m%d0800%Y'))")
adb root > /dev/null; sleep 4; adb wait-for-device
adb shell settings put global auto_time 0; adb shell date -u "$night" > /dev/null
adb shell am broadcast -a android.intent.action.TIME_SET -p $PKG > /dev/null
shot 6-night 5
adb shell am start -W -n $PKG/.MainActivity > /dev/null
shot 7-app-night 6
# Three bins plus a hard rubbish date: the fullest the widget gets.
adb shell am force-stop $PKG
python3 - "$home" "$night" <<'P' > out/prefs.xml
import datetime as d, json, sys
from xml.sax.saxutils import escape
now = d.datetime.strptime(sys.argv[2], "%m%d%H%M%Y").date()
data = {"checked": str(now), "hard": {"date": str(now + d.timedelta(40))},
        "collections": [{"date": str(now + d.timedelta(1)), "bins": ["green", "yellow", "red"]}]}
print(f'<map><string name="home">{sys.argv[1]}</string><string name="data">{escape(json.dumps(data))}</string></map>')
P
adb push out/prefs.xml /data/local/tmp/prefs.xml > /dev/null
adb shell "cat /data/local/tmp/prefs.xml > /data/data/$PKG/shared_prefs/bins.xml"
adb shell svc wifi disable; adb shell svc data disable
adb shell am broadcast -f 32 -n $PKG/.BinWidget -a android.intent.action.TIME_SET > /dev/null
adb shell input keyevent HOME
shot 8-three-bins 5
if adb logcat -d -b crash | grep -q "$PKG"; then echo "FAIL: the app crashed"; adb logcat -d -b crash | tail -40; result=1; fi
adb emu kill > /dev/null 2>&1
[ $result = 0 ] && echo "ALL GOOD"
exit $result
