#!/bin/sh
# Installs what the cartridges and tests need in build/tools: llvm-mos, 7800sign, the ProSystem
# core and the Concerto's firmware 0.98, each from its own site.
set -eu
SDK=v23.5.0
SIGN=2e6c7df3c1f2b3ff6cf086be2ce65dcaec4d97bd
PROSYSTEM=8a88014287c7a01cd568067e5a557d0a2b2a051f
FIRMWARE=5e81eb3487d492ade5494a2d8e24506eed148ec7197440032e81590ace0ead46
github=https://github.com
get="curl -fsSL --retry 5"
mkdir -p "$(dirname "$0")/build/tools"
cd "$(dirname "$0")/build/tools"
test -d llvm-mos || $get "$github/llvm-mos/llvm-mos-sdk/releases/download/$SDK/llvm-mos-linux.tar.xz" | tar xJ
$get "https://raw.githubusercontent.com/7800-devtools/7800basic/$SIGN/7800sign.c" -o 7800sign.c
cc -O2 -w -o 7800sign 7800sign.c
test -d prosystem || git clone -q "$github/libretro/prosystem-libretro" prosystem
git -C prosystem checkout -q "$PROSYSTEM"
make -s -C prosystem -j2
$get https://7800.8bitdev.org/images/1/15/Hbios_concerto_0.98.zip -o firmware.zip
python3 -c 'import zipfile; z = zipfile.ZipFile("firmware.zip"); open("hbios_concerto_0.98.bin", "wb").write(z.read(z.namelist()[0]))'
echo "$FIRMWARE  hbios_concerto_0.98.bin" | sha256sum -c --quiet
