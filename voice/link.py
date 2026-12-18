"""One volatile microphone + e-paper session per enabled voice switch."""
import time,sys,struct,threading,io,contextlib,zlib,queue
from pathlib import Path
BASE=Path(__file__).resolve().parent

class Link:
    def __init__(self,report):
        self.report=report
        self.audio=queue.Queue(120)
        self.lock=threading.Lock()
        self.stop=threading.Event()
        self.pending=None
        self.active=False
        self.ready=False
        self.trouble=''
        self.thread=threading.Thread(target=self.run,daemon=True)
    def submit(self,data,label):
        if len(data)!=172800:raise ValueError('frame size')
        with self.lock:
            if self.stop.is_set():raise RuntimeError('麦克风连接已停止')
            self.pending=(data,label)
            return self.active
    def cancel(self):
        with self.lock:self.pending=None
    def quit(self):
        with self.lock:
            self.pending=None
            self.stop.set()
    def run(self):
        chip=None
        try:
            from .fw import board
            from device import find_port
            port=find_port()
            if not port:raise OSError('port')
            with contextlib.redirect_stdout(io.StringIO()):
                chip=board.open_ram(port)
            self.transfer(chip._port)
        except Exception as e:
            self.trouble=type(e).__name__
        finally:
            self.ready=False
            if chip:
                try:
                    if self.active:chip._port.close() # allow the on-board guard to finish
                    else:
                        with contextlib.redirect_stdout(io.StringIO()):board.close(chip)
                except Exception:pass
            self.report('end',self.trouble)
    def transfer(self,s):
        s.baudrate=921600;s.timeout=.18;s.write_timeout=3
        if hasattr(s,'set_buffer_size'):s.set_buffer_size(rx_size=262144,tx_size=65536)
        deadline=time.monotonic()+4
        while time.monotonic()<deadline:
            if self.stop.is_set():return
            if b'INKVOICE2' in s.readline():break
        else:raise TimeoutError('boot')
        buf=bytearray()
        last=time.monotonic()
        beat=0;job=0;phase=0;muted=False;started=0
        label=''
        while True:
            now=time.monotonic()
            if self.stop.is_set() and not self.active:
                s.write(b'Q')
                return
            if self.stop.is_set() and not muted:
                s.write(b'M');muted=True
            if now-last>4:raise TimeoutError('transport')
            if now-beat>.6:s.write(b'V');beat=now
            if self.active and (now-started>260 or (phase<2 and now-started>10)):
                raise TimeoutError('page')
            if not self.active and self.ready:
                with self.lock:
                    part=self.pending
                    if part:self.active=True;self.pending=None
                if part:
                    page,label=part
                    job=(job%254)+1;phase=0
                    started=time.monotonic()
                    self.report('upload',label)
                    s.write(b'P4WX'+struct.pack('<BI',job,zlib.crc32(page))+page)
                    beat=0
            buf.extend(s.read(max(652,min(65536,s.in_waiting))))
            while len(buf)>=652:
                pos=buf.find(b'INKA')
                if pos<0:del buf[:-3];break
                del buf[:pos]
                if len(buf)<652:break
                if zlib.crc32(buf[:648])!=struct.unpack_from('<I',buf,648)[0]:
                    del buf[:4];continue
                idx,ident,st=struct.unpack_from('<HBB',buf,4)
                last=time.monotonic()
                if not self.ready:
                    self.ready=True
                    self.report('active',None)
                if self.active and ident==job and st!=phase:
                    phase=st
                    if st==2:self.report('checked',label)
                    if st==3:self.report('refresh',label)
                    if st in (4,5,6,7):
                        self.active=False
                        self.report('finish',(label,st))
                if not self.stop.is_set():
                    if self.audio.full():
                        try:self.audio.get_nowait()
                        except queue.Empty:pass
                    self.audio.put_nowait(bytes(buf[8:648]))
                del buf[:652]
