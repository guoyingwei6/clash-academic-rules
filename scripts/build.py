#!/usr/bin/env python3
"""Compile modular configs under custom/ into Clash, Verge/Party, Shadowrocket, and bundle artifacts."""

from __future__ import annotations

import ipaddress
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
RULESETS_DIR = DIST_DIR / "rulesets"
OUTPUT_REL = "dist/clash-academic-rules.yaml"
OUTPUT_PATH = ROOT / OUTPUT_REL
HAKO_OVERRIDE_REL = "dist/hako-override.js"
HAKO_OVERRIDE_PATH = ROOT / HAKO_OVERRIDE_REL
CLASH_OVERRIDE_REL = "dist/clash-override.js"
CLASH_OVERRIDE_PATH = ROOT / CLASH_OVERRIDE_REL
SR_CONF_REL = "dist/shadowrocket-academic.conf"
SR_CONF_PATH = ROOT / SR_CONF_REL
SR_RULESETS_DIR = DIST_DIR / "shadowrocket" / "rulesets"
MODULES_DIR = DIST_DIR / "modules"
CUSTOM_MODULES_DIR = CUSTOM_DIR / "modules"
CUSTOM_SCRIPTS_DIR = CUSTOM_DIR / "scripts"
SCRIPTS_DIR = DIST_DIR / "scripts"
ANTI_PCDN_MODULE_REL = "dist/modules/anti-pcdn.sgmodule"
ANTI_PCDN_MODULE_PATH = ROOT / ANTI_PCDN_MODULE_REL
IOS_ADBLOCK_MODULE_REL = "dist/modules/ios-app-adblock.sgmodule"
IOS_ADBLOCK_MODULE_PATH = ROOT / IOS_ADBLOCK_MODULE_REL
UNLOCK_CHECK_MODULE_REL = "dist/modules/unlock-check.sgmodule"
UNLOCK_CHECK_MODULE_PATH = ROOT / UNLOCK_CHECK_MODULE_REL
BUNDLE_PATH = DIST_DIR / "rules-bundle.json"
EXPLORER_DATA_REL = "dist/explorer-data.json"
EXPLORER_DATA_PATH = ROOT / EXPLORER_DATA_REL
PAGES_RULESET_BASE = "https://guoyingwei6.github.io/clash-academic-rules/dist/rulesets"
PAGES_SR_RULESET_BASE = "https://guoyingwei6.github.io/clash-academic-rules/dist/shadowrocket/rulesets"
PAGES_SCRIPT_BASE = "https://guoyingwei6.github.io/clash-academic-rules/dist/scripts"

BUILTIN_POLICIES = {"DIRECT", "REJECT", "REJECT-DROP", "PASS", "COMPATIBLE"}
CORE_PROTECTED_GROUPS = {"节点选择", "自动选择", "全局直连", "漏网之鱼"}
RULE_TRAILING_OPTIONS = {"no-resolve"}
SIMPLE_RULE_TYPES = {
    "DOMAIN",
    "DOMAIN-SUFFIX",
    "DOMAIN-KEYWORD",
    "DOMAIN-WILDCARD",
    "PROCESS-NAME",
    "IP-CIDR",
    "IP-CIDR6",
}
DOMAIN_BEHAVIOR_TYPES = {"DOMAIN", "DOMAIN-SUFFIX"}
SUPPORTED_RULESET_BEHAVIORS = {"domain", "classical", "ipcidr"}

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
    "127.0.0.1",
    "10.0.0.0",
    "172.16.0.0",
    "192.168.0.0",
    "100.64.0.0",
    "169.254.0.0",
    "224.0.0.0",
    "255.255.255.255",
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
    "www.google.com",
    "github.com",
    "guoyingwei6.github.io",
}

ALLOWED_PROBE_URL_HOSTS = {
    "chatgpt.com",
    "api.openai.com",
    "claude.ai",
    "gemini.google.com",
    "api.ip.sb",
    "www.netflix.com",
    "www.youtube.com",
    "www.disneyplus.com",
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
_NESTED_RULE_SET_RE = re.compile(r"\(\s*RULE-SET\s*,\s*([^(),\s]+)\s*\)", re.IGNORECASE)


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


def resolve_rules_subpath(rel_path: str) -> Path:
    """Resolve a relative path inside custom/rules/ and block directory traversal."""
    rules_root = RULES_DIR.resolve()
    target = (rules_root / rel_path).resolve()
    if not target.is_relative_to(rules_root):
        raise SystemExit(f"[build] 规则文件路径越界被拒绝: {rel_path}")
    if not target.exists():
        raise SystemExit(f"[build] 规则目标文件不存在: {target}")
    return target


def parse_ruleset_entry(raw_line: str, src_label: str) -> tuple[str, str, str | None]:
    """Parse one targetless rule entry inside a custom/rules/ source ruleset file."""
    if raw_line.startswith("@"):
        raise SystemExit(f"[build] 规则集源文件 {src_label} 不允许嵌套指令: {raw_line!r}")

    parts = split_rule_parts(raw_line)
    if len(parts) not in (2, 3):
        raise SystemExit(f"[build] {src_label} 规则格式无效（禁止携带目标策略组）: {raw_line!r}")

    rule_type = parts[0].upper()
    if rule_type not in SIMPLE_RULE_TYPES:
        raise SystemExit(f"[build] {src_label} 暂不支持规则类型 {rule_type!r}: {raw_line!r}")

    pattern = parts[1].strip()
    if not pattern:
        raise SystemExit(f"[build] {src_label} 存在空匹配模式: {raw_line!r}")

    option: str | None = None
    if len(parts) == 3:
        if parts[2].casefold() != "no-resolve" or rule_type not in {"IP-CIDR", "IP-CIDR6"}:
            raise SystemExit(
                f"[build] {src_label} 不应包含策略目标或非法第三字段 {parts[2]!r}: {raw_line!r}"
            )
        option = "no-resolve"

    return rule_type, pattern, option


def check_entries_no_overlap(
    entries: list[tuple[str, str, str]], check_cross_target: bool = False
) -> None:
    """Reject exact duplicate keys and redundant parent-child domain/keyword overlaps.

    Each entry is (rule_type, pattern, owner_label) or with check_cross_target=True:
    entries with the same exact (rule_type, pattern) are rejected globally, while
    parent-child / keyword containment checks run within each owner/target bucket so
    deliberate higher-priority overrides (e.g. REJECT subdomain before DIRECT parent)
    remain allowed.
    """
    seen_exact: dict[tuple[str, str], str] = {}
    buckets: dict[str, list[tuple[str, str, str]]] = {}

    for rule_type, pattern, bucket_and_loc in entries:
        norm_pat = pattern.lower() if rule_type in DOMAIN_BEHAVIOR_TYPES or rule_type in {"DOMAIN-KEYWORD", "DOMAIN-WILDCARD"} else pattern
        key = (rule_type, norm_pat)
        if key in seen_exact:
            raise SystemExit(
                f"[build] 检测到重复规则 {rule_type},{pattern}（冲突来源: {seen_exact[key]} 与 {bucket_and_loc}）"
            )
        seen_exact[key] = bucket_and_loc
        bucket = bucket_and_loc.split(" -> ", 1)[0] if check_cross_target else "__same__"
        buckets.setdefault(bucket, []).append((rule_type, norm_pat, bucket_and_loc))

    for bucket_items in buckets.values():
        suffixes = [(pat, loc) for rtype, pat, loc in bucket_items if rtype == "DOMAIN-SUFFIX"]
        domains = [(pat, loc) for rtype, pat, loc in bucket_items if rtype == "DOMAIN"]
        keywords = [(pat, loc) for rtype, pat, loc in bucket_items if rtype == "DOMAIN-KEYWORD"]
        wildcards = [(pat, loc) for rtype, pat, loc in bucket_items if rtype == "DOMAIN-WILDCARD"]
        cidrs = [
            (ipaddress.ip_network(pat, strict=False), pat, loc)
            for rtype, pat, loc in bucket_items
            if rtype in {"IP-CIDR", "IP-CIDR6"}
        ]

        for s_pat, s_loc in suffixes:
            for p_pat, p_loc in suffixes:
                if s_pat != p_pat and s_pat.endswith("." + p_pat):
                    raise SystemExit(
                        f"[build] 检测到父子域名重叠: {s_pat} ({s_loc}) 已被父域 DOMAIN-SUFFIX,{p_pat} ({p_loc}) 覆盖"
                    )

        for d_pat, d_loc in domains:
            for p_pat, p_loc in suffixes:
                if d_pat == p_pat or d_pat.endswith("." + p_pat):
                    raise SystemExit(
                        f"[build] 检测到域名被父后缀覆盖: DOMAIN,{d_pat} ({d_loc}) 已被 DOMAIN-SUFFIX,{p_pat} ({p_loc}) 覆盖"
                    )

        for kw_pat, kw_loc in keywords:
            for t_pat, t_loc in domains + suffixes:
                if kw_pat in t_pat:
                    raise SystemExit(
                        f"[build] 检测到关键词与域名重叠: DOMAIN-KEYWORD,{kw_pat} ({kw_loc}) 已包含 {t_pat} ({t_loc})"
                    )

        for w_pat, w_loc in wildcards:
            w_regex = re.compile(
                "^" + re.escape(w_pat).replace(r"\*", "[^.]*").replace(r"\?", "[^.]").replace(r"\+", ".+") + "$"
            )
            for t_pat, t_loc in domains + suffixes:
                if w_regex.match(t_pat):
                    raise SystemExit(
                        f"[build] 检测到通配域名重叠: DOMAIN-WILDCARD,{w_pat} ({w_loc}) 已覆盖 {t_pat} ({t_loc})"
                    )

        for idx, (net_a, pat_a, loc_a) in enumerate(cidrs):
            for net_b, pat_b, loc_b in cidrs[idx + 1:]:
                if net_a.version == net_b.version and net_a.overlaps(net_b):
                    raise SystemExit(
                        f"[build] 检测到 CIDR 网段重叠: {pat_a} ({loc_a}) 与 {pat_b} ({loc_b})"
                    )


def compile_ruleset_file(
    provider_name: str, rel_file: str, behavior: str
) -> tuple[str, list[tuple[str, str]]]:
    """Compile one source ruleset into YAML payload text and normalized (type, pattern) pairs."""
    if behavior not in SUPPORTED_RULESET_BEHAVIORS:
        raise SystemExit(f"[build] 不支持的 ruleset behavior {behavior!r} ({provider_name})")

    src_path = resolve_rules_subpath(rel_file)
    parsed: list[tuple[str, str, str | None]] = []
    overlap_items: list[tuple[str, str, str]] = []

    for line_no, raw_line in enumerate(src_path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        rtype, pattern, opt = parse_ruleset_entry(line, f"{rel_file}:{line_no}")
        parsed.append((rtype, pattern, opt))
        overlap_items.append((rtype, pattern, f"{rel_file}:{line_no}"))

    if not parsed:
        raise SystemExit(f"[build] 规则集源文件为空: {rel_file}")

    check_entries_no_overlap(overlap_items, check_cross_target=False)

    payload: list[str] = []
    for rtype, pattern, opt in parsed:
        if behavior == "domain":
            if rtype not in DOMAIN_BEHAVIOR_TYPES:
                raise SystemExit(
                    f"[build] {provider_name} (behavior: domain) 不允许规则类型 {rtype!r}: {pattern}"
                )
            payload.append(f"+.{pattern}" if rtype == "DOMAIN-SUFFIX" else pattern)
        elif behavior == "ipcidr":
            if rtype not in {"IP-CIDR", "IP-CIDR6"}:
                raise SystemExit(
                    f"[build] {provider_name} (behavior: ipcidr) 不允许规则类型 {rtype!r}: {pattern}"
                )
            payload.append(pattern)
        else:
            payload.append(f"{rtype},{pattern},{opt}" if opt else f"{rtype},{pattern}")

    body = yaml.safe_dump(
        {"payload": payload},
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
        width=4096,
    )
    rendered = f"# Auto-generated by scripts/build.py from custom/rules/{rel_file}\n{body}"
    return rendered, [(rtype, pat) for rtype, pat, _ in parsed]


def expand_rule_pipeline(
    order_path: Path,
    removed_groups: set[str],
    existing_providers: set[str],
) -> tuple[list[str], dict[str, dict[str, Any]], dict[str, str]]:
    """Expand rule-order.txt with @include and @ruleset directives, checking cross-file overlaps."""
    rules: list[str] = []
    self_providers: dict[str, dict[str, Any]] = {}
    ruleset_files: dict[str, str] = {}
    cross_items: list[tuple[str, str, str]] = []

    def walk_include(path: Path, stack: set[Path]) -> None:
        resolved = path.resolve()
        if resolved in stack:
            raise SystemExit(f"[build] 规则文件存在循环 @include: {path}")
        next_stack = stack | {resolved}

        for line_no, raw_line in enumerate(resolved.read_text(encoding="utf-8-sig").splitlines(), 1):
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue

            if line.startswith("@include "):
                rel = line[len("@include "):].strip()
                walk_include(resolve_rules_subpath(rel), next_stack)
                continue

            if line.startswith("@ruleset,"):
                meta = [p.strip() for p in line.split(",")]
                if len(meta) != 5:
                    raise SystemExit(
                        f"[build] @ruleset 指令必须为 5 段 (@ruleset,provider,file,target,behavior): {line!r}"
                    )
                _, provider_name, rel_file, target_policy, behavior = meta
                if provider_name in existing_providers or provider_name in self_providers:
                    raise SystemExit(f"[build] 重复的 rule-provider 名称: {provider_name!r}")

                ruleset_yaml, entries = compile_ruleset_file(provider_name, rel_file, behavior)
                if target_policy.casefold() in removed_groups:
                    continue

                ruleset_files[provider_name] = ruleset_yaml
                self_providers[provider_name] = {
                    "type": "http",
                    "format": "yaml",
                    "interval": 86400,
                    "behavior": behavior,
                    "url": f"{PAGES_RULESET_BASE}/{provider_name}.yaml",
                    "path": f"./ruleset/car/{provider_name}.yaml",
                }
                rules.append(f"RULE-SET,{provider_name},{target_policy}")
                for rtype, pat in entries:
                    cross_items.append((rtype, pat, f"{target_policy} -> {rel_file}"))
                continue

            rules.append(line)
            parts = split_rule_parts(line)
            if parts and parts[0].upper() in SIMPLE_RULE_TYPES and len(parts) >= 3:
                p_idx = rule_policy_index(parts)
                target_policy = parts[p_idx]
                if target_policy.casefold() not in removed_groups:
                    cross_items.append(
                        (parts[0].upper(), parts[1].strip(), f"{target_policy} -> {resolved.name}:{line_no}")
                    )

    walk_include(order_path, set())
    check_entries_no_overlap(cross_items, check_cross_target=True)
    return rules, self_providers, ruleset_files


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
            for hk in ("url", "interval", "timeout", "lazy", "max-failed-times", "expected-status"):
                if hk in health_defaults:
                    group[hk] = health_defaults[hk]

        for field in ("include-all", "tolerance", "filter", "exclude-filter", "exclude-type", "empty-fallback", "icon"):
            if field in spec:
                group[field] = resolve_constant(spec[field], constants)

        if "hidden" in spec:
            group["hidden"] = bool(spec["hidden"])
        elif "hidden" in health_defaults:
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


def scan_output_safety(
    label: str, text: str, *, extra_allowed_hosts: set[str] | None = None
) -> None:
    """Enforce strict IPv4, URL host allowlists and generic secret checks on build outputs."""
    allowed_hosts = ALLOWED_URL_HOSTS | extra_allowed_hosts if extra_allowed_hosts else ALLOWED_URL_HOSTS
    for ip_literal in _IPV4_RE.findall(text):
        if ip_literal not in ALLOWED_IPV4_LITERALS:
            raise SystemExit(
                f"[build] 隐私与安全扫描失败 ({label}): 检测到未在白名单内的 IPv4 地址 {ip_literal!r}"
            )

    for url_str in _URL_RE.findall(text):
        host = (urlparse(url_str).hostname or "").lower()
        if host not in allowed_hosts:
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
    referenced_groups: set[str] = set()
    for grp in groups:
        for member in grp.get("proxies") or []:
            if member not in valid_targets:
                raise SystemExit(
                    f"[build] 策略组 {grp['name']!r} 引用了不存在的目标组 {member!r}"
                )
            referenced_groups.add(member)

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
        referenced_groups.add(target)
        if rule_type == "RULE-SET":
            provider_name = parts[1]
            if provider_name not in providers:
                raise SystemExit(
                    f"[build] 规则引用了未定义的 rule-provider {provider_name!r}: {rule_line}"
                )
        for nested_rp in _NESTED_RULE_SET_RE.findall(rule_line):
            if nested_rp not in providers:
                raise SystemExit(
                    f"[build] 复合规则引用了未定义的 rule-provider {nested_rp!r}: {rule_line}"
                )

    orphan_groups = [name for name in group_names if name not in referenced_groups]
    if orphan_groups:
        raise SystemExit(
            f"[build] 检测到未被任何规则或策略组引用的孤立策略组: {sorted(orphan_groups)}"
        )

    fip_list = (config.get("dns") or {}).get("fake-ip-filter") or []
    seen_fip: set[str] = set()
    plus_suffixes = [str(x)[2:].lower() for x in fip_list if isinstance(x, str) and x.startswith("+.")]
    for raw_pat in fip_list:
        pat = str(raw_pat).lower()
        if pat in seen_fip:
            raise SystemExit(f"[build] dns.fake-ip-filter 存在重复条目: {raw_pat!r}")
        seen_fip.add(pat)
        if pat.startswith("*."):
            base = pat[2:]
            if base in plus_suffixes:
                raise SystemExit(
                    f"[build] dns.fake-ip-filter 存在冗余通配: {raw_pat!r} 已被 '+.{base}' 覆盖"
                )
        elif pat.startswith("+."):
            base = pat[2:]
            for parent in plus_suffixes:
                if parent != base and base.endswith("." + parent):
                    raise SystemExit(
                        f"[build] dns.fake-ip-filter 存在父子后缀重叠: {raw_pat!r} 已被 '+.{parent}' 覆盖"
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


SELF_HOSTED_HEALTH_CHECK_OVERRIDES: dict[str, Any] = {
    "interval": 60,
    "timeout": 4000,
    "lazy": True,
    "max-failed-times": 2,
    "expected-status": 204,
}


def _render_override_js(
    date_str: str,
    general_cfg: dict[str, Any],
    dns_cfg: dict[str, Any],
    groups_cfg: dict[str, Any],
    *,
    mode: str,
    compiled_groups: list[dict[str, Any]] | None = None,
    all_providers: dict[str, dict[str, Any]] | None = None,
    compiled_rules: list[str] | None = None,
) -> str:
    """Render a zero-secret JS override script for Hako ('hako') or Clash Verge/Party ('clash')."""
    if mode not in {"hako", "clash"}:
        raise ValueError(f"Unsupported override mode: {mode!r}")

    constants = groups_cfg.get("constants") or {}
    info_exclude_regex = str(constants.get("info_exclude_regex") or "")
    auto_exclude_regex = str(constants.get("auto_exclude_regex") or "")
    info_exclude_js_pattern = re.sub(r"^\(\?i\)", "", info_exclude_regex)
    health_defaults = dict(constants.get("health_check") or {})
    self_hosted_health_check_payload = {
        "url": health_defaults.get("url", "https://www.gstatic.com/generate_204"),
        **SELF_HOSTED_HEALTH_CHECK_OVERRIDES,
    }
    dns_payload = dict(dns_cfg.get("dns") or {})
    sniffer_payload = dict(general_cfg.get("sniffer") or {})
    profile_defaults = dict(general_cfg.get("profile") or {})

    general_scalars = {
        k: general_cfg[k]
        for k in (
            "ipv6",
            "unified-delay",
            "tcp-concurrent",
            "find-process-mode",
            "geodata-loader",
            "geosite-matcher",
            "log-level",
            "keep-alive-interval",
            "keep-alive-idle",
        )
        if k in general_cfg
    }

    if mode == "hako":
        header_comment = f"""// Auto-generated by scripts/build.py on {date_str} — do not edit manually
// Clash Academic Rules · Clash.app (Hako) 通用覆写脚本（v2.3）
// 仓库：https://github.com/guoyingwei6/clash-academic-rules
// 说明：
// 1. Hako「规则方案」同步仅更新 proxy-groups / rule-providers / rules，不会带入远端 dns 与 sniffer；
//    在「配置管理 → 覆写脚本 → 添加脚本（链接）」填入本脚本后，可自动补全以下通用配置（不含任何个人隐私或节点）：
//    - 注入完整 DNS（67 条去重 fake-ip-filter、零 geosite 依赖、direct-nameserver-follow-policy、rule-set:private-domain/ts.net 走 system、edu.cn 回退国内 DoH）
//    - 注入 HTTP / TLS / QUIC 嗅探与 keep-alive / store-fake-ip（刻意不触碰 tun 与个人自定义节点）
//    - 按本机 config.proxies 动态组装「优先自建」「家宽」「家宽中转」，并与机场订阅/「机场家宽」池完全隔离
//    - 为所有未配置 exclude-filter 的自定义 url-test 分组自动补全 AUTO_EXCLUDE_REGEX"""
        base_rule_consts = ""
        groups_init_block = """  var groups = config['proxy-groups'];
  if (!Array.isArray(groups)) {
    return config;
  }"""
    else:
        header_comment = f"""// Auto-generated by scripts/build.py on {date_str} — do not edit manually
// Clash Academic Rules · Clash Verge Rev / Mihomo Party 通用覆写脚本（v2.3）
// 仓库：https://github.com/guoyingwei6/clash-academic-rules
// 说明：
// 1. 在 Clash Verge Rev（「订阅」右键 → 编辑/全局扩展脚本）或 Mihomo Party（「覆写」→ 添加远程覆写）引入本脚本；
//    可完整注入 23 组学术/AI 分层策略组、35 个 rule-providers、43 条规则、DNS 与 QUIC 嗅探，保留原有订阅节点与 TUN 开关。
// 2. 自动适配两种常见结构：
//    - 单机场订阅（无 proxy-providers，所有机场节点都在 proxies）：保持纯分层 23 组零私有空组，绝不误建「优先自建」；仅当节点显式携带 dialer-proxy 时才生成「家宽」与「家宽中转」并隔离底层池。
//    - 多订阅（proxy-providers）+ 本机静态自建/家宽：按需动态生成「优先自建」「家宽」「家宽中转」，并将 8 个底层订阅池切换为 include-all-providers: true 隔离静态节点。"""
        base_rule_consts = f"""
var BASE_PROXY_GROUPS = {json.dumps(compiled_groups or [], ensure_ascii=False, indent=2)};

var BASE_RULE_PROVIDERS = {json.dumps(all_providers or {}, ensure_ascii=False, indent=2)};

var BASE_RULES = {json.dumps(compiled_rules or [], ensure_ascii=False, indent=2)};
"""
        groups_init_block = """  var baseGroups = clone(BASE_PROXY_GROUPS);
  config['proxy-groups'] = baseGroups;
  config['rule-providers'] = clone(BASE_RULE_PROVIDERS);
  config.rules = clone(BASE_RULES);
  var groups = baseGroups;"""

    return f"""{header_comment}

var OVERRIDE_MODE = {json.dumps(mode)};

var DEFAULT_DNS = {json.dumps(dns_payload, ensure_ascii=False, indent=2)};

var DEFAULT_SNIFFER = {json.dumps(sniffer_payload, ensure_ascii=False, indent=2)};

var DEFAULT_GENERAL = {json.dumps(general_scalars, ensure_ascii=False, indent=2)};

var DEFAULT_PROFILE = {json.dumps(profile_defaults, ensure_ascii=False, indent=2)};

var SELF_HOSTED_HEALTH_CHECK = {json.dumps(self_hosted_health_check_payload, ensure_ascii=False, indent=2)};

var UDP_QUIC_PROTOCOLS = {{
  hysteria2: true,
  hysteria: true,
  tuic: true,
  wireguard: true,
  masque: true,
  shadowquic: true
}};

var INFO_EXCLUDE_JS_PATTERN = {json.dumps(info_exclude_js_pattern, ensure_ascii=False)};

var AUTO_EXCLUDE_REGEX = {json.dumps(auto_exclude_regex, ensure_ascii=False)};

var ICON_SELFHOSTED = 'https://fastly.jsdelivr.net/gh/clash-verge-rev/clash-verge-rev.github.io@main/docs/assets/icons/guard.svg';
var ICON_RESIDENTIAL = 'https://fastly.jsdelivr.net/gh/clash-verge-rev/clash-verge-rev.github.io@main/docs/assets/icons/openwrt.svg';
var ICON_RESIDENTIAL_TRANSIT = 'https://fastly.jsdelivr.net/gh/clash-verge-rev/clash-verge-rev.github.io@main/docs/assets/icons/warp.svg';

var STANDARD_GROUP_NAMES = [
  '节点选择', '自动选择', '学术直连', 'AI', '谷歌服务', 'YouTube',
  '电报消息', 'TikTok', 'X(Twitter)', '微软服务', '苹果服务', '邮件',
  '地区选择', '机场家宽', '广告过滤', '全局直连', '漏网之鱼',
  '香港节点', '台湾节点', '日本节点', '新加坡节点', '美国节点', '其他地区'
];
var DYNAMIC_GROUP_NAMES = ['优先自建', '家宽', '家宽中转'];
var POOL_GROUP_NAMES = [
  '自动选择', '香港节点', '台湾节点', '日本节点',
  '新加坡节点', '美国节点', '其他地区'
];
var PROVIDER_ISOLATED_GROUP_NAMES = POOL_GROUP_NAMES.concat(['机场家宽']);
var SERVICE_GROUP_NAMES = [
  '谷歌服务', 'YouTube', '电报消息', 'TikTok',
  'X(Twitter)', '苹果服务', '邮件'
];
var DIRECT_FIRST_SELECT_GROUPS = ['学术直连', '微软服务'];
{base_rule_consts}
function clone(value) {{
  return JSON.parse(JSON.stringify(value));
}}

function hasOwn(obj, key) {{
  return Object.prototype.hasOwnProperty.call(obj, key);
}}

function arrayToMap(arr) {{
  var map = Object.create(null);
  for (var i = 0; i < arr.length; i++) {{
    map[arr[i]] = true;
  }}
  return map;
}}

function escapeRegex(str) {{
  return String(str).replace(/[.*+?^${{}}()|[\\]\\\\]/g, '\\\\$&');
}}

function splitTopLevelAlternation(pattern) {{
  var parts = [];
  var buf = '';
  var parenDepth = 0;
  var inClass = false;
  var escaped = false;
  for (var i = 0; i < pattern.length; i++) {{
    var ch = pattern.charAt(i);
    if (escaped) {{
      buf += ch;
      escaped = false;
      continue;
    }}
    if (ch === '\\\\') {{
      buf += ch;
      escaped = true;
      continue;
    }}
    if (ch === '[' && !inClass) {{
      inClass = true;
      buf += ch;
      continue;
    }}
    if (ch === ']' && inClass) {{
      inClass = false;
      buf += ch;
      continue;
    }}
    if (!inClass) {{
      if (ch === '(') {{
        parenDepth++;
      }} else if (ch === ')' && parenDepth > 0) {{
        parenDepth--;
      }} else if (ch === '|' && parenDepth === 0) {{
        parts.push(buf);
        buf = '';
        continue;
      }}
    }}
    buf += ch;
  }}
  parts.push(buf);
  return parts;
}}

function splitRuleParts(ruleLine) {{
  var parts = [];
  var buf = '';
  var depth = 0;
  for (var i = 0; i < ruleLine.length; i++) {{
    var ch = ruleLine.charAt(i);
    if (ch === '(') {{
      depth++;
      buf += ch;
    }} else if (ch === ')') {{
      if (depth > 0) depth--;
      buf += ch;
    }} else if (ch === ',' && depth === 0) {{
      parts.push(buf.trim());
      buf = '';
    }} else {{
      buf += ch;
    }}
  }}
  parts.push(buf.trim());
  return parts;
}}

function getRuleTarget(ruleLine) {{
  if (typeof ruleLine !== 'string') return '';
  var parts = splitRuleParts(ruleLine.trim());
  for (var i = parts.length - 1; i >= 0; i--) {{
    if (parts[i].toLowerCase() !== 'no-resolve') {{
      return parts[i];
    }}
  }}
  return '';
}}

function findGroupIndex(groups, name) {{
  for (var i = 0; i < groups.length; i++) {{
    if (groups[i] && groups[i].name === name) {{
      return i;
    }}
  }}
  return -1;
}}

function stripAndDedupe(list, dropMap) {{
  var out = [];
  var seen = Object.create(null);
  for (var i = 0; i < list.length; i++) {{
    var item = list[i];
    if (typeof item !== 'string' || !item) continue;
    if (dropMap && hasOwn(dropMap, item)) continue;
    if (!hasOwn(seen, item)) {{
      seen[item] = true;
      out.push(item);
    }}
  }}
  return out;
}}

function prependUnique(list, items) {{
  var itemMap = arrayToMap(items);
  var rest = stripAndDedupe(list, itemMap);
  return stripAndDedupe(items, null).concat(rest);
}}

function insertAfterAnchor(list, anchor, items) {{
  var itemMap = arrayToMap(items);
  var cleanItems = stripAndDedupe(items, null);
  var cleaned = stripAndDedupe(list, itemMap);
  var idx = cleaned.indexOf(anchor);
  if (idx === -1) {{
    return cleaned.concat(cleanItems);
  }}
  return cleaned.slice(0, idx + 1).concat(cleanItems, cleaned.slice(idx + 1));
}}

function sortSelfHostedByProtocol(names, typeMap, networkMap) {{
  var tcpTier = [];
  var udpTier = [];
  for (var i = 0; i < names.length; i++) {{
    var name = names[i];
    var proto = typeMap && hasOwn(typeMap, name) ? typeMap[name] : '';
    var net = networkMap && hasOwn(networkMap, name) ? networkMap[name] : '';
    if (hasOwn(UDP_QUIC_PROTOCOLS, proto) || net === 'quic') {{
      udpTier.push(name);
    }} else {{
      tcpTier.push(name);
    }}
  }}
  return tcpTier.concat(udpTier);
}}

function isGroupReferencedOutsideResidential(groupName, groups, rules, proxies) {{
  for (var r = 0; r < rules.length; r++) {{
    if (getRuleTarget(rules[r]) === groupName) {{
      return true;
    }}
  }}
  for (var g = 0; g < groups.length; g++) {{
    var grp = groups[g];
    if (!grp || grp.name === '家宽' || grp.name === groupName) continue;
    if (Array.isArray(grp.proxies) && grp.proxies.indexOf(groupName) !== -1) {{
      return true;
    }}
  }}
  for (var p = 0; p < proxies.length; p++) {{
    var px = proxies[p];
    if (px && typeof px['dialer-proxy'] === 'string' && px['dialer-proxy'].trim() === groupName) {{
      return true;
    }}
  }}
  return false;
}}

function main(config, profileName) {{
  if (!config || typeof config !== 'object' || Array.isArray(config)) {{
    return config;
  }}

  if (!config.mode) {{
    config.mode = 'rule';
  }}

  var gKey;
  for (gKey in DEFAULT_GENERAL) {{
    if (hasOwn(DEFAULT_GENERAL, gKey)) {{
      config[gKey] = DEFAULT_GENERAL[gKey];
    }}
  }}

  var profileObj = (config.profile && typeof config.profile === 'object' && !Array.isArray(config.profile))
    ? config.profile
    : {{}};
  var pKey;
  for (pKey in DEFAULT_PROFILE) {{
    if (hasOwn(DEFAULT_PROFILE, pKey)) {{
      profileObj[pKey] = DEFAULT_PROFILE[pKey];
    }}
  }}
  config.profile = profileObj;

  config.sniffer = clone(DEFAULT_SNIFFER);
  config.dns = clone(DEFAULT_DNS);

{groups_init_block}

  var providersObj = config['proxy-providers'];
  var hasProviders = !!(providersObj && typeof providersObj === 'object' && !Array.isArray(providersObj) && Object.keys(providersObj).length > 0);
  var allowKeywordRes = OVERRIDE_MODE === 'hako' || hasProviders;
  var collectStaticDirect = OVERRIDE_MODE === 'hako' || hasProviders;

  var infoRe = INFO_EXCLUDE_JS_PATTERN ? new RegExp(INFO_EXCLUDE_JS_PATTERN, 'i') : null;
  var rawProxies = Array.isArray(config.proxies) ? config.proxies : [];
  var allProxyNameMap = Object.create(null);
  var residentialProxies = [];
  var resNames = [];
  var resNameMap = Object.create(null);
  var directProxies = [];
  var directNames = [];
  var directNameMap = Object.create(null);
  var directTypeMap = Object.create(null);
  var directNetworkMap = Object.create(null);
  var otherUpstreamCount = 0;

  for (var i = 0; i < rawProxies.length; i++) {{
    var px = rawProxies[i];
    if (!px || typeof px !== 'object' || Array.isArray(px)) continue;
    if (typeof px.name !== 'string' || px.name.trim() === '') continue;
    var pName = px.name;
    allProxyNameMap[pName] = true;

    var pType = typeof px.type === 'string' ? px.type.trim().toLowerCase() : '';
    var pNetwork = typeof px.network === 'string' ? px.network.trim().toLowerCase() : '';
    if (pType === 'direct') continue;
    if (infoRe && infoRe.test(pName)) continue;

    var hasDialer = typeof px['dialer-proxy'] === 'string' && px['dialer-proxy'].trim() !== '';
    var isResidential = hasDialer || (allowKeywordRes && /家宽|住宅|落地|residential/i.test(pName));
    if (isResidential) {{
      residentialProxies.push(px);
      if (!hasOwn(resNameMap, pName)) {{
        resNameMap[pName] = true;
        resNames.push(pName);
      }}
    }} else if (collectStaticDirect) {{
      directProxies.push(px);
      if (!hasOwn(directNameMap, pName)) {{
        directNameMap[pName] = true;
        directTypeMap[pName] = pType;
        directNetworkMap[pName] = pNetwork;
        directNames.push(pName);
      }}
    }} else {{
      otherUpstreamCount++;
    }}
  }}

  var hasUpstream = hasProviders || directProxies.length > 0 || otherUpstreamCount > 0;

  var standardGroupMap = arrayToMap(STANDARD_GROUP_NAMES);
  var dynamicGroupMap = arrayToMap(DYNAMIC_GROUP_NAMES);

  var filteredGroups = [];
  for (var g = 0; g < groups.length; g++) {{
    var existingGrp = groups[g];
    if (!existingGrp || typeof existingGrp !== 'object') continue;
    if (hasOwn(dynamicGroupMap, existingGrp.name)) continue;
    if (Array.isArray(existingGrp.proxies)) {{
      existingGrp.proxies = stripAndDedupe(existingGrp.proxies, dynamicGroupMap);
    }}
    filteredGroups.push(existingGrp);
  }}
  groups = filteredGroups;

  var existingGroupMap = Object.create(null);
  for (var eg = 0; eg < groups.length; eg++) {{
    if (groups[eg] && groups[eg].name) {{
      existingGroupMap[groups[eg].name] = true;
    }}
  }}

  var hasDirectGroup = directProxies.length > 0;
  var hasResGroup = residentialProxies.length > 0;

  var transitProxies = [];
  for (var tc = 0; tc < POOL_GROUP_NAMES.length; tc++) {{
    if (hasOwn(existingGroupMap, POOL_GROUP_NAMES[tc])) {{
      transitProxies.push(POOL_GROUP_NAMES[tc]);
    }}
  }}
  if (hasDirectGroup) {{
    transitProxies = prependUnique(transitProxies, ['优先自建']);
  }}

  var canBuildTransit = hasResGroup && hasUpstream && transitProxies.length > 0;
  var staleTransitMap = Object.create(null);
  var anyResUsesTransit = false;
  for (var rd = 0; rd < residentialProxies.length; rd++) {{
    var rdProxy = residentialProxies[rd];
    var origDialer = typeof rdProxy['dialer-proxy'] === 'string' ? rdProxy['dialer-proxy'].trim() : '';
    if (canBuildTransit && origDialer && !hasOwn(allProxyNameMap, origDialer)) {{
      if (!hasOwn(standardGroupMap, origDialer) && !hasOwn(dynamicGroupMap, origDialer)) {{
        staleTransitMap[origDialer] = true;
      }}
      rdProxy['dialer-proxy'] = '家宽中转';
      origDialer = '家宽中转';
    }}
    if (origDialer === '家宽中转') {{
      anyResUsesTransit = true;
    }}
  }}
  var hasTransitGroup = canBuildTransit && anyResUsesTransit;

  var rulesList = Array.isArray(config.rules) ? config.rules : [];
  var cleanedGroups = [];
  for (var cg = 0; cg < groups.length; cg++) {{
    var candidateGrp = groups[cg];
    if (
      candidateGrp.name &&
      hasOwn(staleTransitMap, candidateGrp.name) &&
      !isGroupReferencedOutsideResidential(candidateGrp.name, groups, rulesList, rawProxies)
    ) {{
      continue;
    }}
    cleanedGroups.push(candidateGrp);
  }}
  groups = cleanedGroups;

  if (hasDirectGroup) {{
    var selfHostedGroup = {{
      name: '优先自建',
      type: 'fallback'
    }};
    var hcKeys = ['url', 'interval', 'timeout', 'lazy', 'max-failed-times', 'expected-status'];
    for (var h = 0; h < hcKeys.length; h++) {{
      var hk = hcKeys[h];
      if (hasOwn(SELF_HOSTED_HEALTH_CHECK, hk)) {{
        selfHostedGroup[hk] = SELF_HOSTED_HEALTH_CHECK[hk];
      }}
    }}
    selfHostedGroup.hidden = false;
    selfHostedGroup.icon = ICON_SELFHOSTED;
    selfHostedGroup.proxies = sortSelfHostedByProtocol(directNames, directTypeMap, directNetworkMap);

    var nodeSelectIdx = findGroupIndex(groups, '节点选择');
    if (nodeSelectIdx !== -1) {{
      groups.splice(nodeSelectIdx + 1, 0, selfHostedGroup);
    }} else {{
      groups.unshift(selfHostedGroup);
    }}
  }}

  if (hasResGroup) {{
    var resGroupsToInsert = [
      {{
        name: '家宽',
        type: 'select',
        hidden: false,
        icon: ICON_RESIDENTIAL,
        proxies: resNames.slice()
      }}
    ];
    if (hasTransitGroup) {{
      resGroupsToInsert.push({{
        name: '家宽中转',
        type: 'select',
        hidden: false,
        icon: ICON_RESIDENTIAL_TRANSIT,
        proxies: transitProxies
      }});
    }}

    var autoIdx = findGroupIndex(groups, '自动选择');
    if (autoIdx !== -1) {{
      Array.prototype.splice.apply(groups, [autoIdx + 1, 0].concat(resGroupsToInsert));
    }} else {{
      groups = groups.concat(resGroupsToInsert);
    }}
  }}

  var serviceGroupMap = arrayToMap(SERVICE_GROUP_NAMES);
  var directFirstMap = arrayToMap(DIRECT_FIRST_SELECT_GROUPS);
  var providerIsolatedMap = arrayToMap(PROVIDER_ISOLATED_GROUP_NAMES);

  var escapedResNames = [];
  for (var er = 0; er < resNames.length; er++) {{
    escapedResNames.push('^' + escapeRegex(resNames[er]) + '$');
  }}

  for (var gi = 0; gi < groups.length; gi++) {{
    var grp = groups[gi];
    if (!grp || !grp.name) continue;

    if (Array.isArray(grp.proxies)) {{
      if (grp.name === '节点选择') {{
        if (hasDirectGroup) {{
          grp.proxies = prependUnique(grp.proxies, ['优先自建']);
        }}
        if (hasResGroup) {{
          grp.proxies = insertAfterAnchor(grp.proxies, '自动选择', ['家宽']);
        }}
      }} else if (grp.name === 'AI') {{
        if (hasResGroup) {{
          grp.proxies = prependUnique(grp.proxies, ['家宽']);
        }}
        if (hasDirectGroup) {{
          grp.proxies = insertAfterAnchor(grp.proxies, '节点选择', ['优先自建']);
        }}
      }} else if (hasOwn(serviceGroupMap, grp.name)) {{
        var svcInsert = [];
        if (hasDirectGroup) svcInsert.push('优先自建');
        if (hasResGroup) svcInsert.push('家宽');
        if (svcInsert.length > 0) {{
          grp.proxies = insertAfterAnchor(grp.proxies, '节点选择', svcInsert);
        }}
      }} else if (hasOwn(directFirstMap, grp.name)) {{
        if (hasDirectGroup) {{
          grp.proxies = insertAfterAnchor(grp.proxies, '节点选择', ['优先自建']);
        }}
      }} else if (grp.name === '漏网之鱼') {{
        var fallbackInsert = [];
        if (hasDirectGroup) fallbackInsert.push('优先自建');
        if (hasResGroup) fallbackInsert.push('家宽');
        if (fallbackInsert.length > 0) {{
          grp.proxies = insertAfterAnchor(grp.proxies, '节点选择', fallbackInsert);
        }}
      }}
    }}

    if (hasOwn(providerIsolatedMap, grp.name)) {{
      if (hasProviders && (hasDirectGroup || hasResGroup)) {{
        delete grp['include-all'];
        delete grp['include-all-proxies'];
        if (!(Array.isArray(grp.use) && grp.use.length > 0)) {{
          grp['include-all-providers'] = true;
        }}
      }} else if (!hasProviders && hasResGroup && hasUpstream && escapedResNames.length > 0) {{
        var currentFilter = typeof grp['exclude-filter'] === 'string' ? grp['exclude-filter'] : '';
        var existingBranches = currentFilter ? splitTopLevelAlternation(currentFilter) : [];
        var branchMap = arrayToMap(existingBranches);
        var missingBranches = [];
        for (var mb = 0; mb < escapedResNames.length; mb++) {{
          var escName = escapedResNames[mb];
          if (!hasOwn(branchMap, escName)) {{
            branchMap[escName] = true;
            missingBranches.push(escName);
          }}
        }}
        if (missingBranches.length > 0) {{
          grp['exclude-filter'] = currentFilter
            ? currentFilter + '|' + missingBranches.join('|')
            : missingBranches.join('|');
        }}
      }}
    }}

    if (grp.type === 'url-test' && !grp['exclude-filter'] && AUTO_EXCLUDE_REGEX) {{
      grp['exclude-filter'] = AUTO_EXCLUDE_REGEX;
    }}
  }}

  config['proxy-groups'] = groups;
  return config;
}}
"""


def render_hako_override_js(
    date_str: str,
    general_cfg: dict[str, Any],
    dns_cfg: dict[str, Any],
    groups_cfg: dict[str, Any],
) -> str:
    """Compile a self-contained zero-secret Hako JS override script from custom/."""
    return _render_override_js(date_str, general_cfg, dns_cfg, groups_cfg, mode="hako")


def render_clash_override_js(
    date_str: str,
    general_cfg: dict[str, Any],
    dns_cfg: dict[str, Any],
    groups_cfg: dict[str, Any],
    compiled_groups: list[dict[str, Any]],
    all_providers: dict[str, dict[str, Any]],
    compiled_rules: list[str],
) -> str:
    """Compile a full-rule zero-secret JS override script for Clash Verge Rev and Mihomo Party."""
    return _render_override_js(
        date_str,
        general_cfg,
        dns_cfg,
        groups_cfg,
        mode="clash",
        compiled_groups=compiled_groups,
        all_providers=all_providers,
        compiled_rules=compiled_rules,
    )


def build_shadowrocket_policy_regex(inc_filter: str | None, exc_filter: str | None) -> str:
    """Combine Clash filter / exclude-filter into one comma-free Shadowrocket policy-regex-filter."""
    inc = re.sub(r"^\(\?i\)", "", str(inc_filter or "")).strip()
    exc = re.sub(r"^\(\?i\)", "", str(exc_filter or "")).strip()
    parts: list[str] = ["(?i)^"]
    if inc:
        parts.append(f"(?=.*(?:{inc}))")
    if exc:
        parts.append(f"(?!.*(?:{exc}))")
    if not inc and not exc:
        raise SystemExit("[build] Shadowrocket 底层分组缺少 filter 或 exclude-filter")
    parts.append(".+$")
    combined = "".join(parts)
    if "," in combined:
        raise SystemExit(f"[build] Shadowrocket policy-regex-filter 不允许包含逗号: {combined!r}")
    try:
        re.compile(combined)
    except re.error as exc_err:
        raise SystemExit(f"[build] Shadowrocket policy-regex-filter 正则无效: {exc_err}") from exc_err
    return combined


def compile_shadowrocket_rulesets(
    order_path: Path, removed_groups: set[str]
) -> dict[str, str]:
    """Compile custom/rules/ source files referenced by @ruleset into Shadowrocket classical .list payloads."""
    sr_rulesets: dict[str, str] = {}

    def walk(path: Path, stack: set[Path]) -> None:
        resolved = path.resolve()
        if resolved in stack:
            raise SystemExit(f"[build] 规则文件存在循环 @include: {path}")
        next_stack = stack | {resolved}

        for raw_line in resolved.read_text(encoding="utf-8-sig").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("@include "):
                rel = line[len("@include "):].strip()
                walk(resolve_rules_subpath(rel), next_stack)
                continue
            if not line.startswith("@ruleset,"):
                continue

            meta = [p.strip() for p in line.split(",")]
            if len(meta) != 5:
                continue
            _, provider_name, rel_file, target_policy, _ = meta
            if target_policy.casefold() in removed_groups:
                continue

            src_path = resolve_rules_subpath(rel_file)
            entries: list[str] = []
            for line_no, entry_raw in enumerate(src_path.read_text(encoding="utf-8-sig").splitlines(), 1):
                entry = entry_raw.strip()
                if not entry or entry.startswith("#"):
                    continue
                rtype, pattern, opt = parse_ruleset_entry(entry, f"{rel_file}:{line_no}")
                if rtype == "PROCESS-NAME":
                    continue
                entries.append(f"{rtype},{pattern},{opt}" if opt else f"{rtype},{pattern}")

            if entries:
                rendered = (
                    f"# Auto-generated by scripts/build.py from custom/rules/{rel_file}\n"
                    + "\n".join(entries)
                    + "\n"
                )
                scan_output_safety(f"dist/shadowrocket/rulesets/{provider_name}.list", rendered)
                sr_rulesets[provider_name] = rendered

    walk(order_path, set())
    return sr_rulesets


SHADOWROCKET_AI_SUPPLEMENTAL_SUFFIXES = (
    "x.ai",
    "grok.com",
    "perplexity.ai",
    "huggingface.co",
    "cursor.com",
    "cursor.sh",
    "poe.com",
    "civitai.com",
    "midjourney.com",
    "cohere.com",
    "mistral.ai",
)


def render_shadowrocket_conf(
    date_str: str,
    compiled_groups: list[dict[str, Any]],
    sr_ruleset_names: set[str],
) -> str:
    """Compile a single-source Shadowrocket (iOS) .conf configuration from modular custom rules."""
    header = "\n".join(
        [
            f"# Clash Academic Rules · Shadowrocket (iOS) 科研/AI 分流配置（更新日期：{date_str}）",
            "# 由 scripts/build.py 从 custom/ 同源编译生成，请勿手动编辑产物文件",
            "# 仓库：https://github.com/guoyingwei6/clash-academic-rules",
            "#",
            "# 使用说明：",
            "# 1. 先在小火箭首页添加个人机场/自建节点；",
            "# 2. 打开本链接或点击网页「导入到 Shadowrocket」安装远程配置，首页切换为「配置」模式即可使用；",
            "# 3. 完整复刻 Clash 23 组科研直连 / AI / 专项服务 / 机场家宽故障转移分组、公共 DoH 与代理侧 QUIC 阻断。",
        ]
    )

    general_lines = [
        "[General]",
        "ipv6 = false",
        "prefer-ipv6 = false",
        "bypass-system = true",
        "skip-proxy = 192.168.0.0/16, 10.0.0.0/8, 172.16.0.0/12, localhost, *.local, captive.apple.com, *.ccb.com, *.abchina.com.cn, *.psbc.com, *.icbc.com.cn, *.cmbchina.com, *.ts.net",
        "tun-excluded-routes = 10.0.0.0/8, 127.0.0.0/8, 169.254.0.0/16, 172.16.0.0/12, 192.168.0.0/16, 100.64.0.0/10, 224.0.0.0/4, 255.255.255.255/32",
        "dns-server = https://1.1.1.1/dns-query, https://dns.alidns.com/dns-query, https://doh.pub/dns-query",
        "dns-direct-system = true",
        "dns-direct-fallback-proxy = false",
        "dns-fallback-system = false",
        "private-ip-answer = true",
        "icmp-auto-reply = true",
        "always-reject-url-rewrite = false",
        "hijack-dns = 8.8.8.8:53, 8.8.4.4:53",
        "udp-policy-not-supported-behaviour = REJECT",
        "block-quic = all-proxy",
        "stun-response-ip = 1.0.0.1",
        "stun-response-ipv6 = ::1",
    ]

    group_lines = ["[Proxy Group]"]
    for grp in compiled_groups:
        name = str(grp["name"])
        gtype = str(grp["type"])
        if grp.get("include-all"):
            sr_regex = build_shadowrocket_policy_regex(grp.get("filter"), grp.get("exclude-filter"))
            if gtype == "url-test":
                url = str(grp.get("url", "https://www.gstatic.com/generate_204"))
                interval = int(grp.get("interval", 300))
                tolerance = int(grp.get("tolerance", 0))
                timeout_sec = max(1, round(int(grp.get("timeout", 3000)) / 1000))
                group_lines.append(
                    f"{name} = url-test,url={url},interval={interval},tolerance={tolerance},"
                    f"timeout={timeout_sec},select=0,policy-regex-filter={sr_regex}"
                )
            elif gtype == "fallback":
                url = str(grp.get("url", "https://www.gstatic.com/generate_204"))
                interval = int(grp.get("interval", 300))
                timeout_sec = max(1, round(int(grp.get("timeout", 3000)) / 1000))
                group_lines.append(
                    f"{name} = fallback,url={url},interval={interval},"
                    f"timeout={timeout_sec},select=0,policy-regex-filter={sr_regex}"
                )
            else:
                group_lines.append(f"{name} = select,policy-regex-filter={sr_regex}")
        else:
            members = [str(m) for m in (grp.get("proxies") or [])]
            if name == "节点选择" and "自动选择" in members and "PROXY" not in members:
                auto_pos = members.index("自动选择")
                members = members[: auto_pos + 1] + ["PROXY"] + members[auto_pos + 1 :]
            default_member = members[0]
            group_lines.append(
                f"{name} = select,{','.join(members)},policy-select-name={default_member}"
            )

    def sr_ruleset(name: str, target: str) -> str:
        if name not in sr_ruleset_names:
            raise SystemExit(f"[build] Shadowrocket 引用了不存在的本地 ruleset: {name}")
        return f"RULE-SET,{PAGES_SR_RULESET_BASE}/{name}.list,{target}"

    jsd = "https://fastly.jsdelivr.net/gh"
    rule_lines = [
        "[Rule]",
        "# 1. 前置防检测与核心直连",
        "DOMAIN,msmp.abchina.com.cn,REJECT",
        sr_ruleset("car-direct-core", "DIRECT"),
        "# 2. 学术三层分流（受限检索代理 -> 学术直连）",
        "DOMAIN-KEYWORD,scholar.google,谷歌服务",
        sr_ruleset("car-academic-proxy", "节点选择"),
        sr_ruleset("car-academic-extra", "学术直连"),
        f"RULE-SET,{jsd}/blackmatrix7/ios_rule_script@master/rule/Shadowrocket/Scholar/Scholar.list,学术直连",
        "# 3. 私有网络与去广告",
        f"RULE-SET,{jsd}/Loyalsoldier/surge-rules@release/ruleset/private.txt,DIRECT",
        f"RULE-SET,{jsd}/Cats-Team/AdRules@main/adrules.list,广告过滤",
        f"RULE-SET,{jsd}/TG-Twilight/AWAvenue-Ads-Rule@main/Filters/AWAvenue-Ads-Rule-Surge-RULE-SET-No.Unwelcome.list,广告过滤",
        "# 4. AI 全域路由",
        sr_ruleset("car-ai-domains", "AI"),
        f"RULE-SET,{jsd}/blackmatrix7/ios_rule_script@master/rule/Shadowrocket/OpenAI/OpenAI.list,AI",
        f"RULE-SET,{jsd}/blackmatrix7/ios_rule_script@master/rule/Shadowrocket/Claude/Claude.list,AI",
        f"RULE-SET,{jsd}/blackmatrix7/ios_rule_script@master/rule/Shadowrocket/Anthropic/Anthropic.list,AI",
        f"RULE-SET,{jsd}/blackmatrix7/ios_rule_script@master/rule/Shadowrocket/Gemini/Gemini.list,AI",
        f"RULE-SET,{jsd}/blackmatrix7/ios_rule_script@master/rule/Shadowrocket/Copilot/Copilot.list,AI",
    ]
    for ai_domain in SHADOWROCKET_AI_SUPPLEMENTAL_SUFFIXES:
        rule_lines.append(f"DOMAIN-SUFFIX,{ai_domain},AI")

    rule_lines.extend(
        [
            "# 5. 国内刚需与 Apple CDN 加速",
            sr_ruleset("car-direct-extra", "全局直连"),
            f"RULE-SET,{jsd}/blackmatrix7/ios_rule_script@master/rule/Shadowrocket/WeChat/WeChat.list,DIRECT",
            f"RULE-SET,{jsd}/blackmatrix7/ios_rule_script@master/rule/Shadowrocket/Tencent/Tencent.list,DIRECT",
            f"RULE-SET,{jsd}/blackmatrix7/ios_rule_script@master/rule/Shadowrocket/ChinaMobile/ChinaMobile.list,DIRECT",
            f"RULE-SET,{jsd}/Loyalsoldier/surge-rules@release/ruleset/apple.txt,DIRECT",
            f"RULE-SET,{jsd}/blackmatrix7/ios_rule_script@master/rule/Shadowrocket/SteamCN/SteamCN.list,DIRECT",
            "# 6. 海外专项服务",
            sr_ruleset("car-proxy-extra", "节点选择"),
            "DOMAIN-SUFFIX,gmail.com,邮件",
            "DOMAIN-SUFFIX,googlemail.com,邮件",
            f"RULE-SET,{jsd}/blackmatrix7/ios_rule_script@master/rule/Shadowrocket/Telegram/Telegram.list,电报消息",
            f"RULE-SET,{jsd}/blackmatrix7/ios_rule_script@master/rule/Shadowrocket/GitHub/GitHub.list,节点选择",
            f"RULE-SET,{jsd}/blackmatrix7/ios_rule_script@master/rule/Shadowrocket/Microsoft/Microsoft.list,微软服务",
            f"RULE-SET,{jsd}/blackmatrix7/ios_rule_script@master/rule/Shadowrocket/Apple/Apple.list,苹果服务",
            f"RULE-SET,{jsd}/blackmatrix7/ios_rule_script@master/rule/Shadowrocket/YouTube/YouTube.list,YouTube",
            f"RULE-SET,{jsd}/blackmatrix7/ios_rule_script@master/rule/Shadowrocket/TikTok/TikTok.list,TikTok",
            f"RULE-SET,{jsd}/blackmatrix7/ios_rule_script@master/rule/Shadowrocket/Twitter/Twitter.list,X(Twitter)",
            f"RULE-SET,{jsd}/blackmatrix7/ios_rule_script@master/rule/Shadowrocket/Google/Google.list,谷歌服务",
            "# 7. 通用海外与国内域名分流",
            f"RULE-SET,{jsd}/Loyalsoldier/surge-rules@release/ruleset/gfw.txt,节点选择",
            f"RULE-SET,{jsd}/Loyalsoldier/surge-rules@release/ruleset/tld-not-cn.txt,节点选择",
            f"RULE-SET,{jsd}/blackmatrix7/ios_rule_script@master/rule/Shadowrocket/Global/Global.list,节点选择",
            "DOMAIN-SUFFIX,cn,全局直连",
            f"RULE-SET,{jsd}/Loyalsoldier/surge-rules@release/ruleset/direct.txt,全局直连",
            f"RULE-SET,{jsd}/blackmatrix7/ios_rule_script@master/rule/Shadowrocket/China/China.list,全局直连",
            f"RULE-SET,{jsd}/blackmatrix7/ios_rule_script@master/rule/Shadowrocket/Lan/Lan.list,DIRECT",
            "# 8. 纯 IP 与 GeoIP 收尾",
            f"RULE-SET,{jsd}/Loyalsoldier/surge-rules@release/ruleset/telegramcidr.txt,电报消息,no-resolve",
            f"RULE-SET,{jsd}/Loyalsoldier/surge-rules@release/ruleset/cncidr.txt,全局直连,no-resolve",
            "GEOIP,LAN,DIRECT,no-resolve",
            "GEOIP,CN,全局直连,no-resolve",
            "FINAL,漏网之鱼",
        ]
    )

    host_lines = [
        "[Host]",
        "*.ts.net = server:system",
        "*.edu.cn = server:system",
        "*.apple.com = server:system",
        "*.icloud.com = server:system",
        "localhost = 127.0.0.1",
    ]

    rewrite_lines = [
        "[URL Rewrite]",
        r"^https?://(www\.)?g\.cn https://www.google.com 302",
        r"^https?://(www\.)?google\.cn https://www.google.com 302",
    ]

    mitm_lines = [
        "[MITM]",
        "# 默认关闭 MITM 解密，不包含任何个人证书",
    ]

    sections = [
        header,
        "\n".join(general_lines),
        "\n".join(group_lines),
        "\n".join(rule_lines),
        "\n".join(host_lines),
        "\n".join(rewrite_lines),
        "\n".join(mitm_lines),
    ]
    return "\n\n".join(sections) + "\n"


def validate_shadowrocket_conf(conf_text: str, sr_ruleset_names: set[str]) -> None:
    """Validate compiled Shadowrocket .conf structure, regexes, rule targets, and safety."""
    sections: dict[str, list[str]] = {}
    current_sec: str | None = None
    for raw_line in conf_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        sec_match = re.match(r"^\[([^\]]+)\]$", line)
        if sec_match:
            current_sec = sec_match.group(1)
            sections.setdefault(current_sec, [])
            continue
        if current_sec is not None:
            sections[current_sec].append(line)

    for required in ("General", "Proxy Group", "Rule", "Host", "URL Rewrite"):
        if not sections.get(required):
            raise SystemExit(f"[build] Shadowrocket 配置缺少非空段 [{required}]")

    group_names: set[str] = set()
    parsed_groups: list[tuple[str, str]] = []
    for line in sections["Proxy Group"]:
        if "=" not in line:
            raise SystemExit(f"[build] Shadowrocket [Proxy Group] 语法无效: {line!r}")
        name, rhs = [part.strip() for part in line.split("=", 1)]
        if name in group_names:
            raise SystemExit(f"[build] Shadowrocket 存在重复策略组: {name!r}")
        group_names.add(name)
        parsed_groups.append((name, rhs))

    sr_builtins = {"DIRECT", "REJECT", "REJECT-NO-DROP", "PROXY"}
    valid_targets = group_names | sr_builtins

    for name, rhs in parsed_groups:
        regex_marker = "policy-regex-filter="
        if regex_marker in rhs:
            prefix, regex_body = rhs.split(regex_marker, 1)
            if "," in regex_body:
                raise SystemExit(f"[build] Shadowrocket 分组 {name!r} 的正则含逗号: {regex_body!r}")
            try:
                re.compile(regex_body)
            except re.error as exc_err:
                raise SystemExit(f"[build] Shadowrocket 分组 {name!r} 的正则无效: {exc_err}") from exc_err
            tokens = [t.strip() for t in prefix.rstrip(",").split(",") if t.strip()]
        else:
            tokens = [t.strip() for t in rhs.split(",") if t.strip()]

        if not tokens or tokens[0] not in {"select", "url-test", "fallback"}:
            raise SystemExit(f"[build] Shadowrocket 分组 {name!r} 类型不受支持: {rhs!r}")
        for tok in tokens[1:]:
            if "=" in tok:
                k, v = [p.strip() for p in tok.split("=", 1)]
                if k == "policy-select-name" and v not in valid_targets:
                    raise SystemExit(f"[build] Shadowrocket 分组 {name!r} 默认成员无效: {v!r}")
            elif tok not in valid_targets:
                raise SystemExit(f"[build] Shadowrocket 分组 {name!r} 引用未知目标: {tok!r}")

    rules = sections["Rule"]
    if rules[-1] != "FINAL,漏网之鱼":
        raise SystemExit(f"[build] Shadowrocket 末条规则必须为 'FINAL,漏网之鱼'，实际为: {rules[-1]!r}")

    for rule_line in rules:
        parts = split_rule_parts(rule_line)
        rtype = parts[0].upper()
        if rtype == "PROCESS-NAME":
            raise SystemExit(f"[build] Shadowrocket 不支持 PROCESS-NAME 规则: {rule_line!r}")
        p_idx = rule_policy_index(parts)
        target = parts[p_idx]
        if target not in valid_targets:
            raise SystemExit(f"[build] Shadowrocket 规则引用未知目标 {target!r}: {rule_line!r}")
        if rtype == "RULE-SET" and parts[1].startswith(PAGES_SR_RULESET_BASE + "/"):
            local_name = parts[1][len(PAGES_SR_RULESET_BASE) + 1 :].removesuffix(".list")
            if local_name not in sr_ruleset_names:
                raise SystemExit(f"[build] Shadowrocket 引用缺失的本地 ruleset: {parts[1]!r}")

    scan_output_safety(SR_CONF_REL, conf_text)


def load_clean_rules_entries(
    rel_files: list[str], *, allow_process: bool = True
) -> list[tuple[str, str, str | None]]:
    """Parse one or more custom/rules/*.txt files and verify zero overlap across entries."""
    parsed: list[tuple[str, str, str | None]] = []
    overlap_items: list[tuple[str, str, str]] = []

    for rel_file in rel_files:
        src_path = resolve_rules_subpath(rel_file)
        for line_no, raw_line in enumerate(src_path.read_text(encoding="utf-8-sig").splitlines(), 1):
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            rtype, pattern, opt = parse_ruleset_entry(line, f"{rel_file}:{line_no}")
            if not allow_process and rtype == "PROCESS-NAME":
                raise SystemExit(f"[build] {rel_file}:{line_no} 不允许使用桌面 PROCESS-NAME: {line!r}")
            parsed.append((rtype, pattern, opt))
            overlap_items.append((rtype, pattern, f"{rel_file}:{line_no}"))

    if not parsed:
        raise SystemExit(f"[build] 规则源文件为空: {', '.join(rel_files)}")

    check_entries_no_overlap(overlap_items, check_cross_target=False)
    return parsed


def compile_anti_pcdn_module(date_str: str) -> tuple[str, int]:
    """Compile pcdn-reject.txt + telemetry-reject.txt into a cross-client zero-MITM .sgmodule file."""
    parsed = load_clean_rules_entries(
        ["pcdn-reject.txt", "telemetry-reject.txt"], allow_process=False
    )

    rule_lines = [
        f"{rtype},{pattern},REJECT-DROP,{opt}" if opt else f"{rtype},{pattern},REJECT-DROP"
        for rtype, pattern, opt in parsed
    ]
    header_lines = [
        "#!name=Anti-PCDN & Telemetry",
        "#!desc=拦截国内视频站/直播/网盘 PCDN 上传节点及常见客户端专用遥测埋点（58 条 REJECT-DROP 静默丢包，免 HTTPS 解密；建议在 iPhone 启用，Mac 桌面端如遇模块 rules-before 影响代理分流请保持关闭）",
        "#!author=guoyingwei6",
        "#!homepage=https://github.com/guoyingwei6/clash-academic-rules",
        f"#!date={date_str}",
        "",
        "[Rule]",
    ]
    rendered = "\n".join(header_lines + rule_lines) + "\n"
    if "[MITM]" in rendered:
        raise SystemExit("[build] anti-pcdn.sgmodule 不得包含 [MITM] 段")
    scan_output_safety(ANTI_PCDN_MODULE_REL, rendered)
    return rendered, len(parsed)


def parse_ini_sections(text: str) -> dict[str, list[str]]:
    """Parse INI-like [Section] lines ignoring blank lines and # comments."""
    sections: dict[str, list[str]] = {}
    current_sec: str | None = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        sec_match = re.match(r"^\[([^\]]+)\]$", line)
        if sec_match:
            current_sec = sec_match.group(1)
            sections.setdefault(current_sec, [])
            continue
        if current_sec is not None:
            sections[current_sec].append(line)
    return sections


def compile_ios_adblock_module(date_str: str) -> tuple[str, int]:
    """Compile custom/modules/ios-app-adblock.sgmodule.in with syntax, regex, and MITM allowlist checks."""
    tpl_path = CUSTOM_MODULES_DIR / "ios-app-adblock.sgmodule.in"
    if not tpl_path.exists():
        raise SystemExit(f"[build] 缺失 iOS 模块模板: {tpl_path}")

    rendered = tpl_path.read_text(encoding="utf-8-sig").replace("{date}", date_str).rstrip() + "\n"
    if not rendered.startswith("#!name="):
        raise SystemExit("[build] ios-app-adblock.sgmodule 必须以 #!name= 开头")

    sections = parse_ini_sections(rendered)

    for forbidden in ("Rule", "Script"):
        if forbidden in sections:
            raise SystemExit(f"[build] ios-app-adblock.sgmodule 不得包含 [{forbidden}] 段")

    for required in ("URL Rewrite", "Body Rewrite", "Map Local", "MITM"):
        if not sections.get(required):
            raise SystemExit(f"[build] ios-app-adblock.sgmodule 缺少非空 [{required}] 段")

    rewrite_count = 0
    for sec_name in ("URL Rewrite", "Body Rewrite", "Map Local"):
        for line in sections[sec_name]:
            rewrite_count += 1
            if "(?>" in line:
                raise SystemExit(f"[build] {sec_name} 不允许使用原子分组 '(?>': {line!r}")
            tokens = line.split(None, 3)
            if sec_name in ("URL Rewrite", "Map Local"):
                patterns = [tokens[0]]
            elif tokens[0].lower() == "http-response-jq":
                if len(tokens) < 3:
                    raise SystemExit(f"[build] [Body Rewrite] JQ 规则格式无效: {line!r}")
                patterns = [tokens[1]]
            else:
                if len(tokens) < 4:
                    raise SystemExit(f"[build] [Body Rewrite] 正则替换规则格式无效: {line!r}")
                patterns = [tokens[1], tokens[2]]
            for pat in patterns:
                try:
                    re.compile(pat)
                except re.error as exc_err:
                    raise SystemExit(f"[build] {sec_name} 正则编译失败 ({pat!r}): {exc_err}") from exc_err

    forbidden_mitm_tokens = (
        "google",
        "apple",
        "icloud",
        "abchina",
        "icbc",
        "ccb",
        "cmbchina",
        "psbc",
        "openai",
        "anthropic",
    )
    mitm_hosts: list[str] = []
    for line in sections["MITM"]:
        if "=" not in line:
            continue
        k, v = [p.strip() for p in line.split("=", 1)]
        if k.lower() != "hostname":
            continue
        cleaned = re.sub(r"^%(APPEND|INSERT)%\s*", "", v, flags=re.IGNORECASE)
        for host in cleaned.split(","):
            h = host.strip().lower()
            if h:
                mitm_hosts.append(h)

    if not mitm_hosts:
        raise SystemExit("[build] ios-app-adblock.sgmodule [MITM] hostname 不能为空")
    for h in mitm_hosts:
        for tok in forbidden_mitm_tokens:
            if tok in h:
                raise SystemExit(f"[build] ios-app-adblock.sgmodule [MITM] 禁止包含敏感域名 {h!r} (命中 {tok!r})")

    scan_output_safety(IOS_ADBLOCK_MODULE_REL, rendered)
    return rendered, rewrite_count


def _parse_module_kv_entry(line: str, context: str) -> tuple[str, dict[str, str]]:
    """Parse `name = k1=v1, k2=v2` module line."""
    if "=" not in line:
        raise SystemExit(f"[build] {context} 缺少 '=': {line!r}")
    name, rhs = [p.strip() for p in line.split("=", 1)]
    if not name:
        raise SystemExit(f"[build] {context} 名称为空: {line!r}")
    params: dict[str, str] = {}
    for item in rhs.split(","):
        if "=" not in item:
            raise SystemExit(f"[build] {context} 参数格式无效 {item!r}: {line!r}")
        k, v = [p.strip() for p in item.split("=", 1)]
        params[k.lower()] = v
    return name, params


def compile_unlock_check_module(date_str: str) -> tuple[str, dict[str, str]]:
    """Compile cross-platform zero-MITM unlock-check .sgmodule and self-hosted probe scripts."""
    tpl_path = CUSTOM_MODULES_DIR / "unlock-check.sgmodule.in"
    if not tpl_path.exists():
        raise SystemExit(f"[build] 缺失解锁检测模块模板: {tpl_path}")

    rendered = tpl_path.read_text(encoding="utf-8-sig").replace("{date}", date_str).rstrip() + "\n"
    if not rendered.startswith("#!name="):
        raise SystemExit("[build] unlock-check.sgmodule 必须以 #!name= 开头")
    if "#!system=" in rendered.lower():
        raise SystemExit("[build] unlock-check.sgmodule 为跨端模块，不得包含 #!system=")

    sections = parse_ini_sections(rendered)
    for forbidden in ("Rule", "MITM", "URL Rewrite", "Body Rewrite", "Map Local"):
        if forbidden in sections:
            raise SystemExit(f"[build] unlock-check.sgmodule 不得包含 [{forbidden}] 段")
    for required in ("Panel", "Script"):
        if not sections.get(required):
            raise SystemExit(f"[build] unlock-check.sgmodule 缺少非空 [{required}] 段")

    for sec_lines in sections.values():
        for ln in sec_lines:
            low = ln.lower()
            if "cron" in low or "update-interval" in low:
                raise SystemExit(f"[build] unlock-check.sgmodule 不得包含定时参数: {ln!r}")

    scripts_cfg: dict[str, dict[str, str]] = {}
    compiled_scripts: dict[str, str] = {}
    for line in sections["Script"]:
        sname, params = _parse_module_kv_entry(line, "unlock-check [Script]")
        if params.get("type", "").lower() != "generic":
            raise SystemExit(f"[build] unlock-check [Script] {sname!r} 必须为 type=generic")
        spath = params.get("script-path", "")
        prefix = PAGES_SCRIPT_BASE + "/"
        if not spath.startswith(prefix) or not spath.endswith(".js"):
            raise SystemExit(f"[build] unlock-check [Script] {sname!r} script-path 无效: {spath!r}")
        fname = spath[len(prefix) :]
        if "/" in fname:
            raise SystemExit(f"[build] unlock-check [Script] {sname!r} 不允许嵌套脚本路径: {fname!r}")
        src_js = CUSTOM_SCRIPTS_DIR / fname
        if not src_js.exists():
            raise SystemExit(f"[build] 缺失脚本源文件: {src_js}")
        js_text = src_js.read_text(encoding="utf-8-sig").rstrip() + "\n"
        scan_output_safety(
            f"dist/scripts/{fname}", js_text, extra_allowed_hosts=ALLOWED_PROBE_URL_HOSTS
        )
        scripts_cfg[sname] = params
        compiled_scripts[fname] = js_text

    for line in sections["Panel"]:
        pname, params = _parse_module_kv_entry(line, "unlock-check [Panel]")
        target_script = params.get("script-name", "")
        if target_script not in scripts_cfg:
            raise SystemExit(
                f"[build] unlock-check [Panel] {pname!r} 引用未知脚本: {target_script!r}"
            )

    scan_output_safety(UNLOCK_CHECK_MODULE_REL, rendered)
    return rendered, compiled_scripts


EXPLORER_GENERAL_KEYS = (
    "mode",
    "ipv6",
    "unified-delay",
    "tcp-concurrent",
    "find-process-mode",
    "geodata-loader",
    "geosite-matcher",
    "log-level",
    "keep-alive-interval",
    "keep-alive-idle",
    "profile",
    "sniffer",
    "tun",
)


def _build_constants_payload(groups_cfg: dict[str, Any]) -> dict[str, Any]:
    """Build shared constants metadata for bundle and explorer artifacts."""
    constants = groups_cfg.get("constants") or {}
    health_check = constants.get("health_check") or {}
    return {
        "info_exclude_regex": constants.get("info_exclude_regex", ""),
        "auto_exclude_regex": constants.get("auto_exclude_regex", ""),
        "health_check": health_check,
        "self_hosted_health_check": {
            "url": health_check.get("url", "https://www.gstatic.com/generate_204"),
            **SELF_HOSTED_HEALTH_CHECK_OVERRIDES,
        },
    }


def _parse_sgmodule_headers(text: str) -> dict[str, str]:
    """Extract #!key=value header metadata from a compiled .sgmodule file."""
    headers: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("#!"):
            body = line[2:]
            if "=" in body:
                key, value = body.split("=", 1)
                headers[key.strip().lower()] = value.strip()
        elif not line.startswith("#"):
            break
    return headers


def _build_self_module_entry(
    slug: str,
    file_rel: str,
    compiled_text: str,
    count_label: str,
) -> dict[str, Any]:
    """Summarize one compiled self-hosted .sgmodule artifact."""
    headers = _parse_sgmodule_headers(compiled_text)
    sections = parse_ini_sections(compiled_text)
    return {
        "slug": slug,
        "name": headers.get("name", slug),
        "file": file_rel,
        "mitm": bool(sections.get("MITM")),
        "hasRules": bool(sections.get("Rule")),
        "system": headers.get("system"),
        "countLabel": count_label,
        "desc": headers.get("desc", ""),
    }


def build_explorer_data(
    *,
    date_str: str,
    general_cfg: dict[str, Any],
    dns_cfg: dict[str, Any],
    groups_cfg: dict[str, Any],
    compiled_groups: list[dict[str, Any]],
    upstream_providers: dict[str, dict[str, Any]],
    self_providers: dict[str, dict[str, Any]],
    ruleset_files: dict[str, str],
    compiled_rules: list[str],
    self_modules_meta: list[tuple[str, str, str, str]],
) -> dict[str, Any]:
    """Build structured metadata payload for dist/explorer-data.json."""
    general_payload = {
        key: general_cfg[key]
        for key in EXPLORER_GENERAL_KEYS
        if key in general_cfg
    }
    dns_payload = dict(dns_cfg.get("dns") or {})

    rules_payload: list[dict[str, Any]] = []
    for idx, raw_rule in enumerate(compiled_rules, 1):
        parts = split_rule_parts(raw_rule)
        rule_type = parts[0].upper()
        p_idx = rule_policy_index(parts)
        value = ",".join(parts[1:p_idx])
        target = parts[p_idx]
        no_resolve = any(p.casefold() == "no-resolve" for p in parts[p_idx + 1 :])
        provider = parts[1] if rule_type == "RULE-SET" else None
        if rule_type == "RULE-SET":
            kind = "self" if provider in self_providers else "upstream"
        else:
            kind = "inline"
        rules_payload.append(
            {
                "idx": idx,
                "raw": raw_rule,
                "type": rule_type,
                "value": value,
                "target": target,
                "noResolve": no_resolve,
                "provider": provider,
                "kind": kind,
            }
        )

    all_providers = dict(upstream_providers)
    all_providers.update(self_providers)
    rule_providers_payload: dict[str, dict[str, Any]] = {}
    for name, spec in all_providers.items():
        is_self = name in self_providers
        entries: list[str] | None = None
        count: int | None = None
        if is_self:
            loaded = yaml.safe_load(ruleset_files[name]) or {}
            entries = list(loaded.get("payload") or [])
            count = len(entries)
        rule_providers_payload[name] = {
            "kind": "self" if is_self else "upstream",
            "format": spec.get("format", ""),
            "behavior": spec.get("behavior", ""),
            "interval": spec.get("interval"),
            "url": spec.get("url", ""),
            "path": spec.get("path", ""),
            "entries": entries,
            "count": count,
        }

    self_modules = [
        _build_self_module_entry(slug, file_rel, compiled_text, count_label)
        for slug, file_rel, compiled_text, count_label in self_modules_meta
    ]

    mirrors_manifest = load_yaml_file(CUSTOM_MODULES_DIR / "upstream-mirrors.yaml")
    mirror_modules = [
        {
            "slug": entry["slug"],
            "name": entry["name"],
            "repo": entry["repo"],
            "license": entry["license"],
            "requires_mitm": bool(entry.get("requires_mitm", False)),
            "has_rules": bool(entry.get("has_rules", False)),
            "file": f"dist/modules/vendor/{entry['slug']}.sgmodule",
        }
        for entry in (mirrors_manifest.get("mirrors") or [])
    ]

    visible_groups = sum(1 for grp in compiled_groups if not grp.get("hidden"))
    hidden_groups = len(compiled_groups) - visible_groups

    return {
        "generatedAt": date_str,
        "stats": {
            "rules": len(compiled_rules),
            "providers": len(all_providers),
            "upstreamProviders": len(upstream_providers),
            "selfProviders": len(self_providers),
            "groups": len(compiled_groups),
            "visibleGroups": visible_groups,
            "hiddenGroups": hidden_groups,
            "fakeIpFilters": len(dns_payload.get("fake-ip-filter") or []),
            "modules": len(self_modules) + len(mirror_modules),
            "selfModules": len(self_modules),
            "mirrorModules": len(mirror_modules),
        },
        "general": general_payload,
        "dns": dns_payload,
        "groups": compiled_groups,
        "constants": _build_constants_payload(groups_cfg),
        "rules": rules_payload,
        "ruleProviders": rule_providers_payload,
        "modules": {
            "self": self_modules,
            "mirrors": mirror_modules,
        },
    }


def build_all() -> None:
    """Compile dist/clash-academic-rules.yaml, dist/rulesets/*.yaml, dist/hako-override.js, dist/rules-bundle.json, and dist/explorer-data.json."""
    date_str = beijing_today()
    header_tpl = (CUSTOM_DIR / "header.txt").read_text(encoding="utf-8-sig")
    general_cfg = load_yaml_file(CUSTOM_DIR / "general.yaml")
    dns_cfg = load_yaml_file(CUSTOM_DIR / "dns.yaml")
    providers_cfg = load_yaml_file(CUSTOM_DIR / "rule-providers.yaml")
    groups_cfg = load_yaml_file(CUSTOM_DIR / "groups.yaml")

    upstream_providers = dict(providers_cfg.get("rule-providers") or {})
    removed_groups = load_remove_groups()
    raw_rules, self_providers, ruleset_files = expand_rule_pipeline(
        RULES_DIR / "rule-order.txt", removed_groups, set(upstream_providers.keys())
    )
    compiled_groups = compile_groups(groups_cfg, removed_groups)
    compiled_rules, dedup_count = compile_rules(raw_rules, removed_groups)

    all_providers = dict(upstream_providers)
    all_providers.update(self_providers)

    config: dict[str, Any] = {}
    config.update(general_cfg)
    config.update(dns_cfg)
    config["proxy-groups"] = compiled_groups
    config["rule-providers"] = all_providers
    config["rules"] = compiled_rules

    header = header_tpl.replace("{date}", date_str)
    rendered = render_yaml_document(header, config)
    validate_compiled_config(config, rendered)

    for provider_name, rs_yaml in ruleset_files.items():
        scan_output_safety(f"dist/rulesets/{provider_name}.yaml", rs_yaml)

    RULESETS_DIR.mkdir(parents=True, exist_ok=True)
    expected_rs_files = {f"{name}.yaml" for name in ruleset_files}
    for existing in RULESETS_DIR.glob("*.yaml"):
        if existing.name not in expected_rs_files:
            existing.unlink()
    for provider_name, rs_yaml in ruleset_files.items():
        atomic_write(RULESETS_DIR / f"{provider_name}.yaml", rs_yaml)

    atomic_write(OUTPUT_PATH, rendered)

    override_js = render_hako_override_js(date_str, general_cfg, dns_cfg, groups_cfg)
    scan_output_safety(HAKO_OVERRIDE_REL, override_js)
    atomic_write(HAKO_OVERRIDE_PATH, override_js)

    clash_override_js = render_clash_override_js(
        date_str, general_cfg, dns_cfg, groups_cfg, compiled_groups, all_providers, compiled_rules
    )
    scan_output_safety(CLASH_OVERRIDE_REL, clash_override_js)
    atomic_write(CLASH_OVERRIDE_PATH, clash_override_js)

    sr_rulesets = compile_shadowrocket_rulesets(RULES_DIR / "rule-order.txt", removed_groups)
    SR_RULESETS_DIR.mkdir(parents=True, exist_ok=True)
    expected_sr_files = {f"{name}.list" for name in sr_rulesets}
    for existing_sr in SR_RULESETS_DIR.glob("*.list"):
        if existing_sr.name not in expected_sr_files:
            existing_sr.unlink()
    for sr_name, sr_body in sr_rulesets.items():
        atomic_write(SR_RULESETS_DIR / f"{sr_name}.list", sr_body)

    sr_conf = render_shadowrocket_conf(date_str, compiled_groups, set(sr_rulesets.keys()))
    validate_shadowrocket_conf(sr_conf, set(sr_rulesets.keys()))
    atomic_write(SR_CONF_PATH, sr_conf)

    anti_pcdn_module, anti_pcdn_count = compile_anti_pcdn_module(date_str)
    ios_adblock_module, ios_adblock_count = compile_ios_adblock_module(date_str)
    unlock_check_module, unlock_scripts = compile_unlock_check_module(date_str)
    SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    expected_scripts = set(unlock_scripts.keys())
    for existing_js in SCRIPTS_DIR.glob("*.js"):
        if existing_js.name not in expected_scripts:
            existing_js.unlink()
    for fname, js_body in unlock_scripts.items():
        atomic_write(SCRIPTS_DIR / fname, js_body)

    MODULES_DIR.mkdir(parents=True, exist_ok=True)
    atomic_write(ANTI_PCDN_MODULE_PATH, anti_pcdn_module)
    atomic_write(IOS_ADBLOCK_MODULE_PATH, ios_adblock_module)
    atomic_write(UNLOCK_CHECK_MODULE_PATH, unlock_check_module)

    bundle = {
        "generatedAt": date_str,
        "file": OUTPUT_REL,
        "yaml": rendered,
        "groups": compiled_groups,
        "constants": _build_constants_payload(groups_cfg),
        "stats": {
            "groups": len(compiled_groups),
            "providers": len(all_providers),
            "rulesets": len(ruleset_files),
            "rules": len(compiled_rules),
            "sr_rulesets": len(sr_rulesets),
        },
    }
    bundle_json = json.dumps(bundle, ensure_ascii=False, indent=2) + "\n"
    scan_output_safety("rules-bundle.json", bundle_json)
    atomic_write(BUNDLE_PATH, bundle_json)

    unlock_sections = parse_ini_sections(unlock_check_module)
    self_modules_meta = [
        (
            "anti-pcdn",
            ANTI_PCDN_MODULE_REL,
            anti_pcdn_module,
            f"{anti_pcdn_count} 条 REJECT-DROP",
        ),
        (
            "ios-app-adblock",
            IOS_ADBLOCK_MODULE_REL,
            ios_adblock_module,
            f"{ios_adblock_count} 条重写",
        ),
        (
            "unlock-check",
            UNLOCK_CHECK_MODULE_REL,
            unlock_check_module,
            f"{len(unlock_sections.get('Panel') or [])} 面板 / {len(unlock_scripts)} 脚本",
        ),
    ]
    explorer_data = build_explorer_data(
        date_str=date_str,
        general_cfg=general_cfg,
        dns_cfg=dns_cfg,
        groups_cfg=groups_cfg,
        compiled_groups=compiled_groups,
        upstream_providers=upstream_providers,
        self_providers=self_providers,
        ruleset_files=ruleset_files,
        compiled_rules=compiled_rules,
        self_modules_meta=self_modules_meta,
    )
    explorer_json = json.dumps(explorer_data, ensure_ascii=False, indent=2) + "\n"
    scan_output_safety("explorer-data.json", explorer_json)
    atomic_write(EXPLORER_DATA_PATH, explorer_json)

    print(
        f"[build] {OUTPUT_REL} (groups={len(compiled_groups)}, "
        f"providers={len(all_providers)} [upstream={len(upstream_providers)}, self={len(self_providers)}], "
        f"rules={len(compiled_rules)}, dedup={dedup_count})"
    )
    print(f"[build] rulesets: {len(ruleset_files)} files -> {RULESETS_DIR.relative_to(ROOT)}/")
    print(f"[build] override: {HAKO_OVERRIDE_REL}, {CLASH_OVERRIDE_REL}")
    print(
        f"[build] shadowrocket: {SR_CONF_REL} + {len(sr_rulesets)} rulesets -> {SR_RULESETS_DIR.relative_to(ROOT)}/"
    )
    print(
        f"[build] module: {ANTI_PCDN_MODULE_REL} (rules={anti_pcdn_count}), "
        f"{IOS_ADBLOCK_MODULE_REL} (rewrites={ios_adblock_count}), "
        f"{UNLOCK_CHECK_MODULE_REL} (scripts={len(unlock_scripts)})"
    )
    print(f"[build] bundle: {BUNDLE_PATH.relative_to(ROOT)} (generatedAt={date_str})")
    print(
        f"[build] explorer: {EXPLORER_DATA_REL} "
        f"(rules={explorer_data['stats']['rules']}, providers={explorer_data['stats']['providers']}, "
        f"groups={explorer_data['stats']['groups']}, modules={explorer_data['stats']['modules']})"
    )


if __name__ == "__main__":
    build_all()
