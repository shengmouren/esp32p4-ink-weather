from pathlib import Path
# ESP-IDF 6.1.1 on P4-ECO2: leave space for mandatory init sections
# in lower internal SRAM. Link regular read-only data into upper DRAM.
path = Path("build/esp-idf/esp_system/ld/sections.ld")
s = path.read_text()
pattern = "*(.rodata .rodata.* .sdata2 .sdata2.* .srodata .srodata.*)"
if s.count(pattern) == 2 and ".dram1.data" in s:
    s = s.replace(pattern, "/* Move constants into .dram1.data for RAM execution. */", 1)
    path.write_text(s)
elif "Move constants into" not in s:
    raise RuntimeError("Unexpected RAM layout")
for block in ("*(.data .data.*)", "*(.dram1 .dram1.*)"):
    if s.count(block)==2:
        s=s.replace(block, "/* use upper RAM for data */",1)
path.write_text(s)

point="_bss_start_high = ABSOLUTE(.);"
if point not in s:raise RuntimeError("Missing high bss")
if "*(.voiceimg)" not in s:
    path.write_text(s.replace(point,point+"\n    *(.voiceimg)"))
