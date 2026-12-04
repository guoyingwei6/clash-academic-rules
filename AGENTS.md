# 项目约定

## 架构

- `custom/` — 模块化规则与配置源文件，修改后 push 会触发 CI 自动重新构建
- `scripts/build.py` — 构建脚本，将 `custom/` 编译为 `dist/` 下的三个发布变体及 `dist/rules-bundle.json`
- `scripts/check_config.py` — 零联网本地校验脚本，检测占位符、空策略组回退风险、链式代理 `dialer-proxy` 与规则引用
- `dist/` — 构建产物目录（由 `scripts/build.py` / CI 自动生成，不要手动编辑）
  - `dist/clash-rules-universal.yaml` — 通用标准版（仅机场，默认主推）
  - `dist/clash-rules-selfhosted.yaml` — 双层进阶版（机场 + 自建）
  - `dist/clash-rules-full-isp.yaml` — 完整三层版（机场 + 自建 + 家宽链式）
  - `dist/rules-bundle.json` — 供 `index.html` 纯前端本地生成器读取的静态产物清单
- `examples/` — 脱敏后的本地节点与个人覆写示例模板（含 `REPLACE_WITH_YOUR_` 占位符）
- `agent/` — AI Agent 一键引导配置 Prompt（`install.prompt.md`）与结构化技能说明（`SKILL.md`）
- `index.html` — GitHub Pages 发布页、一键导入入口与 100% 本地浏览器配置生成器
- `.github/workflows/update.yml` — CI 流程，push / 每日定时 / 手动触发构建、`mihomo -t` 校验并部署 GitHub Pages

## `custom/` 目录文件说明

| 文件 / 目录 | 作用 |
|-------------|------|
| `header.txt` | 输出 YAML 头部注释模板，支持 `{date}` 与 `{variant}` 占位符 |
| `general.yaml` | 通用内核参数、`sniffer` 嗅探与 `tun` 配置（含 RFC1918 与 Tailscale 旁路） |
| `dns.yaml` | `fake-ip`、国内外 DoH 与 `nameserver-policy` 分流解析配置 |
| `rule-providers.yaml` | Loyalsoldier 与 blackmatrix7 规则集合声明 |
| `groups.yaml` | 策略组定义及三档变体裁剪/映射规则 |
| `remove_groups.conf` | 需要从配置中移除的策略组清单（一行一个） |
| `rules/top-direct-reject.txt` | 前置拦截与刚需直连规则（农行防检测、极光推送、`.cn`、iCost、LAN/Tailscale） |
| `rules/ai.txt` | AI 服务补充域名规则 |
| `rules/academic.txt` | 主流学术出版商与文献数据库直连规则 |
| `rules/direct-extra.txt` | 额外直连域名补充 |
| `rules/proxy-extra.txt` | 额外代理域名补充 |
| `rules/process.txt` | 桌面客户端 `PROCESS-NAME` 进程规则 |
| `rules/rule-order.txt` | 全局规则拼装顺序模板 |

## 重要注意事项

- **不要直接编辑 `dist/` 下的文件**，它们会被 `scripts/build.py` 与 CI 覆盖。所有规则或配置修改都应在 `custom/` 目录下进行，然后运行 `python3 scripts/build.py` 重新生成。
- **严禁提交个人隐私信息**：`.gitignore` 已忽略 `local/`、`*.local.yaml`、`*.local.json`；任何提交到仓库的文件都不得包含真实机场订阅链接、节点密码/UUID/公钥、个人服务器 IP 或个人 DoH 域名。
- **修改 `custom/` 或 `scripts/build.py` 后**，务必在本地运行 `python3 scripts/build.py` 与 `python3 scripts/check_config.py` 验证产物及 `dist/rules-bundle.json` 结构完整。
