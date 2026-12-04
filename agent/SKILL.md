---
name: clash-academic-rules-setup
description: 交互式收集用户机场订阅、自建节点与家宽 SOCKS5 信息，安全合并 clash-academic-rules 规则模板为本地完整 Clash/Mihomo 配置并完成离线校验。
---

# Clash / Mihomo 规则模板本地装配工作流

当用户要求基于本仓库生成个人 Clash / Mihomo 配置时，严格按以下步骤执行。

## 安全与红线

1. **绝不生成占位符交付物**：最终输出的 `local/clash-custom.yaml` 中绝对不能出现 `REPLACE_WITH_YOUR_`、示例域名或伪造节点。若用户尚未提供必要信息，先提问等待回复。
2. **隐私只进 `local/`**：用户的订阅 URL、节点密钥、服务器 IP、家宽账密、个人 DoH 仅可写入 `local/` 目录（已被 `.gitignore` 忽略）。禁止改动 `custom/`、`dist/`、`examples/` 或其他受 Git 追踪的文件。
3. **版本匹配校验**：若用户没有自建节点，引导使用 `universal`；没有家宽 SOCKS5 节点，不要让用户使用 `full_isp`，避免 Mihomo 空 `filter` 回退内置 `COMPATIBLE`（等价于直连 `DIRECT`）陷阱。

## 执行步骤

### 1. 收集用户输入

向用户确认以下信息（缺项即问，已提供的跳过）：

- **规则版本（三选一）**：
  - `universal` -> `dist/clash-rules-universal.yaml`（仅机场，默认推荐）
  - `selfhosted` -> `dist/clash-rules-selfhosted.yaml`（机场 + 自建双层）
  - `full_isp` -> `dist/clash-rules-full-isp.yaml`（完整三层：机场 + 自建 + 家宽链式）
- **机场订阅（至少 1 个，若选 `selfhosted` 且仅自建可为空但建议保留兜底机场）**：
  - 名称（如 `机场A`）
  - 订阅 URL（`https://...`）
  - User-Agent（默认 `clash.meta`）
- **自建节点（仅 `selfhosted` / `full_isp`）**：
  - 原始 Clash 节点 YAML（vless / tuic / hysteria2 / ss / trojan 等）
  - 检查每个节点的 `name` 是否以 `🛠 `（`U+1F6E0` + 空格）开头；缺失时经用户同意或提示后自动补全
- **家宽落地节点（仅 `full_isp`）**：
  - 名称（必须以 `🏠 ` 开头，默认 `🏠 家宽-ISP`）
  - `server`、`port`、`username`、`password`
  - 强制写入 `type: socks5`、`udp: true` 与 `dialer-proxy: "🚇 家宽中转"`
- **可选项**：
  - 是否启用农行防检测拦截（`DOMAIN,msmp.abchina.com.cn,REJECT`）
  - 个人 DoH 地址（仅当用户显式提供 `https://...` 时，插到代理 DNS 列表首位；不主动向未提供者询问复杂 DNS 配置）

### 2. 写入 `local/my-nodes.yaml`

参照 `examples/my-nodes.example.yaml` 的结构，把用户提供的 `proxy-providers`、`proxies`（含 `🛠 ` 自建节点与 `🏠 ` 家宽节点）写入 `local/my-nodes.yaml`（UTF-8 无 BOM）。

### 3. 合并生成 `local/clash-custom.yaml`

读取用户选定的 `dist/clash-rules-*.yaml`，在内存中与 `local/my-nodes.yaml` 合并后输出到 `local/clash-custom.yaml`：

1. 将用户提供的 `proxy-providers` 合并入根级 `proxy-providers`，为每个订阅设置合理的 `additional-prefix`（如 `"[机场A] "`）与 `health-check`（`enable: true`, `url: https://www.gstatic.com/generate_204`, `interval: 300`）。
2. 将用户提供的 `proxies` 合并入根级 `proxies`。
3. **处理 `优先自建` 顺序（关键）**：在 `selfhosted` 与 `full_isp` 中，如果用户提供了显式 `🛠 ` 自建节点，将它们的准确名称按用户期望顺序写入 `优先自建` 策略组的 `proxies` 列表**最前面**，末尾再放置 `⚡️ 自动选择` 作为兜底；同时保持 `include-all` 不干扰显式优先级顺序。
4. **处理 `🏠 家宽` 与链式出站（仅 `full_isp`）**：确保 `🏠 ` 节点具备 `dialer-proxy: "🚇 家宽中转"`，且 `🏠 家宽` 策略组可命中该节点。
5. 如用户关闭农行防检测规则，移除 `DOMAIN,msmp.abchina.com.cn,REJECT`；如用户提供了个人 DoH URL，将其加入 `dns.nameserver` 首位。

### 4. 本地校验

1. 必跑零联网脚本校验：
   ```bash
   python3 scripts/check_config.py local/clash-custom.yaml
   ```
   若报错或出现警告，修复后重跑直至退出码为 `0` 且无异常告警。
2. 如本机安装了 Mihomo 内核（例如 `/Applications/Clash Verge.app/Contents/MacOS/verge-mihomo` 或系统 `PATH` 中的 `mihomo`），可执行语法校验（仅校验配置结构时注意 `-d` 工作目录需有 GeoSite/GeoIP 数据文件）：
   ```bash
   mihomo -t -f local/clash-custom.yaml
   ```
3. 提醒用户将 `local/clash-custom.yaml` 导入 Clash 客户端后，按 README 中的「导入后 3 步验收清单」核对连通性与分流状态。
