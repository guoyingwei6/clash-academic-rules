请读取本仓库的 `agent/SKILL.md`、`README.md` 与 `examples/my-nodes.example.yaml`，帮我生成并验证一份可直接导入 Clash / Mihomo 客户端的完整本地配置文件：

1. 先依次向我询问以下信息（未回答前不要自己编造节点或保留 `REPLACE_WITH_YOUR_` 占位符）：
   - **选定档位**：`universal`（仅机场，默认推荐）/ `selfhosted`（机场 + 自建双层）/ `full_isp`（机场 + 自建 + 家宽链式三层）
   - **机场订阅列表**：每个机场的名称、订阅链接（`http/https`）及所需 User-Agent（默认 `clash.meta`）
   - **自建节点（仅 `selfhosted` / `full_isp` 需要）**：节点配置内容；确认每个自建节点名称以 `🛠 `（锤子 + 空格）开头，未加前缀请帮我自动补全
   - **家宽 SOCKS5 节点（仅 `full_isp` 需要）**：节点名称（默认 `🏠 家宽-ISP`）、服务器地址、端口、用户名、密码；自动补全必填字段 `dialer-proxy: "🚇 家宽中转"`
   - **可选偏好**：是否保留农行防代理检测规则（`msmp.abchina.com.cn -> REJECT`）、是否替换为我自己的加密 DoH 地址
2. 将我的真实节点与订阅信息仅写入受 `.gitignore` 保护的 `local/my-nodes.yaml`，严禁修改 `custom/`、`dist/` 或提交任何隐私信息。
3. 基于对应的 `dist/clash-rules-*.yaml` 变体合并生成 `local/clash-custom.yaml`：
   - 合并 `proxy-providers` 与 `proxies`
   - 若为 `selfhosted` 或 `full_isp`，在策略组 `优先自建` 中将我的显式 `🛠 ` 自建节点名称放在列表最前、仅在末尾保留 `⚡️ 自动选择` 作为兜底（避免 Mihomo `proxies` 与 `include-all` 顺序冲突）
   - 若为 `full_isp`，确保 `🏠 家宽` 指向我的 `🏠 ` 节点且该节点带有 `dialer-proxy: "🚇 家宽中转"`
4. 运行 `python3 scripts/check_config.py local/clash-custom.yaml`（若本机存在 `mihomo` 或 `verge-mihomo`，同时执行 `-t` 配置校验）确认零错误与零残留占位符后，再把最终文件绝对路径和导入验收步骤发给我。
