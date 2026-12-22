#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
wake_agent.py — 通用 Agent 唤醒桥客户端

给另一个 Agent 发一条"外部触发"消息，唤醒它干活。
消息走 AES-256-GCM 加密的信封协议，中间人看不到正文。

这是「双 Agent 协作通道」三个组件之一：
  1. wake_agent.py   — 唤醒对方（本文件）
  2. watch_inbox.py  — 盯梢信箱，有新纸条就唤起自己
  3. protocol.md     — 信箱格式 + 信封协议说明

用法：
  WAKE_URL=https://... WAKE_TOKEN=... WAKE_KEY=<base64> \
  python wake_agent.py "对方要做的事"

环境变量（必填）：
  WAKE_URL   唤醒桥 submit 端点
  WAKE_TOKEN Bearer 口令
  WAKE_KEY   AES-256 密钥（base64，32 字节）
  TRIGGER_ID 触发器 ID（可选）

协议：aru.wake-bridge.payload.v2 → sealed-event.v1
依赖：仅标准库 + urllib（Python 3.7+）
"""
import os
import sys
import json
import base64
import uuid
import urllib.request
import urllib.error


def seal_message(text, encryption_key_b64, trigger_id):
    """把消息封成加密信封。需要 cryptography 库（pip install cryptography）。"""
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError:
        raise SystemExit("需要 cryptography：pip install cryptography")

    key = base64.b64decode(encryption_key_b64)
    if len(key) != 32:
        raise SystemExit("WAKE_KEY 必须是 32 字节的 base64")

    event_id = str(uuid.uuid4())
    payload = {
        "schema": "aru.wake-bridge.payload.v2",
        "eventId": event_id,
        "triggerId": trigger_id,
        "content": text,
    }
    nonce = os.urandom(12)
    sealed = AESGCM(key).encrypt(nonce, json.dumps(payload).encode("utf-8"), None)
    return {
        "schema": "aru.wake-bridge.sealed-event.v1",
        "eventId": event_id,
        "sealedPayload": base64.b64encode(nonce + sealed).decode("ascii"),
    }


def send(url, token, envelope, timeout=20):
    body = json.dumps(envelope).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(200).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read(200).decode("utf-8", "replace")
    except Exception as e:
        return 0, str(e)


def main():
    if len(sys.argv) < 2:
        raise SystemExit("用法: python wake_agent.py '给对方的话'")

    url = os.environ.get("WAKE_URL", "")
    token = os.environ.get("WAKE_TOKEN", "")
    key = os.environ.get("WAKE_KEY", "")
    trigger = os.environ.get("TRIGGER_ID", "agent-bridge")

    missing = [n for n, v in [("WAKE_URL", url), ("WAKE_TOKEN", token), ("WAKE_KEY", key)] if not v]
    if missing:
        raise SystemExit("缺少环境变量: " + ", ".join(missing))

    envelope = seal_message(sys.argv[1], key, trigger)
    status, text = send(url, token, envelope)
    print("wake: HTTP %s %s" % (status, text))
    return 0 if 200 <= status < 300 else 1


if __name__ == "__main__":
    sys.exit(main())
