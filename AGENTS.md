# 项目约定

## 架构

- `custom/` — 模块化规则与配置源文件，修改后 push 会触发 CI 自动重新编译
- `scripts/build.py` — 单一源码构建脚本，将 `custom/` 同步编译为 `dist/clash-academic-rules.yaml`、`dist/rulesets/car-*.yaml`（9 个自托管分流集）、`dist/hako-override.js`、`dist/clash-override.js`、`dist/shadowrocket-academic.conf`、`dist/shadowrocket/rulesets/car-*.list`（6 个古典 `.list`）、3 个可选模块 `dist/modules/*.sgmodule`、`dist/scripts/*.js` 探针脚本与 `dist/rules-bundle.json`，并内置重复、父子重叠与安全扫描校验
- `scripts/check_config.py` — 零联网本地校验脚本，检测占位符、节点与订阅格式、策略组与 `dialer-proxy` 引用及规则有效性
- `scripts/sync_upstream_modules.py` — 上游精选 `.sgmodule` 与配套 `.js`/`.json` 资源每日镜像同步脚本，读取 `custom/modules/upstream-mirrors.yaml` 并输出至 `dist/modules/vendor/`（上游失效时保留上一份可用快照，不注入动态日期戳，禁用 SHA256）
- `dist/` — 构建产物目录（由 `scripts/build.py` / CI 自动生成，不要手动编辑）
  - `dist/clash-academic-rules.yaml` — 单一通用纯规则文件（23 组纯文字策略组骨架：17 组可见 + 6 个隐藏地区测速池，通过「地区选择」统一收口；仅 8 个底层池开启 `include-all`，手动 `select` 组不平铺单节点；35 个 `rule-providers` + 43 条 `rules`）
  - `dist/rulesets/car-*.yaml` — 9 个 Clash 自维护规则编译产物（由 GitHub Pages 托管，供 `rule-providers` 引用）
  - `dist/hako-override.js` — Clash.app (Hako) 配套零隐私覆写脚本（注入 `dns` / `sniffer` / 通用参数且不触碰 `tun`；按本地 `proxies` 动态组装 `优先自建` / `家宽` / `家宽中转` 并隔离 8 个底层池防回环）
  - `dist/clash-override.js` — Clash Verge Rev / Mihomo Party 通用 JS 覆写脚本（完整注入 23 组与 43 条规则，自动识别单机场 vs `proxy-providers` + 静态自建/家宽结构）
  - `dist/shadowrocket-academic.conf` — iOS Shadowrocket（小火箭）远程配置（从 `custom/` 同源编译 23 组策略、`[Rule]`、`[Host]`、`[URL Rewrite]` 与公共 DoH）
  - `dist/shadowrocket/rulesets/car-*.list` — 6 个 Shadowrocket 古典规则集产物（自动剔除 `PROCESS-NAME`）
  - `dist/modules/anti-pcdn.sgmodule` — `Anti-PCDN & Telemetry` 全端通用可选反 PCDN 与软件遥测拦截模块（Clash.app Hako / Shadowrocket / Surge / Loon 兼容，58 条 `REJECT-DROP` 静默丢包，免 HTTPS 解密）
  - `dist/modules/ios-app-adblock.sgmodule` — `iOS App AdBlock Lite` iPhone 端可选高频 App 去开屏与信息流广告模块（`#!system=ios`，纯声明式重写、零外部 JS、21 域名 MITM 白名单）
  - `dist/modules/unlock-check.sgmodule` — `AI & Media Unlock Check` 跨端可选 AI 与流媒体解锁检测面板模块（iPhone / Mac 通用，免 HTTPS 解密、零后台常驻、不含规则改写）
  - `dist/scripts/ai-unlock-check.js`、`dist/scripts/media-unlock-check.js` — `unlock-check.sgmodule` 配套自托管探测脚本（`$httpClient` / `$done` 兼容 JavaScriptCore）
  - `dist/modules/vendor/*.sgmodule` 与 `dist/modules/vendor/<slug>/` — 10 个精选上游模块的完全自托管每日镜像及配套 `script-path` 脚本 / `[Map Local]` 资源
  - `dist/rules-bundle.json` — 供 `index.html` 纯前端本地合成器读取的静态产物清单（含 `yaml`、`stats`、`groups` 与 `constants`）
- `examples/` — 脱敏后的本地节点与个人扩展覆写示例（含 `REPLACE_WITH_YOUR_` 占位符）
- `agent/` — AI Agent 一键引导配置 Prompt（`install.prompt.md`）与技能说明（`SKILL.md`）
- `docs/assets/` — README 与工作台共用的深/浅双主题全景路由 SVG
- `index.html` — GitHub Pages 发布页、纯规则复制入口与 100% 本地浏览器节点合并工具
- `.github/workflows/update.yml` — CI 流程，push / 每日定时 / 手动触发构建、`mihomo -t` 校验并部署 GitHub Pages

## `custom/` 目录文件说明

| 文件 / 目录 | 作用 |
|-------------|------|
| `header.txt` | 输出 YAML 头部注释模板，支持 `{date}` 占位符 |
| `general.yaml` | 通用内核参数、`keep-alive`、`store-fake-ip`、`sniffer`（HTTP/TLS/QUIC）嗅探与 `tun` 预设（默认关闭 `tun.enable: false`，预设 RFC1918 与 Tailscale 旁路） |
| `dns.yaml` | `fake-ip`（67 条去重白名单、零 `geosite:` 依赖）、`direct-nameserver-follow-policy`、`rule-set:private-domain`/`ts.net` 走 `system`、`edu.cn` 回退国内 DoH 与国内外 DoH 隔离分流（`1.1.1.1`/`8.8.8.8#节点选择`） |
| `rule-providers.yaml` | MetaCubeX（`.mrs`）、Cats-Team AdRules（`.mrs`）、TG-Twilight AWAvenue（`.mrs`）与 Loyalsoldier 共 26 个每日更新规则集合声明 |
| `groups.yaml` | 23 个纯文字通用策略组定义（17 个可见组含「学术直连」「地区选择」「机场家宽」+ 6 个 `hidden: true` 地区 `url-test` 池；统一采用 `clash-verge-rev` SVG 图标）；仅 8 个底层池（7 个常规测速/地区池 + 1 个 `机场家宽` `fallback` 故障转移池）开启 `include-all` + `exclude-type: Direct`（韩国节点并入 `其他地区`，常规池保留 `免费` 并跳过 `家宽/住宅/落地/residential`；`机场家宽` 专门收录机场家宽节点） |
| `remove_groups.conf` | 需要从输出配置中移除的低频策略组清单（一行一个） |
| `rules/direct-core.txt` | 17 条前置核心直连规则（极光推送、内网/CGNAT CIDR、五大银行、iCost、微信公众号流量主/广告后台及微信内置 HTTPDNS 白名单；已剔除被 `tencent`/`private-domain` 覆盖项） |
| `rules/academic-proxy.txt` | 21 条受限文献检索与学术镜像域名（`Sci-Hub` / `Anna's Archive` / `LibGen` / `Z-Lib`，走 `节点选择`） |
| `rules/academic-extra.txt` | 22 条生信数据库与开放科研增量域名（已剔除与 MetaCubeX `scholar-cn`/`!cn` 重合及父子冗余，走 `学术直连`） |
| `rules/process-academic.txt` | 4 条文献管理桌面进程规则（`Zotero` / `EndNote`，走 `学术直连`） |
| `rules/ai-extra.txt` | 30 条零重叠 AI 增量域名（Apple Intelligence / Claude MCP / Antigravity / NotebookLM / Hailuo，编为 `car-ai-domains`） |
| `rules/process-ai.txt` | 14 条桌面 AI 客户端进程规则（与 AI 域名拆分编为 `car-ai-process`） |
| `rules/direct-extra.txt` | 3 条 Apple 下载分发增量加速域名（已剔除被 `cn-domain` 覆盖项） |
| `rules/process-direct.txt` | 4 条国内常用桌面客户端进程直连规则（`WeChat` / `OneDrive`） |
| `rules/proxy-extra.txt` | 21 条出口 IP / DNS 泄露检测与 gfw 独有 `.cn` 代理增量域名（已剔除与 MetaCubeX 重合项） |
| `rules/pcdn-reject.txt` | 32 条反 PCDN / P2P 上传节点域名与通配规则（与 `telemetry-reject.txt` 合并编译为 `dist/modules/anti-pcdn.sgmodule`） |
| `rules/telemetry-reject.txt` | 26 条常见客户端专用遥测/埋点域名（Adobe / JetBrains / Microsoft 诊断 / 国内 App 日志子域，与 `pcdn-reject.txt` 合并为 `dist/modules/anti-pcdn.sgmodule`） |
| `modules/ios-app-adblock.sgmodule.in` | iPhone 端轻量零脚本去广告模块模板（`#!system=ios`，编译为 `dist/modules/ios-app-adblock.sgmodule`） |
| `modules/unlock-check.sgmodule.in` | 跨端 AI 与流媒体解锁检测面板模块模板（免 HTTPS 解密、零定时任务，编译为 `dist/modules/unlock-check.sgmodule`） |
| `scripts/ai-unlock-check.js` | AI 解锁检测脚本（出口 IP + ChatGPT / Claude / Gemini，输出至 `dist/scripts/`） |
| `scripts/media-unlock-check.js` | 流媒体与出口 IP 检测脚本（出口 IP/ISP + Netflix / YouTube / Disney+，输出至 `dist/scripts/`） |
| `modules/upstream-mirrors.yaml` | 10 个上游精选模块镜像清单（由 `scripts/sync_upstream_modules.py` 每日同步并生成 `dist/modules/vendor/`） |
| `rules/rule-order.txt` | 全局规则拼装顺序模板（通过 `@ruleset` 指令编译为 35 个 `RULE-SET` + 8 条内联规则共 43 条） |

## 重要注意事项

- **不要直接编辑 `dist/` 下的文件**，它们会被 `scripts/build.py` 与 CI 覆盖。所有规则或配置修改都应在 `custom/` 目录下进行，然后运行 `python3 scripts/build.py` 重新生成。
- **严禁提交个人隐私信息**：`.gitignore` 已忽略 `local/`、`*.local.yaml`、`*.local.json`；任何提交到仓库的文件都不得包含真实订阅链接、节点密码/UUID/公钥、个人服务器 IP 或个人 DoH 域名。
- **修改 `custom/` 或 `scripts/build.py` 后**，务必在本地运行 `python3 scripts/build.py` 与 `python3 scripts/check_config.py` 验证产物及 `dist/rules-bundle.json` 结构完整。
