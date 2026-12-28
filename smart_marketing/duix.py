# -*- coding: utf-8 -*-
"""
Duix-Avatar 适配层（开源数字人，github.com/duixcom/Duix-Avatar）
按官方开放 API 协议对接：
- TTS / 声音克隆:  POST {tts}/v1/invoke            （fish-speech, 端口 18180）
- 声音预处理:      POST {tts}/v1/preprocess_and_tran（模特训练第一步）
- 视频合成:        POST {video}/easy/submit        （口型合成, 端口 8383）
- 进度查询:        GET  {video}/easy/query?code=xx
本机无 NVIDIA GPU 时服务不可达，合成走 fallback（降级为前端口型动画），不报错阻塞业务。
"""
import json
import threading
import time
import urllib.error
import urllib.request

import db as store

TIMEOUT = 20


def _cfg():
    s = store.get_settings(["duix_video_api", "duix_tts_api"])
    return (s.get("duix_video_api") or "").rstrip("/"), (s.get("duix_tts_api") or "").rstrip("/")


def _post(url, body, timeout=TIMEOUT):
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


def _get(url, timeout=TIMEOUT):
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return json.load(resp)


def available():
    """Duix 视频合成服务可达性检测（供前端决定播放真视频还是降级动画）。"""
    video_api, _ = _cfg()
    if not video_api:
        return False
    try:
        _get(video_api + "/easy/query?code=healthcheck", timeout=3)
        return True   # 有响应（包括错误码 body）即视为服务存活
    except urllib.error.HTTPError:
        return True   # 4xx/5xx 也说明服务在线
    except Exception:
        return False


def tts(text, voice_ref=None, speaker=None):
    """文字 → 克隆音 WAV。voice_ref 为模特训练产物（reference_audio/reference_text）。"""
    _, tts_api = _cfg()
    body = {"text": text, "format": "wav", "topP": 0.8, "temperature": 0.7}
    if voice_ref:
        body.update({"reference_audio": voice_ref.get("reference_audio"),
                     "reference_text": voice_ref.get("reference_text")})
    elif speaker:
        body["speaker"] = speaker
    resp = _post(tts_api + "/v1/invoke", body, timeout=60)
    # 返回结构以 fish-speech 约定为准，兼容 url/data 两种键
    return resp.get("url") or resp.get("data") or resp


def preprocess_and_tran(reference_audio, lang="zh", fmt=".wav"):
    """模特训练第一步：参考音频 → asr_format_audio_url + reference_audio_text。"""
    _, tts_api = _cfg()
    resp = _post(tts_api + "/v1/preprocess_and_tran",
                 {"format": fmt, "reference_audio": reference_audio, "lang": lang}, timeout=120)
    return {"reference_audio": resp.get("asr_format_audio_url"),
            "reference_text": resp.get("reference_audio_text")}


def submit_video(audio_url, video_url, code):
    """提交口型视频合成任务，返回任务受理结果。"""
    video_api, _ = _cfg()
    return _post(video_api + "/easy/submit",
                 {"audio_url": audio_url, "video_url": video_url, "code": code,
                  "chaofen": 0, "watermark_switch": 0, "pn": 1}, timeout=30)


def query_video(code):
    """轮询合成进度。"""
    video_api, _ = _cfg()
    return _get(video_api + f"/easy/query?code={code}", timeout=10)


# ================================================================ 合成任务编排（含降级）
def start_synth_task(task_id, avatar_id, text):
    """后台线程：TTS → 视频合成提交 → 轮询。任一环不可达即置 fallback。"""
    def worker():
        try:
            av = store.get_avatar(avatar_id)
            if not av:
                store.update_task(task_id, state="failed", error="分身不存在")
                return
            if not available():
                store.update_task(task_id, state="fallback",
                                  error="Duix 视频合成服务不可达（本机无 NVIDIA GPU 或未部署）")
                return
            # 1) TTS
            wav = tts(text, voice_ref=av.get("voiceRef"))
            store.update_task(task_id, state="running", progress=20)
            # 2) 提交合成
            resp = submit_video(wav, av.get("videoUrl") or "", code=task_id)
            store.update_task(task_id, state="running", progress=40)
            # 3) 轮询
            deadline = time.time() + 600
            while time.time() < deadline:
                q = query_video(task_id)
                # 以官方 query 返回为准；常见字段 code/progress/status
                done = q.get("code") in (200, 0) and q.get("status") in (2, "success", "done")
                prog = int(q.get("progress") or 0)
                store.update_task(task_id, progress=40 + min(60, int(prog * 0.6)))
                if done:
                    store.update_task(task_id, state="success",
                                      video_path=q.get("video_url") or q.get("data") or "")
                    return
                if q.get("code") not in (200, 0, None, "processing", 1):
                    store.update_task(task_id, state="failed",
                                      error=json.dumps(q, ensure_ascii=False)[:200])
                    return
                time.sleep(3)
            store.update_task(task_id, state="failed", error="合成超时（10 分钟）")
        except Exception as e:
            # 服务不可达等所有异常 → fallback（前端降级播放），不让业务报错
            store.update_task(task_id, state="fallback", error=str(e)[:200])

    threading.Thread(target=worker, daemon=True).start()
