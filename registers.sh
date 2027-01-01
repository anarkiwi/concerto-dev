#!/bin/sh
# Writes roms/a7800.h, the console's and POKEY's numbers, from retrochipmap; --check compares it.
set -eu
registers=
for name in INPT4 SWCHA SWCHB BACKGRND WSYNC MSTAT DPPH DPPL CHARBASE CTRL; do
  registers="$registers $name=A7800_$name"
done
# shellcheck disable=SC2086
python3 -m retrochipmap.export atari7800 --format c --chip pokey@0 --output roms/a7800.h "$@" \
  $registers SWCHA_RIGHT SWCHA_LEFT SWCHA_DOWN SWCHA_UP SWCHB_RESET SWCHB_SELECT \
  MSTAT_VBLANK CTRL_DMA_ON CTRL_DMA_OFF CTRL_WIDE_CHARACTERS \
  POKEY_AUDF1 POKEY_AUDC1 POKEY_AUDCTL POKEY_SKCTL POKEY_AUDC_PURE=POKEY_PURE \
  POKEY_SKCTL_RESET=SKCTL_RESET POKEY_SKCTL_RUN=SKCTL_RUN
