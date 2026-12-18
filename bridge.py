"""Receive a 4-bpp frame over stdin and run one P4 RAM job. Never write flash."""
import contextlib, hashlib, io, struct, sys, time, zlib
from pathlib import Path
import esptool
from esptool.targets.esp32p4 import ESP32P4ROM
from esptool.bin_image import LoadFirmwareImage
from device import find_port

BASE = Path(__file__).resolve().parent
SIZE = 480 * 720 // 2
VALID = {i*16+j for i in [0,1,2,3,5,6] for j in [0,1,2,3,5,6]}

def prepare(frame):
    if len(frame)!=SIZE or not set(frame)<=VALID:
        raise ValueError("Invalid page")
    raw=(BASE/'epd.ram.bin').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=(BASE/'epd.sha256').read_text().strip():
        raise ValueError("Invalid RAM firmware hash")
    image=LoadFirmwareImage('esp32p4',raw)
    limits=[(0x30100000,0x30102000),(0x4ff00000,0x4ff2bbd0),(0x4ff40000,0x4ffa0000)]
    if not all(any(lo<=s.addr and s.addr+len(s.data)<=hi for lo,hi in limits) for s in image.segments):
        raise ValueError("Non-RAM segment")
    if not any(s.addr<=image.entrypoint<s.addr+len(s.data) for s in image.segments[:-1]):
        raise ValueError("Invalid entry")
    slot=image.segments[-1]
    if slot.addr!=0x4ff40000 or len(slot.data)!=SIZE+12 or slot.data[:8]!=b'INKP4V01':
        raise ValueError("Page slot missing")
    for s in image.segments:
        s.name='' # esptool 5.7: input segments lack ELF section names
    if image.save(None)!=raw:
        raise ValueError("Unexpected RAM format")
    slot.data=b'INKP4V01'+struct.pack('<I',zlib.crc32(frame))+frame
    data=image.save(None)
    check=LoadFirmwareImage('esp32p4',data)
    if (check.checksum!=check.calculate_checksum() or check.segments[-1].data!=slot.data or
        check.entrypoint!=image.entrypoint or hashlib.sha256(data[:-32]).digest()!=data[-32:]):
        raise ValueError("Unexpected serialization")
    return data

def push(frame):
    data=prepare(frame)
    port=find_port()
    if not port:
        raise OSError('PORT_MISSING')
    log=BASE/'logs'/time.strftime('%Y%m%d-%H%M%S.log')
    log.parent.mkdir(exist_ok=True)
    print('CONNECT',port,flush=True)
    quiet=io.StringIO()
    with contextlib.redirect_stdout(quiet):
        board=ESP32P4ROM(port,115200)
    s=board._port
    running=done=checked=False
    result=1
    try:
        with contextlib.redirect_stdout(quiet):
            board.connect(attempts=2)
            if board.get_chip_revision()!=103:
                raise OSError('Wrong chip revision')
            board.change_baud(921600)
            esptool.load_ram(board,data)
            running=True
        s.baudrate=115200
        s.timeout=.3
        deadline=time.monotonic()+260
        with log.open('w',encoding='utf-8') as f:
            while time.monotonic()<deadline:
                line=s.readline().decode('ascii','replace').strip()
                if not line:continue
                if line.startswith(('EPD','BUSY','RST')):
                    print(line,flush=True)
                    f.write(line+'\n')
                    f.flush()
                if 'EPD FRAME OK' in line:checked=True
                if 'EPD BUSY VERIFIED' in line:result=0
                if 'EPD UNCONFIRMED' in line:result=2
                if 'EPD END' in line:
                    done=True
                    break
                if 'panic' in line or 'abort()' in line:break
    finally:
        try:
            if done or not running:
                with contextlib.redirect_stdout(quiet):board.hard_reset()
        finally:s.close()
    if not done or not checked:
        return 1
    return result

if __name__=='__main__':
    try:
        sys.exit(push(sys.stdin.buffer.read(SIZE+1)))
    except Exception as exc:
        print('ERROR',type(exc).__name__,str(exc),flush=True)
        sys.exit(1)
