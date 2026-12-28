# -*- coding: utf-8 -*-
"""
大模型调用层：OpenAI 兼容 chat 接口（base_url / api_key / model 由管理后台配置）。
未配置或调用失败时返回 None，调用方降级为规则引擎。
"""
import json
import urllib.request

import db as store

TIMEOUT = 30

def llm_configured():
    cfg = store.get_settings(["llm_base_url", "llm_api_key", "llm_model"])
    return bool(cfg.get("llm_base_url") and cfg.get("llm_api_key") and cfg.get("llm_model"))

def get_rules_text(scene):
    """取启用中的分析要点规则文本，组装进 prompt。"""
    rules = store.list_rules(scene, enabled_only=True)
    return "\n".join(f"- [{r['title']}] {r['content']}" for r in rules)

def chat(messages, temperature=0.4, max_tokens=1200):
    """调用 OpenAI 兼容 /chat/completions。失败返回 None（调用方降级）。"""
    cfg = store.get_settings(["llm_base_url", "llm_api_key", "llm_model"])
    base, key, model = cfg.get("llm_base_url"), cfg.get("llm_api_key"), cfg.get("llm_model")
    if not (base and key and model):
        return None
    url = base.rstrip("/") + "/chat/completions"
    body = json.dumps({"model": model, "messages": messages,
                       "temperature": temperature, "max_tokens": max_tokens}).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            data = json.load(resp)
            return data["choices"][0]["message"]["content"]
    except Exception:
        return None

def chat_json(messages, temperature=0.3):
    """要求模型输出 JSON；解析失败返回 None。"""
    msgs = messages + [{"role": "system",
                        "content": "只输出合法 JSON，不要输出任何其他文字或代码块标记。"}]
    text = chat(msgs, temperature=temperature)
    if not text:
        return None
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```")[1].lstrip("json").strip()
    try:
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            return json.loads(text[start:end + 1])
    except Exception:
        return None
    return None
