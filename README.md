# 纸景 · ESP32-P4 语音天气与六色相框

对着 INMP441 说 **「查询北京天气」**，墨水屏就会切换到北京的天气卡，展示当前天气和未来三天预报。也可以在电脑上输入地名，或拖入图片，预览六色效果后发送。

![北京天气卡历史示例，720 × 480 横屏](北京横屏预览.png)

**运行方式**　果云 ESP32-P4 负责麦克风采集和屏幕刷新。Windows 电脑通过 USB 连接 P4，在本地识别普通话、联网查询天气、生成画面。拔掉 USB 后，墨水屏保留最后一张画面，语音和定时更新随之停止。

## 快速开始

需要 Windows x64、Python 3.12 x64、Git、微软雅黑和 Segoe UI 字体。项目适配果云 P4 v1.3、CH343 串口、3.7 英寸 E6 六色 SPI 底板和 INMP441。已包含两份校验过的 RAM 固件，日常使用无需 ESP-IDF。

1. 参照[接线表](#接线与诊断)断电接好模块，再用 Type-C 数据线接入电脑。在设备管理器的「端口」中确认 P4 对应的 COM 号。
2. 在 PowerShell 中运行以下命令。安装脚本使用当前的 `python` 创建独立环境，下载依赖和约 163 MB 的 [SenseVoice INT8 压缩包](https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models)，对模型及词表进行 SHA-256 校验。

```powershell
git clone https://github.com/shengmouren/esp32p4-ink-weather.git
cd esp32p4-ink-weather
.\setup.cmd
.\.venv\Scripts\python.exe device.py
```

3. 按提示输入端口号，例如 `COM5`。设备绑定只在本机 `device.txt` 保存。更换开发板时重新运行最后一条命令。绑定程序只读取串口列表，无需刷机。
4. 双击 [语音天气.cmd](语音天气.cmd) 开始聆听，或用 [纸景.cmd](纸景.cmd) 打开普通窗口。只预览天气或图片可以跳过绑定。

如果下载模型时网络中断，可重新运行 `setup.cmd`。也可以手动下载 [2024-07-17 版本](https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17.tar.bz2)，将 `model.int8.onnx` 和 `tokens.txt` 放在 `voice/model/` 下，再运行安装脚本校验。

## 说一句话切换城市

1. 接好果云 P4、INMP441 和 E6 八针墨水屏，用 Type-C 数据线连接电脑。先退出扫描取景器、串口监视器和麦克风检测程序。
2. 双击 **语音天气.cmd**。如果普通窗口已经打开，在天气页点右上角 **语音查天气**。
3. 等窗口提示「正在聆听」，说 **查询北京天气**，说完停顿半秒。也可以说「查询上海天气」「查询杭州市天气」。命令是中文的「查询 + 地名 + 天气」。不要把示例中的加号读出来。
4. 识别成功后，城市框和预览会自动更新，程序随即向墨水屏发送天气卡。**不用点发送，也不用勾选每小时更新**。若上一张还在刷新，可以继续说，等当前刷新结束后仅发送最新一张。遇到同名城市可以用下拉框选择，再手动发送。
5. 点击「关闭语音」停止采音。切换到图片页也会关闭语音。刷新过程中关闭窗口会先停麦，等刷新结束再退出，请保持 USB 供电。

**使用条件**　电脑端离线处理普通话，联网查询天气。语音模式通过 P4 外接麦克风收音，音频只在内存中短暂缓冲，程序不写录音文件，也不向天气服务发送声音。窗口保留最近选定地点和校准方向。语音模式日志只记时间、阶段和结果码。识别没有独立唤醒词，附近其他人说出同样的口令也会触发。

**刷新时间**　首次连接要先加载 RAM 程序和本地模型。语音模式工作时不用逐次重启板子，收到数据便发出刷新命令。实测北京卡的传图和面板初始化共约 4.3 秒。屏幕每次全刷还需要时间，当前接线未读到可靠的 BUSY 周期，保留约 60 秒保护等待。提示「已下发」只能证明 P4 执行了写入和刷新命令。

## 天气与图片

- 国内天气优先使用[中央气象台](https://www.nmc.cn/publish/forecast/ABJ/beijing.html)。[本地索引](stations.json)自中央气象台公开城市目录整理，共 34 个地区、2529 条站点记录。北京和北京市匹配同一个站点。气温、湿度和风速优先取实况，天气现象缺失时用当天对应时段预报。空值以横线显示。网页接口可能变化，可通过 `.\.venv\Scripts\python.exe -B stations.py` 重建目录。
- 其他地区与部分失败查询回退到 [Open-Meteo](https://open-meteo.com/en/docs) 及 [GeoNames](https://open-meteo.com/en/docs/geocoding-api)，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 署名。风速换算为米每秒，气温取整。无网络时无法获取新天气，查询失败不刷掉原画面。
- 手动查询时先预览，再点 **发送到墨水屏**。每小时自动发送单独控制，默认关闭。切换图片页时停用。
- 点击「选择图片」或拖入 JPG、PNG、BMP、WebP、TIFF 或 GIF。可选留白、铺满裁切、旋转 90°、调亮度、六色照片、六色色块或黑白。图片只在电脑本地转换。镜像和 180° 按钮只校准硬件方向。

## 接线与诊断

断开供电后再调整接线。核对 P4 排针完全插入、同一侧无整排错位，两个模块均接 3V3 和 GND。以丝印为准，不靠线色。表中 G 号对应开发板 GPIO 丝印。

| 模块 | 模块信号 | P4 |
| --- | --- | --- |
| E6 八针底板 | 3V3 / GND | 3V3 / GND |
| E6 八针底板 | BUSY / CS / DC / RST | G4 / G22 / G23 / G5 |
| E6 八针底板 | SDA / CLK | G21 / G20 |
| INMP441 | VDD / GND | 3V3 / GND |
| INMP441 | SCK / SD / WS | **G33 / G31 / G32** |
| INMP441 | L/R | GND，选择左声道 |

屏上残留旧画面并不能证明屏有电。先查供电、地线和排针。成功接通时 G22 上能观察到片选下拉。若板上校验通过却没变化，查看 logs 文件里的 G22。UP=3 DOWN=0 表示输入跟随内部拉电阻变化，优先检查排针与 CS。UP=0 DOWN=0 与本底板的下拉特征相符，仍需目视确认屏幕。刷新时无可靠 BUSY 周期，按实测程序留出约 60 秒，关高压后发休眠命令。

麦克风按实际跳线设置，**G31 为输入，G32 为输出**。若语音模式下音量条一直没有变化，先检查排针、L/R 接地、供电和三根信号线。

## 开发与验证

- [桌面端](desk.py)使用 PyQt5，语音引擎在 [voice](voice/) 内。普通模式和语音模式分别用各自的 RAM 程序，不写入 Flash。正常退出后恢复板子原来的程序。
- [语音模式固件](voice/fw/main/voice.c)同时运行 I²S、串口和屏幕任务。[USB 通信](voice/link.py)使用 921600 波特率，音频为 16 kHz 左声道，数据帧带校验。720 × 480 横屏每行 360 字节，左像素在高四位。完整帧 172800 字节，传输后验证 CRC32。请勿将图像预先转成 480 × 720。
- [语音识别](voice/engine.py)使用 [sherpa-onnx SenseVoice](https://k2-fsa.github.io/sherpa/onnx/sense-voice/pretrained.html) 中文模式和 [Silero VAD](https://github.com/snakers4/silero-vad)。模型由[下载脚本](voice/download.py)单独安装，许可参见[上游说明](voice/model/LICENSE)。Silero 仅使用 ONNX 文件，无需安装 PyTorch。常见城市拼音纠错参考[行政区划项目](https://github.com/modood/Administrative-divisions-of-China)中的市名。
- [普通窗口的驱动](main/epd.c)与语音固件的屏幕命令、色码参考 [OSPTEK 鱼鹰光电示例](https://github.com/osptek/display-epd-3.7inch-480x720/blob/main/examples/esp32s3-jd7601-spi-bringup/main/screen_driver/screen_driver.c)，按果云 P4 实测调整了引脚、延时、通信和校验。见 [CC BY 4.0](LICENSE-OSPTEK.txt)。如需重新编译，在已激活 ESP-IDF 6.1.1 的 PowerShell 中运行 `.\rebuild.ps1` 和 `.\voice\fw\rebuild.ps1`。脚本会更新各自的 RAM 镜像和校验文件。
- 既往实机测试中，北京天气卡开始传图后约 1.87 秒校验完成，4.29 秒下发刷新。状态 4 表示保护等待已结束，缺少 BUSY 硬件确认。面板是否正常刷新需要目视检查。

### 离线测试

在仓库根目录执行。后两项采用 Windows 自带的中文语音合成，需要已安装普通话语音包。四项测试均无需实际录音或刷屏。

```powershell
.\.venv\Scripts\python.exe -B test\check.py
.\.venv\Scripts\python.exe -B test\transport.py
.\.venv\Scripts\python.exe -B test\speech.py
.\.venv\Scripts\python.exe -B test\flow.py
```

四项测试依次检查图像与方向、逐行序列化、口令识别、自动提交与刷新排队。另有单独的 [hardware.py](test/hardware.py) 会实际接收麦克风数据、联网查天气并刷新北京天气卡，仅在准备实测且桌面窗口已关闭时运行。
