# References

## The Concerto

- [Concerto](https://7800.8bitdev.org/index.php/Concerto): models, firmware releases, updates, file types
- [Concerto firmware thread](https://forums.atariage.com/topic/314640-concerto-firmware-thread/) on AtariAge, where its author answers
- [Harmony Programming Tool](https://github.com/sa666666/harmonycart): the USB loader

## The console

- [7800 Software Guide](https://7800.8bitdev.org/index.php/7800_Software_Guide): Atari's own guide, corrected. Start here
- [Maria Display Structure Overview](https://7800.8bitdev.org/index.php/Maria_Display_Structure_Overview): display lists in pictures
- [Atari 7800 Color Documentation](https://7800.8bitdev.org/index.php/Atari_7800_Color_Documentation)
- [RIOT limitations and workarounds](https://7800.8bitdev.org/index.php/RIOT_limitations_and_workarounds)
- [Tutorials and guides](https://7800.8bitdev.org/index.php/7800_Tutorials_and_Guides), [historic documents](https://7800.8bitdev.org/index.php/Historic_Documents) and [disassembled games](https://7800.8bitdev.org/index.php/Assembly_Source_Code)

## Cartridges

- [The SuperGame Format](https://7800.8bitdev.org/index.php/The_SuperGame_Format)
- [Bankswitching guide](https://7800.8bitdev.org/index.php/ATARI_7800_BANKSWITCHING_GUIDE), by Eckhard Stolberg
- [A78 Header Specification](https://7800.8bitdev.org/index.php/A78_Header_Specification)

## Languages and tools

- [7800basic](https://github.com/7800-devtools/7800basic): a compiled BASIC, with `7800sign` and `7800header`
- [7800AsmDevKit](https://7800.8bitdev.org/index.php/7800AsmDevKit): assembly with [DASM](https://dasm-assembler.github.io)
- [ca65](https://cc65.github.io/doc/ca65.html): the assembler of cc65
- [llvm-mos-sdk](https://github.com/llvm-mos/llvm-mos-sdk): C and C++, used here

## Emulators

- [A7800](https://github.com/7800-devtools/a7800): the wiki's choice for developers, with MAME's [debugger](https://7800.8bitdev.org/index.php/Introduction_to_the_MAME_debugger)
- [JS7800](https://raz0red.github.io/js7800): in a browser
- [prosystem-libretro](https://github.com/libretro/prosystem-libretro): less exact, but easy to drive from a script, which is what the tests here do
- [Common emulator issues](https://7800.8bitdev.org/index.php/Common_Emulator_Development_Issues)

No emulator listed here runs the Concerto's firmware: a program that works in all of them can still fail
on the cartridge.
