/* SuperGame bank. $40-$FF is RAM, below it MARIA and TIA registers. $1800-$203F
   holds the display lists; $2040-$21FF mirrors zero page and stack; $2200-$22FF
   outlives a restart. */
__rc0 = 0x40;
INCLUDE imag-regs.ld
__stack = 0x2800;
MEMORY {
  zp : ORIGIN = __rc31 + 1, LENGTH = 0x100 - (__rc31 + 1)
  ram (w) : ORIGIN = 0x2300, LENGTH = 0x500
  rom : ORIGIN = 0xC000, LENGTH = 0x3E00
  footer : ORIGIN = 0xFE00, LENGTH = 0x200
}
REGION_ALIAS("c_writeable", ram)
REGION_ALIAS("c_readonly", rom)
SECTIONS {
  INCLUDE c.ld
  /* The bank's own page, which build.py fills, signature, region byte, hash start page and format,
     vectors. */
  .footer 0xFE00 : {
    FILL(0xFFFFFFFF)
    . = 0xFFF8;
    BYTE(0xFF) BYTE(0xC7)
    SHORT(on_nmi) SHORT(_start) SHORT(on_break)
  } >footer
}
OUTPUT_FORMAT { FULL(rom) FULL(footer) }
