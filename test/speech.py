"""Offline voice checks, using Windows local speech synthesis. No microphone or network."""
from pathlib import Path
import sys,subprocess,base64,os,time
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from voice.engine import Speech,parse,choices_for_voice
def speak(s):
    # Local SAPI voice, synthesised to a memory stream instead of speakers.
    phrase=base64.b64encode(s.encode()).decode()
    script="""
$ProgressPreference='SilentlyContinue'
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.SelectVoiceByHints([System.Speech.Synthesis.VoiceGender]::Female,[System.Speech.Synthesis.VoiceAge]::Adult,0,[System.Globalization.CultureInfo]::GetCultureInfo('zh-CN'))
$m = New-Object System.IO.MemoryStream
$fmt=New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000,[System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen,[System.Speech.AudioFormat.AudioChannel]::Mono)
$s.SetOutputToAudioStream($m,$fmt)
$s.Speak([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('"""+phrase+"""')))
$s.Dispose()
$b=$m.ToArray()
[Console]::OpenStandardOutput().Write($b,0,$b.Length)
"""
    b=subprocess.check_output(['powershell.exe','-NoProfile','-NonInteractive','-EncodedCommand',base64.b64encode(script.encode('utf-16le')).decode()],creationflags=subprocess.CREATE_NO_WINDOW)
    assert len(b)>10000
    return np.frombuffer(b,dtype='<i2').astype('float32')/32768.
def run(engine,text):
    audio=np.concatenate([np.zeros(8000,np.float32),speak(text),np.zeros(20000,np.float32)])
    engine.vad.reset()
    results=[]
    for i in range(0,len(audio)-512,512):
        engine.vad.accept_waveform(audio[i:i+512])
        while not engine.vad.empty():
            data=np.array(engine.vad.front.samples,np.float32)
            engine.vad.pop()
            if data.size>=6800:results.append(engine.decode(data))
    return [r for r in results if r]
if __name__=='__main__':
    assert parse('查询天气') is None
    assert parse('请帮我查询一下上海市的天气。')=='上海市'
    for p in ['我是北京人','查询明天天气','查询北京明天天气','能不能查询苏州天气','天气预报','查询天气预报','查询今天的天气']:
        assert not parse(p),p
    assert choices_for_voice('南经',lambda s:[])[0]['name']=='南京'
    assert choices_for_voice('北京市',lambda s:[])[0]['name']=='北京'
    print('parser ok')
    engine=Speech()
    for text in ['查询上海天气','查询北京天气','查询杭州天气','查询南京天气','今天天气怎么样']:
        result=run(engine,text)
        print(text,result)
        assert result==([text[2:4]] if text.startswith('查询') else [])
