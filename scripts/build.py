#!/usr/bin/env python3
"""Compile modular configs under custom/ into dist/clash-academic-rules.yaml and rules-bundle.json."""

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
BUNDLE_PATH = DIST_DIR / "rules-bundle.json"
PAGES_RULESET_BASE = "https://guoyingwei6.github.io/clash-academic-rules/dist/rulesets"

BUILTIN_POLICIES = {"DIRECT", "REJECT", "REJECT-DROP", "PASS", "COMPATIBLE"}
CORE_PROTECTED_GROUPS = {"节点选择", "⚡️ 自动选择", "全局直连", "漏网之鱼"}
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
    "guoyingwei6.github.io",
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


def render_hako_override_js(
    date_str: str,
    general_cfg: dict[str, Any],
    dns_cfg: dict[str, Any],
    groups_cfg: dict[str, Any],
) -> str:
    """Compile a self-contained zero-secret Hako JS override script from custom/."""
    constants = groups_cfg.get("constants") or {}
    info_exclude_regex = str(constants.get("info_exclude_regex") or "")
    dns_payload = dict(dns_cfg.get("dns") or {})
    sniffer_payload = dict(general_cfg.get("sniffer") or {})
    profile_defaults = dict(general_cfg.get("profile") or {})

    general_scalars = {
        k: general_cfg[k]
        for k in (
            "unified-delay",
            "tcp-concurrent",
            "tcp-fast-open",
            "find-process-mode",
            "geodata-loader",
            "geosite-matcher",
            "keep-alive-interval",
            "keep-alive-idle",
        )
        if k in general_cfg
    }

    return f"""// Auto-generated by scripts/build.py on {date_str} — do not edit manually
// Clash Academic Rules · Clash.app (Hako) 通用覆写脚本
// 仓库：https://github.com/guoyingwei6/clash-academic-rules
// 说明：
// 1. Hako「规则方案」同步仅更新 proxy-groups / rule-providers / rules，不会带入远端 dns 与 sniffer；
//    在「配置管理 → 覆写脚本 → 添加脚本（链接）」填入本脚本后，可自动补全以下通用配置（不含任何个人隐私或节点）：
//    - 注入完整 DNS（43 条去重 fake-ip-filter 含 +.ts.net、direct-nameserver-follow-policy、private/ts.net/edu.cn 独占 system）
//    - 注入 HTTP / TLS / QUIC 嗅探与 keep-alive / store-fake-ip（刻意不触碰 tun 与个人自定义节点）
//    - 为所有未配置 exclude-filter 的自定义 url-test 分组（如用户本地中转组）自动补全信息节点过滤正则

var DEFAULT_DNS = {json.dumps(dns_payload, ensure_ascii=False, indent=2)};

var DEFAULT_SNIFFER = {json.dumps(sniffer_payload, ensure_ascii=False, indent=2)};

var DEFAULT_GENERAL = {json.dumps(general_scalars, ensure_ascii=False, indent=2)};

var DEFAULT_PROFILE = {json.dumps(profile_defaults, ensure_ascii=False, indent=2)};

var INFO_EXCLUDE_REGEX = {json.dumps(info_exclude_regex, ensure_ascii=False)};

function clone(value) {{
  return JSON.parse(JSON.stringify(value));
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
    if (Object.prototype.hasOwnProperty.call(DEFAULT_GENERAL, gKey)) {{
      config[gKey] = DEFAULT_GENERAL[gKey];
    }}
  }}

  var profileObj = (config.profile && typeof config.profile === 'object' && !Array.isArray(config.profile))
    ? config.profile
    : {{}};
  var pKey;
  for (pKey in DEFAULT_PROFILE) {{
    if (Object.prototype.hasOwnProperty.call(DEFAULT_PROFILE, pKey)) {{
      profileObj[pKey] = DEFAULT_PROFILE[pKey];
    }}
  }}
  config.profile = profileObj;

  config.sniffer = clone(DEFAULT_SNIFFER);
  config.dns = clone(DEFAULT_DNS);

  var groups = config['proxy-groups'];
  if (Array.isArray(groups) && INFO_EXCLUDE_REGEX) {{
    for (var i = 0; i < groups.length; i++) {{
      var grp = groups[i];
      if (grp && grp.type === 'url-test' && !grp['exclude-filter']) {{
        grp['exclude-filter'] = INFO_EXCLUDE_REGEX;
      }}
    }}
  }}

  return config;
}}
"""


def build_all() -> None:
    """Compile dist/clash-academic-rules.yaml, dist/rulesets/*.yaml, dist/hako-override.js, and dist/rules-bundle.json."""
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

    bundle = {
        "generatedAt": date_str,
        "file": OUTPUT_REL,
        "yaml": rendered,
        "stats": {
            "groups": len(compiled_groups),
            "providers": len(all_providers),
            "rulesets": len(ruleset_files),
            "rules": len(compiled_rules),
        },
    }
    bundle_json = json.dumps(bundle, ensure_ascii=False, indent=2) + "\n"
    scan_output_safety("rules-bundle.json", bundle_json)
    atomic_write(BUNDLE_PATH, bundle_json)

    print(
        f"[build] {OUTPUT_REL} (groups={len(compiled_groups)}, "
        f"providers={len(all_providers)} [upstream={len(upstream_providers)}, self={len(self_providers)}], "
        f"rules={len(compiled_rules)}, dedup={dedup_count})"
    )
    print(f"[build] rulesets: {len(ruleset_files)} files -> {RULESETS_DIR.relative_to(ROOT)}/")
    print(f"[build] override: {HAKO_OVERRIDE_REL}")
    print(f"[build] bundle: {BUNDLE_PATH.relative_to(ROOT)} (generatedAt={date_str})")


if __name__ == "__main__":
    build_all()
