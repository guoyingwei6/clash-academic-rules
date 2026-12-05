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
_NESTED_RULE_SET_RE = re.compile(r"\(\s*RULE-SET\s*,\s*([^(),\s]+)\s*\)", re.IGNORECASE)
_VALID_RULESET_BEHAVIORS = {"domain", "classical", "ipcidr"}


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
    config: dict[str, Any], errors: list[str]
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
            "未检测到任何节点 (`proxies`) 或订阅 (`proxy-providers`)。"
            "若这是纯规则文件，请先合并个人节点后再导入客户端（Clash.app 可直接导入为规则方案）。"
        )

    return proxies, providers, proxy_names


def validate_dialer_proxy(
    proxies: list[dict[str, Any]],
    group_names: set[str],
    proxy_names: set[str],
    errors: list[str],
) -> None:
    """Validate generic dialer-proxy references on any chained node."""
    known_targets = group_names | proxy_names
    for proxy in proxies:
        if "dialer-proxy" not in proxy:
            continue
        name = str(proxy.get("name", "<unknown>"))
        dialer = proxy.get("dialer-proxy")
        if not isinstance(dialer, str) or not dialer.strip():
            errors.append(f"节点 `{name}` 的 `dialer-proxy` 必须是非空字符串。")
            continue
        dialer = dialer.strip()
        if known_targets and dialer not in known_targets:
            errors.append(
                f"节点 `{name}` 的 `dialer-proxy` 指向不存在的策略组或节点 `{dialer}`。"
            )


def validate_groups(
    config: dict[str, Any], proxy_names: list[str], errors: list[str]
) -> set[str]:
    """Validate proxy-groups syntax, member references, and regex filters."""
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
    valid_targets = group_names | set(proxy_names) | BUILTIN_POLICIES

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
            for rp_name, rp_cfg in raw_rp.items():
                providers.add(str(rp_name))
                if not isinstance(rp_cfg, dict):
                    errors.append(f"`rule-providers.{rp_name}` 必须是 YAML 对象。")
                    continue
                behavior = rp_cfg.get("behavior")
                if behavior is not None and str(behavior) not in _VALID_RULESET_BEHAVIORS:
                    errors.append(
                        f"`rule-providers.{rp_name}` 的 `behavior` 无效: `{behavior}`。"
                    )
                if str(rp_cfg.get("type", "http")).strip().lower() == "http":
                    rp_url = str(rp_cfg.get("url", "")).strip()
                    if not (rp_url.startswith("http://") or rp_url.startswith("https://")):
                        errors.append(
                            f"`rule-providers.{rp_name}` 的 `url` 必须以 http:// 或 https:// 开头。"
                        )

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
        cleaned_rule = item.strip()
        parts = split_rule_parts(cleaned_rule)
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
        for nested_rp in _NESTED_RULE_SET_RE.findall(cleaned_rule):
            if nested_rp not in providers:
                errors.append(
                    f"`rules[{idx}]` 的复合规则引用了未定义的 rule-provider `{nested_rp}`: `{item}`"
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
    for path, val in find_placeholders(data):
        errors.append(f"存在未替换的占位符 `{path}` = `{val}`")

    proxies, providers, proxy_names = validate_proxies_and_providers(data, errors)
    group_names = validate_groups(data, proxy_names, errors)
    validate_dialer_proxy(proxies, group_names, set(proxy_names), errors)
    rp_count, rule_count = validate_rules_and_providers(
        data, group_names, set(proxy_names), errors
    )

    print(f"配置文件检查: {config_path}")
    print(
        f"统计摘要: 静态节点 {len(proxies)} 个 | "
        f"订阅源 {len(providers)} 个 | "
        f"策略组 {len(group_names)} 个 | "
        f"规则集 {rp_count} 个 | "
        f"规则 {rule_count} 条"
    )

    for e in errors:
        print(f"❌ 错误: {e}")

    if errors:
        print(f"❌ 校验未通过：共 {len(errors)} 个错误。")
        return 1
    print("✅ 校验通过：未发现占位符、无效策略引用或断链 dialer-proxy。")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description="零联网校验 Clash / Mihomo 本地配置（占位符、策略组引用、dialer-proxy、规则集合）"
    )
    parser.add_argument("config", type=Path, help="待检查的 YAML 配置文件路径")
    args = parser.parse_args()
    raise SystemExit(check_file(args.config))


if __name__ == "__main__":
    main()
