#!/usr/bin/env python3
"""Sync selected upstream .sgmodule files and their script/map-local dependencies."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

import yaml

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = ROOT / "custom" / "modules" / "upstream-mirrors.yaml"
VENDOR_DIR = ROOT / "dist" / "modules" / "vendor"
PAGES_VENDOR_BASE = "https://guoyingwei6.github.io/clash-academic-rules/dist/modules/vendor"

SECTION_RE = re.compile(
    r"^\[(?:General|Rule|URL Rewrite|Header Rewrite|Body Rewrite|Map Local|Script|MITM|Panel)\]\s*$",
    re.MULTILINE,
)
SCRIPT_PATH_RE = re.compile(r"script-path\s*=\s*(https?://[^\s,]+)")
MAP_LOCAL_DATA_RE = re.compile(r'data-type\s*=\s*file\b.*?data\s*=\s*"(https?://[^"]+)"')


def fetch_text(url: str, *, allow_html: bool = False) -> str:
    """Download UTF-8 text via curl without emitting dynamic timestamps or hashes."""
    proc = subprocess.run(
        ["curl", "-fsSL", "--max-time", "25", "--retry", "2", url],
        capture_output=True,
    )
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"curl failed ({proc.returncode}) for {url}: {err}")
    text = proc.stdout.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    if not text.strip():
        raise RuntimeError(f"empty response from {url}")
    head = text.lstrip()[:200].lower()
    if not allow_html and (head.startswith("<html") or head.startswith("<!doctype")):
        raise RuntimeError(f"unexpected HTML response from {url}")
    return text


def validate_sgmodule(text: str, slug: str) -> None:
    if not text.lstrip().startswith("#!"):
        raise RuntimeError(f"{slug}: .sgmodule header must start with #!")
    if not SECTION_RE.search(text):
        raise RuntimeError(f"{slug}: missing valid [Section] header")


def collect_asset_urls(lines: list[str]) -> list[str]:
    urls: list[str] = []
    seen: set[str] = set()
    for line in lines:
        if line.lstrip().startswith("#"):
            continue
        for pattern in (SCRIPT_PATH_RE, MAP_LOCAL_DATA_RE):
            for match in pattern.finditer(line):
                url = match.group(1)
                if url not in seen:
                    seen.add(url)
                    urls.append(url)
    return urls


def assign_filenames(urls: list[str]) -> dict[str, str]:
    used: set[str] = set()
    mapping: dict[str, str] = {}
    for url in urls:
        base = Path(urlparse(url).path).name or "asset"
        candidate = base
        idx = 2
        while candidate in used:
            candidate = f"{idx}-{base}"
            idx += 1
        used.add(candidate)
        mapping[url] = candidate
    return mapping


def replace_match_url(pattern: re.Pattern[str], line: str, rewritten: dict[str, str]) -> str:
    def _sub(match: re.Match[str]) -> str:
        full = match.group(0)
        start = match.start(1) - match.start(0)
        end = match.end(1) - match.start(0)
        return full[:start] + rewritten[match.group(1)] + full[end:]

    return pattern.sub(_sub, line)


def rewrite_sgmodule(lines: list[str], rewritten: dict[str, str]) -> str:
    out: list[str] = []
    for line in lines:
        if not line.lstrip().startswith("#"):
            line = replace_match_url(SCRIPT_PATH_RE, line, rewritten)
            line = replace_match_url(MAP_LOCAL_DATA_RE, line, rewritten)
        out.append(line)
    text = "\n".join(out)
    return text if text.endswith("\n") else text + "\n"


def atomic_write_utf8(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(content, encoding="utf-8", newline="\n")
    tmp.replace(path)


def sync_one(entry: dict) -> None:
    slug = entry["slug"]
    url = entry["url"]
    sgmodule_path = VENDOR_DIR / f"{slug}.sgmodule"
    asset_dir = VENDOR_DIR / slug

    raw_sgmodule = fetch_text(url)
    validate_sgmodule(raw_sgmodule, slug)

    lines = raw_sgmodule.split("\n")
    if lines and lines[-1] == "":
        lines.pop()

    asset_urls = collect_asset_urls(lines)
    url_to_name = assign_filenames(asset_urls)
    assets: dict[str, str] = {}
    for asset_url, filename in url_to_name.items():
        asset_text = fetch_text(asset_url, allow_html=filename.lower().endswith((".html", ".htm")))
        if filename.lower().endswith(".json"):
            json.loads(asset_text)
        assets[filename] = asset_text

    rewritten_urls = {u: f"{PAGES_VENDOR_BASE}/{slug}/{name}" for u, name in url_to_name.items()}
    final_sgmodule = rewrite_sgmodule(lines, rewritten_urls)

    if assets:
        asset_dir.mkdir(parents=True, exist_ok=True)
        for existing in list(asset_dir.iterdir()):
            if existing.is_file() and existing.name not in assets:
                existing.unlink()
            elif existing.is_dir():
                shutil.rmtree(existing)
        for filename, content in assets.items():
            atomic_write_utf8(asset_dir / filename, content)
    elif asset_dir.exists():
        shutil.rmtree(asset_dir)

    atomic_write_utf8(sgmodule_path, final_sgmodule)
    print(f"[mirror] OK {slug}: sgmodule={len(final_sgmodule)}B assets={len(assets)}")


def cleanup_orphans(valid_slugs: set[str]) -> None:
    if not VENDOR_DIR.exists():
        return
    for item in VENDOR_DIR.iterdir():
        if item.is_file() and item.suffix == ".sgmodule" and item.stem not in valid_slugs:
            item.unlink()
            print(f"[mirror] CLEAN orphan file {item.name}")
        elif item.is_dir() and item.name not in valid_slugs:
            shutil.rmtree(item)
            print(f"[mirror] CLEAN orphan dir {item.name}")


def main() -> int:
    data = yaml.safe_load(MANIFEST_PATH.read_text(encoding="utf-8")) or {}
    mirrors = data.get("mirrors") or []
    if not mirrors:
        raise SystemExit("No entries found in upstream-mirrors.yaml")

    VENDOR_DIR.mkdir(parents=True, exist_ok=True)
    valid_slugs = {entry["slug"] for entry in mirrors}
    cleanup_orphans(valid_slugs)

    failed_without_snapshot: list[str] = []
    for entry in mirrors:
        slug = entry["slug"]
        sgmodule_path = VENDOR_DIR / f"{slug}.sgmodule"
        try:
            sync_one(entry)
        except Exception as exc:
            print(f"[mirror] WARN {slug}: {exc}", file=sys.stderr)
            if sgmodule_path.is_file():
                print(f"[mirror] KEEP {slug}: preserving existing snapshot {sgmodule_path.name}")
            else:
                failed_without_snapshot.append(f"{slug}: {exc}")

    if failed_without_snapshot:
        print("[mirror] ERROR missing initial snapshots:", file=sys.stderr)
        for msg in failed_without_snapshot:
            print(f"  - {msg}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
