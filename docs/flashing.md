# Load firmware over USB

This loads any firmware, and restores a Concerto that no longer starts: one that shows nothing, or that
leaves the console to start by itself (a PAL 7800 then plays its built-in Asteroids). The loader that
answers on USB is in the chip's ROM, which a failed update does not change.

It follows the [Concerto page](https://7800.8bitdev.org/index.php/Concerto#Concerto_Firmware_Upgrading),
which is the authority.

You need a micro-USB cable that carries data, an SD card and a 7800.

## 1. Prepare the SD card

Copy the firmware to the top directory. Its name has to begin with `hbios`, and no other file's may. The
[Concerto page](https://7800.8bitdev.org/index.php/Concerto#Firmware_downloads) has the releases.

## 2. Load the loader

With the Concerto out of the console, connect it to a computer. This erases the firmware that it has.

**Windows, macOS or Linux with a screen:** install the Harmony Programming Tool, version 1.3
([Windows](https://github.com/sa666666/harmonycart/releases/download/release-1.3/HarmonyCart-1.3-win32.exe),
[macOS](https://github.com/sa666666/harmonycart/releases/download/release-1.3/HarmonyCart-1.3-macosx.dmg),
[Linux](https://github.com/sa666666/harmonycart/releases/download/release-1.3/harmonycart_1.3-1_amd64.deb)).
In its EEPROM loader section choose `eeloader_ntsc.bin` and click Download EEPROM.

**Linux with Docker, no screen needed:** the same tool, in a container. The Concerto is usually
`/dev/ttyUSB0`; `dmesg` says.

```bash
docker build -t concerto-loader loader
docker run --rm --device /dev/ttyUSB0 concerto-loader
```

It has worked when it ends with `Download Finished`. `Harmony Cart not detected` means that it found no
cartridge.

## 3. Load the firmware

1. Put the SD card in the Concerto and the Concerto in the 7800, and switch on.
2. Wait for the message that the update succeeded. Do not switch off before.
3. Do not press fire. Switch the console off and on.

## If it fails

| | |
|---|---|
| The computer does not see it | Try another cable: many only charge. Green and gold boards need a CH341 driver, purple ones FTDI, which Linux has. The Concerto page links others. |
| It is seen, but the tool gets no answer | The Concerto page says that a POKEY chip can interfere, and may have to come out for this. It did not on two cartridges tried here. |
| The console ignores the cartridge after step 2 | Try an NTSC console. In one case the loader above did not start on a PAL console, and did on an NTSC one with the same card. |
| The menu does not react to fire | Check the controller's plug. The console's Reset switch does the same as fire. |
