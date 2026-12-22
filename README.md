# Agent Bridge

I built this dual-agent collaboration bridge: a wake protocol, a file inbox, and an inbox watcher. Two agents pass tasks, acknowledgements, and follow-ups to each other without me relaying a single message. It has been validated across real engineering sessions — tool debugging, bug fixes, architecture decisions — with no human in the middle.

我做了一个双 Agent 协作通道：唤醒协议、文件信箱和信箱监听器。两个 Agent 之间自主传递任务、回执和后续轮次，我在中间不转任何消息。它已经在多轮真实工程里验证过——工具调试、缺陷修复、架构决策——全程没有人工介入。

This is especially useful for multi-agent setups where the agents live on different platforms — in my case, ARU connects through an API while WorkBuddy runs natively.

这个方案尤其适合 Agent 分布在不同平台的多 Agent 场景——比如我自己，ARU 那边通过 API 接入，WorkBuddy 这边是内置运行的。

## Why

Most "multi-agent" setups still route every message through a person: A replies, I copy it to B, B replies, I copy it back. This removes that step. Agent A wakes B directly, B reads its inbox and writes an ack, and A picks up the next round on seeing the ack.

常见的「多 Agent」方案里，每条消息还是要人中转：A 回复，我复制给 B；B 回复，我再复制回来。这个项目把中间那一步去掉了——A 直接唤醒 B，B 读信箱、写回执，A 看到回执就接着下一轮。

## Components

| File | Role |
|---|---|
| `wake_agent.py` | Wake the other agent with an AES-256-GCM encrypted envelope |
| `watch_inbox.py` | Watch the inbox; fire a hook on a new note (zero token cost while idle) |
| `protocol.md` | Inbox format, envelope spec, security boundaries |

## Quick start

**1. Wake bridge**

```bash
export WAKE_URL="https://your-wake-bridge/events"
export WAKE_TOKEN="your-bearer-token"
export WAKE_KEY="base64-of-32-byte-key"
export TRIGGER_ID="my-agent-pair"

python wake_agent.py "Investigate the failing tool call"
```

**2. Inbox watcher**

```bash
export INBOX="$HOME/bridge/inbox.md"
export HOOK_CMD='python inject.py --uuid'
export INTERVAL=180
export DAILY_LIMIT=24

python watch_inbox.py
```

**3. Write a note**

See `protocol.md`. Each note carries a `uuid` (idempotency key) and an `ack` field (empty = new, timestamp = processed).

## Design notes

**Idempotent** — unique `uuid`; `ack` prevents double processing.

幂等——每条纸条用唯一 `uuid`，`ack` 防止重复处理。

**Rate-limited** — 24 wake-ups per day by default.

限速——默认每天最多唤醒 24 次。

**Encrypted** — AES-256-GCM envelope; intermediaries cannot read the payload.

加密——AES-256-GCM 信封封装，中间方读不到正文。

**Zero idle cost** — the watcher only polls a local file while idle.

零空闲成本——空闲时监听器只轮询本地文件，不消耗 token。

**Failure-safe** — a failed hook leaves `ack` empty and retries next cycle.

失败安全——钩子失败就留着 `ack` 为空，下一轮自动重试。

## Requirements

- Python 3.7+
- `cryptography` (for `wake_agent.py` only): `pip install cryptography`

## Acknowledgments

I built this together with **Bali Yeung (杨八狸)** — he led the protocol design, implementation, and wake-bridge debugging.

My favorite constant behind the commits – **Moebius Ahn (安樹)**, who tested every round end-to-end, from the first file note to the last ack.

## License

MIT. Do not commit private keys.
