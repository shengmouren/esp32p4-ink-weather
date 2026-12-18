"""Send page bytes via a separate Python process. No image files are written."""
from pathlib import Path
import os, sys, subprocess, time
from art import pack
BASE=Path(__file__).resolve().parent
from device import find_port
PYTHON=Path(sys.executable).with_name('python.exe')

def send(page,rotate=False,mirror=False,report=print):
    if not find_port():raise RuntimeError('请连接 USB 数据线并用 device.py 绑定果云 P4')
    frame=pack(page,rotate,mirror)
    (BASE/'tmp').mkdir(exist_ok=True)
    env=dict(os.environ,PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',TEMP=str(BASE/'tmp'),TMP=str(BASE/'tmp'))
    with subprocess.Popen([str(PYTHON),'-B',str(BASE/'bridge.py')],
          stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
          cwd=BASE,env=env,creationflags=subprocess.CREATE_NO_WINDOW) as p:
        p.stdin.write(frame)
        p.stdin.close()
        lines=[]
        for line in p.stdout:
            s=line.decode('utf8','replace').strip()
            lines.append(s)
            report(s)
        status=p.wait()
    if status not in (0,2) or 'EPD END' not in lines:
        if any('EPD FAIL' in s for s in lines):raise RuntimeError('屏幕未就绪，请核对接线和刷新日志')
        if any('EPD refreshing' in s for s in lines):raise RuntimeError('未收到结束信号，请保持供电并检查屏幕')
        raise RuntimeError('发送失败，请关闭占用串口的程序并检查 USB 连接')
    return status
