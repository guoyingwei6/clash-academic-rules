# Clash Academic Rules · 学术直连与 AI 增强分流规则

面向科研、AI 工具与日常高频场景的通用模块化 Clash / Mihomo（Clash Meta）纯规则仓库。公共仓库只维护规则、DNS 与基础策略组骨架（不耦合任何个人订阅、自建服务器或特殊节点命名规范），同时支持客户端零门槛直接导入，以及个人订阅与链式节点的本地自由扩展。

**作者：Yingwei Guo ([@guoyingwei6](https://github.com/guoyingwei6))**  
**在线发布页与本地配置合成：[https://guoyingwei6.github.io/clash-academic-rules/](https://guoyingwei6.github.io/clash-academic-rules/)**

---

## 分流规则与路由全景图

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/routing-architecture-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/routing-architecture-light.svg">
  <img alt="Clash Academic Rules 分流规则与路由全景图" src="docs/assets/routing-architecture-dark.svg" width="100%">
</picture>

### 六大类规则与默认分流速查

规则按 `mode: rule` 自上而下顺序匹配（首条命中即停止）：

| 优先级与类别 | 核心覆盖范围 | 命中策略组 | 默认出口（以及可手选扩展） |
|---|---|---|---|
| **P1 防误杀与精准去广告** | 农行 `msmp` 置顶防检测；`AdRules (.mrs)` + `reject`、精准拦截海外代理侧 `QUIC (UDP 443)` 置后于核心直连与学术域 | `REJECT` / `广告过滤` | `REJECT`（置于金融、核心直连与学术域之后，不误伤国内应用） |
| **P2 学术三层分流** | `Google Scholar` + 21 条 `Sci-Hub` / `Anna's Archive` / `LibGen` / `Z-Lib` 代理；22 条生信与开放科研增量域、`scholar-cn`/`scholar-!cn (.mrs)`、4 条 `Zotero`/`EndNote` 进程 | `谷歌服务` / `节点选择`<br>`🎓 学术直连` | 受限检索固定走代理；出版商与文献库进 `🎓 学术直连`（默认 `DIRECT`，支持一键切代理） |
| **P3 AI 全域路由** | 30 条零重叠 AI 增量域（Apple AI / Claude MCP / Antigravity / NotebookLM / Hailuo）、`category-ai-!cn (.mrs)`、`car-ai-process` 14 条桌面 AI 进程（域名与进程拆分托管） | `AI` | 默认 `节点选择` / `⚡️ 自动选择`；开启 `include-all` 可直接手选任意自建或链式节点 |
| **P4 国内 CDN 与海外专项** | `tencent`、`chinamobile`、`Apple-CN`、`Microsoft@CN`、`Steam@CN`、`GooglePlay@CN` 与 `WeChat`/`OneDrive` 进程先直连；`Telegram`、`GitHub`、`YouTube`、`TikTok`、`X`、`Google`、`Apple`、`Microsoft`、IP 泄露检测域 | `DIRECT` / `全局直连` 与对应 8 个专项组 | 国内服务与 CDN 直连；`微软服务` 默认 `DIRECT`，其余专项默认 `节点选择` |
| **P5 通用海外与国内域名** | `gfw (.mrs)` + `geolocation-!cn (.mrs)`；`.cn` + `cn-domain (.mrs)` | `节点选择` / `全局直连` | `⚡️ 自动选择`、6 大地区组与 `🌍 其他地区`；`.cn` 走 `全局直连` |
| **P6 纯 IP 置底与兜底** | `private-ip`、`telegram-ip`、`cn-ip`、`GEOIP(LAN, CN)`（纯 IP 置底且全带 `no-resolve`）；末尾 `MATCH` | 直连 IP → `DIRECT` / `全局直连`<br>`MATCH` → `漏网之鱼` | 纯 IP 置底避免域名阶段 DNS 泄露；`MATCH` 默认 `⚡️ 自动选择` |

---

## 核心特性

1. **学术三层分流（核心特色）** — 把 `Google Scholar` + 21 条 `Sci-Hub` / `Anna's Archive` / `LibGen` / `Z-Lib` 从学术直连集合中前置剥离并走代理（`car-academic-proxy`）；剔除与 MetaCubeX 重合及父子冗余后保留 22 条生信与科研增量域（`car-academic-extra`）+ 每日更新的 `MetaCubeX scholar-cn/!cn` + 4 条 `Zotero` / `EndNote` 进程（`car-academic-process`），全部汇入独立 **`🎓 学术直连`** 组，校内默认 `DIRECT` 保机构订阅权限，校外可一键切代理。
2. **AI 全域覆盖（核心特色）** — 剔除与 `category-ai-!cn` 重合项及父子冗余后，将 30 条独占 AI / Apple Intelligence / Claude MCP / Antigravity / NotebookLM 增量域名（`car-ai-domains`）与 14 条桌面 AI 进程（`car-ai-process`）拆分为独立规则集（配合 `MetaCubeX category-ai-!cn`），刻意剔除 `sentry` / `datadog` / `stripe` 等宽泛第三方域名，防止普通流量挤占 AI 节点额度。
3. **零节点命名约束 + `🌍 其他地区` 兜底** — 所有主要 `select` 组与 `⚡️ 自动选择` 均开启 `include-all: true` + `exclude-type: Direct`，过滤中英文官网/剩余流量/过期/低倍率提示（**故意保留 `ISP` 与 `测试`**）；其中自动测速 `url-test` 组（`⚡️ 自动选择` 及 6 大地区测速组）会额外跳过 `家宽/住宅/落地/residential` 避免误跑家宽流量，而 `AI`、`节点选择` 等手选 `select` 组继续完整展示；港台日新韩美之外的欧亚节点自动汇入 **`🌍 其他地区`**。
4. **全量 `RULE-SET` 封装与零重叠校验** — 全面使用每日自动构建的 27 个上游规则集（`MetaCubeX` / `Cats-Team AdRules` `.mrs` 与 `Loyalsoldier`）+ 9 个零重叠自托管分流集（`dist/rulesets/car-*.yaml`，共 36 个 `rule-providers`），22 个精简策略组，将 `rules:` 压缩为 45 条；构建时自动拦截重复、父子域名/通配/CIDR 重叠与孤立策略组，严格遵循「纯域名/进程前置 → 精准海外代理侧 QUIC 阻断 → 纯 IP 置底 + `no-resolve`」。
5. **分层 DNS（`direct-nameserver`）与 QUIC/TUN 预设** — `fake-ip`（`198.18.0.1/16`、`store-fake-ip`、含 `+.ts.net` 豁免）+ `direct-nameserver-follow-policy: true`，`private`/`ts.net`/`edu.cn` 独占 `system` 避免公网 DoH `NXDOMAIN` 竞速，国内 `geosite:cn` 走国内 DoH、海外走境外 DoH；Sniffer 支持 HTTP/TLS/QUIC 嗅探；TUN 默认关闭（按需在客户端开启），已预设旁路 RFC1918 内网及 Tailscale（`100.64.0.0/10` + `ts.net`）。
6. **纯静态本地合成** — 在线网页工作台 100% 在浏览器内存中合成 `clash-custom.yaml`，订阅链接、节点密钥与个人扩展均不离开本机。

---

## 规则地址与客户端用法

在线发布页与本地合成工具：[https://guoyingwei6.github.io/clash-academic-rules/](https://guoyingwei6.github.io/clash-academic-rules/)

- **GitHub Pages（推荐）**：`https://guoyingwei6.github.io/clash-academic-rules/dist/clash-academic-rules.yaml`
- **GitHub Raw**：`https://raw.githubusercontent.com/guoyingwei6/clash-academic-rules/main/dist/clash-academic-rules.yaml`
- **Clash.app（Hako）配套覆写脚本（推荐同时填入）**：`https://guoyingwei6.github.io/clash-academic-rules/dist/hako-override.js`
- **协议直链（按独立 Profile 导入，不含节点）**：
  - `clash://install-config?url=https%3A%2F%2Fguoyingwei6.github.io%2Fclash-academic-rules%2Fdist%2Fclash-academic-rules.yaml&name=Clash-Academic-Rules`
  - `hako://install-config?url=https%3A%2F%2Fguoyingwei6.github.io%2Fclash-academic-rules%2Fdist%2Fclash-academic-rules.yaml&name=Clash-Academic-Rules`

> [!NOTE]
> 上述直链提供的是**纯规则模板**（不含节点、默认关闭 TUN）：
> - **Clash.app（Hako）推荐用法**：
>   1. 复制 GitHub Pages 规则链接，进入 **「规则库 → 添加规则方案 → 通过链接导入规则方案」**；
>   2. 到 **「配置 → 节点来源和规则方案」** 绑定你的 **「节点库」** 与该规则方案；
>   3. 进入该配置的 **「覆写脚本 → 添加脚本 → 链接」**，填入上面的 `hako-override.js` 地址即可自动补全完整 `dns`、`sniffer`（HTTP/TLS/QUIC）与个人自建 `url-test` 组过滤正则（不会覆写你的 TUN 与本地节点）。
> - **Clash Verge Rev / Mihomo Party / FlClash**：请使用网页端 **「本地合并节点」** 合成后导入（导入客户端后按需手动开启 TUN）。
> - **本地添加个人例外规则**：若需要额外的个人直连/代理域名，无需修改公共规则；在 Clash.app 的 **「配置 → 自定义规则」** 本地添加即可，规则方案自动更新时不会被覆盖。

---

## 进阶：搭配本地自定义节点与链式代理

本规则不限制节点命名，你可以按手中节点自由组合：

### 1. 仅使用订阅，或加入普通自建节点（任意命名）

直接通过网页「本地合并节点」粘贴订阅链接和自定义节点 YAML 即可，节点保持原名（例如 `My-Custom-VPS`）：
- `⚡️ 自动选择`、6 大地区测速组与 `🌍 其他地区` 会自动收录所有节点并排除信息提示节点。
- `节点选择`、`AI`、各专项服务组已开启 `include-all: true`，在客户端策略面板里可直接点选你的自建节点，无需添加任何特殊前缀。

### 2. 配置双跳链式出站（订阅作中转 → 独立落地出口）

如果你既有机场/高速订阅，又有需要通过中转再出站的干净落地节点（如静态住宅 SOCKS5 / 独享落地），只需在**你本地节点配置**中为该落地节点加上一行 `dialer-proxy`：

```yaml
proxies:
  - name: "My-Chained-Exit"
    type: socks5
    server: REPLACE_WITH_YOUR_EXIT_HOST
    port: 1080
    username: REPLACE_WITH_YOUR_EXIT_USERNAME
    password: REPLACE_WITH_YOUR_EXIT_PASSWORD
    udp: true
    dialer-proxy: "⚡️ 自动选择"  # 也可写具体地区组，如 "🇯🇵 日本节点" 或 "🇺🇸 美国节点"
```

导入后，在客户端把 `AI`（或你需要的指定策略组）切换为选中 `My-Chained-Exit`，流量便会经由订阅测速节点中转后从该落地出口访问目标站点（完整脱敏模板见 [`examples/my-nodes.example.yaml`](examples/my-nodes.example.yaml)）。

### 3. 可选：在本地新增故障转移组（`fallback`）

如果希望「主力自建可用时优先走自建、自建挂掉时自动切回测速池」，可在你本地覆写配置中追加一个 `fallback` 组（**务必把具体自建节点名写在 `⚡️ 自动选择` 前面，且不要同时混用 `include-all: true`**）：

```yaml
extra-proxy-groups:
  - name: 我的主力节点
    type: fallback
    url: https://www.gstatic.com/generate_204
    interval: 300
    proxies:
      - "My-Custom-VPS"
      - "⚡️ 自动选择"
```

更多本地覆写示例（自定义加密 DoH、服务器 `/32` TUN 旁路、前置个人规则）可查看 [`examples/personal-override.example.yaml`](examples/personal-override.example.yaml)。

---

## AI Agent 一句话本地装配

如果你使用 **Claude Code**、**Codex** 或 **Antigravity**，克隆本仓库后可直接将 [`agent/install.prompt.md`](agent/install.prompt.md) 发给 Agent（工作流见 [`agent/SKILL.md`](agent/SKILL.md)）：
- 你的订阅与个人节点只写入受 `.gitignore` 保护的 `local/` 目录。
- 生成后会自动运行离线校验脚本：
  ```bash
  python3 scripts/check_config.py local/clash-custom.yaml
  ```

---

## 导入后 3 步快速验收清单

1. **检查测速与地区组**：确认 `⚡️ 自动选择`、港台日新韩美 6 大地区组与 `🌍 其他地区` 能正常加载节点，且信息提示节点已被过滤（`ISP` / `测试` 节点保持可见）。
2. **验证学术三层与 AI 路由**：访问 `nature.com` / `ieeexplore.ieee.org` 应命中 `🎓 学术直连`（可一键切换代理），访问 `scholar.google.com` 应命中 `谷歌服务`；访问 Claude / ChatGPT / Gemini / Hugging Face 应命中 `AI`。
3. **验证自定义或链式节点（如配置）**：在 `AI` 或 `节点选择` 中确认能直接看到并选中你的自定义节点；如配置了 `dialer-proxy`，访问 `ipinfo.io` 核对出口 IP 为落地端而非直连本机或中转 IP。

---

## 自定义修改与本地构建

不要直接编辑 `dist/` 下的生成文件；如需修改规则或参数，请编辑 `custom/` 下对应源文件后运行构建与校验：

```bash
python3 scripts/build.py
python3 scripts/check_config.py <你的合并配置文件.yaml>
```

## 致谢

- [MetaCubeX / mihomo](https://github.com/MetaCubeX/mihomo) 与 [MetaCubeX / meta-rules-dat](https://github.com/MetaCubeX/meta-rules-dat) — Mihomo 内核与每日更新 `.mrs` 规则集
- [Cats-Team / AdRules](https://github.com/Cats-Team/AdRules) 与 [Loyalsoldier / clash-rules](https://github.com/Loyalsoldier/clash-rules) — 去广告与基础规则集合
- [SukkaW / Surge](https://github.com/SukkaW/Surge)、[powerfullz / override-rules](https://github.com/powerfullz/override-rules) 与 [n0de-sudo / Perfect-Rules](https://github.com/n0de-sudo/Perfect-Rules) — 纯域名优先防泄露架构、AI 域名整理与地区排除思路参考
- [LOWERTOP / Shadowrocket](https://github.com/LOWERTOP/Shadowrocket) — 代理侧 QUIC 与国内金融直连防误杀思路参考
