请读取本仓库的 `agent/SKILL.md`、`README.md` 与 `examples/my-nodes.example.yaml`，帮我生成并验证一份可直接导入 Clash / Mihomo 客户端的完整本地配置文件：

1. 先向我询问以下信息（未回答前不要编造节点或保留 `REPLACE_WITH_YOUR_` 占位符）：
   - **订阅链接（可选，可多个）**：每个订阅的名称、URL（`http/https`）及 User-Agent（默认 `clash.meta`）
   - **自定义静态节点（可选）**：我的 Clash/Mihomo 节点 YAML 片段（保持原节点名即可，无需重命名；普通自建会自动组装为「优先自建」，家宽/住宅/落地或带 `dialer-proxy` 节点会自动组装为「家宽」+「家宽中转」并置入「AI」首位）
   - **可选偏好**：是否替换为个人加密 DoH 地址、是否追加前置个人例外规则（`prepend-rules`）或开启 `tun.enable: true`（模板已默认内置农行防代理检测 `msmp.abchina.com.cn -> REJECT` 并默认关闭 `tun.enable: false`）
2. 将我的真实节点与订阅信息仅写入受 `.gitignore` 保护的 `local/my-nodes.yaml`，不修改 `custom/` 或 `dist/`。
3. 基于 `dist/clash-academic-rules.yaml` 合并生成 `local/clash-custom.yaml`（存在静态节点时，按 `dist/hako-override.js` 同款逻辑自动完成 `优先自建`/`家宽`/`家宽中转` 按需动态组装与底层池防回环隔离；纯机场用户保持零私有空组）。
4. 运行 `python3 scripts/check_config.py local/clash-custom.yaml`（若本机装有 `mihomo` / `verge-mihomo` 一并跑 `-t` 检验）确认退出码为 `0` 后，把配置文件绝对路径发给我。
