#!/usr/bin/env python3
"""Compile modular configs under custom/ into dist/clash-academic-rules.yaml and rules-bundle.json."""

from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yaml

ROOT = Path(__file__).resolve().parent.parent
CUSTOM_DIR = ROOT / "custom"
RULES_DIR = CUSTOM_DIR / "rules"
DIST_DIR = ROOT / "dist"
OUTPUT_REL = "dist/clash-academic-rules.yaml"
OUTPUT_PATH = ROOT / OUTPUT_REL
BUNDLE_PATH = DIST_DIR / "rules-bundle.json"

BUILTIN_POLICIES = {"DIRECT", "REJECT", "REJECT-DROP", "PASS", "COMPATIBLE"}
CORE_PROTECTED_GROUPS = {"节点选择", "⚡️ 自动选择", "全局直连", "漏网之鱼"}
RULE_TRAILING_OPTIONS = {"no-resolve"}

ALLOWED_IPV4_LITERALS = {
    "0.0.0.0",
    "1.1.1.1",
    "1.0.0.1",
    "8.8.8.8",
    "8.8.4.4",
    "223.5.5.5",
    "119.29.29.29",
    "198.18.0.1",
    "127.0.0.0",
    "10.0.0.0",
    "172.16.0.0",
    "192.168.0.0",
    "100.64.0.0",
    "169.254.0.0",
    "224.0.0.0",
}

ALLOWED_ROUTE_EXCLUDE_CIDRS = {
    "127.0.0.0/8",
    "10.0.0.0/8",
    "172.16.0.0/12",
    "192.168.0.0/16",
    "100.64.0.0/10",
    "169.254.0.0/16",
    "224.0.0.0/4",
}

ALLOWED_URL_HOSTS = {
    "1.1.1.1",
    "1.0.0.1",
    "8.8.8.8",
    "8.8.4.4",
    "223.5.5.5",
    "doh.pub",
    "dns.alidns.com",
    "dns.quad9.net",
    "fastly.jsdelivr.net",
    "www.gstatic.com",
    "github.com",
}

GENERIC_SECRET_MARKERS = (
    "token=",
    "password:",
    "uuid:",
    "private-key:",
    "public-key:",
    "REPLACE_WITH_YOUR_",
)

_IPV4_RE = re.compile(r"(?<![0-9.])\d{1,3}(?:\.\d{1,3}){3}(?![0-9.])")
_URL_RE = re.compile(r"https?://[^\s'\"\\,;>)]+")


def beijing_today() -> str:
    """Return current date string in UTC+8 (Beijing Time)."""
    tz = timezone(timedelta(hours=8))
    return datetime.now(tz).strftime("%Y-%m-%d")


def load_yaml_file(path: Path) -> dict[str, Any]:
    """Load a UTF-8 YAML mapping file."""
    raw = path.read_text(encoding="utf-8-sig")
    data = yaml.safe_load(raw)
    if not isinstance(data, dict):
        raise SystemExit(f"[build] 配置文件顶层必须是 YAML 映射: {path}")
    return data


def atomic_write(path: Path, content: str) -> None:
    """Write UTF-8 text (without BOM) atomically via same-directory temp file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
        os.chmod(tmp_name, 0o644)
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def load_remove_groups() -> set[str]:
    """Load case-folded group names to strip from custom/remove_groups.conf."""
    conf = CUSTOM_DIR / "remove_groups.conf"
    if not conf.exists():
        return set()
    removed: set[str] = set()
    for raw_line in conf.read_text(encoding="utf-8-sig").splitlines():
        name = raw_line.split("#", 1)[0].strip()
        if not name:
            continue
        if name.upper() in BUILTIN_POLICIES:
            raise SystemExit(f"[build] remove_groups.conf 不能包含内置策略 {name!r}")
        if name in CORE_PROTECTED_GROUPS:
            raise SystemExit(f"[build] remove_groups.conf 不能移除核心策略组 {name!r}")
        removed.add(name.casefold())
    return removed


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


def expand_rule_file(path: Path, stack: set[Path] | None = None) -> list[str]:
    """Load rules recursively, expanding '@include <filename>' directives."""
    resolved = path.resolve()
    active = set(stack or set())
    if resolved in active:
        raise SystemExit(f"[build] 规则文件存在循环 @include: {path}")
    active.add(resolved)

    rules: list[str] = []
    for raw_line in resolved.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("@include "):
            rel = line[len("@include "):].strip()
            target = (resolved.parent / rel).resolve()
            if not target.is_relative_to(RULES_DIR.resolve()):
                raise SystemExit(f"[build] @include 越界访问被拒绝: {rel}")
            if not target.exists():
                raise SystemExit(f"[build] @include 目标文件不存在: {target}")
            rules.extend(expand_rule_file(target, active))
            continue
        rules.append(line)
    return rules


def resolve_constant(value: Any, constants: dict[str, Any]) -> Any:
    """Resolve '$constant_name' placeholders from groups.yaml constants."""
    if isinstance(value, str) and value.startswith("$"):
        key = value[1:]
        if key not in constants:
            raise SystemExit(f"[build] groups.yaml 引用了未定义常量: {value}")
        return constants[key]
    return value


def compile_groups(groups_cfg: dict[str, Any], removed_groups: set[str]) -> list[dict[str, Any]]:
    """Compile ordered proxy-groups list."""
    constants = groups_cfg.get("constants", {})
    health_defaults = dict(constants.get("health_check", {}))
    raw_groups = groups_cfg.get("groups", [])
    compiled: list[dict[str, Any]] = []

    for spec in raw_groups:
        name = spec["name"]
        if name.casefold() in removed_groups:
            continue

        group: dict[str, Any] = {
            "name": name,
            "type": spec["type"],
        }

        if group["type"] in {"url-test", "fallback", "load-balance"}:
            for hk in ("url", "interval", "timeout", "lazy", "max-failed-times"):
                if hk in health_defaults:
                    group[hk] = health_defaults[hk]

        for field in ("include-all", "tolerance", "filter", "exclude-filter", "exclude-type", "icon"):
            if field in spec:
                group[field] = resolve_constant(spec[field], constants)

        if "hidden" in health_defaults:
            group["hidden"] = health_defaults["hidden"]

        proxies = spec.get("proxies")
        if proxies is not None:
            filtered = [p for p in proxies if str(p).casefold() not in removed_groups]
            if not filtered and not group.get("include-all"):
                raise SystemExit(f"[build] 策略组 {name!r} 过滤后没有任何节点或子组")
            group["proxies"] = filtered

        for regex_key in ("filter", "exclude-filter"):
            if regex_key in group:
                try:
                    re.compile(str(group[regex_key]))
                except re.error as exc:
                    raise SystemExit(
                        f"[build] 策略组 {name!r} 的 {regex_key} 正则无效: {exc}"
                    ) from exc

        compiled.append(group)

    return compiled


def compile_rules(raw_rules: list[str], removed_groups: set[str]) -> tuple[list[str], int]:
    """Strip removed group rules and deduplicate rules while checking conflicts."""
    compiled: list[str] = []
    seen_exact: set[str] = set()
    seen_keys: dict[tuple[str, str], str] = {}
    dedup_dropped = 0

    for line in raw_rules:
        parts = split_rule_parts(line)
        if len(parts) < 2:
            raise SystemExit(f"[build] 非法规则格式（字段不足）: {line!r}")

        rule_type = parts[0].upper()
        p_idx = rule_policy_index(parts)
        target = parts[p_idx]

        if target.casefold() in removed_groups:
            continue

        normalized = ",".join(parts)
        if normalized in seen_exact:
            dedup_dropped += 1
            continue

        pattern_key = (rule_type, ",".join(parts[1:p_idx]))
        if pattern_key in seen_keys and seen_keys[pattern_key] != target:
            raise SystemExit(
                f"[build] 规则存在冲突重复: {pattern_key!r} 同时指向 "
                f"{seen_keys[pattern_key]!r} 与 {target!r}"
            )

        seen_exact.add(normalized)
        seen_keys[pattern_key] = target
        compiled.append(normalized)

    return compiled, dedup_dropped


def scan_output_safety(label: str, text: str) -> None:
    """Enforce strict IPv4, URL host allowlists and generic secret checks on build outputs."""
    for ip_literal in _IPV4_RE.findall(text):
        if ip_literal not in ALLOWED_IPV4_LITERALS:
            raise SystemExit(
                f"[build] 隐私与安全扫描失败 ({label}): 检测到未在白名单内的 IPv4 地址 {ip_literal!r}"
            )

    for url_str in _URL_RE.findall(text):
        host = (urlparse(url_str).hostname or "").lower()
        if host not in ALLOWED_URL_HOSTS:
            raise SystemExit(
                f"[build] 隐私与安全扫描失败 ({label}): 检测到未在白名单内的 URL 域名 {host!r} ({url_str!r})"
            )

    lowered = text.lower()
    for secret_marker in GENERIC_SECRET_MARKERS:
        if secret_marker.lower() in lowered:
            raise SystemExit(
                f"[build] 隐私与安全扫描失败 ({label}): 输出产物包含敏感凭据或占位符标记 {secret_marker!r}"
            )


def validate_compiled_config(config: dict[str, Any], rendered_yaml: str) -> None:
    """Run pre-flight integrity and allowlist leak checks before writing artifacts."""
    for forbidden_root in ("proxies", "proxy-providers"):
        if forbidden_root in config:
            raise SystemExit(
                f"[build] 安全校验失败: 公共产物不得包含 {forbidden_root!r}"
            )

    tun_excludes = set((config.get("tun") or {}).get("route-exclude-address") or [])
    if tun_excludes != ALLOWED_ROUTE_EXCLUDE_CIDRS:
        raise SystemExit(
            "[build] 安全校验失败: tun.route-exclude-address "
            f"仅允许标准内网/Tailscale CIDR，检测到异常项: {sorted(tun_excludes ^ ALLOWED_ROUTE_EXCLUDE_CIDRS)}"
        )

    groups = config.get("proxy-groups") or []
    group_names: set[str] = set()
    for grp in groups:
        name = grp["name"]
        if name in group_names:
            raise SystemExit(f"[build] 存在重复策略组: {name!r}")
        group_names.add(name)

    valid_targets = group_names | BUILTIN_POLICIES
    for grp in groups:
        for member in grp.get("proxies") or []:
            if member not in valid_targets:
                raise SystemExit(
                    f"[build] 策略组 {grp['name']!r} 引用了不存在的目标组 {member!r}"
                )

    providers = set((config.get("rule-providers") or {}).keys())
    for rule_line in config.get("rules") or []:
        parts = split_rule_parts(rule_line)
        rule_type = parts[0].upper()
        p_idx = rule_policy_index(parts)
        target = parts[p_idx]
        if target not in valid_targets:
            raise SystemExit(
                f"[build] 规则引用了不存在的目标组 {target!r}: {rule_line}"
            )
        if rule_type == "RULE-SET":
            provider_name = parts[1]
            if provider_name not in providers:
                raise SystemExit(
                    f"[build] 规则引用了未定义的 rule-provider {provider_name!r}: {rule_line}"
                )

    scan_output_safety(OUTPUT_REL, rendered_yaml)


def render_yaml_document(header_text: str, config: dict[str, Any]) -> str:
    """Render header comment + YAML document cleanly."""
    body = yaml.safe_dump(
        config,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
        width=4096,
    )
    return header_text.rstrip() + "\n\n" + body


def build_all() -> None:
    """Compile dist/clash-academic-rules.yaml and dist/rules-bundle.json."""
    date_str = beijing_today()
    header_tpl = (CUSTOM_DIR / "header.txt").read_text(encoding="utf-8-sig")
    general_cfg = load_yaml_file(CUSTOM_DIR / "general.yaml")
    dns_cfg = load_yaml_file(CUSTOM_DIR / "dns.yaml")
    providers_cfg = load_yaml_file(CUSTOM_DIR / "rule-providers.yaml")
    groups_cfg = load_yaml_file(CUSTOM_DIR / "groups.yaml")

    removed_groups = load_remove_groups()
    raw_rules = expand_rule_file(RULES_DIR / "rule-order.txt")
    compiled_groups = compile_groups(groups_cfg, removed_groups)
    compiled_rules, dedup_count = compile_rules(raw_rules, removed_groups)

    config: dict[str, Any] = {}
    config.update(general_cfg)
    config.update(dns_cfg)
    config["proxy-groups"] = compiled_groups
    config.update(providers_cfg)
    config["rules"] = compiled_rules

    header = header_tpl.replace("{date}", date_str)
    rendered = render_yaml_document(header, config)
    validate_compiled_config(config, rendered)

    atomic_write(OUTPUT_PATH, rendered)

    bundle = {
        "generatedAt": date_str,
        "file": OUTPUT_REL,
        "yaml": rendered,
        "stats": {
            "groups": len(compiled_groups),
            "providers": len(config["rule-providers"]),
            "rules": len(compiled_rules),
        },
    }
    bundle_json = json.dumps(bundle, ensure_ascii=False, indent=2) + "\n"
    scan_output_safety("rules-bundle.json", bundle_json)
    atomic_write(BUNDLE_PATH, bundle_json)

    print(
        f"[build] {OUTPUT_REL} (groups={len(compiled_groups)}, "
        f"providers={len(config['rule-providers'])}, "
        f"rules={len(compiled_rules)}, dedup={dedup_count})"
    )
    print(f"[build] bundle: {BUNDLE_PATH.relative_to(ROOT)} (generatedAt={date_str})")


if __name__ == "__main__":
    build_all()
