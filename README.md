# Clash Academic Rules · 学术直连与 AI 增强分流规则（v2.3）

面向科研、AI 工具与日常高频场景的通用模块化分流规则仓库，现已支持 **Clash.app (Hako)**、**Clash Verge Rev / Mihomo Party / FlClash** 与 **Shadowrocket (iOS 小火箭)** 多端同源兼容。公共仓库只维护纯文字策略组骨架、规则集与通用 DNS/Sniffer 配置（不耦合任何个人订阅、自建服务器或隐私参数），同时支持零门槛直接导入与本机按需动态组装自建/家宽链式节点。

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
| **P1 防误杀与精准去广告** | 农行 `msmp` 置顶防检测；`AdRules (.mrs)` 去广告、精准拦截海外代理侧 `QUIC (UDP 443)` 置后于核心直连与学术域 | `REJECT` / `广告过滤` | `REJECT`（置于金融、核心直连与学术域之后，不误伤国内应用） |
| **P2 学术三层分流** | `Google Scholar` + 21 条 `Sci-Hub` / `Anna's Archive` / `LibGen` / `Z-Lib` 代理；22 条生信与开放科研增量域、`scholar-cn`/`scholar-!cn (.mrs)`、4 条 `Zotero`/`EndNote` 进程 | `机场家宽` / `节点选择`<br>`学术直连` | `Google Scholar` 默认走 `机场家宽`（`fallback` 故障转移，防机房 IP 403），受限检索镜像走代理；出版商与文献库进 `学术直连`（默认 `DIRECT`，支持一键切代理或切 `优先自建`） |
| **P3 AI 全域路由** | 30 条零重叠 AI 增量域（Apple AI / Claude MCP / Antigravity / NotebookLM / Hailuo）、`category-ai-!cn (.mrs)`、`car-ai-process` 14 条桌面 AI 进程（域名与进程拆分托管） | `AI` | 纯机场默认 `节点选择` / `自动选择`（可选 `机场家宽` 故障转移池）；本机含静态家宽时自动将 `家宽` 置为 `AI` 首位 |
| **P4 国内 CDN 与海外专项** | `tencent`、`chinamobile`、`Apple-CN`、`Microsoft@CN`、`Steam@CN`、`GooglePlay@CN` 与 `WeChat`/`OneDrive` 进程先直连；`Telegram`、`GitHub`、`YouTube`、`TikTok`、`X`、`Google`、`Apple`、`Microsoft`、IP 泄露检测域 | `DIRECT` / `全局直连` 与对应 8 个专项组 | 国内服务与 CDN 直连；`微软服务` 默认 `全局直连 -> 节点选择`，其余专项默认 `节点选择`（可按需置入 `优先自建` / `家宽` / `机场家宽`） |
| **P5 通用海外与国内域名** | `geolocation-!cn (.mrs)`；`.cn` + `cn-domain (.mrs)` | `节点选择` / `全局直连` | `自动选择`、`地区选择`（6 个隐藏地区测速池）与 `机场家宽`（`fallback`）；`.cn` 走 `全局直连` |
| **P6 纯 IP 置底与兜底** | `private-ip`、`telegram-ip`、`cn-ip`、`GEOIP(LAN)`（纯 IP 置底且全带 `no-resolve`）；末尾 `MATCH` | 直连 IP → `DIRECT` / `全局直连`<br>`MATCH` → `漏网之鱼` | 纯 IP 置底避免域名阶段 DNS 泄露；`MATCH` 默认 `节点选择` |

---

## 核心特性

1. **学术三层分流（核心特色）** — 把 `Google Scholar`（走 `机场家宽` `fallback` 防机房 IP 403）+ 21 条 `Sci-Hub` / `Anna's Archive` / `LibGen` / `Z-Lib` 从学术直连集合中前置剥离并走代理（`car-academic-proxy`）；剔除与 MetaCubeX 重合及父子冗余后保留 22 条生信与科研增量域（`car-academic-extra`）+ 每日更新的 `MetaCubeX scholar-cn/!cn` + 4 条 `Zotero` / `EndNote` 进程（`car-academic-process`），全部汇入独立 **`学术直连`** 组，校内默认 `DIRECT` 保机构订阅权限，校外可一键切代理。
2. **AI 全域覆盖（核心特色）** — 剔除与 `category-ai-!cn` 重合项及父子冗余后，将 30 条独占 AI / Apple Intelligence / Claude MCP / Antigravity / NotebookLM 增量域名（`car-ai-domains`）与 14 条桌面 AI 进程（`car-ai-process`）拆分为独立规则集（配合 `MetaCubeX category-ai-!cn`），刻意剔除 `sentry` / `datadog` / `stripe` 等宽泛第三方域名，防止普通流量挤占 AI 节点额度；本机配好家宽/链式节点后自动把 `家宽` 置为 `AI` 首选。
3. **纯分层策略组 + `地区选择` 折叠与 `机场家宽`（`fallback`）** — 公开模板采用纯文字 23 组命名与统一 `clash-verge-rev` SVG 图标（**17 组可见 + 6 个隐藏地区测速池**）：15 个手动 `select` 组（`节点选择`、各专项、`地区选择`、`广告过滤`、`全局直连`、`漏网之鱼`）保持纯分层引用，不平铺机场单节点；业务组内不再铺开各国地区，而是统一收口为 1 项 **`地区选择`**（内含 `香港节点`、`台湾节点`、`日本节点`、`新加坡节点`、`美国节点`、`其他地区` 共 6 个 `hidden: true` 自动测速池，韩国并入 `其他地区`）；仅 8 个底层节点池开启 `include-all: true` + `exclude-type: Direct`（自动排除信息提示、保留 `免费` 与普通 `ISP`/`测试`、跳过 `家宽/住宅/落地/residential`）；`fallback` 故障转移组 **`机场家宽`** 专门收录机场家宽节点并按列表顺序自动故障转移（空池时 `empty-fallback: REJECT` 防误走直连），默认承接 `scholar.google`。
4. **多端同源兼容与本机动态组装（零隐私、纯机场零空组）** — 单一数据源 `custom/` 同时编译 **Clash.app (Hako)**（`clash-academic-rules.yaml` + `hako-override.js`）、**Clash Verge Rev / Mihomo Party**（`clash-override.js`）与 **Shadowrocket 小火箭**（`shadowrocket-academic.conf` + `car-*.list`），**FlClash / CMFA** 可通过网页工作台 Tab 2 本地合并生成完整 YAML。无论何种端，均在本机按静态节点动态组装 `优先自建`、`家宽`、`家宽中转`（纯机场保持零私有空组）。
5. **全量 `RULE-SET` 封装与零重叠校验** — 全面使用每日自动构建的 25 个上游规则集（`MetaCubeX` / `Cats-Team AdRules` `.mrs` 与 `Loyalsoldier`）+ 9 个零重叠自托管分流集（`dist/rulesets/car-*.yaml`，共 34 个 `rule-providers`；Shadowrocket 同步生成 6 个古典 `.list`），23 个公共策略组，将 Clash `rules:` 压缩为 42 条；构建时自动拦截重复、父子域名/通配/CIDR 重叠与孤立策略组。
6. **分层 DNS（`direct-nameserver`）与 QUIC/TUN 预设** — `fake-ip`（`198.18.0.1/16`、`store-fake-ip`、67 条去重白名单、零 `geosite:` 依赖）+ `direct-nameserver-follow-policy: true`，`rule-set:private-domain` 与 `+.ts.net` 走 `system`，`+.edu.cn` 优先 `system` 并回退国内 DoH（兼容 Apple NE），`rule-set:cn-domain` 走国内 DoH（`223.5.5.5` / `doh.pub#DIRECT`）、海外走境外 DoH（`1.1.1.1` / `8.8.8.8#节点选择`）；Sniffer 支持 HTTP/TLS/QUIC 嗅探（预设内网与高频国内应用白名单旁路）；TUN 默认关闭（按需在客户端开启），已预设旁路 RFC1918 内网及 Tailscale（`100.64.0.0/10` + `ts.net`）。

---

## 多客户端入口与用法（打开发布页可一键切换）

在线发布页与本地合成工具：[https://guoyingwei6.github.io/clash-academic-rules/](https://guoyingwei6.github.io/clash-academic-rules/)

| 客户端 | 推荐方式 / 产物链接（Pages） | 使用要点 |
|---|---|---|
| **Clash.app (Hako)** | 纯规则：`https://guoyingwei6.github.io/clash-academic-rules/dist/clash-academic-rules.yaml`<br>覆写脚本：`https://guoyingwei6.github.io/clash-academic-rules/dist/hako-override.js` | 1. 「规则库 → 通过链接导入」填入纯规则；<br>2. 「配置」绑定个人「节点库」与该规则方案；<br>3. 「覆写脚本 → 添加脚本（链接）」填入 `hako-override.js`；后续点「规则库更新 + 覆写脚本全部更新」再重载。如需隐藏组图标，在代理页把 `Type Icons` 设为 `None`。 |
| **Clash Verge Rev / Mihomo Party** | 通用覆写脚本：<br>`https://guoyingwei6.github.io/clash-academic-rules/dist/clash-override.js` | **Verge Rev** 在「订阅」右键编辑/全局扩展脚本（JavaScript）填入；**Mihomo Party** 在「覆写 → 远程覆写」填入并启用。完整注入 23 组与 42 条规则，保留原订阅节点与 TUN，单机场绝不误建 `优先自建`。 |
| **Shadowrocket（iOS 小火箭）** | 远程配置：<br>`https://guoyingwei6.github.io/clash-academic-rules/dist/shadowrocket-academic.conf`<br>一键拉起：`shadowrocket://config/add/https://guoyingwei6.github.io/clash-academic-rules/dist/shadowrocket-academic.conf` | 先在首页导入机场/自建节点，再通过发布页「导入到 Shadowrocket」或在「配置 → + → 从 URL 下载」添加并启用；复刻 23 组科研/AI 策略、「免费」节点参与测速、`机场家宽`（`fallback`）、公共 DoH 与代理侧 QUIC 阻断（`[MITM]` 默认关闭）。 |
| **FlClash / CMFA (Android)** | 网页 **「本地合并节点」（Tab 2）** | 不支持远程 JS 覆写，直接在发布页 Tab 2 输入订阅（及可选自建/家宽 YAML）在本地浏览器合成完整 `clash-custom.yaml` 导入。 |
| **可选模块 · Anti-PCDN & Telemetry (`REJECT-DROP`)** | 模块链接：<br>`https://guoyingwei6.github.io/clash-academic-rules/dist/modules/anti-pcdn.sgmodule` | Clash.app (Hako)「配置 → 模块 → 模块链接」或 Shadowrocket「模块」导入并开启即可，合并 58 条 PCDN/P2P 与客户端专用遥测域名（`REJECT-DROP` 静默丢包）；**无需开启 HTTPS 解密或装证书**，iPhone / Mac 均可用（若 Mac 桌面端偶发代理工具异常，优先临时关停含 `[Rule]` 的模块排查）。 |
| **iPhone 可选模块 · iOS App AdBlock Lite** | 模块链接：<br>`https://guoyingwei6.github.io/clash-academic-rules/dist/modules/ios-app-adblock.sgmodule` | 仅针对 iOS（`#!system=ios`），用纯声明式 `[URL Rewrite]` / `[Body Rewrite]` / `[Map Local]` 清理 B站、知乎、小红书、微信公众号、高德、美团、大众点评、百度网盘、网易云音乐广告，零外部 JS 脚本；**需在 iPhone 开启 HTTPS 解密并安装信任模块 CA 证书**（不解密银行、Apple、Google 或 AI 域名）。 |
| **可选通用模块 · AI & Media Unlock Check** | 模块链接：<br>`https://guoyingwei6.github.io/clash-academic-rules/dist/modules/unlock-check.sgmodule` | iPhone / Mac Clash.app 通用（兼容 Shadowrocket），**免 HTTPS 解密、零后台常驻、不含 `[Rule]`**；在「配置 → 模块 → 详情 → Panels」手动点击刷新，按当前生效路由探测出口 IP 与 ChatGPT、Claude、Gemini、Netflix、YouTube、Disney+ 解锁状态。 |

> [!NOTE]
> - **备用 GitHub Raw 地址**（发布页「更多选项」也可一键切换）：`https://raw.githubusercontent.com/guoyingwei6/clash-academic-rules/main/dist/<文件名>`。
> - **本地添加个人例外规则**：在 Clash.app 的 **「配置 → 自定义规则」** 本地添加即可，规则方案自动更新时不会被覆盖。

### 可选扩展模块使用说明

- **AI & Media Unlock Check（`dist/modules/unlock-check.sgmodule`）**：
  - **支持端与安全性**：iPhone 与 Mac 的 Clash.app 均可用（兼容 Shadowrocket）；**无需开启 HTTPS 解密、无需装证书、不含规则改写、零后台常驻**（不会触发模块 `rules-before` 规则重排，也不会影响 Antigravity / Google 分流）。
  - **使用入口**：在 Clash.app 进入「配置 → 模块 → 模块链接」导入并启用，然后点进该模块详情 → **Panels（面板）** 区块 → 点击右侧 **刷新 / Refresh** 手动触发检测（`AI 解锁检测` 含出口 IP、ChatGPT、Claude、Gemini；`流媒体与出口检测` 含出口 IP/ISP、Netflix、YouTube、Disney+）。
  - **Hako 客户端机制边界**：① App 端脚本发出的探测请求走**当前生效的规则分流出口**（`AI 解锁检测` 实际测的是 `AI` 策略组当前所选节点，`流媒体与出口检测` 实际测的是 `YouTube` / `节点选择` 当前所选节点，切换节点后再点刷新即可测新出口）；② 「代理页长按单节点触发脚本」的快捷菜单在 Clash.app 当前仅对 iOS 开放，Mac 端统一在模块详情页 Panels 刷新。
- **iOS App AdBlock Lite（`dist/modules/ios-app-adblock.sgmodule`）**：
  - **支持端与边界**：声明 `#!system=ios`，**仅限 iPhone 开启**；采用纯声明式 `[URL Rewrite]` / `[Body Rewrite]` / `[Map Local]` 覆盖 B站、知乎、小红书、微信公众号、高德地图、美团、大众点评、百度网盘、网易云音乐共 9 款 App，零外部 JS 脚本、不含 `[Rule]`；`[MITM]` 仅白名单匹配上述 9 款 App 的 21 个广告/信息流子域（不含任何银行、Apple、iCloud、Google 或 AI 域名）。
  - **启用步骤**：① iPhone Clash.app「配置 → 模块」导入并开启该模块；② 打开 **HTTPS 解密**，生成并安装证书描述文件；③ 到 iOS「设置 → 通用 → 关于本机 → 证书信任设置」开启针对根证书的完全信任；④ 仅在手机侧使用，Mac 端无需开启。
- **Anti-PCDN & Telemetry（`dist/modules/anti-pcdn.sgmodule`）**：
  - 合并 32 条 PCDN/P2P 域名与 26 条客户端专用遥测域名（共 58 条，均使用 `REJECT-DROP` 静默丢包），**无需开启 HTTPS 解密**，iPhone / Mac 均可用。若 Mac 桌面端偶发代理工具异常，优先临时关停含 `[Rule]` 的模块排查即可。

### 上游精选模块每日自托管镜像（防删库备份）

本仓库通过 `scripts/sync_upstream_modules.py` 每日 UTC+8 18:30 自动拉取以下 10 个上游模块及其引用的全部外部 `script-path` 脚本与 `[Map Local]` 资源（重写为本仓库 `guoyingwei6.github.io` 自托管链接）；若上游仓库删库或拉取失败，CI 自动保留上一份可用快照不覆盖。

| 模块 | 自托管 Pages 链接（可直接导入） | 上游仓库 / 协议 | HTTPS 解密 | 建议启用端与说明 |
| :--- | :--- | :--- | :--- | :--- |
| YouTube / YT Music 增强 | https://guoyingwei6.github.io/clash-academic-rules/dist/modules/vendor/youtube-enhance.sgmodule | [Maasea/sgmodule](https://github.com/Maasea/sgmodule) (Apache-2.0) | 需要 | 建议 iPhone 为主（针对 iOS App 接口；Mac 桌面浏览器推荐直接用 uBlock Origin 等扩展），可在参数中启用单语中文翻译；**注意：** iOS 端会解密 `*.googlevideo.com` 并启用 `max-size=-1` 全量响应缓存，高码率播放时可能加剧 iOS PacketTunnelProvider 50 MiB Jetsam 内存压力，若遇断流建议关闭 |
| Spotify 中英双语歌词 | https://guoyingwei6.github.io/clash-academic-rules/dist/modules/vendor/dualsubs-spotify.sgmodule | [DualSubs/Spotify](https://github.com/DualSubs/Spotify) (Apache-2.0) | 需要 | iPhone / Mac 均可；含歌词脚本与设置面板映射自托管备份 |
| 微信外链安全拦截跳过 | https://guoyingwei6.github.io/clash-academic-rules/dist/modules/vendor/fries-wechat.sgmodule | [VirgilClyne/GetSomeFries](https://github.com/VirgilClyne/GetSomeFries) (GPL-3.0) | 需要 | iPhone 为主；打开第三方外链自动跳过微信拦截提示页 |
| 国行 Apple 天气恢复 | https://guoyingwei6.github.io/clash-academic-rules/dist/modules/vendor/iringo-weatherkit.sgmodule | [NSRingo/WeatherKit](https://github.com/NSRingo/WeatherKit) (Apache-2.0) | 需要 | 建议 iPhone 为主（含 `[Rule]`；当前暂锁 `v4.0.0-beta5` 以支持 iOS 27.3 WeatherKit v3 `/api/v3/weather/`，QUIC 规则已排除 `mask-api.icloud.com`，待 `v4` 正式版发布后切回 `latest`）；主要改善天气 App/小组件数据展示，不依赖且难稳定触发云端 APNs 后台推送；**注意：** 该模块含 `IP-ASN`（会加载 GeoLite2-ASN 数据库）及 ~672 KiB JS Bundle（`webview` + `binary-body-mode=1`），会显著增加 iOS 50 MiB Jetsam 内存压力，仅建议按需启用 |
| 拦截国内 App HTTPDNS | https://guoyingwei6.github.io/clash-academic-rules/dist/modules/vendor/httpdns-block.sgmodule | [VirgilClyne/GetSomeFries](https://github.com/VirgilClyne/GetSomeFries) (GPL-3.0) | 需要 | 仅建议 iPhone 试用（含大量 `[Rule]`，Mac 若影响直连或开发工具请关闭）；**注意：** 其 `rules-before` 与 `[URL Rewrite]` 会拦截 `dns.weixin.qq.com` / `dns.weixin.qq.com.cn`，与主规则 `car-direct-core` 的微信 HTTPDNS 直连白名单直接冲突，可能导致微信消息或图片加载异常；若单开 `iOS App AdBlock Lite` 已干净建议保持关闭 |
| 红果短剧去广告 | https://guoyingwei6.github.io/clash-academic-rules/dist/modules/vendor/hongguo-adblock.sgmodule | [LOWERTOP/Shadowrocket-First](https://github.com/LOWERTOP/Shadowrocket-First) (Unspecified) | 不需要 | 最推荐新增：全文 17 行（`657 B`）纯 `[Rule]` 规则（零 JS，含 `DOMAIN-WILDCARD` 与 `p3-ad-sign.byteimg.com,DIRECT`），**免 HTTPS 解密、内存开销接近 0**，Clash.app (Hako) 原生支持 `.module` |
| BiliUniverse / Biliverse 哔哩哔哩增强 | https://guoyingwei6.github.io/clash-academic-rules/dist/modules/vendor/biliverse-enhanced.sgmodule | [Biliverse/Enhanced](https://github.com/Biliverse/Enhanced) (Apache-2.0) | 需要 | 原 `BiliUniverse` 更名仓；含 3 个 JS（约 `365 KB`）与 `home.html` 面板映射自托管备份，无 `[Rule]`；**注意：** Clash.app (Hako) 当前尚未执行 `[Map Local]` `data-type=file`（网页设置页打不开），请在 Clash.app 模块参数中将 `Storage` 设为 `Argument` 并直接修改参数；适合 iPhone 按需单开 |
| Biliverse 哔哩哔哩去广告 | https://guoyingwei6.github.io/clash-academic-rules/dist/modules/vendor/biliverse-adblock.sgmodule | [Biliverse/ADBlock](https://github.com/Biliverse/ADBlock) (Apache-2.0) | 需要 | **重型警示（极不建议 iPhone 常开）**：含约 `1.30 MB` 脚本并解密 13 个宿主，极易触发 iOS 50 MiB Jetsam 断流；且与自研 `ios-app-adblock.sgmodule` B 站规则重叠，二选一试用即可 |
| 小红书去广告与去水印 | https://guoyingwei6.github.io/clash-academic-rules/dist/modules/vendor/xiaohongshu-enhance.sgmodule | [Reukix/ukix](https://github.com/Reukix/ukix) (MIT) | 需要 | iPhone 按需试用；含 `PROTOCOL,QUIC`（Hako 自动映射为 UDP 443 阻断）、`http-response-jq` 与 `xiaohongshu.js`；与自研 `ios-app-adblock.sgmodule` 小红书去广告规则重叠，勿同时开启 |
| 高德地图去广告净化 | https://guoyingwei6.github.io/clash-academic-rules/dist/modules/vendor/amap-enhance.sgmodule | [zirawell/R-Store](https://github.com/zirawell/R-Store) (GPL-3.0) | 需要 | iPhone 按需试用；含 `extended-matching` / `pre-matching` `[Rule]`（Hako 原生支持）与 `amap.js`；与自研 `ios-app-adblock.sgmodule` 高德规则重叠，且 App 升级易误伤入口，勿与自研同时叠加 |

> 注意：除「红果短剧去广告」为纯 `[Rule]` 免解密外，其余 9 个镜像模块均会改写对应站点的 HTTPS 请求并依赖客户端开启 HTTPS 解密与信任根证书。
>
> **排除项与客户端兼容性边界**（如 `彩云天气 SVIP` 破解脚本不收录理由、以及 `Tailscale（小火箭内置模块）` 不支持 Clash 的替代配置）及全部模块的详细原理对比，见独立说明：[扩展模块备选清单与兼容性说明 (`docs/module-watchlist.md`)](docs/module-watchlist.md)。

### 分端启用与模块排序建议（iPhone / Mac）

- **Mac 推荐方案**：保持关闭 **HTTPS 解密**、无需安装证书，默认开启 2 个免解密自研模块即可（1. `Anti-PCDN & Telemetry`、2. `AI & Media Unlock Check`；如在 Mac 端刷红果短剧，也可叠加免解密的 `红果短剧去广告`）；其余需 HTTPS 解密的模块留给 iPhone 按需使用。
- **iPhone 推荐排序**：3 个自研模块之间无 `[Rule]` 或 `[MITM]` 冲突；但镜像模块 `httpdns-block` 会拦截 `dns.weixin.qq.com`（与主规则微信直连白名单冲突），`biliverse-adblock` / `xiaohongshu-enhance` / `amap-enhance` 与自研 `ios-app-adblock` 存在同 App 规则重叠（二选一试用），且 `youtube-enhance` / `iringo-weatherkit` / `biliverse-adblock` 会显著抬升 iOS 50 MiB Jetsam 内存占用，请按需精简开启。按「底层规则拦截 → 通用去广告 → 系统增强 → 单 App 脚本增强 → 手动面板」分层排序方便排查：
  1. `🍟 Fries: 🚫 Block HTTPDNS`（按需选用）
  2. `Anti-PCDN & Telemetry`
  3. `红果短剧去广告`（免解密按需开启）
  4. `iOS App AdBlock Lite`（主力 App 去广告，与下方 B 站/小红书/高德镜像勿叠开）
  5. ` iRingo: 🌤 WeatherKit`
  6. `Youtube (Music) Enhance`
  7. `🍿️ DualSubs: 🎵 Spotify`（按需选用）
  8. `🍟 Fries: 💬 WeChat`
  9. `Biliverse: Enhanced`（按需单开）
  10. `Biliverse: ADBlock`（重型脚本，仅测试试用勿常开）
  11. `小红书去广告与去水印`（按需与自研二选一）
  12. `高德地图去广告净化`（按需与自研二选一）
  13. `AI & Media Unlock Check`

### 自动更新周期

- **GitHub 仓库与发布页构建**：每次 `push` 到 `main` 会立即触发构建与校验；即使没有提交，每天**北京时间 18:30（UTC 10:30）**也会自动重建一次并同步 GitHub Pages。
- **34 个 Clash 规则集（25 上游 + 9 自托管）**：全部配置 `interval: 86400`（每 **24 小时**），客户端运行期间会自动静默拉取最新域名/IP 规则，无需手动点更新。
- **节点测速与 Tab 2 订阅**：机场 `url-test` 池健康检查默认 `interval: 300`（**5 分钟**、`timeout: 3000`、`lazy: true`、`expected-status: 204`），`优先自建` 独立采用快速探测（`interval: 60` / `timeout: 4000` / `max-failed-times: 2` / `lazy: true` / `expected-status: 204`），网页 Tab 2 导出的 `proxy-providers` 设为 `interval: 3600`（**1 小时**、`lazy: true`、`expected-status: 204`）。
- **规则方案 / 覆写脚本 / Shadowrocket `.conf` 本体**：配置文件自身何时重新下载由客户端决定（Hako / Verge / Party / 小火箭均可在对应配置页开启自动更新）；仅当你修改了策略组结构或覆写脚本代码时，在客户端点一次更新即可立即同步。
- **可选 `.sgmodule` 模块与 `dist/scripts/*.js`**：随仓库构建一并更新并托管于 GitHub Pages，客户端可在对应模块详情页更新同步；其中 `unlock-check.sgmodule` 未配置 `cron` 或 `update-interval`，仅在手动点击面板刷新时运行。

---

## 分层策略组架构与本机按需动态组装（v2.3 核心机制）

### 1. 公开分层骨架与零隐私边界

- **纯文字策略组 + 隐藏地区池收口于 `地区选择`**：公共仓库 `dist/clash-academic-rules.yaml` 维护 23 个纯文字策略组（**17 组主列表可见**：`节点选择`、`自动选择`、`学术直连`、`AI`、`谷歌服务`、`YouTube`、`电报消息`、`TikTok`、`X(Twitter)`、`微软服务`、`苹果服务`、`邮件`、`地区选择`、`机场家宽`、`广告过滤`、`全局直连`、`漏网之鱼`；**6 个地区测速池默认 `hidden: true` 隐藏顶层卡片**：`香港节点`、`台湾节点`、`日本节点`、`新加坡节点`、`美国节点`、`其他地区`，其中韩国并入 `其他地区`），并统一配备 `clash-verge-rev` 同源 SVG `icon:`。点开任意业务组可选择 `地区选择`，再到 `地区选择` 中选具体地区；在 Clash.app（Hako）代理页显示设置中可通过 `Type Icons`（`Standard` / `Icon Only` / `None`）一键切换或隐藏 SVG 图标。
- **手动组不平铺 100+ 机场单节点 + `机场家宽`（`fallback`）隔离**：仅有 8 个底层池开启 `include-all: true` + `exclude-type: Direct`：`自动选择` 与 6 个隐藏地区 `url-test` 池自动排除信息提示并跳过 `家宽/住宅/落地/residential`（避免 3x/6x 高倍率节点消耗测速与常规流量）；**`机场家宽`**（`fallback` 故障转移池）专门匹配 `家宽|住宅|落地|residential`，按订阅列表顺序自动故障转移（不按低延迟抢高倍率），默认承接 `scholar.google` 防机房 IP 403，也可在 `AI` / `节点选择` / `TikTok` 等手动切换，并且当本机有静态 `家宽` 时会与 `机场家宽` 完全隔离。
- **总控联动分层速览**（动态组仅在本机存在对应静态节点时按需出现）：
  ```text
  节点选择 (select) ─▶ [优先自建 (fallback，有自建时首位)] ─▶ 仅自建节点间故障切换（绝不回退机场）
                    ├─▶ 自动选择 / 地区选择 (──▶ 6 隐藏地区池) / 机场家宽
                    └─▶ 全局直连
  AI (select)       ─▶ [家宽 (select，有静态家宽/链式节点时首位)] ─(dialer-proxy)─▶ 家宽中转 (select: 优先自建 / 自动选择 / 6 地区池)
                    └─▶ 节点选择 / 地区选择 / 机场家宽
  ```
- **绝对隐私边界**：GitHub 仓库和 `dist/` 产物里**零个人 IP、零域名、零订阅链接、零特殊节点命名、零预置私有分组**。所有静态节点识别、链式属性对齐与动态组拼装均只在**用户本机**执行。

### 2. 三种用户场景下的本机自动识别与动态组装

`dist/hako-override.js`、`dist/clash-override.js`（当存在 `proxy-providers` 时）与网页工作台 Tab 2 本地合并器采用**完全一致**的识别与组装规则（以 `config.proxies` 与 `proxy-providers` 存在情况为输入）：

| 用户场景 | 本地节点特征识别 | 本机动态生成的策略组 | 核心策略组顺位联动 | 底层 8 池防回环与隔离机制 |
|---|---|---|---|---|
| **1. 纯机场用户** | 无静态 `proxies`（或 `clash-override.js` 单机场无 `dialer-proxy`） | **0 个私有组、0 个空组**（保持 23 个公共组，17 组可见） | `节点选择` 默认 `自动选择`；`AI` 默认 `节点选择`（含 `地区选择` 与 `机场家宽`） | 保持公共 `include-all: true`；`机场家宽` 仅收录机场家宽节点 |
| **2. 机场 + 自建 VPS** | 存在普通静态自建节点（无 `dialer-proxy` 且名称不含 `家宽/住宅/落地/residential`） | 自动生成 **`优先自建`**（`type: fallback`，图标 `guard.svg`）：成员严格仅含 `[...自建节点]`（TCP 协议优先于 UDP/QUIC，60s 快速探测，不自动兜底机场） | `优先自建` 自动置入 **`节点选择` 首位**；并插入 `AI`、7 大常规专项组、`学术直连`、`微软服务`、`漏网之鱼` 的 `节点选择` 之后 | 若同时有订阅，8 个底层池（含 `机场家宽`）自动切换为 `include-all-providers: true`（或保留既有 `use`），只读订阅不混入静态节点 |
| **3. 机场 + 自建 + 家宽/链式落地** | 任一静态节点携带非空 `dialer-proxy`，或多订阅下名称匹配 `家宽\|住宅\|落地\|residential` | 自动生成 **`家宽`**（`type: select`，`openwrt.svg`）；仅当存在带非节点 `dialer-proxy` 的链式节点时按需生成 **`家宽中转`**（`type: select`，`warp.svg`，有自建时首位 `优先自建` + `自动选择` + 6 个地区池，无自建时首位 `自动选择` + 6 个地区池，共 7–8 项）；若有直连自建则同时生成 `优先自建` | **`家宽` 自动置入 `AI` 首位**，并插入 `节点选择`（`自动选择` 后）、7 大常规专项与 `漏网之鱼`（`节点选择`/`优先自建` 后）；仅将非指向真实节点名的 `dialer-proxy` 对齐为 `"家宽中转"`（直连家宽节点不强行注入 `dialer-proxy`） | 有订阅时 8 池切换为 `include-all-providers: true`（静默隔离静态 `家宽` 与订阅 `机场家宽`）；无订阅仅靠静态中转时，8 池 `exclude-filter` 自动追加精确锚定 `^节点名$` 排除静态家宽，彻底杜绝回环 |

#### 场景详解与关键设计细节

1. **纯机场用户：零私有空组、零污染**  
   如果你只绑定机场订阅、没有任何自建或家宽节点，客户端面板里不会出现空荡荡的 `优先自建`、`家宽` 或 `家宽中转`，所有策略组即刻可用且顺位干净。
2. **机场 + 自建 VPS 用户：仅自建内部故障切换，不兜底机场**  
   只要静态 `proxies` 里有任意命名的自建节点（例如 `My-Custom-VPS`），本机组装会自动创建 `fallback` 类型的 **`优先自建`** 组并置入 `节点选择` 首位：成员按协议分层稳定排序（TCP 协议如 `vless`/`anytls`/`trojan`/`ss` 优先于 `hysteria2`/`tuic`/`wireguard`/`masque`/`shadowquic` 及 `network: quic` 等 UDP/QUIC 协议，各层内保持原顺序），并采用独立快速探测（`60s` / `4000ms` / `2` 次失败 / `lazy: true` / `expected-status: 204`）**仅在你自己的自建节点之间故障切换**；若所有自建节点均不可用，连接会直接超时断联、**绝不自动切到未知机场节点**（如需切换出口，在面板手动选 `家宽`、`自动选择` 或 `地区选择` 即可）。
3. **机场 + 自建 + 家宽/链式落地用户：一键切换中转地区 + 防回环**  
   - **自动识别，不强迫改名**：无论你是显式写了 `dialer-proxy`，还是节点名带 `家宽` / `住宅` / `落地` / `residential`（例如 `US-Residential-01`、`日本-家宽`），本机都会自动将其归入 `家宽`。
   - **灵活 `select` 型 `家宽中转`**：若本地存在使用中转的链式节点且存在上游来源（机场订阅或直连自建），脚本/工作台会自动生成 `type: select` 的 **`家宽中转`**（存在自建时按 `优先自建`、`自动选择`、`香港节点`、`台湾节点`、`日本节点`、`新加坡节点`、`美国节点`、`其他地区` 共 8 项排列，无自建时默认 `自动选择` 首位共 7 项）。有自建节点时默认由 `优先自建` 承载前置中转，也可在客户端策略面板里一键切为 `自动选择`、`日本节点` 或 `美国节点` 等指定中转出口。
   - **安全对齐与旧中转组清理**：仅当链式节点原本带有非空 `dialer-proxy` 且未指向已有静态节点名时，才将其对齐改写为 `"家宽中转"`（无 `dialer-proxy` 的直连家宽节点不会被强行注入中转），并在 Hako 覆写中幂等清理此前手工残留的旧中转组，避免断链引用。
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
   - 确认 `自动选择`、`地区选择`（内含隐藏的 `香港节点`、`台湾节点`、`日本节点`、`新加坡节点`、`美国节点`、`其他地区`，韩国并入 `其他地区`）与 `机场家宽`（`fallback` 故障转移池）能正常加载节点（「免费」节点正常参与测速，官网/流量提示已过滤），主界面精简（纯机场 17 组可见、含 3 个动态组共 20 组可见），手动 `select` 组保持简洁分层不刷屏；
   - **纯机场用户**：确认面板无空组、无多余私有组；
   - **含静态节点用户**：有自建 VPS 时确认 `节点选择` 首位出现 `优先自建`；有家宽/链式节点时确认 `AI` 首位出现 `家宽`，且 `家宽中转` 仅包含机场测速/地区组而不包含家宽节点自身。
2. **验证学术三层与 AI 路由**：访问 `nature.com` / `ieeexplore.ieee.org` 应命中 `学术直连`（默认 `DIRECT`，可一键切代理或 `优先自建`），访问 `scholar.google.com` 应命中 `机场家宽`（`fallback` 故障转移池）；访问 Claude / ChatGPT / Gemini / Hugging Face 应命中 `AI`。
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
- [Cats-Team / AdRules](https://github.com/Cats-Team/AdRules)、[Loyalsoldier / clash-rules](https://github.com/Loyalsoldier/clash-rules) 与 [Loyalsoldier / surge-rules](https://github.com/Loyalsoldier/surge-rules) — Clash 与 Shadowrocket 去广告及基础规则集合
- [blackmatrix7 / ios_rule_script](https://github.com/blackmatrix7/ios_rule_script) — Shadowrocket 学术、AI 与各专项古典规则集
- [SukkaW / Surge](https://github.com/SukkaW/Surge)、[powerfullz / override-rules](https://github.com/powerfullz/override-rules) 与 [n0de-sudo / Perfect-Rules](https://github.com/n0de-sudo/Perfect-Rules) — 纯域名优先防泄露架构、AI 域名整理与地区排除思路参考
- [LOWERTOP / Shadowrocket](https://github.com/LOWERTOP/Shadowrocket) — 代理侧 QUIC 与国内金融直连防误杀思路参考
- [fmz200 / wool_scripts](https://github.com/fmz200/wool_scripts) — 纯声明式 iOS 去广告重写规则参考
- [Maasea / sgmodule](https://github.com/Maasea/sgmodule) — YouTube / YouTube Music 增强模块上游（Apache-2.0）
- [DualSubs](https://github.com/DualSubs) — Spotify 双语歌词模块上游（Apache-2.0）
- [VirgilClyne / GetSomeFries](https://github.com/VirgilClyne/GetSomeFries) — 微信外链跳转与 HTTPDNS 拦截模块上游（GPL-3.0）
- [NSRingo / WeatherKit](https://github.com/NSRingo/WeatherKit) — Apple 天气功能增强模块上游（Apache-2.0）
- [LOWERTOP / Shadowrocket-First](https://github.com/LOWERTOP/Shadowrocket-First) — 红果短剧纯规则去广告模块上游
- [Biliverse / Enhanced](https://github.com/Biliverse/Enhanced) 与 [Biliverse / ADBlock](https://github.com/Biliverse/ADBlock) — 原 BiliUniverse 哔哩哔哩增强与去广告模块上游（Apache-2.0）
- [Reukix / ukix](https://github.com/Reukix/ukix) — 小红书去广告与去水印模块上游（MIT）
- [zirawell / R-Store](https://github.com/zirawell/R-Store) — 高德地图去广告净化模块上游（GPL-3.0）
