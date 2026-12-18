"""纸景 • a local six-ink desktop for the GOOUUU P4."""
from pathlib import Path
import json, os, queue, sys, threading, time, traceback
from datetime import datetime
BASE=Path(__file__).resolve().parent
os.chdir(BASE)
(BASE/'tmp').mkdir(exist_ok=True)
(BASE/'logs').mkdir(exist_ok=True)
os.environ['TMP']=os.environ['TEMP']=str(BASE/'tmp')
sys.dont_write_bytecode=True
from PyQt5.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QFrame, QLabel,
    QLineEdit,QPushButton,QComboBox,QCheckBox,QStackedWidget,QProgressBar,
    QSlider,QFileDialog,QSizePolicy,QGraphicsDropShadowEffect,QButtonGroup,QMessageBox)
from PyQt5.QtGui import QImage,QColor,QIcon,QPixmap,QPainter,QPen,QFont
from PyQt5.QtCore import Qt,QTimer,QSize,QLockFile,QRectF
from PyQt5.QtSvg import QSvgRenderer
import art, weather, send

TEAL='#09634f'
INK='#192e29'
SVG={
'mic':'<rect x="9" y="2" width="6" height="13" rx="3"/><path d="M5 10v1a7 7 0 0 0 14 0v-1M12 18v4M9 22h6"/>',
'logo':'<rect width="24" height="24" rx="6" fill="#09634f" stroke="none"/><circle cx="16" cy="7.6" r="3" fill="#ffda62" stroke="none"/><path d="m4 15 5-6 4.4 5.4 2-2 4.6 4.7H4Z" fill="white" stroke="none"/>',
'cloud':'<path d="M7 19h11a4 4 0 0 0 0-8 6 6 0 0 0-11.8.4A3.9 3.9 0 0 0 7 19Z"/><path d="M3 4l1 1M9 2v1M2 10h1M6 9a3.5 3.5 0 0 1 4-3"/>',
'pic':'<rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="9" cy="9" r="1.6"/><path d="m4 18 5-5 3 3 4-5 5 6"/>',
'search':'<circle cx="10" cy="10" r="6.6"/><path d="m15 15 6 6"/>',
'send':'<path d="M3 11 21 3l-6 18-4-7Z M11 14 21 3"/>',
'rotate':'<path d="M20 8a8.5 8.5 0 1 0 .2 7M20 3v6h-6"/>',
'mirror':'<path d="M12 3v18M3 6l5 4v9l-5-3zM21 6l-5 4v9l5-3z"/>',
'plus':'<path d="M5 12h14M12 5v14"/>',
'zoom':'<path d="M3 9V3h6M15 3h6v6M21 15v6h-6M9 21H3v-6"/>',
'reload':'<path d="M21 5v5h-5M3 19v-5h5M4 9a8.4 8.4 0 0 1 16-1M20 15a8.4 8.4 0 0 1-16 1"/>',
'dot':'<circle cx="12" cy="12" r="6" fill="currentColor" stroke="none"/>',
'empty':'<rect x="2" y="4" width="20" height="16" rx="3"/><path d="M4 17l6-6 4 4 2-2 5 5"/><circle cx="16" cy="9" r="1.5"/>'
}
def icon(name,c=TEAL):
    svg=('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="'+c+'" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'+SVG[name].replace('currentColor',c)+'</svg>')
    px=QPixmap(96,96);px.fill(Qt.transparent)
    paint=QPainter(px);QSvgRenderer(svg.encode()).render(paint);paint.end()
    return QIcon(px)
def row(parent=None,gap=8):
    b=QHBoxLayout(parent);b.setSpacing(gap);b.setContentsMargins(0,0,0,0);return b
def col(parent=None,gap=8):
    b=QVBoxLayout(parent);b.setSpacing(gap);b.setContentsMargins(0,0,0,0);return b
def lab(s,name=''):
    l=QLabel(s);l.setObjectName(name);l.setTextFormat(Qt.PlainText);return l
def btn(s,ico='',name='normal',tip=''):
    b=QPushButton(s);b.setObjectName(name)
    if ico:b.setIcon(icon(ico,'white' if name=='action' else TEAL));b.setIconSize(QSize(19,19))
    if tip:b.setToolTip(tip)
    b.setCursor(Qt.PointingHandCursor)
    return b
def picture(im):
    a=im.convert('RGB')
    return QPixmap.fromImage(QImage(a.tobytes(),a.width,a.height,a.width*3,QImage.Format_RGB888).copy())
def box(name):
    f=QFrame();f.setObjectName(name);return f
class Stage(QWidget):
    def __init__(self):
        super().__init__()
        self.pix=None
        self.setMinimumSize(425,300)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)
    def set(self,im):
        self.pix=picture(im) if im else None
        self.update()
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        w,h=self.width(),self.height()
        p.setPen(Qt.NoPen);p.setBrush(QColor('#e9efea'));p.drawRoundedRect(self.rect(),16,16)
        p.setPen(QPen(QColor('#cfdbd3'),1.4))
        for a in range(12,w-4,17):
            for b in range(12,h-4,17):p.drawPoint(a,b)
        pw=int(min(w-76,(h-74)*1.5,960))
        ph=round(pw/1.5)
        r=QRectF(round((w-pw)*.5),round((h-ph)*.5)-1,pw,ph)
        p.setPen(Qt.NoPen)
        for pad in range(18,8,-1):
            p.setBrush(QColor(15,49,32,6))
            p.drawRoundedRect(r.adjusted(-pad,-pad,pad,pad).translated(1,6),pad,pad)
        p.setBrush(QColor('#1a2826'));p.drawRoundedRect(r.adjusted(-10,-10,10,10),11,11)
        p.setBrush(QColor('#fffff9'));p.drawRect(r)
        if self.pix:
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawPixmap(r,self.pix,QRectF(self.pix.rect()))
        else:
            p.setPen(QColor('#547568'));p.setFont(QFont('Microsoft YaHei UI',12))
            p.drawText(r,Qt.AlignCenter,'等待画面')
        p.end()

STYLE="""
QWidget { color: #192e29; font-family: "Microsoft YaHei UI"; font-size:14px; }
QWidget#shell { background:#f5f7f4; }
QFrame#header {background:white; border-bottom:1px solid #dfE6df;}
QFrame#panel {background:white; border:1px solid #e1e6df; border-radius:18px;}
QLabel#title {font-weight:700; font-size:22px; letter-spacing:1px;}
QLabel#head {font-size:17px; font-weight:700;}
QLabel#tag {color:#6b8177; font-size:13px;}
QLabel#caption {font-size:13px; font-weight:600; color:#476057;}
QLabel#small {font-size:12px; color:#688076;}
QLabel#small2 {font-size:12px; color:#547064;}
QLabel#port {font-size:13px; font-weight:600; background:#e2f5e9; color:#08684a; border-radius:15px; padding:6px 14px;}
QLabel#large {font-size:26px; font-weight:700; color:#164b3c;}
QLabel#busy {font-size:13px; font-weight:600; color:#176750;}
QFrame#tabs {background:#edf2ef; border:0; border-radius:12px;}
QFrame#info {background:#f1f6f2; border-radius:12px;}
QFrame#divider {background:#e4ebe6;}
QLineEdit, QComboBox {background:#fbfcfb; border:1px solid #d7e1d9; border-radius:9px; padding:7px 10px; min-height:23px;}
QLineEdit:focus, QComboBox:focus{border:1px solid #098063; background:white;}
QComboBox::drop-down {border:0;subcontrol-position:center right;width:27px;}
QComboBox::down-arrow {image:url(down.svg);width:13px;height:9px;}
QComboBox QAbstractItemView{background:white; selection-background-color:#ceebdb; selection-color:#133d31; outline:none;}
QPushButton {font-weight:600; color:#265449; border-radius:9px; padding:6px 11px; min-height:24px; border:1px solid #dbe3df; background:white;}
QPushButton:hover {background:#edf7f0;border-color:#acd1bf;}
QPushButton:pressed {background:#c4e6d5;}
QPushButton#tab {border:none; background:transparent; color:#71837a; min-height:26px;}
QPushButton#tab:checked {background:white;color:#075f4b;}
QPushButton#action {background:#08634f; color:white; border:none; font-size:15px; min-height:33px; border-radius:11px;}
QPushButton#action:hover {background:#087d60;}
QPushButton#action:pressed {background:#004838;}
QPushButton#action:disabled {background:#a5b8af;color:#fafbfa;}
QPushButton#tool {padding:3px 9px; font-size:13px;}
QPushButton#choose {border:1px dashed #86b09e;background:#f2f8f4;color:#166b53;padding:13px;}
QPushButton#choose:hover{background:#e4f3eb;}
QPushButton#plain {font-size:13px; padding:1px 4px;border:none;color:#09634f;background:transparent;}
QPushButton#plain:hover {background:#e2f3eb;}
QProgressBar {background:#e5eee8;border:none;border-radius:3px;max-height:6px;}
QProgressBar::chunk {background:#18a07b;border-radius:3px;}
QSlider::groove:horizontal {height:5px;background:#dce8e1;border-radius:2px;}
QSlider::sub-page:horizontal {background:#178166;border-radius:2px;}
QSlider::handle:horizontal{background:#09634f;width:14px;margin:-5px 0;border-radius:7px;}
QCheckBox{spacing:8px;font-size:13px;}
QCheckBox::indicator {width:16px;height:16px;}
QToolTip {background:white;color:#164b3c;padding:5px;}
"""

class Window(QWidget):
    def __init__(self,online=True):
        super().__init__()
        self.setObjectName('shell');self.setWindowTitle('纸景  ·  六色墨水屏');self.setWindowIcon(icon('logo'))
        self.cfgpath=BASE/'settings.json';self.state_log=BASE/'logs'/'voice-state.log'
        try:self.cfg=json.loads(self.cfgpath.read_text('utf8'))
        except Exception:self.cfg={}
        self.q=queue.Queue()
        self.voice_engine=None;self.voice_task=None;self.link=None;self.request_id=0
        self.ink_busy=False;self.ink_queued=None;self.ink_start=None;self.ink_label=''
        self.voice_generation=0;self.voice_pending=False;self.voice_listening=False
        self.voice_shutdown=False
        self.place=weather.nmc.best(self.cfg.get('place',weather.SHANGHAI))
        self.ready=[None,None];self.data=None;self.source=None;self.turns=0
        self.sending=False;self.loading=False;self.port=None;self.tab=0;self.auto_run=False
        self.weather_at=0;self.last_report=None;self.filepath=None;self.dirty=False
        self.setAcceptDrops(True)
        avail=QApplication.primaryScreen().availableGeometry()
        self.resize(min(1220,avail.width()-36),min(804,avail.height()-49))
        outer=col(self,0)
        top=box('header');head=row(top,12);head.setContentsMargins(30,16,30,16)
        logo=lab('');logo.setPixmap(icon('logo').pixmap(40,40))
        head.addWidget(logo);head.addWidget(lab('纸景','title'));head.addWidget(lab('   /    六色墨水屏工作台','tag'))
        head.addStretch()
        self.voice_note=lab('试说「查询北京天气」','tag')
        self.voice_note.setMinimumWidth(0);self.voice_note.setSizePolicy(QSizePolicy.Preferred,QSizePolicy.Preferred)
        head.addWidget(self.voice_note)
        self.meter=QProgressBar();self.meter.setTextVisible(False);self.meter.setFixedWidth(48);self.meter.hide();head.addWidget(self.meter)
        self.voice_btn=btn(' 语音查天气','mic','normal','仅使用 P4 外接麦克风。语音在电脑离线识别，查询地名和天气需联网。')
        self.voice_btn.setCheckable(True)
        self.voice_btn.setStyleSheet('QPushButton:checked{background:#d6f4e1;color:#09634f;border:1px solid #7cc2a8;}')
        self.voice_btn.toggled.connect(self.voice_toggle);head.addWidget(self.voice_btn)
        self.porttag=lab('正在检测 USB','port');head.addWidget(self.porttag)
        outer.addWidget(top)
        body=row(gap=20);body.setContentsMargins(24,23,24,24);outer.addLayout(body,1)
        sidebar=box('panel');sidebar.setFixedWidth(320)
        left=col(sidebar,12);left.setContentsMargins(21,21,21,21);body.addWidget(sidebar)
        self.left=left
        tb=box('tabs');t=row(tb,5);t.setContentsMargins(4,4,4,4);left.addWidget(tb)
        self.group=QButtonGroup(self)
        for i,(name,ic) in enumerate([(' 天气','cloud'),(' 图片','pic')]):
            b=btn(name,ic,'tab');b.setCheckable(True);self.group.addButton(b,i);t.addWidget(b)
            b.clicked.connect(lambda _,i=i:self.switch(i))
        self.group.button(0).setChecked(True)
        self.pages=QStackedWidget()
        left.addWidget(self.pages,1)
        page=QWidget();v=col(page,10);self.pages.addWidget(page)
        v.addSpacing(5);v.addWidget(lab('选择地点','head'))
        search=row()
        self.city=QLineEdit(self.place['name']);self.city.setPlaceholderText('输入城市或区县');self.city.setMaxLength(50)
        self.city.setClearButtonEnabled(True)
        self.city.returnPressed.connect(self.query)
        search.addWidget(self.city,1)
        self.queryBtn=btn('','search','action','查询天气  ·  Enter');self.queryBtn.setStyleSheet("min-height:24px;padding:4px;");self.queryBtn.setFixedSize(42,39)
        self.queryBtn.clicked.connect(self.query);search.addWidget(self.queryBtn)
        v.addLayout(search)
        self.places=QComboBox();self.places.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.places.setMinimumContentsLength(8)
        self.places.addItem(weather.address(self.place),self.place)
        self.places.activated.connect(self.chosen)
        v.addWidget(self.places)
        v.addSpacing(4)
        info=box('info');wx=col(info,5);wx.setContentsMargins(14,12,14,13)
        a=row();a.addWidget(lab('当地天气','caption'));a.addStretch()
        self.again=btn(' 更新','reload','plain');self.again.clicked.connect(self.query);a.addWidget(self.again);wx.addLayout(a)
        self.temp=lab('—','large');wx.addWidget(self.temp)
        self.now=lab('输入地点后按回车','small2');wx.addWidget(self.now)
        v.addWidget(info)
        self.auto=QCheckBox('每小时更新并发送天气');v.addWidget(self.auto)
        self.auto.setToolTip('仅在窗口运行且停留在天气页时生效，默认关闭')
        self.auto.toggled.connect(self.schedule)
        self.auto_timer=QTimer(self);self.auto_timer.setInterval(3600000);self.auto_timer.timeout.connect(self.tick)
        credit=QLabel('<a style="color:#567268;text-decoration:none" href="https://www.nmc.cn/">中央气象台</a>  ·  <a style="color:#567268;text-decoration:none" href="https://open-meteo.com/">Open-Meteo</a>  /  GeoNames')
        credit.setObjectName('small');credit.setOpenExternalLinks(True);v.addWidget(credit)
        self.city.textEdited.connect(self.edit_city)
        v.addStretch()
        pp=QWidget();self.pages.addWidget(pp);u=col(pp,9);u.addSpacing(5)
        u.addWidget(lab('本地图片','head'))
        self.choose=btn(' 选择图片','plus','choose');self.choose.clicked.connect(self.pick);u.addWidget(self.choose)
        self.filename=lab('也可拖入 JPG、PNG、WebP 或 BMP','small')
        self.filename.setMinimumWidth(0);self.filename.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        u.addWidget(self.filename)
        u.addWidget(lab('构图','caption'));line=row()
        self.fit=QComboBox();self.fit.addItems(['完整显示 · 留白','铺满屏幕 · 居中裁切']);line.addWidget(self.fit,1)
        self.turn=btn(' 90°','rotate','normal','顺时针旋转照片');self.turn.clicked.connect(self.turn_pic);line.addWidget(self.turn)
        u.addLayout(line);u.addWidget(lab('色彩','caption'))
        self.mode=QComboBox();self.mode.addItems(['六色照片 · 误差扩散','六色色块 · 适合插画','黑白 · 适合文字'])
        u.addWidget(self.mode)
        sl=row();sl.addWidget(lab('亮度','caption'));sl.addStretch()
        self.lval=lab('100%','caption');sl.addWidget(self.lval);u.addLayout(sl)
        self.light=QSlider(Qt.Horizontal);self.light.setRange(50,170);self.light.setValue(100);u.addWidget(self.light)
        self.preview_timer=QTimer(self);self.preview_timer.setSingleShot(True);self.preview_timer.timeout.connect(self.rephoto)
        self.light.valueChanged.connect(self.slider)
        self.mode.currentIndexChanged.connect(self.rephoto);self.fit.currentIndexChanged.connect(self.rephoto)
        u.addWidget(lab('图片仅在本机转换，通过 USB 发送。','small'));u.addStretch()
        line=box('divider');line.setFixedHeight(1);left.addWidget(line)
        self.status=lab('准备就绪','busy');self.status.setWordWrap(True);self.status.setMinimumHeight(40)
        self.status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);left.addWidget(self.status)
        self.progress=QProgressBar();self.progress.setTextVisible(False);self.progress.hide();left.addWidget(self.progress)
        self.pushbtn=btn(' 发送到墨水屏','send','action');self.pushbtn.clicked.connect(self.push);left.addWidget(self.pushbtn)
        tip=lab('全屏刷新约 1 分钟，期间请勿断电','small');tip.setAlignment(Qt.AlignCenter);left.addWidget(tip)
        preview=box('panel');v=col(preview,17);v.setContentsMargins(22,18,22,17);body.addWidget(preview,1)
        opts=row()
        opts.addWidget(lab('墨水屏预览','head'));opts.addStretch()
        self.rotate=btn(' 180°','rotate','tool','校准实物屏幕方向，重新发送后生效')
        self.mirror=btn(' 镜像','mirror','tool','左右镜像校准，重新发送后生效')
        for key,b in (('rotate',self.rotate),('mirror',self.mirror)):
            b.setCheckable(True);b.setChecked(bool(self.cfg.get(key)))
            b.setStyleSheet('QPushButton:checked{background:#c6ebd9;border-color:#4f987b;}')
            b.clicked.connect(self.orient);opts.addWidget(b)
        big=btn('','zoom','tool','按原分辨率查看');big.clicked.connect(self.zoom);opts.addWidget(big)
        v.addLayout(opts);self.stage=Stage();v.addWidget(self.stage,1)
        bot=row(gap=6)
        for r,g,b in art.RGB:
            dot=lab('');dot.setFixedSize(15,15)
            dot.setStyleSheet('background:rgb(%d,%d,%d);border:1px solid %s;border-radius:7px;'%(r,g,b,'#ced7d1' if r==255 and b>200 else 'transparent'))
            bot.addWidget(dot)
        bot.addWidget(lab('  六色模拟','small'));bot.addStretch();bot.addWidget(lab('3.7″   /   720 × 480 px   /   E6','small2'));v.addLayout(bot)
        self.poll=QTimer(self);self.poll.setInterval(120);self.poll.timeout.connect(self.polling);self.poll.start()
        self.device_timer=QTimer(self);self.device_timer.setInterval(3000);self.device_timer.timeout.connect(self.rescan);self.device_timer.start()
        self.rescan();self.enable()
        if online:self.fetch(place=self.place)

    def message(self,msg,warn=False):
        self.status.setText(msg);self.status.setStyleSheet('color:'+('#b04224' if warn else TEAL))
    def save(self):
        self.cfg.update(place=self.place,rotate=self.rotate.isChecked(),mirror=self.mirror.isChecked())
        tmp=self.cfgpath.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.cfg,ensure_ascii=False,indent=2),'utf8');tmp.replace(self.cfgpath)
    def rescan(self):
        try:self.port=send.find_port()
        except OSError:self.port=None
        if self.port:
            self.porttag.setText('●   果云 P4    ·    '+self.port);self.porttag.setStyleSheet('')
        else:
            self.porttag.setText('○   USB 未连接或未绑定');self.porttag.setStyleSheet('background:#f3ede1;color:#83561c')
        self.enable()
    def voice_toggle(self,enabled):
        self.voice_pending=False
        if not enabled:
            self.voice_btn.setText(' 语音查天气')
            self.voice_note.setText('试说「查询北京天气」')
            self.meter.hide()
            self.voice_listening=False
            self.ink_queued=None
            if self.link:
                self.link.quit()
                if self.ink_busy:self.voice_note.setText('语音已关 · 等待刷屏结束')
        else:
            from voice.link import Link
            self.voice_generation+=1
            token=self.voice_generation
            self.voice_btn.setText(' 关闭语音')
            self.voice_note.setText('连接 P4 麦克风…')
            self.meter.setValue(0);self.meter.show()
            def report(event,value):
                self.q.put(('mic',(token,event,value)))
            link=Link(report)
            self.link=link
            link.thread.start()
            def work():
                try:
                    from voice.engine import Speech
                    if self.voice_engine is None:self.voice_engine=Speech()
                    if not link.stop.is_set():self.voice_engine.run(link,report)
                except Exception as exc:
                    report('fail',type(exc).__name__)
            self.voice_task=threading.Thread(target=work,daemon=True)
            self.voice_task.start()
        self.enable()
    def voice_event(self,token,evt,val):
        if token!=self.voice_generation:return
        if evt in ('active','listening','city','upload','checked','refresh','finish','end','fail'):
            # Operational state only. No recognition text, city or audio.
            try:
                with self.state_log.open('a',encoding='utf8') as f:
                    extra=str(val[1]) if evt=='finish' else ''
                    print(time.strftime('%Y-%m-%d %H:%M:%S'),evt,extra,file=f)
            except OSError:pass
        if evt=='end':
            was_on=self.voice_btn.isChecked()
            self.ink_busy=False;self.ink_queued=None;self.link=None
            if self.voice_shutdown:QTimer.singleShot(0,self.close)
            self.progress.hide();self.voice_btn.setChecked(False)
            self.voice_note.setText('试说「查询北京天气」')
            self.enable()
            if was_on:self.message('语音连接中断，请检查串口再开启',True)
            return
        if evt=='finish':
            label,phase=val
            self.ink_busy=False
            self.progress.hide();self.enable()
            if phase==5:self.message(label+' · 已收到刷新反馈')
            elif phase==4:self.message(label+' · 已下发，未收到 BUSY 反馈，请看实屏')
            else:self.message(label+' · 发送失败，请检查屏幕接线',True)
            return
        if evt in ('upload','checked','refresh'):
            self.ink_busy=True
            self.ink_queued=None
            self.ink_label=val;self.progress.show()
            self.ink_start=time.monotonic() if evt=='refresh' else None
            self.progress.setValue({'upload':6,'checked':12,'refresh':20}[evt])
            self.message(val+{'upload':' · 自动传图中','checked':' · 板端校验通过','refresh':' · 正在刷新，请勿断电'}[evt])
            self.enable()
            return
        if not self.voice_btn.isChecked():return
        if evt=='active':self.enable()
        elif evt=='listening':
            self.voice_listening=True
            self.voice_note.setText('正在聆听 · 说「查询北京天气」')
        elif evt=='level':self.meter.setValue(val)
        elif evt=='decode':self.voice_note.setText('正在识别口令…')
        elif evt=='miss':self.voice_note.setText('没有听清 · 请说「查询北京天气」')
        elif evt=='repeat':self.voice_note.setText('已收到 '+val+' · 继续聆听')
        elif evt=='fail':
            self.voice_btn.setChecked(False)
            self.message('语音引擎异常，请重新开启',True)
        elif evt=='city':
            if self.tab:return
            self.city.setText(val);self.city.clearFocus()
            self.voice_note.setText('已听到 '+val+' · 正在查询')
            self.fetch(query=val,spoken=True)
    def send_online(self):
        if not self.link or self.link.stop.is_set() or not self.link.ready:
            self.message('语音正在连接，请稍等',True)
            return
        name=self.place['name']
        raw=art.pack(self.ready[0],self.rotate.isChecked(),self.mirror.isChecked())
        try:queued=self.link.submit(raw,name)
        except RuntimeError:
            self.message('串口已断开，请重试',True);return
        if queued:
            self.ink_queued=name
            self.message(name+' · 上一张刷新结束后自动发送')
        else:
            self.ink_busy=True;self.ink_label=name;self.ink_start=None
            self.message(name+' · 即将自动发送')
        self.enable()
    def voice_progress(self):
        if self.voice_shutdown:
            self.message('已停止语音。刷新结束后自动关闭。')
            return
        if self.ink_busy and self.ink_start is not None:
            seconds=int(time.monotonic()-self.ink_start)
            self.progress.setValue(min(98,20+int(seconds*1.3)))
            if self.ink_queued:
                self.message(f'{self.ink_label}刷新中，约 {max(1,61-seconds)} 秒后自动发送{self.ink_queued}')
            elif not self.loading and not self.dirty:
                self.message(f'{self.ink_label}已下发 · 等待刷新 {seconds} 秒，请勿断电')
    def enable(self):
        self.voice_btn.setEnabled(self.voice_btn.isChecked() or bool(self.port and self.tab==0 and not self.sending and not self.link))
        self.pushbtn.setEnabled(bool((not self.link or (not self.tab and self.link.ready and not self.link.stop.is_set() and not self.ink_busy)) and self.port and self.ready[self.tab] and not self.sending and not self.preview_timer.isActive() and (self.tab or (not self.loading and not self.dirty and time.time()-self.weather_at<7200))))
        for w in (self.city,self.again,self.places,self.queryBtn):
            w.setEnabled(not self.loading and not self.sending)
        self.pages.setEnabled(not self.sending)
        for w in [self.rotate,self.mirror,*self.group.buttons()]:w.setEnabled(not self.sending)
    def switch(self,i):
        if self.sending:return
        if self.ink_busy and i:
            self.group.button(0).setChecked(True);self.message('当前正在刷屏，完成后可切换到图片');return
        self.tab=i;self.pages.setCurrentIndex(i);self.group.button(i).setChecked(True)
        if i==1:
            self.auto.setChecked(False);self.voice_btn.setChecked(False)
        self.redraw()
    def redraw(self):
        self.stage.set(self.ready[self.tab])
        self.enable()
        if self.sending:return
        if self.tab==0 and self.loading:self.message('正在获取当地天气…')
        elif self.tab==0 and self.dirty:self.message('按回车查询新地点')
        elif self.ready[self.tab] is None:self.message('请先选择一张图片' if self.tab else '输入地名，按回车查询')
        elif self.tab==0 and time.time()-self.weather_at>=7200:self.message('天气已过期，请点击更新',True)
        else:self.message('预览已就绪' if self.port else '预览已就绪，连接 P4 后可发送')
    def orient(self):
        self.save();self.message('校准仅影响发送方向，预览保持正向')
    def zoom(self):
        if self.ready[self.tab] is None:return
        self.zoomwin=QLabel(self,Qt.Window)
        self.zoomwin.setPixmap(picture(self.ready[self.tab]));self.zoomwin.setWindowTitle('纸景 · 六色原图')
        self.zoomwin.setFixedSize(720,480);self.zoomwin.show()
    def schedule(self,on):
        if on:self.auto_timer.start()
        else:self.auto_timer.stop()
    def tick(self):
        if not (self.tab or self.loading or self.sending or self.dirty) and self.port and self.auto.isChecked():
            self.fetch(place=self.place,autosend=True)
    def edit_city(self):
        self.dirty=True;self.auto.setChecked(False);self.redraw()
    def query(self):
        if self.loading or self.sending:return
        name=self.city.text().strip()
        if name==self.place['name'] and not self.dirty:self.fetch(place=self.place)
        else:self.fetch(query=name)
    def chosen(self,index):
        if index>=0:self.fetch(place=self.places.itemData(index))
    def fetch(self,query=None,place=None,autosend=False,spoken=False):
        self.request_id+=1;req=self.request_id
        self.voice_pending=spoken
        if spoken and self.link:
            if self.link.active:self.link.cancel();self.ink_queued=None
        if query or place!=self.place:
            self.ready[0]=None
            self.temp.setText('—');self.now.setText('正在查询…')
        self.loading=True;self.auto_run=autosend;self.redraw()
        def work():
            try:
                if spoken:
                    from voice.engine import choices_for_voice
                    places=choices_for_voice(query,weather.locations)
                else:places=weather.locations(query) if place is None else None
                d=weather.forecast(places[0] if places else place)
                self.q.put(('weather',(req,(places,d,art.poster(d)))))
            except Exception as e:
                msg=str(e) if isinstance(e,ValueError) and str(e).startswith(('天气','当前天气','请输入','没有','气象','预报')) else '获取失败，请检查网络或更换地点'
                self.q.put(('badweather',(req,msg)))
        threading.Thread(target=work,daemon=True).start()
    def got_weather(self,result):
        places,d,page=result
        self.data=d;self.ready[0]=page;self.loading=False;self.dirty=False;self.weather_at=time.time()
        self.place=d['place']
        if places:
            self.places.clear()
            for place in places:self.places.addItem(weather.address(place),place)
        self.city.setText(self.place['name']);self.places.setToolTip(weather.address(self.place))
        c=d['current'];self.temp.setText(f"{round(c['temperature_2m'])}°C   {c.get('text') or art.condition(c['weather_code'])[0]}")
        humidity=c.get('relative_humidity_2m')
        self.now.setText(f"{c['time'][5:10].replace('-','/')}  {c['time'][11:]}   ·   湿度 {round(humidity) if humidity is not None else '—'}%")
        self.save();self.enable()
        if self.tab==0:
            self.redraw()
            should_push=(self.auto_run and self.auto.isChecked()) or (self.voice_pending and self.voice_btn.isChecked())
            if self.voice_pending and self.voice_btn.isChecked():self.voice_note.setText('已查到 '+self.place['name']+' · 继续聆听')
            if should_push and self.voice_btn.isChecked():self.send_online()
            elif should_push and self.pushbtn.isEnabled():self.push()
        self.voice_pending=False;self.auto_run=False
    def pick(self):
        path,_=QFileDialog.getOpenFileName(self,'选择本地图片','','图片 (*.png *.jpg *.jpeg *.bmp *.webp *.tif *.tiff *.gif);;所有文件 (*)')
        if path:self.load(path)
    def dragEnterEvent(self,e):
        if not self.sending and e.mimeData().hasUrls() and e.mimeData().urls()[0].isLocalFile():e.acceptProposedAction()
    def dropEvent(self,e):
        if not self.sending and not self.ink_busy:self.load(e.mimeData().urls()[0].toLocalFile())
    def load(self,path):
        self.switch(1)
        try:im=art.load_photo(path)
        except Exception:
            self.message('无法打开，请换用 JPG 或 PNG 图片',True);return
        self.turns=0;self.source=im;self.filepath=path
        self.light.setValue(100)
        self.filename.setText(self.filename.fontMetrics().elidedText(Path(path).name,Qt.ElideMiddle,258))
        self.filename.setToolTip(Path(path).name);self.choose.setText(' 更换图片')
        self.rephoto()
    def slider(self,n):
        self.lval.setText(str(n)+'%')
        if self.source is not None:self.preview_timer.start(95);self.enable()
    def turn_pic(self):
        self.turns=(self.turns+1)%4;self.rephoto()
    def rephoto(self):
        self.preview_timer.stop()
        if self.source is None:return
        self.ready[1]=art.photo(self.source,self.fit.currentIndex(),self.mode.currentIndex(),self.turns,self.light.value())
        if self.tab:self.redraw()
    def push(self):
        if not self.pushbtn.isEnabled() or self.sending:return
        if self.voice_btn.isChecked():self.send_online();return
        listener=self.voice_task
        page=self.ready[self.tab].copy()
        direction=(self.rotate.isChecked(),self.mirror.isChecked())
        self.sending=True;self.enable();self.message('连接开发板，请勿断开 USB…')
        self.progress.show();self.progress.setValue(3);self.pushbtn.setText(' 正在发送…');self.guard_start=None
        def work():
            try:
                if listener and listener.is_alive():
                    listener.join(12)
                    if listener.is_alive():raise RuntimeError('麦克风尚未释放串口，请重试')
                status=send.send(page,*direction,report=lambda s:self.q.put(('line',s)))
                self.q.put(('done',status))
            except Exception as e:
                self.q.put(('error',str(e) if isinstance(e,RuntimeError) else '发送失败，请检查 USB 和串口'))
        threading.Thread(target=work,daemon=True).start()
    def polling(self):
        if self.tab==0 and not self.loading and self.ready[0] and not self.dirty and not self.auto.isChecked() and time.time()-self.weather_at>=7200:
            self.dirty=True
            self.enable()
            if not self.sending:self.message('天气已过期，请点击更新',True)
        while not self.q.empty():
            evt,val=self.q.get()
            if evt=='mic':self.voice_event(*val)
            if evt in ('weather','badweather'):
                req,val=val
                if req!=self.request_id:continue
            if evt=='weather':self.got_weather(val)
            if evt=='badweather':
                self.loading=False;self.dirty=True;self.auto_run=False;self.voice_pending=False
                if self.voice_btn.isChecked():self.voice_note.setText('查询未成功 · 继续聆听')
                self.enable()
                if self.ready[0] is None:self.now.setText('未取得该地点的天气')
                if not self.tab:self.message(val,True)
            if evt=='line':
                if val.startswith('CONNECT'):self.progress.setValue(8);self.message('正在通过 USB 传输画面…')
                if val.startswith('EPD FRAME OK'):self.progress.setValue(16);self.message('板端校验通过，正在写入屏幕…')
                if 'EPD refreshing' in val:self.guard_start=time.monotonic()
            if evt in ('error','done'):
                self.sending=False;self.guard_start=None

                self.progress.hide();self.pushbtn.setText(' 发送到墨水屏');self.rescan()
                if evt=='error':self.message(val,True)
                elif val==2:self.message('已发送，未收到 BUSY 反馈。请看实屏确认。',True)
                else:self.message('已收到屏幕刷新信号，P4 已重启')
        self.voice_progress()
        if self.sending and self.guard_start:
            seconds=int(time.monotonic()-self.guard_start)
            self.progress.setValue(min(98,20+int(seconds*1.3)))
            self.message(f'等待刷新  ·  已过 {seconds} 秒，请勿断电')
    def closeEvent(self,e):
        if self.sending or self.ink_busy or (self.link and self.link.active):
            if self.link:
                self.voice_shutdown=True
                self.voice_btn.setChecked(False)
                self.message('已停止语音。刷新结束后自动关闭。',True)
            else:self.message('正在刷新，请等完成后再关闭',True)
            e.ignore()
        else:
            self.voice_btn.setChecked(False)
            if self.link and self.link.thread.is_alive():self.link.thread.join(5)
            if self.voice_task and self.voice_task.is_alive():self.voice_task.join(3)
            e.accept()

def application():
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps)
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app=QApplication(sys.argv)
    app.setStyle('Fusion');app.setStyleSheet(STYLE);app.setApplicationName('纸景')
    return app

if __name__=='__main__':
    app=application()
    lock=QLockFile(str(BASE/'window.lock'))
    if not lock.tryLock(100):
        QMessageBox.information(None,'纸景','窗口已打开，请切回纸景。点右上角「语音查天气」即可开始。')
        sys.exit()
    win=Window();win.show()
    if '--listen' in sys.argv:
        win.voice_btn.setChecked(True)
    app.exec_();lock.unlock()
