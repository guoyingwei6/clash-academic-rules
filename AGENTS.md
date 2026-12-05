# 项目约定

## 架构

- `custom/` — 模块化规则与配置源文件，修改后 push 会触发 CI 自动重新编译
- `scripts/build.py` — 构建脚本，将 `custom/` 编译为 `dist/clash-academic-rules.yaml` 与 `dist/rules-bundle.json`
- `scripts/check_config.py` — 零联网本地校验脚本，检测占位符、节点与订阅格式、策略组与 `dialer-proxy` 引用及规则有效性
- `dist/` — 构建产物目录（由 `scripts/build.py` / CI 自动生成，不要手动编辑）
  - `dist/clash-academic-rules.yaml` — 单一通用纯规则文件（开启 `include-all`，零节点命名约束）
  - `dist/rules-bundle.json` — 供 `index.html` 纯前端本地合成器读取的静态产物清单
- `examples/` — 脱敏后的本地节点与个人扩展覆写示例（含 `REPLACE_WITH_YOUR_` 占位符）
- `agent/` — AI Agent 一键引导配置 Prompt（`install.prompt.md`）与技能说明（`SKILL.md`）
- `docs/assets/` — README 与工作台共用的深/浅双主题全景路由 SVG
- `index.html` — GitHub Pages 发布页、纯规则复制入口与 100% 本地浏览器节点合并工具
- `.github/workflows/update.yml` — CI 流程，push / 每日定时 / 手动触发构建、`mihomo -t` 校验并部署 GitHub Pages

## `custom/` 目录文件说明

| 文件 / 目录 | 作用 |
|-------------|------|
| `header.txt` | 输出 YAML 头部注释模板，支持 `{date}` 占位符 |
| `general.yaml` | 通用内核参数、`keep-alive`、`store-fake-ip`、`sniffer` 嗅探与 `tun` 预设（默认关闭 `tun.enable: false`，预设 RFC1918 与 Tailscale 旁路） |
| `dns.yaml` | `fake-ip`（黑名单过滤）、`direct-nameserver`（`system` 置顶）、国内外 DoH 与 `nameserver-policy` 分流配置 |
| `rule-providers.yaml` | MetaCubeX（`.mrs`）、Cats-Team AdRules（`.mrs`）与 Loyalsoldier 共 27 个每日更新规则集合声明 |
| `groups.yaml` | 23 个通用策略组定义（新增「🎓 学术直连」与「🌍 其他地区」，主要组开启 `include-all` + `exclude-type: Direct`） |
| `remove_groups.conf` | 需要从配置中移除的低频策略组清单（一行一个） |
| `rules/top-direct-reject.txt` | 前置防检测与刚需规则（农行防检测、极光推送、五大银行、微信核心域、`ts.net`、iCost、LAN/Tailscale） |
| `rules/ai.txt` | 117 条 AI、Claude MCP、Antigravity、Cursor/Windsurf、Hugging Face 与 Apple Intelligence 核心域名 |
| `rules/academic.txt` | 112 条学术三层分流域名（22 条受限学术检索走代理 + 90 个主流出版商/PDF CDN/生信/国内文献库走 `🎓 学术直连`） |
| `rules/direct-extra.txt` | 额外直连域名补充 |
| `rules/proxy-extra.txt` | 额外海外代理、邮件与出口 IP / DNS 泄露检测域名 |
| `rules/process.txt` | 22 条桌面客户端 `PROCESS-NAME` 进程规则（AI 客户端、微信、OneDrive、Zotero/EndNote） |
| `rules/rule-order.txt` | 全局规则拼装顺序模板 |

## 重要注意事项

- **不要直接编辑 `dist/` 下的文件**，它们会被 `scripts/build.py` 与 CI 覆盖。所有规则或配置修改都应在 `custom/` 目录下进行，然后运行 `python3 scripts/build.py` 重新生成。
- **严禁提交个人隐私信息**：`.gitignore` 已忽略 `local/`、`*.local.yaml`、`*.local.json`；任何提交到仓库的文件都不得包含真实订阅链接、节点密码/UUID/公钥、个人服务器 IP 或个人 DoH 域名。
- **修改 `custom/` 或 `scripts/build.py` 后**，务必在本地运行 `python3 scripts/build.py` 与 `python3 scripts/check_config.py` 验证产物及 `dist/rules-bundle.json` 结构完整。
