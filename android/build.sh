#!/usr/bin/env bash
# Builds the app with Google's own command-line tools: no Gradle, no libraries.
# Needs ANDROID_HOME. Signs with KEYSTORE + KEYPASS, or a throwaway key for testing.
set -euo pipefail
cd "$(dirname "$0")"
TOOLS=$(ls -d "$ANDROID_HOME"/build-tools/* | grep -E '/[0-9.]+$' | sort -V | tail -1)
JAR=$(ls -d "$ANDROID_HOME"/platforms/android-* | grep -E 'android-[0-9]+$' | sort -V | tail -1)/android.jar
echo "Using $TOOLS and $JAR"
rm -rf out && mkdir -p out/gen out/classes out/dex
SITE="https://${GITHUB_REPOSITORY%%/*}.github.io/${GITHUB_REPOSITORY#*/}/"
echo "package io.github.tfrancis2024lang.binday; final class Config { static final String SITE = \"$SITE\"; }" > out/gen/Config.java
"$TOOLS/aapt2" compile --dir res -o out/res.zip
"$TOOLS/aapt2" link -o out/raw.apk -I "$JAR" --manifest AndroidManifest.xml --java out/gen \
  --min-sdk-version 26 --target-sdk-version 34 --version-code "${VERSION:-1}" --version-name "1.${VERSION:-1}" out/res.zip
javac -encoding UTF-8 --release 11 -Xlint:-options -cp "$JAR" -d out/classes $(find src out/gen -name '*.java')
"$TOOLS/d8" --release --min-api 26 --lib "$JAR" --output out/dex $(find out/classes -name '*.class')
(cd out/dex && zip -q ../raw.apk classes.dex)
"$TOOLS/zipalign" -f 4 out/raw.apk out/aligned.apk
if [ -z "${KEYPASS:-}" ]; then
  export KEYPASS=throwaway KEYSTORE=out/test.p12
  keytool -genkeypair -keystore "$KEYSTORE" -storetype PKCS12 -storepass:env KEYPASS -alias bins -keyalg RSA -keysize 2048 -validity 30 -dname "CN=Test" 2>/dev/null
fi
"$TOOLS/apksigner" sign --ks "$KEYSTORE" --ks-pass env:KEYPASS --ks-key-alias bins --out out/bin-day.apk out/aligned.apk
"$TOOLS/apksigner" verify --verbose out/bin-day.apk | head -4
ls -l out/bin-day.apk
