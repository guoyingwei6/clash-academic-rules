# Clash Academic Rules · 学术与 AI 增强分流规则

面向科研、AI 工具与日常高频场景设计的模块化 Clash / Mihomo（Clash Meta）分流规则仓库。所有规则与参数保存在 `custom/` 目录，通过 `scripts/build.py` 与 GitHub Actions 自动编译发布为三档开箱即用版本，并提供纯前端本地配置生成器与一键导入页。

**作者：Yingwei Guo ([@guoyingwei6](https://github.com/guoyingwei6))**  
**在线发布页与本地配置生成器：[https://guoyingwei6.github.io/clash-academic-rules/](https://guoyingwei6.github.io/clash-academic-rules/)**

---

## 分流规则与路由全景图

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/routing-architecture-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/routing-architecture-light.svg">
  <img alt="Clash Academic Rules 分流规则与三层出站路由全景图" src="docs/assets/routing-architecture-dark.svg" width="100%">
</picture>

### 六大类规则与三档默认分流速查

规则按 `mode: rule` 自上而下顺序匹配（首条命中即停止），六大类核心规则及三档版本默认出口如下：

| 优先级与类别 | 核心覆盖范围 | 命中策略组 | 通用标准版 (`universal`) 默认出口 | 双层进阶版 (`selfhosted`) 默认出口 | 完整三层版 (`full_isp`) 默认出口 |
|---|---|---|---|---|---|
| **P1 广告拦截与防检测** | 农行 `msmp` 防检测、`Advertising` + `reject`、代理前 `QUIC (UDP 443)` | `REJECT` / `广告过滤` | `REJECT`（阻断） | `REJECT`（阻断） | `REJECT`（阻断） |
| **P2 学术直连与文献工具** | 36 个学术域名（Nature/IEEE/Elsevier/arXiv/CNKI）、`Scholar`、`Zotero`/`EndNote` | `DIRECT` / `全局直连` | `DIRECT`（直连保权限） | `DIRECT`（直连保权限） | `DIRECT`（直连保权限） |
| **P3 AI 全域路由** | 58 个 AI 与 Apple AI 域名、`OpenAI`/`Claude`/`Gemini` 规则集、13 条桌面 AI 进程 | `AI` | `节点选择`（机场测速） | `🛠 优先自建`（fallback 机场） | `🏠 家宽`（经 `🚇 家宽中转`） |
| **P4 海外专项与常见服务** | `Telegram`(含 CIDR)、`GitHub`、`YouTube`、`TikTok`、`X`、`google`、`apple`、`Microsoft`、`Gmail` | 对应 8 个专项组 + `节点选择` | `微软服务` 直连；其余走 `节点选择` | `微软服务` 直连；其余走 `优先自建` | `微软服务` 直连；其余走 `优先自建`（可切 `🏠 家宽`） |
| **P5 通用海外代理与办公** | `proxy` + `gfw` + `tld-not-cn` 规则集、`wpsoffice`/`wpscloudsvr` 进程 | `优先自建` / `节点选择` | 自动重映射 → `节点选择` | `🛠 优先自建`（fallback 机场） | `🛠 优先自建`（fallback 机场） |
| **P6 国内刚需与最终兜底** | 内网/Tailscale、`.cn`、`WeChat`、`ChinaMobile`、`jpush`、`DeepSeek`/`Kimi`、`direct`/Geo-CN；末尾 `MATCH` | 国内 → `DIRECT` / `全局直连`<br>`MATCH` → `漏网之鱼` | 国内 `DIRECT`；`MATCH` 走 `⚡️ 自动选择` | 国内 `DIRECT`；`MATCH` 走 `⚡️ 自动选择` | 国内 `DIRECT`；`MATCH` 走 `⚡️ 自动选择` |

---

## 核心特性

1. **学术直连增强** — 内置 36 个主流出版商与文献数据库域名直连规则，并叠加 blackmatrix7 `Scholar` 规则集，覆盖 Nature、IEEE、Springer、Elsevier/ScienceDirect、Wiley、arXiv、Web of Science、Scopus、Zotero、EndNote 等平台，保障校园网与机构 IP 访问权限不被误代理。
2. **AI 四层全覆盖与防风控链式出站** — 23 个核心 AI 域名 + 35 条 Apple Intelligence / AI 补充域名 + blackmatrix7 `OpenAI` / `Claude` / `Gemini` 规则集 + 23 条桌面端 `PROCESS-NAME` 进程规则，并支持在完整版中通过 `🏠 家宽` 经由 `🚇 家宽中转` 链式出站降低风控概率。
3. **国内高频刚需直连与精准拦截** — 在规则前置层优先命中 `WeChat`、`ChinaMobile`、极光推送 `jpush.cn`、`icostapp.com` 与 `.cn` 短路直连，消除常见 App 延迟与风控拦截；附带农行 App 防代理检测拦截（`msmp.abchina.com.cn -> REJECT`）。
4. **大规模去广告** — 集成 blackmatrix7 `Advertising` 与 `reject` 规则集并置于分流规则靠前位置，优先拦截常见广告与追踪域名。
5. **6 大地区自动测速与低噪声过滤** — 内置 `🇭🇰 香港节点`、`🇹🇼 台湾节点`、`🇯🇵 日本节点`、`🇸🇬 新加坡节点`、`🇰🇷 韩国节点`、`🇺🇸 美国节点` 六个 `url-test` 分组，自动剔除官网、剩余流量、过期提醒、低倍率等提示性信息节点。
6. **DNS 与 TUN 防泄漏优化** — 启用 `fake-ip`（`198.18.0.1/16`）、`respect-rules: true`、国内/海外 DoH 分流与 `nameserver-policy`，屏蔽代理侧 QUIC（UDP 443），TUN 默认旁路 RFC1918 内网与 Tailscale `100.64.0.0/10` 网段。
7. **纯静态零后端配置生成** — 在线网页端 100% 在本地浏览器中读取 `dist/rules-bundle.json` 合并订阅与节点并校验输出，不向任何服务器上传订阅链接或节点密钥。

---

## 30 秒版本选择

请根据你实际拥有的节点类型选择对应版本，避免因策略组匹配不到节点而触发静默直连：

| 版本 | 适用人群 | 包含核心策略组 | 需要准备的节点 | 推荐度 |
|---|---|---|---|---|
| **通用标准版**<br>`dist/clash-rules-universal.yaml` | 仅使用机场订阅的绝大多数用户 | `⚡️ 自动选择`、`节点选择`、6 大地区分组、AI/流媒体/常见服务组 | 仅需 1 个及以上机场订阅 | **默认主推** |
| **双层进阶版**<br>`dist/clash-rules-selfhosted.yaml` | 有自建 VPS 节点，同时保留机场兜底 | 在通用版基础上增加 `优先自建`（`fallback`） | 机场订阅 + 至少 1 个 `🛠 ` 前缀自建节点 | 进阶推荐 |
| **完整三层链式版**<br>`dist/clash-rules-full-isp.yaml` | 需要“机场/中转 → 家宽落地”防风控 | 在双层版基础上增加 `🏠 家宽` 与 `🚇 家宽中转` | 机场订阅 + `🛠 ` 自建节点 + `🏠 ` 家宽 SOCKS5 | 高级定制 |

---

## 一键导入与订阅地址

推荐直接访问在线发布页使用「一键导入」或「本地配置生成器」：[https://guoyingwei6.github.io/clash-academic-rules/](https://guoyingwei6.github.io/clash-academic-rules/)

### 各版本订阅直链

| 版本 | GitHub Pages（推荐） | GitHub Raw |
|---|---|---|
| 通用标准版（默认） | `https://guoyingwei6.github.io/clash-academic-rules/dist/clash-rules-universal.yaml` | `https://raw.githubusercontent.com/guoyingwei6/clash-academic-rules/main/dist/clash-rules-universal.yaml` |
| 双层进阶版（机场 + 自建） | `https://guoyingwei6.github.io/clash-academic-rules/dist/clash-rules-selfhosted.yaml` | `https://raw.githubusercontent.com/guoyingwei6/clash-academic-rules/main/dist/clash-rules-selfhosted.yaml` |
| 完整三层链式版 | `https://guoyingwei6.github.io/clash-academic-rules/dist/clash-rules-full-isp.yaml` | `https://raw.githubusercontent.com/guoyingwei6/clash-academic-rules/main/dist/clash-rules-full-isp.yaml` |

### Deep-Link 一键导入协议

已核对 Clash.app（Hako）与主流 Clash 客户端 URL Scheme，支持以下格式（请将 `<URL_ENCODED>` 替换为上述对应链接经过 URL 编码后的字符串）：

- **通用 Clash 客户端（Clash.app / Hako / Clash Verge / Mihomo Party）**：  
  `clash://install-config?url=<URL_ENCODED>&name=Clash-Academic-Rules`
- **Clash.app（Hako）专用 Scheme**：  
  `hako://install-config?url=<URL_ENCODED>&name=Clash-Academic-Rules`

> [!NOTE]
> 上述链接导出的是**纯规则模板**（不含任何节点与订阅）。请继续阅读下方「如何配置节点而不踩坑」选择适合你的客户端接入方式。

---

## 如何配置节点而不踩坑

### 1. 节点命名与链式字段规范（双层版 / 完整版必看）

策略组通过正则筛选自建与家宽节点，命名或字段不匹配会导致策略组为空：

| 节点类型 | 正确写法 ✅ | 错误写法 ❌ | 原因说明 |
|---|---|---|---|
| 自建 VPS 节点 | `name: "🛠 自建-TUIC"`<br>（`🛠` 后必须带 1 个半角空格） | `name: "自建-TUIC"` 或 `name: "🛠自建-TUIC"` | `优先自建` 依赖 `^🛠` 正则前缀识别自建节点，且保持统一空格规范可读性更好 |
| 家宽落地节点 | `name: "🏠 家宽-ISP"`<br>且必须含 `dialer-proxy: "🚇 家宽中转"` | `name: "家宽-ISP"` 或缺少 `dialer-proxy` | `🏠 家宽` 依赖 `^🏠` 识别；缺少 `dialer-proxy` 会导致直连家宽 IP 而非经过中转链路 |

### 2. 为什么没有自建或家宽节点时不要选三层版？

在 Mihomo 内核中，当某个策略组使用了 `include-all: true` 与 `filter` 正则过滤，但没有任何节点匹配该规则时，该策略组不会自动切换为机场节点，而是会静默回退到内置策略 **`COMPATIBLE`（行为等价于 `DIRECT` 直连）**。

因此：
- **没有自建/家宽节点**：请直接选择 `universal`（通用标准版），该版本已彻底移除 `优先自建` 与 `🏠 家宽` 组，相关规则安全映射至 `节点选择`，从根本上避免静默直连。
- **只有机场 + 自建节点**：选择 `selfhosted`（双层进阶版）。
- **同时具备自建节点与家宽 SOCKS5 落地**：选择 `full_isp`（完整三层链式版）。

### 3. 避开 Mihomo `proxies` 与 `include-all` 的顺序陷阱

在 Mihomo 中，如果一个策略组同时配置了静态 `proxies:`（例如只放了一个兜底组 `⚡️ 自动选择`）和 `include-all: true` + `filter: "^🛠"`，内核会**始终把 `proxies` 列表排在 `include-all` 之前**，导致 `fallback` 组永远优先命中机场测速组而绕过你的自建节点。

本仓库在 **在线网页本地生成器** 与 **`agent/SKILL.md` 自动装配流程** 中，会自动将你填写的 `🛠 ` 自建节点名按顺序放在 `优先自建` 的最前面，仅把 `⚡️ 自动选择` 置于列表末尾作为兜底，彻底避开该排序陷阱。

### 4. 客户端接入与 Sub-Store 兼容

- **Clash.app（Hako）用户推荐用法（规则方案 / Rule Scheme）**：  
  一键导入后，在 Clash.app 中将其作为**「规则方案」**使用（「添加配置，选择节点来源和规则方案」/「管理规则方案」），再绑定你自己的机场或自建节点来源，即可享受规则方案自动同步更新，无需每次手动合并节点。
- **Clash Verge Rev / Mihomo Party / FlClash 等客户端**：  
  请打开 [在线本地配置生成器](https://guoyingwei6.github.io/clash-academic-rules/)（或克隆本仓库在本地使用 AI Agent），填入你的机场订阅与可选自建/家宽节点后直接下载完整的 `clash-custom.yaml` 导入即可。
- **Sub-Store 模板兼容**：  
  `dist/clash-rules-*.yaml` 保持标准的顶部配置、`proxy-groups`、`rule-providers` 与 `rules` 结构，可直接作为 Sub-Store 的 Clash/Mihomo 配置模板引用，或由 Sub-Store 注入你的组合订阅节点。

---

## AI Agent 一句话自动配置

如果你使用 **Claude Code**、**Codex** 或 **Antigravity**，可以直接克隆本仓库后把 [`agent/install.prompt.md`](agent/install.prompt.md) 的内容粘贴给你的 Agent（Agent 会遵循 [`agent/SKILL.md`](agent/SKILL.md) 流程执行）：

1. Agent 会先向你交互式询问：选定档位、机场订阅链接、可选自建节点与家宽 SOCKS5 信息（不会擅自编造节点，也不会在最终产物里保留占位符）。
2. 你的个人节点与订阅仅保存在受 `.gitignore` 保护的 `local/my-nodes.yaml` 与 `local/clash-custom.yaml` 中。
3. 生成后会自动运行零联网自检脚本确认无占位符、无空策略组陷阱与链式字段缺失：
   ```bash
   python3 scripts/check_config.py local/clash-custom.yaml
   ```

---

## 导入后 3 步快速验收清单

1. **检查节点与地区测速组**：打开客户端策略组面板，确认 `⚡️ 自动选择` 与 6 个地区组（香港/台湾/日本/新加坡/韩国/美国）均能正常加载节点并测出延迟，且列表中已过滤官网/流量/到期提示节点。
2. **验证分流与学术直连**：访问国内 `.cn` 站点、微信或学术出版商（如 `nature.com`、`ieeexplore.ieee.org`）查看连接日志命中 `DIRECT` / `Scholar`；访问 OpenAI / Claude / Gemini 查看流量命中 `AI`（或 `节点选择`）策略组。
3. **验证自建与家宽链式出站（如启用进阶/完整版）**：在 `优先自建` 中确认 `🛠 ` 自建节点排在 `⚡️ 自动选择` 之前；若启用 `full_isp`，触发 `🏠 家宽` 连通性测试并确认出口 IP 为你的家宽落地 IP 而非机场节点 IP。

---

## `custom/` 目录与自定义构建

如需调整默认规则、分组或参数，请勿直接修改 `dist/`（每次构建都会覆盖），而是编辑 `custom/` 下对应文件：

| 路径 | 用途 |
|---|---|
| `custom/header.txt` | 输出文件头部注释模板（含 `{date}` 与 `{variant}`） |
| `custom/general.yaml` | 全局运行模式、`sniffer` 与 `tun` 参数 |
| `custom/dns.yaml` | `fake-ip`、DoH 服务器与 `nameserver-policy` |
| `custom/rule-providers.yaml` | 远程规则集合定义（Loyalsoldier & blackmatrix7） |
| `custom/groups.yaml` | 策略组定义及三档版本生成规则 |
| `custom/remove_groups.conf` | 统一裁剪的低频策略组列表 |
| `custom/rules/*.txt` | 按分类拆分的直连、拦截、AI、学术、进程与规则排序模板 |

本地修改后运行以下命令重新编译所有变体与 `dist/rules-bundle.json`：

```bash
python3 scripts/build.py
```

---

## 致谢

- [MetaCubeX / mihomo](https://github.com/MetaCubeX/mihomo) — 强大的新一代 Clash 内核
- [Loyalsoldier / clash-rules](https://github.com/Loyalsoldier/clash-rules) — 高质量基础分流规则集合
- [blackmatrix7 / ios_rule_script](https://github.com/blackmatrix7/ios_rule_script) — 去广告、Scholar 学术、WeChat、ChinaMobile 与 AI 分流规则集
- [LOWERTOP / Shadowrocket](https://github.com/LOWERTOP/Shadowrocket) — 分流策略分组设计参考
