# -*- coding:utf-8 -*-
#
# 合并版：讯飞 TTS WebSocket 合成 + PCM 转 WAV
# 用法: python3 tts.py "你好，我是药盒"
# 输出: output.wav

import websocket
import datetime
import hashlib
import base64
import hmac
import json
import wave
import sys
import os
import ssl
from urllib.parse import urlencode
from time import mktime
from datetime import datetime
from wsgiref.handlers import format_date_time
from pathlib import Path
import _thread as thread

# ==================== 配置 ====================
APPID = '783dfea6'
APISecret = 'NjBkZGQ1Mzc0NzMzNTc5Mjc3NTYxYmJk'
APIKey = 'f3e8bc476abf101d5bc9f74b38adba17'
VCN = "x4_yezi"           # 发音人
SAMPLE_RATE = 16000
PCM_FILE = "/yaohe/voice/tts_output.pcm"

# ==================== WebSocket 参数 ====================
class Ws_Param(object):
    def __init__(self, text):
        self.APPID = APPID
        self.APIKey = APIKey
        self.APISecret = APISecret
        self.Text = text
        self.CommonArgs = {"app_id": self.APPID}
        self.BusinessArgs = {"aue": "raw", "auf": "audio/L16;rate=%d" % SAMPLE_RATE, "vcn": VCN, "tte": "utf8"}
        self.Data = {"status": 2, "text": str(base64.b64encode(self.Text.encode('utf-8')), "UTF8")}

    def create_url(self):
        url = 'wss://tts-api.xfyun.cn/v2/tts'
        now = datetime.now()
        date = format_date_time(mktime(now.timetuple()))
        signature_origin = "host: " + "ws-api.xfyun.cn" + "\n"
        signature_origin += "date: " + date + "\n"
        signature_origin += "GET " + "/v2/tts " + "HTTP/1.1"
        signature_sha = hmac.new(self.APISecret.encode('utf-8'), signature_origin.encode('utf-8'),
                                 digestmod=hashlib.sha256).digest()
        signature_sha = base64.b64encode(signature_sha).decode(encoding='utf-8')
        authorization_origin = 'api_key="%s", algorithm="%s", headers="%s", signature="%s"' % (
            self.APIKey, "hmac-sha256", "host date request-line", signature_sha)
        authorization = base64.b64encode(authorization_origin.encode('utf-8')).decode(encoding='utf-8')
        v = {"authorization": authorization, "date": date, "host": "ws-api.xfyun.cn"}
        return url + '?' + urlencode(v)


# ==================== WebSocket 回调 ====================
def on_message(ws, message):
    try:
        msg = json.loads(message)
        code = msg["code"]
        audio_data = msg["data"]["audio"]
        status = msg["data"]["status"]
        if code != 0:
            print("[TTS] error: %s (code=%s)" % (msg.get("message", ""), code))
        elif audio_data is not None:
            audio = base64.b64decode(audio_data)
            with open(PCM_FILE, 'ab') as f:
                f.write(audio)
        if status == 2:
            ws.close()
    except Exception as e:
        print("[TTS] parse error:", e)


def on_error(ws, error):
    print("[TTS] websocket error:", error)


def on_close(ws, close_status_code=None, close_msg=None):
    pass


def on_open(ws):
    def run(*args):
        d = {"common": wsParam.CommonArgs,
             "business": wsParam.BusinessArgs,
             "data": wsParam.Data}
        ws.send(json.dumps(d))
        if os.path.exists(PCM_FILE):
            os.remove(PCM_FILE)
    thread.start_new_thread(run, ())


# ==================== PCM -> WAV ====================
def pcm_to_wav(pcm_path, wav_path, channels=1, sample_width=2, sample_rate=SAMPLE_RATE):
    with open(pcm_path, 'rb') as pcm_file, wave.open(str(wav_path), 'wb') as wav_file:
        wav_file.setnchannels(channels)
        wav_file.setsampwidth(sample_width)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(pcm_file.read())


# ==================== 主入口 ====================
def synthesize(text, output_wav="/yaohe/voice/output.wav"):
    """合成语音，返回 wav 文件路径"""
    if not text or not text.strip():
        raise ValueError("text 不能为空")

    print("[TTS] 合成中: %s" % text)

    # 清理旧文件
    if os.path.exists(PCM_FILE):
        os.remove(PCM_FILE)

    global wsParam
    wsParam = Ws_Param(text)
    wsUrl = wsParam.create_url()
    ws = websocket.WebSocketApp(wsUrl, on_message=on_message, on_error=on_error, on_close=on_close)
    ws.on_open = on_open
    ws.run_forever(sslopt={"cert_reqs": ssl.CERT_NONE})

    # 转 WAV 并清理 PCM
    pcm_to_wav(PCM_FILE, output_wav)
    if os.path.exists(PCM_FILE):
        os.remove(PCM_FILE)
    print("[TTS] 完成: %s" % output_wav)
    return output_wav


if __name__ == "__main__":
    text = sys.argv[1] if len(sys.argv) > 1 else "韩韩先生，您该吃药了。请您在五点服用一粒阿莫西林胶囊"
    output = sys.argv[2] if len(sys.argv) > 2 else "/yaohe/voice/output.wav"
    synthesize(text, output)
