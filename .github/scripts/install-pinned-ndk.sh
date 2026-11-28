#!/usr/bin/env bash
set -euo pipefail

cd "$1"
curl --fail --location --retry 3 --silent --show-error \
  --output ndk.zip https://dl.google.com/android/repository/android-ndk-r27d-linux.zip
printf '%s  %s\n' 22105e410cf29afcf163760cc95522b9fb981121 ndk.zip | sha1sum --check
unzip -q ndk.zip
