from pathlib import Path

# Reserve an isolated 172812-byte section in the P4's upper internal RAM.
path = Path("build/esp-idf/esp_system/ld/sections.ld")
ld = path.read_text()
point = "_data_start_high = ABSOLUTE(.);"
if ld.count(point) != 1:
    raise RuntimeError("Unexpected P4 memory map")
if "KEEP(*(.inkpage))" not in ld:
    path.write_text(ld.replace(point,point+"\n    KEEP(*(.inkpage))"))
