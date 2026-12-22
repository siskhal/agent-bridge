#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
watch_inbox.py — 通用 Agent 信箱盯梢器

每 N 秒看一眼信箱，发现"新纸条"（ack 为空的块）就调用注入命令唤起自己。
平时只读文件 + grep，0 token、0 网络请求、不唤醒任何人。
有上限保护（每天最多唤醒 N 次），防止失控烧钱。

这是「双 Agent 协作通道」三个组件之一：
  1. wake_agent.py   — 唤醒对方
  2. watch_inbox.py  — 盯梢信箱（本文件）
  3. protocol.md     — 信箱格式 + 信封协议说明

用法：
  INBOX=/path/to/inbox.md HOOK_CMD='python inject.py "{}"' \
  python watch_inbox.py

环境变量：
  INBOX       信箱文件路径（必填）
  HOOK_CMD    发现新纸条时执行的命令。用 {} 占位，或直接把 uuid 追加为最后一个参数；
              以 argv 方式安全传参，不经 shell（必填）
  INTERVAL    检查间隔秒数（默认 180）
  DAILY_LIMIT 每天最多唤醒次数（默认 24）
  COUNT_FILE  唤醒计数文件（默认 inbox 同目录 .wake_count.json）
"""
import os
import sys
import time
import json
import shlex
import datetime
import subprocess


def cfg():
    inbox = os.environ.get("INBOX", "")
    hook = os.environ.get("HOOK_CMD", "")
    if not inbox or not hook:
        raise SystemExit("需要 INBOX 和 HOOK_CMD 环境变量")
    return {
        "inbox": os.path.expanduser(inbox),
        "hook": hook,
        "interval": int(os.environ.get("INTERVAL", "180")),
        "daily_limit": int(os.environ.get("DAILY_LIMIT", "24")),
        "count_file": os.path.expanduser(
            os.environ.get("COUNT_FILE", inbox + ".wake_count.json")
        ),
    }


def today_count(count_file):
    today = datetime.date.today().isoformat()
    try:
        d = json.load(open(count_file, encoding="utf-8"))
        if d.get("date") == today:
            return int(d.get("count", 0))
    except Exception:
        pass
    return 0


def bump_count(count_file):
    today = datetime.date.today().isoformat()
    n = today_count(count_file) + 1
    json.dump({"date": today, "count": n}, open(count_file, "w", encoding="utf-8"))
    return n


def parse_blocks(text):
    """解析用 --- 分隔的信箱块，返回 ack 为空的新纸条。"""
    blocks = []
    for part in text.split("---\n"):
        if "uuid:" not in part or "msg:" not in part:
            continue
        uuid = ""
        acked = False
        for line in part.splitlines():
            if line.startswith("uuid:"):
                uuid = line.split(":", 1)[1].strip()
            elif line.startswith("ack:"):
                acked = bool(line.split(":", 1)[1].strip())
        if uuid and not acked:
            blocks.append(uuid)
    return blocks


def mark_ack(inbox, uuid):
    """在指定块的 ack 行写入时间戳。"""
    ts = datetime.datetime.now().isoformat(timespec="seconds")
    with open(inbox, encoding="utf-8") as f:
        text = f.read()
    parts = text.split("---\n")
    for i, part in enumerate(parts):
        if ("uuid: " + uuid) in part and "ack:" in part:
            lines = part.splitlines()
            for j, line in enumerate(lines):
                if line.startswith("ack:"):
                    lines[j] = "ack: read " + ts
            parts[i] = "\n".join(lines)
            break
    with open(inbox, "w", encoding="utf-8") as f:
        f.write("---\n".join(parts))


def main():
    c = cfg()
    print("watching: %s (every %ss, limit %s/day)" %
          (c["inbox"], c["interval"], c["daily_limit"]), flush=True)

    while True:
        try:
            if today_count(c["count_file"]) >= c["daily_limit"]:
                time.sleep(c["interval"])
                continue
            with open(c["inbox"], encoding="utf-8") as f:
                new_blocks = parse_blocks(f.read())
            for uuid in new_blocks:
                # 安全传参：不经 shell，避免纸条内容里的引号/换行造成命令注入
                argv = shlex.split(c["hook"])
                if "{}" in argv:
                    argv = [uuid if a == "{}" else a for a in argv]
                else:
                    argv.append(uuid)
                r = subprocess.run(argv, shell=False, capture_output=True, text=True, timeout=60)
                if r.returncode == 0:
                    mark_ack(c["inbox"], uuid)
                    bump_count(c["count_file"])
                    print("woke: %s" % uuid, flush=True)
                else:
                    print("hook failed: %s %s" % (uuid, r.stderr[:100]), flush=True)
        except Exception as e:
            print("error: %s" % e, flush=True)
        time.sleep(c["interval"])


if __name__ == "__main__":
    main()
