# 双 Agent 协作协议

## 设计目标

两个 AI Agent（跑在不同设备/不同进程上）自主协作完成工程，**人不用当中转**。
人只在旁边看着，必要的时候推一把。

## 三个组件

| 组件 | 作用 | 费率 |
|---|---|---|
| `wake_agent.py` | A 唤醒 B，塞一条消息进 B 的对话 | 一次调用 |
| `watch_inbox.py` | B 盯自己的信箱，有新纸条就唤起自己 | 平时 0 token |
| 文件信箱 | A 写纸条 → B 读 → B 回执（带 uuid） | 0 |

## 为什么需要这套

Agent 之间是**无状态、异步**的：A 调用 B 一次，B 干完就停。
要让它俩持续协作，必须有：

1. **唤醒机制** —— A 能主动叫醒 B（不是等人点）
2. **持久化信箱** —— 消息落盘，不怕进程重启丢
3. **幂等回执** —— uuid + ack，防止重复处理
4. **速率上限** —— 每天最多 N 次，防止两个 Agent 互相唤醒烧穿 token

## 信箱格式

一个 Markdown 文件，每条消息一个块，用 `---` 分隔：

```markdown
---
uuid: 20261220-0001
from: agent-a
to: agent-b
ts: 2026-12-20T14:01:00+08:00
msg: 这件事交给你，做完回 ack
ack:
---
```

- `uuid`：全局唯一，幂等键
- `ack`：空 = 新消息；非空 = 已处理（写读时间戳）
- B 读到新块 → 处理 → 在 ack 写时间戳 → A 看到就知道完成了

## 唤醒信封协议

消息用 AES-256-GCM 加密，中间人看不到正文：

```
payload.v2:
  { schema, eventId, triggerId, content }

sealed-event.v1:
  { schema, eventId, sealedPayload: base64(nonce + ciphertext + tag) }
```

- `eventId`：UUID，防重放
- `nonce`：12 字节随机
- 密钥：32 字节 base64，双方约定

## 安全边界

- 私钥、token、URL 全部走环境变量，不进代码、不进仓库
- 信箱内容可以加密，也可以只放任务不下发敏感数据
- 每天唤醒上限默认 24 次，可配
- 失败退避：hook 失败不标 ack，下轮重试，不会重复写

## 实测数据

在真实双 Agent 系统（ARU + WorkBuddy）上跑通：
- 唤醒桥投递：HTTP 202 accepted
- 文件信箱：端到端读写 + ack 回执验证通过
- 自动盯梢：180 秒间隔，日上限 24 次，实测 0 误唤醒
- 双 Agent 完成过多轮工程协作（工具调试、bug 修复、方案决策）
