# 第三方扩展模块清单与 Clash 兼容性说明

本清单汇总用户常用的 7 项扩展功能模块，其中 **5 项可稳定/合规的 `.sgmodule`/`.module` 模块已纳入本仓库每日 UTC+8 18:30 自动同步镜像**（连同配套 JS / JSON / HTML 资源自托管于 `dist/modules/vendor/`，防上游删库失效）；其余 **2 项（彩云天气 SVIP 破解脚本、Tailscale 小火箭内置引擎）因商业会员破解限制或非模块文件架构，不纳入镜像**，下文明确标注原因与替代方案。

> **客户端支持前置说明**
> - **支持模块导入**：仅 **Clash.app (Hako · iOS / macOS)** 与 **Shadowrocket（小火箭）** 支持直接导入 `.sgmodule` / `.module` / `.srmodule` 模块链接。
> - **不支持模块导入**：**Clash Verge Rev**、**Mihomo Party**、**FlClash** 等标准 Mihomo 客户端内核不解析 `.sgmodule`（无原生的 Surge/QX 重写与 MITM 引擎），无法导入下表任何 `.sgmodule` / `.module` 模块。
> - **iOS 50 MiB Jetsam 内存约束**：iPhone 上 Clash.app 的 Network Extension 进程受系统约 `50 MiB` 内存硬上限限制；同时开启多个依赖重型 JS 的 `[MITM]` 模块（例如 `1 MB+` 的 bundle 或 `binary-body-mode=1` 视频流重写）容易触发 VPN 断流。

---

## 总览对照表

| 模块 | Clash.app (Hako) 支持 | HTTPS 解密 | 每日自托管镜像 | 规则/脚本特征 | 本仓库兼容建议 |
|---|---|---|---|---|---|
| **红果短剧去广告**（LOWERTOP `HongGuo.module`） | **✅ 原生支持** | 不需要 | **已镜像** | 17 行 / 657 B 纯 `[Rule]`，零 JS | 最安全轻量；含 `[Rule]` 走 `rules-before` |
| **BiliUniverse / Biliverse 增强**（`Biliverse.Enhanced.sgmodule`） | **✅ 支持** | 需要 | **已镜像** | `v0.6.4`，无 `[Rule]`；3 个 JS 共约 `365 KB` + `home.html` | 功能增强时单开，注意观察 iPhone 内存 |
| **B 站去广告**（`Biliverse/ADBlock` `BiliBili.ADBlock.sgmodule`） | **⚠️ 语法支持但过重** | 需要 | **已镜像** | `v0.7.5`，无 `[Rule]`；2 个 JS 共约 **`1.30 MB`** | **极不建议 iPhone 常开**；且与 [`ios-app-adblock.sgmodule`](../dist/modules/ios-app-adblock.sgmodule) B 站规则重叠 |
| **小红书去广告 / 去水印**（Reukix `Xiaohongshu.sgmodule`） | **⚠️ 语法支持但需谨慎** | 需要 | **已镜像** | 53 行，含 `[Rule]` + `jq` + 外部 JS | 会转发 `QUIC` 为 `UDP 443` 阻断；与 `ios-app-adblock.sgmodule` 小红书规则重叠 |
| **高德地图净化**（zirawell `amap.sgmodule`） | **⚠️ 语法支持但有重叠** | 需要 | **已镜像** | 62 行，含 `[Rule]` + 外部 `amap.js` | 与 `ios-app-adblock.sgmodule` 高德规则重叠；App 更新易失效 |
| **彩云天气 SVIP 模块** | **❌ 不收录 / 不建议** | 需要 | **未镜像** | 商业软件会员校验脚本 | 不收录外部破解脚本；改用仓库现有 [`iringo-weatherkit.sgmodule`](../dist/modules/vendor/iringo-weatherkit.sgmodule) |
| **Tailscale（小火箭内置模块）** | **❌ 不支持 Clash** | — | **不适用** | 非 `.sgmodule` 文件 | Shadowrocket 原生内置引擎，Clash 无法导入；macOS 与 iOS 有各自替代写法 |

---

## 逐项说明与导入链接

### 1. 红果短剧去广告（`HongGuo.module`，LOWERTOP）

- **自托管 GitHub Pages 链接（每日同步，推荐直接导入 Hako / 小火箭）**：  
  https://guoyingwei6.github.io/clash-academic-rules/dist/modules/vendor/hongguo-adblock.sgmodule
- **上游原始链接**：  
  https://raw.githubusercontent.com/LOWERTOP/Shadowrocket-First/main/HongGuo.module
- **兼容与机制（✅ 推荐级：高）**：
  - 经核对 `ProjectClash/Clash-Client` `ModuleParser.swift`（识别 `.sgmodule` / `.module` 后缀）与 `ModuleRuleMapping.swift`（原生支持 `DOMAIN`、`DOMAIN-WILDCARD`、`DOMAIN-SUFFIX`），**Clash.app (Hako) 可直接导入生效**。
  - 全文仅 17 行 / `657 B`，只包含 `[Rule]`（1 条放行 `p3-ad-sign.byteimg.com,DIRECT` + 7 条短剧/字节广告域名 `REJECT`），**无需开启 HTTPS 解密、不加载任何 JS、内存开销接近 0**。
  - 若需要自己调放行/拦截条目，也可以不导入模块，直接把这几条加到 Clash.app 本地的「配置管理 → 自定义规则」。
- **注意事项**：
  - 源仓库未声明开源 License（仅纯规则清单），镜像副本连同原始声明每日自动备份，如未来出现上游版权要求可随时下线；
  - 因模块含 `[Rule]`，在 Clash.app 中同样经过 `rules-before` 前置注入（通常正常，若桌面端极少数情境下受模块规则排序影响可随时关停）。

---

### 2. BiliUniverse（现已更名为 Biliverse）B 站增强（`Biliverse.Enhanced.sgmodule`）

- **自托管 GitHub Pages 链接（每日同步，含 `home.html` 与脚本备份，可直接导入）**：  
  https://guoyingwei6.github.io/clash-academic-rules/dist/modules/vendor/biliverse-enhanced.sgmodule
- **上游原始链接（Apache-2.0）**：  
  https://github.com/Biliverse/Enhanced/releases/latest/download/Biliverse.Enhanced.sgmodule
- **兼容与机制（✅ 支持，按需单开）**：
  - 原 `BiliUniverse` 组织已在 GitHub 更名统一为 **Biliverse**（`Biliverse/Enhanced`，当前核对版本 `v0.6.4`）。
  - 模块只含 `[Map Local]`、`[Script]`、`[MITM]`，**不含 `[Rule]`**，不会引发 `rules-before` 规则重排；配套 JS 与面板 `home.html` 均已重写并自托管至 [`dist/modules/vendor/biliverse-enhanced/`](../dist/modules/vendor/biliverse-enhanced/)。
  - 需开启 **HTTPS 解密并信任根证书**，解密 `biliverse.github.io`、`app.bilibili.com`、`app.biliapi.net`、`grpc.biliapi.net` 4 个宿主，依赖 3 个脚本（`response.bundle.js` 约 `163 KB`、`request.bundle.js` 约 `148 KB`、`PreferencePanes/api.js` 约 `54 KB`，合计约 `365 KB`）。
- **注意事项**：
  - 偏界面/底栏/设置面板增强，不取代去广告功能；
  - **Clash.app (Hako) 网页设置页限制**：经实机日志与 `ProjectClash/Clash-Client` `ModuleRewriteProgram.swift` 核实，当前版本不执行 `[Map Local]` `data-type=file`（模块载入时会标记 `5 not run`），因此无法打开内置网页设置面板（`app.bilibili.com/settings/`）；如需调整底栏或标签页，直接在 Clash.app 模块详情「参数」中把 `Storage` 改为 `Argument` 后按参数修改即可；
  - iPhone 上建议只按需启用，不要与 `youtube-enhance`、`iringo-weatherkit` 或重型去广告 JS 模块同时常开，避免逼近 50 MiB 内存上限。

---

### 3. B 站去广告（`Biliverse/ADBlock` `BiliBili.ADBlock.sgmodule`）

- **自托管 GitHub Pages 链接（每日同步备份，按需试用勿常开）**：  
  https://guoyingwei6.github.io/clash-academic-rules/dist/modules/vendor/biliverse-adblock.sgmodule
- **上游原始链接（Apache-2.0）**：  
  https://github.com/Biliverse/ADBlock/releases/latest/download/BiliBili.ADBlock.sgmodule
- **兼容与风险提示（⚠️ 语法支持，但极不适合 iPhone 常开）**：
  - 虽同为 Apache-2.0 开源模块（当前核对版本 `v0.7.5`，不含 `[Rule]`，含 `[Map Local]`、`[Body Rewrite]`、`[Script]`、`[MITM]`），但仅脚本依赖就有 **约 `1.30 MB`**（`response.bundle.js` 约 `1.09 MB` + `request.bundle.js` 约 `215 KB`），且需要对 13 个 B 站相关域名（含 `grpc.biliapi.net`）做 HTTPS 解密。
  - **在 iPhone Clash.app 上极易因脚本与响应体内存占用过高触发 50 MiB Jetsam 强杀 VPN**。
  - 本仓库自研的零 JS 模块 [`dist/modules/ios-app-adblock.sgmodule`](../dist/modules/ios-app-adblock.sgmodule) 已内置 B 站开屏、首页推荐流与 Story 广告净化规则（纯 `http-response-jq` 与 `[Map Local]`，无外部 JS）。**如果只要 B 站去广告，直接用自研模块即可；若一定要试用 `Biliverse/ADBlock`，请先关闭自研模块或删除其中的 B 站段落，以免规则冲突**。

---

### 4. 小红书去广告 / 去水印

- **自托管 GitHub Pages 链接（每日同步，已集成 Reukix `Xiaohongshu.sgmodule` 与 `xiaohongshu.js`）**：  
  https://guoyingwei6.github.io/clash-academic-rules/dist/modules/vendor/xiaohongshu-enhance.sgmodule
- **上游开源 `.sgmodule` 链接（MIT · Reukix `Xiaohongshu.sgmodule`）**：  
  https://raw.githubusercontent.com/Reukix/ukix/refs/heads/main/Script/Xiaohongshu.sgmodule
- **兼容与风险提示（⚠️ Clash.app 语法支持，但与现有模块重叠）**：
  - **语法核实**：该模块 53 行，含 `[Rule]`、`[Body Rewrite]`、`[Map Local]`、`[Script]`、`[MITM]`；`ModuleRuleMapping.swift` 会把其中的 `PROTOCOL,QUIC` 转译为 `AND,((NETWORK,UDP),(DST-PORT,443))`，且 Clash.app 原生支持 `http-response-jq` 与外部脚本。
  - **冲突与开销**：需开启 **HTTPS 解密**并加载外部 `xiaohongshu.js`；同时，仓库既有零 JS 模块 [`ios-app-adblock.sgmodule`](../dist/modules/ios-app-adblock.sgmodule) 已涵盖小红书营销盲盒/广告接口，仅缺少“下载去水印”功能——同时开启会产生重复解密与规则冲突。
  - **关于墨鱼（`ddgksf2013`）原版规则**：`ddgksf2013` 原版 `XiaoHongShuAds.conf` 为 Quantumult X 重写格式、体积约 `75 KB`（约 1355 行）且仓库无开源 License；虽然 Clash.app 的 `ModuleQuantumultXParser.swift` 对部分 QX 语法做了基础兼容，但**不建议**在需要稳定优先的 Clash.app 环境混用超长 QX 重写表（小红书端改版频率也高，提取图片去水印用 iOS 快捷指令通常更稳、零常驻内存开销）。

---

### 5. 高德地图净化

- **自托管 GitHub Pages 链接（每日同步，已集成 zirawell `amap.sgmodule` 与 `amap.js`）**：  
  https://guoyingwei6.github.io/clash-academic-rules/dist/modules/vendor/amap-enhance.sgmodule
- **上游开源 `.sgmodule` 链接（GPL-3.0 · zirawell `amap.sgmodule`）**：  
  https://raw.githubusercontent.com/zirawell/R-Store/main/Rule/Surge/Adblock/App/G/%E9%AB%98%E5%BE%B7%E5%9C%B0%E5%9B%BE/amap.sgmodule
- **墨鱼原版 QX 参考链接（无开源 License，`AmapAds.conf`）**：  
  https://raw.githubusercontent.com/ddgksf2013/Rewrite/master/AdBlock/AmapAds.conf
- **兼容与风险提示（⚠️ Clash.app 语法支持，但与现有模块重叠）**：
  - **语法核实**：`amap.sgmodule`（62 行）包含 `[Rule]`（含 `extended-matching`、`pre-matching` 参数，已核对 `ModuleRuleMapping.swift` `knownOptions` 原生支持）、`[URL Rewrite]`、`[Map Local]`、`[Script]`（调用 `amap.js`）与 `[MITM]`。
  - **使用注意**：需要开启 **HTTPS 解密**；与 [`ios-app-adblock.sgmodule`](../dist/modules/ios-app-adblock.sgmodule) 中的高德开屏、初始化与推广规则存在明确重叠，且部分激进拦截域名在少数高德版本下容易导致地图模块/打车页异常（墨鱼 README 本身也标注了「卸载重装」边界）。如已有自研模块可满足开屏与首页去广告，无需额外叠加。

---

### 6. 彩云天气 SVIP 模块（❌ 不收录 / 不建议）

- **状态**：**不收录外部链接，不建议在 Clash.app 使用**。
- **原因**：
  1. 属于商业 App 付费会员校验绕过/破解脚本，本公开学术规则仓库不收录、不托管破解类模块链接；
  2. 原帖子提供的是 Shadowrocket 格式 `.module`（含 `[Script]`、`[MITM]`、`[URL Rewrite]`），需要解密天气账号与定位接口且随时随 App 升级失效，安全风险与维护成本均高。
- **合法开源替代**：如果核心诉求只是补全 iPhone 国行原生天气（降水预报、空气质量等 WeatherKit 数据），本仓库镜像清单里已有 Apache-2.0 开源模块 [`dist/modules/vendor/iringo-weatherkit.sgmodule`](../dist/modules/vendor/iringo-weatherkit.sgmodule)（注意该模块体积较大、含 `IP-ASN`，iPhone 上按需启用、不要长期与多个重型 JS 模块叠开）。

---

### 7. Tailscale（小火箭内置模块）（❌ 不支持 Clash）

- **状态**：**不支持 Clash（无可导入的模块文件）**。
- **原因**：Shadowrocket 的 Tailscale 功能是客户端内置的原生集成引擎（在设置中填入 Tailscale Auth Key 后由小火箭内部拉起虚拟网卡路由），**并非 `.sgmodule` 文件**，Clash.app (Hako)、Clash Verge Rev、Mihomo Party 均无法导入它。
- **在 Clash 环境下的替代做法**：
  - **macOS（Mac 上 Clash 与 Tailscale 并行运行）**：本仓库已内置规则与 TUN 旁路——先执行 `tailscale set --accept-dns=false` 归还主 DNS 给 Clash，再写入 `/etc/resolver/ts.net`（内容 `nameserver 100.100.100.100`）即可实现双栈互不抢占共存；[`custom/dns.yaml`](../custom/dns.yaml) 与 [`custom/rules/direct-core.txt`](../custom/rules/direct-core.txt) 已默认放行 `*.ts.net` 与 `100.64.0.0/10`。
  - **iOS（单 VPN 槽位限制）**：iOS 系统同一时间只允许 1 个活跃 VPN 扩展，Clash.app 目前不像 Shadowrocket 那样原生内置 Tailscale 栈。因此外出若需要同时连回家里 Tailnet 与代理外网：要么临时关闭 Clash.app 切到官方 Tailscale App（或把家中节点设为 Tailscale Exit Node），要么在纯需要双栈并行时直接使用带原生 Tailscale 支持的小火箭配合本仓库的 [`dist/shadowrocket-academic.conf`](../dist/shadowrocket-academic.conf)。
