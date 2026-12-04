#!/usr/bin/env python3
"""Zero-network Clash / Mihomo configuration validator with Simplified Chinese diagnostics."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

import yaml

BUILTIN_POLICIES = {"DIRECT", "REJECT", "REJECT-DROP", "PASS", "COMPATIBLE"}
RULE_TRAILING_OPTIONS = {"no-resolve"}
PLACEHOLDER_PREFIX = "REPLACE_WITH_YOUR_"
TRANSIT_GROUP_NAME = "🚇 家宽中转"


def split_rule_parts(rule_line: str) -> list[str]:
    """Split a Clash rule by top-level commas while preserving parenthesized expressions."""
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    for ch in rule_line:
        if ch == "(":
            depth += 1
            buf.append(ch)
        elif ch == ")":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(buf).strip())
            buf.clear()
        else:
            buf.append(ch)
    parts.append("".join(buf).strip())
    return parts


def rule_policy_index(parts: list[str]) -> int:
    """Return index of the target policy field in split rule parts."""
    for idx in range(len(parts) - 1, -1, -1):
        if parts[idx].casefold() not in RULE_TRAILING_OPTIONS:
            return idx
    return len(parts) - 1


def find_placeholders(node: Any, path: str = "") -> list[tuple[str, str]]:
    """Recursively collect unreplaced REPLACE_WITH_YOUR_* values or keys."""
    hits: list[tuple[str, str]] = []
    if isinstance(node, dict):
        for k, v in node.items():
            key_str = str(k)
            sub_path = f"{path}.{key_str}" if path else key_str
            if PLACEHOLDER_PREFIX in key_str:
                hits.append((sub_path, key_str))
            hits.extend(find_placeholders(v, sub_path))
    elif isinstance(node, list):
        for idx, item in enumerate(node):
            hits.extend(find_placeholders(item, f"{path}[{idx}]"))
    elif isinstance(node, str) and PLACEHOLDER_PREFIX in node:
        hits.append((path or "<root>", node))
    return hits


def validate_proxies_and_providers(
    config: dict[str, Any], errors: list[str], warnings: list[str]
) -> tuple[list[dict[str, Any]], dict[str, Any], list[str]]:
    """Validate proxies and proxy-providers presence and basic schema."""
    raw_proxies = config.get("proxies")
    raw_providers = config.get("proxy-providers")

    proxies: list[dict[str, Any]] = []
    providers: dict[str, Any] = {}
    proxy_names: list[str] = []

    if raw_proxies is not None:
        if not isinstance(raw_proxies, list):
            errors.append("`proxies` 必须是节点对象列表。")
        else:
            seen_names: set[str] = set()
            for idx, item in enumerate(raw_proxies):
                if not isinstance(item, dict):
                    errors.append(f"`proxies[{idx}]` 必须是 YAML 对象。")
                    continue
                name = str(item.get("name", "")).strip()
                if not name:
                    errors.append(f"`proxies[{idx}]` 缺少有效的 `name` 字段。")
                    continue
                if name in seen_names:
                    errors.append(f"`proxies` 存在重复节点名: `{name}`。")
                seen_names.add(name)
                if not str(item.get("type", "")).strip():
                    errors.append(f"节点 `{name}` 缺少 `type` 协议类型。")
                proxies.append(item)
                proxy_names.append(name)

    if raw_providers is not None:
        if not isinstance(raw_providers, dict):
            errors.append("`proxy-providers` 必须是映射对象。")
        else:
            for pname, pcfg in raw_providers.items():
                if not isinstance(pcfg, dict):
                    errors.append(f"`proxy-providers.{pname}` 必须是 YAML 对象。")
                    continue
                ptype = str(pcfg.get("type", "http")).strip().lower()
                if ptype == "http":
                    url = str(pcfg.get("url", "")).strip()
                    if not (url.startswith("http://") or url.startswith("https://")):
                        errors.append(
                            f"机场订阅 `proxy-providers.{pname}` 的 `url` 必须以 http:// 或 https:// 开头。"
                        )
                providers[str(pname)] = pcfg

    if not proxies and not providers:
        errors.append(
            "未检测到任何节点 (`proxies`) 或机场订阅 (`proxy-providers`)。"
            "若这是纯规则模板，请先合并个人节点后再导入 Clash Verge / Mihomo Party（Clash.app 可直接导入为规则方案）。"
        )

    if not providers and proxies:
        has_airport_like = any(
            not str(p.get("name", "")).startswith(("🛠", "🏠")) for p in proxies
        )
        if not has_airport_like and config.get("proxy-groups"):
            warnings.append(
                "当前仅配置了自建/家宽静态节点，未配置 `proxy-providers` 机场订阅；`⚡️ 自动选择` 与地区分组将无机场节点可用。"
            )

    return proxies, providers, proxy_names


def validate_isp_dialer(
    proxies: list[dict[str, Any]],
    group_names: set[str],
    proxy_names: set[str],
    errors: list[str],
    warnings: list[str],
) -> None:
    """Ensure residential ISP nodes (🏠) specify dialer-proxy: '🚇 家宽中转'."""
    for proxy in proxies:
        name = str(proxy.get("name", ""))
        if not name.startswith("🏠"):
            continue
        if not name.startswith("🏠 "):
            warnings.append(
                f"家宽节点 `{name}` 建议在 `🏠` 后保留 1 个半角空格（如 `🏠 家宽-ISP`）以保持命名规范。"
            )
        dialer = proxy.get("dialer-proxy")
        if not isinstance(dialer, str) or not dialer.strip():
            errors.append(
                f"家宽节点 `{name}` 缺少必填字段 `dialer-proxy: \"{TRANSIT_GROUP_NAME}\"`，"
                "否则流量将直连家宽 IP 而无法走机场中转链。"
            )
            continue
        dialer = dialer.strip()
        if dialer != TRANSIT_GROUP_NAME:
            if group_names and dialer not in group_names and dialer not in proxy_names:
                errors.append(
                    f"家宽节点 `{name}` 的 `dialer-proxy` 指向不存在的组或节点 `{dialer}`"
                    f"（应为 `{TRANSIT_GROUP_NAME}`）。"
                )
            else:
                warnings.append(
                    f"家宽节点 `{name}` 的 `dialer-proxy` 为 `{dialer}`，通常建议设置为 `{TRANSIT_GROUP_NAME}`。"
                )


def provider_supplies_prefix(providers: dict[str, Any], prefix: str) -> bool:
    """Check whether any proxy-provider defines additional-prefix starting with prefix."""
    for pcfg in providers.values():
        if not isinstance(pcfg, dict):
            continue
        top_prefix = str(pcfg.get("additional-prefix", ""))
        if top_prefix.startswith(prefix):
            return True
        override = pcfg.get("override")
        if isinstance(override, dict):
            add_prefix = str(override.get("additional-prefix", ""))
            if add_prefix.startswith(prefix):
                return True
    return False


def validate_groups_and_traps(
    config: dict[str, Any],
    proxies: list[dict[str, Any]],
    providers: dict[str, Any],
    proxy_names: list[str],
    errors: list[str],
    warnings: list[str],
) -> set[str]:
    """Validate proxy-groups, COMPATIBLE silent-DIRECT traps, and ordering pitfalls."""
    raw_groups = config.get("proxy-groups")
    if raw_groups is None:
        return set()
    if not isinstance(raw_groups, list):
        errors.append("`proxy-groups` 必须是策略组列表。")
        return set()

    group_map: dict[str, dict[str, Any]] = {}
    for idx, grp in enumerate(raw_groups):
        if not isinstance(grp, dict):
            errors.append(f"`proxy-groups[{idx}]` 必须是 YAML 对象。")
            continue
        name = str(grp.get("name", "")).strip()
        if not name:
            errors.append(f"`proxy-groups[{idx}]` 缺少 `name`。")
            continue
        if name in group_map:
            errors.append(f"存在重复的策略组名称: `{name}`。")
        group_map[name] = grp

    group_names = set(group_map.keys())
    static_name_set = set(proxy_names)
    valid_targets = group_names | static_name_set | BUILTIN_POLICIES

    for name, grp in group_map.items():
        if not str(grp.get("type", "")).strip():
            errors.append(f"策略组 `{name}` 缺少 `type`。")
        members = grp.get("proxies")
        if members is not None:
            if not isinstance(members, list):
                errors.append(f"策略组 `{name}` 的 `proxies` 必须是列表。")
            else:
                for member in members:
                    m_str = str(member)
                    if m_str not in valid_targets:
                        errors.append(
                            f"策略组 `{name}` 引用了不存在的节点或目标组 `{m_str}`。"
                        )
        elif not grp.get("include-all") and not grp.get("include-all-providers") and not grp.get("use"):
            errors.append(f"策略组 `{name}` 既无 `proxies` 也无 `include-all`/`use`。")

        for regex_key in ("filter", "exclude-filter"):
            if regex_key in grp:
                try:
                    re.compile(str(grp[regex_key]))
                except re.error as exc:
                    errors.append(f"策略组 `{name}` 的 `{regex_key}` 正则无效: {exc}")

    for pname in proxy_names:
        if pname.startswith("🛠") and not pname.startswith("🛠 "):
            warnings.append(
                f"自建节点 `{pname}` 建议在 `🛠` 后保留 1 个半角空格（如 `🛠 自建-TUIC`）。"
            )

    selfbuilt_nodes = [n for n in proxy_names if n.startswith("🛠")]
    isp_nodes = [n for n in proxy_names if n.startswith("🏠")]

    if "优先自建" in group_map:
        grp = group_map["优先自建"]
        explicit_members = [str(m) for m in (grp.get("proxies") or [])]
        has_explicit_selfbuilt = any(m in static_name_set and m.startswith("🛠") for m in explicit_members)
        uses_filter = bool(grp.get("include-all")) and bool(grp.get("filter"))
        if uses_filter and "⚡️ 自动选择" in explicit_members and not has_explicit_selfbuilt:
            errors.append(
                "策略组 `优先自建` 同时包含 `include-all: true` 与 `proxies: [⚡️ 自动选择]`："
                "Mihomo 会始终把 `proxies` 排在 `include-all` 前面，导致永远优先走机场测速！"
                "请将具体 `🛠 ` 节点名写在 `proxies` 最前面再把 `⚡️ 自动选择` 放末尾，或仅保留 `include-all: true` + `filter`。"
            )

        has_provider_selfbuilt = provider_supplies_prefix(providers, "🛠")
        if not selfbuilt_nodes and not has_provider_selfbuilt and not has_explicit_selfbuilt:
            if not explicit_members or (uses_filter and not explicit_members):
                errors.append(
                    "检测到 `优先自建` 策略组但未提供任何 `🛠 ` 自建节点："
                    "空 `filter` 组在 Mihomo 中会静默回退内置 `COMPATIBLE`（等价于 `DIRECT` 直连）！"
                    "若无自建节点请改用 `universal`（通用标准版），或补充 `🛠 ` 前缀节点。"
                )

    if "🏠 家宽" in group_map:
        grp = group_map["🏠 家宽"]
        explicit_members = [str(m) for m in (grp.get("proxies") or [])]
        has_explicit_isp = any(m in static_name_set and m.startswith("🏠") for m in explicit_members)
        has_provider_isp = provider_supplies_prefix(providers, "🏠")
        if not isp_nodes and not has_provider_isp and not has_explicit_isp:
            errors.append(
                "检测到 `🏠 家宽` 策略组但未提供任何 `🏠 ` 家宽落地节点："
                "空 `filter` 组在 Mihomo 中会静默回退内置 `COMPATIBLE`（等价于 `DIRECT` 直连）！"
                "若无家宽节点请改用 `universal` 或 `selfhosted` 版本。"
            )

    return group_names


def validate_rules_and_providers(
    config: dict[str, Any],
    group_names: set[str],
    proxy_names: set[str],
    errors: list[str],
) -> tuple[int, int]:
    """Validate rule-providers references and rule target policies."""
    raw_rp = config.get("rule-providers")
    providers: set[str] = set()
    if raw_rp is not None:
        if not isinstance(raw_rp, dict):
            errors.append("`rule-providers` 必须是映射对象。")
        else:
            providers = {str(k) for k in raw_rp.keys()}

    raw_rules = config.get("rules")
    if raw_rules is None:
        return len(providers), 0
    if not isinstance(raw_rules, list):
        errors.append("`rules` 必须是规则字符串列表。")
        return len(providers), 0

    valid_targets = group_names | proxy_names | BUILTIN_POLICIES
    for idx, item in enumerate(raw_rules):
        if not isinstance(item, str):
            errors.append(f"`rules[{idx}]` 必须是字符串。")
            continue
        parts = split_rule_parts(item.strip())
        if len(parts) < 2:
            errors.append(f"`rules[{idx}]` 格式无效: `{item}`")
            continue
        rule_type = parts[0].upper()
        p_idx = rule_policy_index(parts)
        target = parts[p_idx]
        if group_names and target not in valid_targets:
            errors.append(f"`rules[{idx}]` 指向了不存在的策略组或目标 `{target}`: `{item}`")
        if rule_type == "RULE-SET":
            rp_name = parts[1]
            if rp_name not in providers:
                errors.append(
                    f"`rules[{idx}]` 引用了未定义的 rule-provider `{rp_name}`: `{item}`"
                )

    return len(providers), len(raw_rules)


def check_file(config_path: Path) -> int:
    """Run all offline checks against a Clash / Mihomo YAML file."""
    if not config_path.exists():
        print(f"❌ 文件不存在: {config_path}", file=sys.stderr)
        return 1

    try:
        raw_text = config_path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        print(f"❌ 文件不是有效的 UTF-8 编码 ({config_path}): {exc}", file=sys.stderr)
        return 1

    try:
        data = yaml.safe_load(raw_text)
    except yaml.YAMLError as exc:
        print(f"❌ YAML 解析失败 ({config_path}): {exc}", file=sys.stderr)
        return 1

    if not isinstance(data, dict):
        print(f"❌ 配置顶层必须是 YAML 映射对象: {config_path}", file=sys.stderr)
        return 1

    errors: list[str] = []
    warnings: list[str] = []

    placeholders = find_placeholders(data)
    for path, val in placeholders:
        errors.append(f"存在未替换的占位符 `{path}` = `{val}`")

    proxies, providers, proxy_names = validate_proxies_and_providers(
        data, errors, warnings
    )
    group_names = validate_groups_and_traps(
        data, proxies, providers, proxy_names, errors, warnings
    )
    validate_isp_dialer(proxies, group_names, set(proxy_names), errors, warnings)
    rp_count, rule_count = validate_rules_and_providers(
        data, group_names, set(proxy_names), errors
    )

    selfbuilt_count = sum(1 for n in proxy_names if n.startswith("🛠"))
    isp_count = sum(1 for n in proxy_names if n.startswith("🏠"))

    print(f"配置文件检查: {config_path}")
    print(
        f"统计摘要: 静态节点 {len(proxies)} 个"
        f"（自建 🛠 {selfbuilt_count} 个 / 家宽 🏠 {isp_count} 个） | "
        f"机场订阅 {len(providers)} 个 | "
        f"策略组 {len(group_names)} 个 | "
        f"规则集 {rp_count} 个 | "
        f"规则 {rule_count} 条"
    )

    for w in warnings:
        print(f"⚠️  警告: {w}")
    for e in errors:
        print(f"❌ 错误: {e}")

    if errors:
        print(f"❌ 校验未通过：共 {len(errors)} 个错误，{len(warnings)} 个警告。")
        return 1
    if warnings:
        print(f"⚠️  校验基本通过，但有 {len(warnings)} 条警告建议处理。")
        return 0
    print("✅ 校验通过：未发现占位符、空策略组回退或链式代理缺失。")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description="零联网校验 Clash / Mihomo 本地配置（占位符、空策略组、dialer-proxy、规则引用）"
    )
    parser.add_argument("config", type=Path, help="待检查的 YAML 配置文件路径")
    args = parser.parse_args()
    raise SystemExit(check_file(args.config))


if __name__ == "__main__":
    main()
