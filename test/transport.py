"""Verify row boundaries and ESP RAM transport on this PC without opening COM."""
from pathlib import Path
import os,subprocess,sys
import numpy as np
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import art
esp=Path(sys.executable)
code="""
import sys,zlib,struct,bridge
from esptool.bin_image import LoadFirmwareImage
payload=sys.stdin.buffer.read()
for bad in [b'',b'X'*172800,payload[:-1]]:
    try:bridge.prepare(bad)
    except ValueError:pass
    else:raise AssertionError('bad input accepted')
blob=bridge.prepare(payload)
img=LoadFirmwareImage('esp32p4',blob)
slot=img.segments[-1]
assert slot.addr==0x4ff40000
assert slot.data[:8]==b'INKP4V01'
assert struct.unpack('<I',slot.data[8:12])[0]==zlib.crc32(slot.data[12:])
sys.stdout.buffer.write(slot.data[12:])
"""
def packed_test(im):
    b=subprocess.check_output([str(esp),'-B','-c',code],input=art.pack(im),cwd=root)
    assert len(b)==480*360
    for y in range(480):
        strip=b[y*360:y*360+360]
        row=bytes(c for i in strip for c in (i>>4,i&15))
        assert row==im.crop((0,y,720,y+1)).tobytes(),y

yy,xx=np.indices((480,720))
raster=np.array(art.CODES,dtype=np.uint8)[(xx//19+yy*3+yy//39)%6]
packed_test(art.indexed(raster.tobytes()))
packed_test(art.photo(art.load_photo(root/'北京横屏预览.png'),fit=1))
print('Verified 480 x 360 bytes, 2 pages. All pixels match previews after ESP32-P4 RAM serialisation.')
