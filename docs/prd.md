可以。把《Probable Markets 交易 CLI》改成 **OpenClaw Skill 版**，而且你现在说“先不做付费”更合适：**Skill 负责把复杂流程变成 Agent 可执行的工作流**；收费以后再加“计费网关/授权”即可，不影响架构。

下面是 **完整 Skill 版 PRD（一次性做全功能，不按 MVP 删功能）**，并明确回答你：**是否需要注册账号**。

---

# PRD：Probable Markets OpenClaw Skill（Agent-native / 免费版）

## 1. 目标

把 Probable Markets 的完整 Orderbook 交易链路（proxy wallet、approvals、API key、EIP-712 order signing、L2 HMAC 下单、WS 监听、仓位/PNL/活动查询）封装成一个 **OpenClaw Skill**，让 Agent 能：

* 一键完成初始化（EOA ↔ Proxy/Gnosis Safe）
* 找市场 → 看盘口 → 下单 → 撤单 → 查单/成交
* 监听 book 与 executionReport，自动更新本地账本
* 生成可审计报告（JSON/Markdown）

**免费版不含任何计费/授权逻辑。**

---

## 2. Skill 形态与交付物

### 2.1 Skill 包结构

遵循 ClawHub Skill 规范：Skill 是一个文件夹，必需 `SKILL.md`，可带辅助文件（schemas、examples、templates 等）。([GitHub][1])

交付目录：

```
skills/probable-trader/
  SKILL.md
  README.md
  schemas/
    intent.schema.json
    order.schema.json
    config.schema.json
  templates/
    report.md.hbs
  examples/
    onboard.md
    place-order.json
    ws-book.json
```

### 2.2 运行模式

Skill 本质是“工作流指令”，它会驱动 OpenClaw 调用工具（shell/http/files）去完成交易动作。OpenClaw 支持 per-skill 注入环境变量与 apiKey（但本 PRD 免费版不要求使用 apiKey）。([OpenClaw][2])

---

## 3. 用户与使用场景

### 3.1 用户

* 量化/套利/做市开发者：需要脚本化执行与审计
* Agent 用户：希望“能跑能改”，在 OpenClaw 里直接调用
* 研究者：需要快速拉取 markets/盘口/历史数据/公开 trades

### 3.2 典型场景（Agent 视角）

* “帮我初始化 Probable 账户（proxy/授权/API key）”
* “搜索 BTC 相关市场，订阅盘口，满足条件就挂单”
* “撤掉所有未成交订单，导出过去 24h 的成交与 PnL 报告”

---

## 4. 核心约束（Skill 安全模型必须写死）

鉴于 OpenClaw skills 生态近期出现恶意技能事件，交易类 Skill 必须把“可审计、最小权限、显式确认”作为默认设计，不然用户不会敢用。([The Verge][3])

### 4.1 敏感信息处理

* 私钥/secret 默认 **不进入 prompt**，只通过 OpenClaw 的 secrets/env 注入或 stdin 读取（由用户控制）
* 默认 **dry-run**：任何链上发 tx / 下单前必须提示并要求显式确认
* 网络请求白名单：仅允许 `*.probable.markets`（可配置扩展，但默认锁死）

---

## 5. 功能需求（全量）

> 你原 CLI PRD 的所有功能，Skill 版照做，只是“交互入口”变成 Agent 可调用的 workflow。

### 5.1 初始化与健康检查（Onboarding）

#### 功能

* 计算/检查 Proxy Wallet 是否存在（deterministic compute + bytecode check）
* 创建 Proxy（需要 EIP-712 typed signature）
* 检查并设置 Approvals（USDT→CTFToken、USDT→Exchange、CTFToken→Exchange），支持 Safe 批处理
* 检查 Proxy USDT 余额并指导 deposit
* 创建/读取/删除 API Key（L1 auth）

#### Agent 指令（在 SKILL.md 里定义的“能力清单”）

* `probable.onboard()`
* `probable.doctor()`
* `probable.proxy.status()`
* `probable.approvals.status()`
* `probable.apikey.create()/get()/delete()`

#### 体验要求

* `onboard` 必须幂等：重复执行不会造成重复创建/重复授权
* 每一步输出结构化摘要（JSON）+ 可读解释（table/markdown）

---

### 5.2 市场发现（Market Discovery）

覆盖 Market Public API：events/markets/search/tags。

* `probable.search(query, filters)`
* `probable.markets.list(...)`
* `probable.market.get(id)`
* 输出必须包含：`condition_id`、`outcomes`、`clobTokenIds(tokenId)`（后续下单要用）

---

### 5.3 行情与盘口（Orderbook Data）

支持 REST + WS：

* REST：price / midpoint / book / prices-history
* WS：

  * public `book:{tokenId}` 订阅与增量更新
  * private executionReport 订阅（用于订单状态与成交回写）

要求：

* Skill 提供“订阅/取消订阅”工作流
* 落库（SQLite 或 OpenClaw 工作目录下的 DB）保存：

  * book snapshots
  * executionReport 原始事件 + 解析字段

---

### 5.4 下单与订单管理（Trading/Orders）

#### 下单工作流（全量）

* 构造 EIP-712 Order（maker=proxy、signer=EOA、owner=proxy）
* L2 HMAC headers 组装（timestamp + method + path + body）
* `place order`（支持 GTC/IOC）
* `get order`、`open orders`、`cancel order`

要求：

* tick size / min order size 约束必须从 `/book` 获取并校验
* `feeRateBps` 必须校验范围（175–1000）
* 每一次 place/cancel/get/open 都要写审计日志（request/response + hash）

---

### 5.5 Trades / Positions / PnL / Activity

* 私有 trades（我的成交）+ 公共 trades（全市场）
* positions/current、pnl、activity 全量接入
* 提供 `probable.report.daily()`：生成过去 24h 交易报告（Markdown/JSON）

---

## 6. Skill 对外“接口”（Agent 可调用的动作层）

在 `SKILL.md` 中明确这些“动作”，并规定输入/输出 schema（放在 `schemas/`）：

### Actions（建议）

1. `probable.setup`：onboard + doctor（可选跳过）
2. `probable.find_market`：search → market.get → 输出 tokenId 列表
3. `probable.watch_book`：订阅 book ws，输出实时 mid/spread
4. `probable.place_order(intent)`：把意图 JSON 转成真实订单并下单
5. `probable.cancel_order(orderId, tokenId)`
6. `probable.sync_state`：拉 open orders / positions / trades，更新本地 DB
7. `probable.report(period)`：输出报告

---

## 7. 配置与存储

### 7.1 skills-config（免费版也要支持配置，但不强制）

OpenClaw 支持 per-skill `env` 与 `apiKey` 注入：([OpenClaw][2])

建议配置项（env）：

* `PROB_RPC_URL`
* `PROB_CHAIN_ID`（默认 56）
* `PROB_EOA_PRIVATE_KEY`（不建议明文，优先 SecretRef 或 stdin）
* `PROB_API_KEY / PROB_API_SECRET / PROB_API_PASSPHRASE`（若用户已有）
* `PROB_DEFAULT_FEE_BPS`
* `PROB_ALLOW_NETWORK_HOSTS`（默认只允许 probable 官方域）

### 7.2 本地存储

* `~/.openclaw/state/probable/` 或 workspace `.probable/`
* SQLite（推荐）：

  * accounts（eoa/proxy）
  * apikeys（加密存储）
  * markets/events cache
  * orders / fills / execution reports
  * audit logs（request/response hash + timestamp）

---

## 8. 非功能需求

### 8.1 安全

* 默认 dry-run；任何链上 tx/下单必须显式确认
* 不在日志中输出私钥/secret/passphrase
* Skill 文档必须声明“第三方 skill 风险”和使用建议（OpenClaw 官方也强调把第三方 skills 当作不可信代码对待）。([OpenClaw][4])

### 8.2 可观测性

* 指标：

  * ws 断连次数、重连成功率
  * 下单成功率/拒单原因
  * 平均 API 延迟
  * executionReport 到达延迟

### 8.3 Agent 友好

* 每个 action 输出都提供稳定 JSON schema
* 错误必须可诊断（包含 step、requestId、响应摘要）

---

## 9. 发布与分发

### 9.1 发布到 ClawHub

ClawHub 是 registry；发布就是按其 skill 目录规范提交/同步。([GitHub][1])

### 9.2 是否需要注册账号？

分两部分回答你：

1. **做 Skill 本身**：不需要账号，你本地就能写 `SKILL.md` 并在 OpenClaw 里加载。([OpenClaw][4])
2. **发布到 ClawHub（公开给别人装）**：通常需要 GitHub 账号/提交权限（因为 ClawHub 本质是 GitHub 上的 registry 项目）。([GitHub][1])
3. **免费版不做付费**：不需要任何计费平台注册账号。

---

## 10. 验收标准（Definition of Done）

1. 用户在 OpenClaw 中启用该 skill 后，可通过自然语言完成：

   * `setup/onboard` 全链路
   * 搜索市场拿 tokenId
   * 订阅 book ws
   * 下单 GTC/IOC、撤单、查 open orders
   * 监听 executionReport 并更新订单状态
   * 导出 24h 报告
2. 所有动作具备：

   * JSON 输出
   * 本地审计日志
   * 安全确认（交易动作）
3. 不要求任何付费/授权

---

## 11. 后续扩展（不属于免费版验收，但要预留）

* 计费：在 actions 前插入 `entitlement.check()`（以后接入 SkillPay/自建网关）
* 策略市场：把 `place_order(intent)` 的“intent”改成策略输出协议，支持 npm 策略包

---

如果你同意这个方向，我下一步可以把 PRD 进一步“落到可直接发布的 skill 交付件”：

* 给你一份**完整 `SKILL.md`（含 frontmatter、动作列表、输入输出格式、护栏、示例对话）**
* 配好 `schemas/*.json`（agent 输出校验用）
* 给你一个 `skills-config` 示例（如何注入 env/secret，免费版也可用）

[1]: https://github.com/openclaw/clawhub/blob/main/docs/skill-format.md?utm_source=chatgpt.com "clawhub/docs/skill-format.md at main"
[2]: https://docs.openclaw.ai/tools/skills-config?utm_source=chatgpt.com "Skills Config - OpenClaw"
[3]: https://www.theverge.com/news/874011/openclaw-ai-skill-clawhub-extensions-security-nightmare?utm_source=chatgpt.com "OpenClaw's AI 'skill' extensions are a security nightmare"
[4]: https://docs.openclaw.ai/tools/skills?utm_source=chatgpt.com "Skills - OpenClaw Docs"
