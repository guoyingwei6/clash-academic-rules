---
name: clash-academic-rules-setup
description: 交互式收集用户订阅链接与可选自定义节点，与 clash-academic-rules 通用规则合并生成本地 Clash/Mihomo 配置并完成校验。
---

# Clash Academic Rules 本地装配工作流

当用户要求基于本仓库生成个人 Clash / Mihomo 配置时，严格按以下步骤执行。

## 安全与红线

1. **绝不保留占位符**：最终生成的 `local/clash-custom.yaml` 不得出现 `REPLACE_WITH_YOUR_` 或示例域名。用户未提供必要节点或订阅时先提问等待回复。
2. **隐私只进 `local/`**：用户的订阅 URL、节点密钥、服务器 IP 与个人 DoH 仅写入受 `.gitignore` 保护的 `local/` 目录，禁止修改 `custom/`、`dist/` 或 `examples/`。
3. **零节点命名限制**：公开模板采用纯分层策略组（仅 8 个底层节点池开启 `include-all`，12 个手动 `select` 组不平铺机场单节点），静态自建与家宽节点通过本机按需动态组装纳管，禁止要求用户重命名或添加任何 emoji 前缀。

## 执行步骤

### 1. 收集用户输入

向用户询问或确认以下内容（已提供项跳过，可仅填订阅，或仅填自定义节点）：

- **订阅来源（可填 1 个或多个，也可留空仅用自定义节点）**：
  - 名称（如 `SubA`）
  - 订阅链接（`http://` 或 `https://`）
  - User-Agent（默认 `clash.meta`）
- **自定义静态节点（可选）**：
  - 任意 Clash / Mihomo `proxies` 节点片段
  - 普通自建节点会自动归入 `优先自建`（`fallback`）并置入 `节点选择` 首位；含 `dialer-proxy` 或名称包含 `家宽`/`住宅`/`落地`/`residential` 的节点会自动归入 `家宽`（置入 `AI` 首位）并经 `家宽中转`（`select`，有自建时默认 `优先自建`，纯机场默认 `自动选择`，支持切各地区）出站
  - 如用户需要显式声明链式节点，可写入 `dialer-proxy: "家宽中转"`（走动态组装）或指定目标组（如 `自动选择` / `日本节点`）
- **可选项**：
  - 个人 DoH 地址（仅当用户显式提供 `https://...` 时插入代理 `dns.nameserver` 首位）
  - 前置个人规则（`prepend-rules`，如个人直连/代理域名）或是否开启 `tun.enable: true`（模板默认关闭 `tun.enable: false`，农行 `msmp.abchina.com.cn -> REJECT` 已默认内置）

### 2. 写入 `local/my-nodes.yaml`

参照 `examples/my-nodes.example.yaml` 的格式，将用户提供的 `proxy-providers` 与 `proxies` 写入 `local/my-nodes.yaml`（UTF-8 无 BOM）。

### 3. 合并生成 `local/clash-custom.yaml`

读取 `dist/clash-academic-rules.yaml`，在内存中合入 `local/my-nodes.yaml` 并写入 `local/clash-custom.yaml`：

1. 将用户 `proxy-providers` 合并入根级 `proxy-providers`，合理配置 `additional-prefix` 与 `health-check`。
2. 将用户 `proxies` 合并入根级 `proxies`；若存在静态节点，务必执行与 `dist/hako-override.js` 一致的 v2.3 本机动态组装（可优先使用 `dist/hako-override.js` 的 `main(config)` 处理合并后的配置对象，或按同款规则生成 `优先自建` / `家宽` / `家宽中转`、仅将非指向真实节点名的链式 `dialer-proxy` 对齐为 `"家宽中转"`、插入对应 `select` 组，并隔离 8 个底层池防回环；纯机场用户保持 23 组零私有空组）。如用户额外指定自定义 `fallback` 组名，再按 `examples/personal-override.example.yaml` 追加，并确保自建节点名排在 `自动选择` 之前。
3. 模板已默认内置农行防检测与关闭 `tun.enable: false`；若用户需要前置个人规则、开启 `tun.enable: true` 或提供个人 DoH URL，按用户指定同步写入并在 `dns.nameserver` 首位插入。

### 4. 本地校验

1. 运行零联网校验脚本：
   ```bash
   python3 scripts/check_config.py local/clash-custom.yaml
   ```
   修复所有报错直到退出码为 `0`。
2. 若本机存在 `mihomo` 或 `verge-mihomo`，可执行内核语法检验（`-d` 工作目录备妥后运行 `mihomo -t -f local/clash-custom.yaml`）。
3. 交付 `local/clash-custom.yaml` 的绝对路径与导入检查方法。
