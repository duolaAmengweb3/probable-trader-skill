# Probable Markets Onboarding Guide

从零到下第一笔单的完整流程。

## 你需要准备什么

| 准备项 | 说明 | 怎么获取 |
|--------|------|----------|
| BSC 钱包 | MetaMask 或其他钱包 | metamask.io 安装 |
| BNB | Gas 费用 | 交易所提币到钱包 |
| USDT (BEP-20) | 交易本金 | 交易所提币到钱包 |
| BSC RPC | 节点地址 | 用 `https://bsc-dataseed.binance.org`（免费） |

**不需要**提前申请 API Key —— 我们的工具会自动帮你生成！

## Step 1: 初始化配置

```bash
# 创建配置目录
python3 scripts/prob.py config init

# 设置最基本的环境变量（只需要私钥！）
export PROB_PRIVATE_KEY="0x你的钱包私钥"
export PROB_RPC_URL="https://bsc-dataseed.binance.org"
```

或者直接编辑 `.probable/config.json`：
```json
{
  "host": "https://api.probable.markets",
  "chain_id": 56,
  "rpc_url": "https://bsc-dataseed.binance.org",
  "private_key": "0x你的钱包私钥"
}
```

## Step 2: 在 probable.markets 网站注册

1. 打开 https://probable.markets
2. 点 **Connect Wallet**，用 MetaMask 连接
3. 网站会自动创建你的 **代理钱包（Gnosis Safe）**
4. 记下你的代理钱包地址

```bash
# 把代理钱包地址也加上
export PROB_MULTI_SIG_ADDR="0x你的代理钱包地址"
```

## Step 3: 自动生成 API Key（一键完成）

这是核心步骤！工具会自动完成：获取 nonce → EIP-712 签名 → 登录 → 生成 API Key

```bash
# 先预览
python3 scripts/prob.py onboard --dry-run --json

# 执行（会自动把 API Key 存到 .probable/config.json）
python3 scripts/prob.py onboard --confirm --json
```

成功后会看到：
```json
{
  "success": true,
  "action": "onboard",
  "data": {
    "eoa_address": "0x...",
    "api_key_generated": true,
    "api_key_preview": "pk_live_...",
    "saved_to": ".probable/config.json"
  }
}
```

## Step 4: 健康检查

```bash
python3 scripts/prob.py doctor --json
```

确认：
- `api_reachable: true` ← API 通了
- `config.ok: true` ← 配置完整
- `authenticated: true` ← 认证有效

## Step 5: 启用交易权限（链上操作）

批准代币转账（幂等，重复运行安全）：

```bash
python3 scripts/prob.py setup --confirm --json
```

这会批准：
- USDT → ConditionalTokens 合约
- USDT → Exchange 合约
- ConditionalTokens → Exchange 合约

## Step 6: 浏览市场

```bash
# 看活跃市场
python3 scripts/prob.py market list --status activated --json

# 看某个市场详情
python3 scripts/prob.py market get <market_id> --json

# 搜索
python3 scripts/prob.py market search "bitcoin" --json
```

关键字段：
- `id` — 市场 ID（下单要用）
- `outcomes` — 结果选项列表
- 每个 outcome 有 `token_id`（下单和看盘口要用）

## Step 7: 看盘口和价格

```bash
python3 scripts/prob.py book <token_id> --json
python3 scripts/prob.py price <token_id> --json
```

## Step 8: 下第一笔单

```bash
# 先 dry-run 看看
python3 scripts/prob.py order place \
  --market-id 42 \
  --token-id "12345678901234567890" \
  --side BUY \
  --price 0.55 \
  --amount 100 \
  --type limit \
  --dry-run --json

# 真的下单
python3 scripts/prob.py order place \
  --market-id 42 \
  --token-id "12345678901234567890" \
  --side BUY \
  --price 0.55 \
  --amount 100 \
  --type limit \
  --confirm --json
```

## Step 9: 监控

```bash
# 查订单
python3 scripts/prob.py order list --json

# 查持仓
python3 scripts/prob.py positions --json

# 实时盘口
python3 scripts/prob.py ws book <token_id> --duration 60 --json

# 每日报告
python3 scripts/prob.py report daily --json
```

## 完整流程图

```
安装 MetaMask → 存入 BNB + USDT
         ↓
probable.markets 连接钱包 → 获得代理钱包地址
         ↓
设置 PROB_PRIVATE_KEY + PROB_MULTI_SIG_ADDR
         ↓
prob.py onboard --confirm  → 自动生成 API Key
         ↓
prob.py doctor             → 检查一切正常
         ↓
prob.py setup --confirm    → 批准代币（链上）
         ↓
prob.py market list        → 找市场
         ↓
prob.py order place        → 下单！
```

## 常见问题

| 问题 | 解决方案 |
|------|----------|
| `api_reachable: false` | 检查网络和 PROB_HOST |
| `PROB_PRIVATE_KEY is required` | 设置环境变量或写入 config.json |
| onboard 失败 | 确认已在 probable.markets 网站注册过 |
| setup 失败 / Gas error | 确保 EOA 有足够 BNB |
| 订单被拒 | 检查价格范围 (0.001-0.999)、余额和手续费 |
| Safe tx 失败 | 确认 PROB_MULTI_SIG_ADDR 是正确的代理钱包地址 |
