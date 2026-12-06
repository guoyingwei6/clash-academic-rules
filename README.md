# Clash Academic Rules · 学术直连与 AI 增强分流规则（v2.2）

面向科研、AI 工具与日常高频场景的通用模块化 Clash / Mihomo（Clash Meta）纯规则仓库。公共仓库只维护纯文字策略组骨架、规则集与通用 DNS/Sniffer 配置（不耦合任何个人订阅、自建服务器或特殊节点命名规范），同时支持客户端零门槛直接导入，以及本机按需动态组装自建与家宽链式节点。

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

| 优先级与类别 | 核心覆盖范围 | 命中策略组 | 默认出口（以及按需动态扩展） |
|---|---|---|---|
| **P1 防误杀与精准去广告** | 农行 `msmp` 置顶防检测；`AdRules (.mrs)` + `reject`、精准拦截海外代理侧 `QUIC (UDP 443)` 置后于核心直连与学术域 | `REJECT` / `广告过滤` | `REJECT`（置于金融、核心直连与学术域之后，不误伤国内应用） |
| **P2 学术三层分流** | `Google Scholar` + 21 条 `Sci-Hub` / `Anna's Archive` / `LibGen` / `Z-Lib` 代理；22 条生信与开放科研增量域、`scholar-cn`/`scholar-!cn (.mrs)`、4 条 `Zotero`/`EndNote` 进程 | `谷歌服务` / `节点选择`<br>`学术直连` | 受限检索固定走代理；出版商与文献库进 `学术直连`（默认 `DIRECT`，支持一键切代理或切 `优先自建`） |
| **P3 AI 全域路由** | 30 条零重叠 AI 增量域（Apple AI / Claude MCP / Antigravity / NotebookLM / Hailuo）、`category-ai-!cn (.mrs)`、`car-ai-process` 14 条桌面 AI 进程（域名与进程拆分托管） | `AI` | 纯机场默认 `节点选择` / `自动选择`；本机含家宽或链式节点时自动将 `家宽` 置为 `AI` 首位 |
| **P4 国内 CDN 与海外专项** | `tencent`、`chinamobile`、`Apple-CN`、`Microsoft@CN`、`Steam@CN`、`GooglePlay@CN` 与 `WeChat`/`OneDrive` 进程先直连；`Telegram`、`GitHub`、`YouTube`、`TikTok`、`X`、`Google`、`Apple`、`Microsoft`、IP 泄露检测域 | `DIRECT` / `全局直连` 与对应 8 个专项组 | 国内服务与 CDN 直连；`微软服务` 默认 `全局直连 -> 节点选择`，其余专项默认 `节点选择`（可按需置入 `优先自建` / `家宽`） |
| **P5 通用海外与国内域名** | `gfw (.mrs)` + `geolocation-!cn (.mrs)`；`.cn` + `cn-domain (.mrs)` | `节点选择` / `全局直连` | `自动选择`、6 大地区组与 `其他地区`；`.cn` 走 `全局直连` |
| **P6 纯 IP 置底与兜底** | `private-ip`、`telegram-ip`、`cn-ip`、`GEOIP(LAN, CN)`（纯 IP 置底且全带 `no-resolve`）；末尾 `MATCH` | 直连 IP → `DIRECT` / `全局直连`<br>`MATCH` → `漏网之鱼` | 纯 IP 置底避免域名阶段 DNS 泄露；`MATCH` 默认 `自动选择` |

---

## 核心特性

1. **学术三层分流（核心特色）** — 把 `Google Scholar` + 21 条 `Sci-Hub` / `Anna's Archive` / `LibGen` / `Z-Lib` 从学术直连集合中前置剥离并走代理（`car-academic-proxy`）；剔除与 MetaCubeX 重合及父子冗余后保留 22 条生信与科研增量域（`car-academic-extra`）+ 每日更新的 `MetaCubeX scholar-cn/!cn` + 4 条 `Zotero` / `EndNote` 进程（`car-academic-process`），全部汇入独立 **`学术直连`** 组，校内默认 `DIRECT` 保机构订阅权限，校外可一键切代理。
2. **AI 全域覆盖（核心特色）** — 剔除与 `category-ai-!cn` 重合项及父子冗余后，将 30 条独占 AI / Apple Intelligence / Claude MCP / Antigravity / NotebookLM 增量域名（`car-ai-domains`）与 14 条桌面 AI 进程（`car-ai-process`）拆分为独立规则集（配合 `MetaCubeX category-ai-!cn`），刻意剔除 `sentry` / `datadog` / `stripe` 等宽泛第三方域名，防止普通流量挤占 AI 节点额度；本机配好家宽/链式节点后自动把 `家宽` 置为 `AI` 首选。
3. **纯分层策略组 + `其他地区` 兜底** — 公开模板采用纯文字 22 组命名与统一 `clash-verge-rev` SVG 图标：12 个手动 `select` 组（`节点选择`、各专项、`漏网之鱼`等）保持纯分层引用，不再开启 `include-all` 平铺 100+ 机场单节点；仅 `自动选择`、6 大地区测速组与 `其他地区` 8 个底层节点池开启 `include-all: true` + `exclude-type: Direct`，过滤中英文官网/剩余流量/过期/低倍率提示（**保留 `ISP` 与 `测试`**），自动测速池额外跳过 `家宽/住宅/落地/residential`，其余欧亚节点自动汇入 **`其他地区`**。
4. **本机按需动态组装（零隐私、纯机场零空组）** — 公共仓库绝不预置 `优先自建`、`家宽`、`家宽中转` 等空组；无论使用 Clash.app（Hako）配套脚本 `dist/hako-override.js` 还是网页工作台 Tab 2，都会在**用户本机**按静态节点（`proxies`）的存在情况实时按需组装并隔离底层机场池（详见下方专项章节）。
5. **全量 `RULE-SET` 封装与零重叠校验** — 全面使用每日自动构建的 27 个上游规则集（`MetaCubeX` / `Cats-Team AdRules` `.mrs` 与 `Loyalsoldier`）+ 9 个零重叠自托管分流集（`dist/rulesets/car-*.yaml`，共 36 个 `rule-providers`），22 个公共策略组，将 `rules:` 压缩为 45 条；构建时自动拦截重复、父子域名/通配/CIDR 重叠与孤立策略组，严格遵循「纯域名/进程前置 → 精准海外代理侧 QUIC 阻断 → 纯 IP 置底 + `no-resolve`」。
6. **分层 DNS（`direct-nameserver`）与 QUIC/TUN 预设** — `fake-ip`（`198.18.0.1/16`、`store-fake-ip`、含 `+.ts.net` 豁免）+ `direct-nameserver-follow-policy: true`，`private`/`ts.net`/`edu.cn` 独占 `system` 避免公网 DoH `NXDOMAIN` 竞速，国内 `geosite:cn` 走国内 DoH、海外走境外 DoH；Sniffer 支持 HTTP/TLS/QUIC 嗅探；TUN 默认关闭（按需在客户端开启），已预设旁路 RFC1918 内网及 Tailscale（`100.64.0.0/10` + `ts.net`）。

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
>   2. 到 **「配置 → 节点来源和规则方案」** 绑定你的 **「节点库」**（订阅与可选静态自建/家宽节点）和该规则方案；
>   3. 进入该配置的 **「覆写脚本 → 添加脚本 → 链接」**，填入上面的 `hako-override.js` 地址：脚本会在本机自动补全完整 `dns`、`sniffer`（HTTP/TLS/QUIC）与 `url-test` 过滤正则，并**按你本地静态节点动态组装 `优先自建` / `家宽` / `家宽中转`**（刻意不触碰你的 `tun` 设置）；若想隐藏左侧图标，可在代理页显示设置将 `Type Icons` 切换为 `None`；
>   4. **后续一键更新**：当仓库规则或脚本更新时，在 Hako 中点击 **「规则库 → 更新」** 以及配置内的 **「覆写脚本 → 全部更新」** 并重载配置即可，你的「节点库」与「自定义规则」不会被覆盖。
> - **Clash Verge Rev / Mihomo Party / FlClash**：请使用网页端 **「本地合并节点」（Tab 2）** 在浏览器本机合成后导出 `clash-custom.yaml`（导入客户端后按需手动开启 TUN）。
> - **本地添加个人例外规则**：若需要额外的个人直连/代理域名，无需修改公共规则；在 Clash.app 的 **「配置 → 自定义规则」** 本地添加即可，规则方案自动更新时不会被覆盖。

---

## 分层策略组架构与本机按需动态组装（v2.2 核心机制）

### 1. 公开分层骨架与零隐私边界

- **纯文字策略组 + 统一矢量图标（为什么去 Emoji 而保留 `icon`）**：公共仓库 `dist/clash-academic-rules.yaml` 只维护 22 个纯文字策略组（去掉所有组名 Emoji 前缀：`节点选择`、`自动选择`、`学术直连`、`AI`、`谷歌服务`、`YouTube`、`电报消息`、`TikTok`、`X(Twitter)`、`微软服务`、`苹果服务`、`邮件`、`香港节点`、`台湾节点`、`日本节点`、`新加坡节点`、`韩国节点`、`美国节点`、`其他地区`、`广告过滤`、`全局直连`、`漏网之鱼`），并统一配备 `clash-verge-rev` 同源 SVG `icon:`。这样做一方面消除「部分组带 Emoji、部分组不带」以及「图标 + Emoji 重复叠加」的混乱；另一方面在 Clash.app（Hako）代理页显示设置中可通过 `Type Icons`（`Standard` / `Icon Only` / `None`）一键切换或隐藏 SVG 图标，而写死在分组名里的 Emoji 客户端无法关闭。
- **手动 `select` 组不平铺 100+ 机场单节点**：12 个手动 `select` 组不再开启 `include-all: true`，面板上只保留清晰的下级分组与策略出口（仅 8 个底层节点池 `自动选择`、6 大地区组、`其他地区` 开启 `include-all: true` + `exclude-type: Direct`）。
- **总控联动分层速览**（动态组仅在本机存在对应静态节点时按需出现）：
  ```text
  节点选择 (select) ─▶ [优先自建 (fallback，有自建时首位)] ─▶ 自建节点... ─(故障回退)─▶ 自动选择 (纯机场)
                    ├─▶ 自动选择 / 6 大地区 / 其他地区 (底层机场池)
                    └─▶ 全局直连
  AI (select)       ─▶ [家宽 (select，有家宽/链式节点时首位)] ─(dialer-proxy)─▶ 家宽中转 (select: 自动选择 / 6 大地区 / 其他地区)
  ```
- **绝对隐私边界**：GitHub 仓库和 `dist/` 产物里**零个人 IP、零域名、零订阅链接、零特殊节点命名、零预置私有分组**。所有静态节点识别、链式属性对齐与动态组拼装均只在**用户本机**执行——Clash.app 通过 `dist/hako-override.js` 在内核加载配置时就地组装，其他客户端通过网页工作台 Tab 2 在浏览器内存中本地合成。

### 2. 三种用户场景下的本机自动识别与动态组装

`dist/hako-override.js`（Hako 覆写脚本）与网页工作台 Tab 2 本地合并器采用**完全一致**的识别与组装规则（以 `config.proxies` 静态节点列表与 `proxy-providers` 订阅存在情况为输入）：

| 用户场景 | 本地节点特征识别 | 本机动态生成的策略组 | 核心策略组顺位联动 | 底层 8 池防回环机制 |
|---|---|---|---|---|
| **1. 纯机场用户** | 无静态 `proxies`（或仅信息/`direct` 节点） | **0 个私有组、0 个空组**（保持 22 个公共组） | `节点选择` 默认 `自动选择`；`AI` 默认 `节点选择` | 保持公共 `include-all: true`（仅存在订阅节点） |
| **2. 机场 + 自建 VPS** | 存在普通静态自建节点（无 `dialer-proxy` 且名称不含 `家宽/住宅/落地/residential`） | 自动生成 **`优先自建`**（`type: fallback`，图标 `guard.svg`）：成员为 `[...自建节点, 自动选择]`（无机场时仅含自建节点） | `优先自建` 自动置入 **`节点选择` 首位**；并插入 `AI`、7 大常规专项组、`学术直连`、`微软服务`、`漏网之鱼` 的 `节点选择` 之后 | 若同时有订阅，8 个底层池自动去掉 `include-all` / `include-all-proxies`（保留既有 `use` 或改为 `include-all-providers: true`），保持纯机场池 |
| **3. 机场 + 自建 + 家宽/链式落地** | 任一静态节点携带非空 `dialer-proxy`，或名称匹配 `家宽\|住宅\|落地\|residential`（忽略大小写） | 自动生成 **`家宽`**（`type: select`，`openwrt.svg`）与 **`家宽中转`**（`type: select`，`warp.svg`，成员为 `自动选择` + 6 地区组 + `其他地区`）；若有直连自建则同时生成 `优先自建` | **`家宽` 自动置入 `AI` 首位**，并在 `节点选择` 插至 `自动选择` 后、在 7 大常规专项与 `漏网之鱼` 插至 `节点选择`/`优先自建` 后；`家宽` 节点 `dialer-proxy` 自动对齐为 `"家宽中转"` | 有订阅时 8 池去除 `include-all` / `include-all-proxies`（保留 `use` 或设 `include-all-providers: true`）；若无订阅仅靠直连自建中转家宽，8 池 `exclude-filter` 自动追加排除家宽节点名，彻底杜绝 `dialer-proxy` 自循环 |

#### 场景详解与关键设计细节

1. **纯机场用户：零私有空组、零污染**  
   如果你只绑定机场订阅、没有任何自建或家宽节点，客户端面板里不会出现空荡荡的 `优先自建`、`家宽` 或 `家宽中转`，所有策略组即刻可用且顺位干净。
2. **机场 + 自建 VPS 用户：故障优先回退**  
   只要静态 `proxies` 里有任意命名的自建节点（例如 `My-Custom-VPS`），本机组装会自动创建 `fallback` 类型的 **`优先自建`** 组并置入 `节点选择` 首位：自建可用时默认走自建节点，自建超时或掉线时按 `health_check`（300s / 3000ms / 3 次失败）自动平滑回退到纯机场测速组 `自动选择`。
3. **机场 + 自建 + 家宽/链式落地用户：一键切换中转地区 + 防回环**  
   - **自动识别，不强迫改名**：无论你是显式写了 `dialer-proxy`，还是节点名带 `家宽` / `住宅` / `落地` / `residential`（例如 `US-Residential-01`、`日本-家宽`），本机都会自动将其归入 `家宽`。
   - **灵活 `select` 型 `家宽中转`**：若本地存在上游来源（机场订阅或直连自建），脚本/工作台会自动生成 `type: select` 的 **`家宽中转`**（成员按 `自动选择`、`香港节点`、`台湾节点`、`日本节点`、`新加坡节点`、`韩国节点`、`美国节点`、`其他地区` 排列）。默认由 `自动选择` 自动择优中转，也可在客户端策略面板里一键切为 `日本节点` 或 `美国节点` 等指定中转地区。
   - **自动对齐与旧中转组清理**：组装时会自动将所有家宽/链式节点的 `dialer-proxy` 对齐改写为 `"家宽中转"`，并（在 Hako 覆写中）幂等清理吸收此前手工残留的旧中转组，避免策略面板同时出现新旧两个中转组或断链引用。
   - **`AI` 首选联动**：生成 `家宽` 后，它会被自动插入 `AI` 策略组的首位，无需用户每次导入后手动调整 AI 出口。

### 3. 本地静态节点示例（按需粘贴即可）

在 Hako 节点库或网页 Tab 2「粘贴自定义节点 YAML」中直接贴入原始节点片段即可，完整脱敏模板见 [`examples/my-nodes.example.yaml`](examples/my-nodes.example.yaml)：

```yaml
proxies:
  # 1) 普通自建 VPS：任意命名，本机自动归入「优先自建」fallback 组并置入「节点选择」首位
  - name: "My-Custom-VPS"
    type: vless
    server: REPLACE_WITH_YOUR_VPS_IP
    port: 443
    uuid: REPLACE_WITH_YOUR_VLESS_UUID
    network: tcp
    tls: true
    udp: true
    flow: xtls-rprx-vision
    client-fingerprint: chrome
    servername: REPLACE_WITH_YOUR_REALITY_SNI
    reality-opts:
      public-key: REPLACE_WITH_YOUR_REALITY_PUBLIC_KEY
      short-id: REPLACE_WITH_YOUR_REALITY_SHORT_ID
      spider-x: /

  # 2) 家宽 / 链式落地：带有 dialer-proxy 或名称含家宽/住宅/落地/residential
  # 经 Hako 覆写或网页 Tab 2 合成时会自动对齐为 dialer-proxy: "家宽中转" 并置入「AI」首位；
  # 若不走动态组装而直接手合并原始规则模板，可写 dialer-proxy: "自动选择" 或具体地区组名。
  - name: "My-Chained-Exit"
    type: socks5
    server: REPLACE_WITH_YOUR_EXIT_HOST
    port: 1080
    username: REPLACE_WITH_YOUR_EXIT_USERNAME
    password: REPLACE_WITH_YOUR_EXIT_PASSWORD
    udp: true
    dialer-proxy: "家宽中转"
```

更多本地高级覆写示例（自定义加密 DoH、服务器 `/32` TUN 旁路、自定义命名 `fallback` 组、前置个人规则）可查看 [`examples/personal-override.example.yaml`](examples/personal-override.example.yaml)。

---

## AI Agent 一句话本地装配

如果你使用 **Claude Code**、**Codex** 或 **Antigravity**，克隆本仓库后可直接将 [`agent/install.prompt.md`](agent/install.prompt.md) 发给 Agent（工作流见 [`agent/SKILL.md`](agent/SKILL.md)）：
- 你的订阅与个人节点只写入受 `.gitignore` 保护的 `local/` 目录。
- 生成时会自动执行与 `dist/hako-override.js` 一致的本机按需动态组装，并运行离线校验脚本：
  ```bash
  python3 scripts/check_config.py local/clash-custom.yaml
  ```

---

## 导入后 3 步快速验收清单

1. **核对分层策略组与按需组装结果**：
   - 确认 `自动选择`、6 大地区组（`香港节点`、`台湾节点`、`日本节点`、`新加坡节点`、`韩国节点`、`美国节点`）与 `其他地区` 能正常加载机场节点，且官网/流量提示节点已被过滤（`ISP` / `测试` 节点保持可见），手动 `select` 组保持简洁分层不刷屏；
   - **纯机场用户**：确认面板无空组、无多余私有组；
   - **含静态节点用户**：有自建 VPS 时确认 `节点选择` 首位出现 `优先自建`；有家宽/链式节点时确认 `AI` 首位出现 `家宽`，且 `家宽中转` 仅包含机场测速/地区组而不包含家宽节点自身。
2. **验证学术三层与 AI 路由**：访问 `nature.com` / `ieeexplore.ieee.org` 应命中 `学术直连`（默认 `DIRECT`，可一键切代理或 `优先自建`），访问 `scholar.google.com` 应命中 `谷歌服务`；访问 Claude / ChatGPT / Gemini / Hugging Face 应命中 `AI`。
3. **验证家宽链式出口 IP（如配置）**：在 `AI` 中保持选中 `家宽`（并在 `家宽中转` 保持 `自动选择` 或任选地区），访问 `ipinfo.io` / `ifconfig.me` 核对出口 IP 为家宽落地端，而非直连本机或机场中转 IP。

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
