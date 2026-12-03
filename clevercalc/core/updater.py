"""自动检查更新:默认从 GitHub 的 jsDelivr 镜像读取 version.json。

更新源顺序:
1. jsDelivr CDN(国内可访问的 GitHub 镜像,加时间戳绕过 CDN 缓存)
2. raw.githubusercontent.com(GitHub 原始地址)
3. gh-proxy.com(GitHub 代理镜像)

可用环境变量 CLEVERCALC_UPDATE_URL 覆盖(逗号分隔多个 URL)。
"""

from __future__ import annotations

import json
import os
import re
import ssl
import time
import urllib.request
from dataclasses import dataclass

GITHUB_OWNER = "Shikaraw"
GITHUB_REPO = "CleverCalculator"
GITHUB_BRANCH = "main"

MIRROR_VERSION_URL = (
    f"https://cdn.jsdelivr.net/gh/{GITHUB_OWNER}/{GITHUB_REPO}"
    f"@{GITHUB_BRANCH}/version.json"
)
RAW_VERSION_URL = (
    f"https://raw.githubusercontent.com/{GITHUB_OWNER}/{GITHUB_REPO}"
    f"/{GITHUB_BRANCH}/version.json"
)
PROXY_VERSION_URL = (
    "https://gh-proxy.com/" + RAW_VERSION_URL
)
RELEASE_PAGE = f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/releases"

_VERSION_RE = re.compile(
    r"^\s*v?(\d+(?:\.\d+)*)(?:[-+]([0-9A-Za-z][0-9A-Za-z.-]*))?\s*$")


class UpdateError(RuntimeError):
    """所有更新源都不可用,或返回内容无法解析。"""


@dataclass(frozen=True)
class UpdateInfo:
    version: str
    notes: tuple[str, ...]
    download_urls: tuple[str, ...]
    release_url: str
    source: str


def parse_version(text: str) -> tuple[tuple[int, ...], str | None]:
    """把 v0.1.0 / 0.1.0-beta 拆成 (数字段, 预发布后缀)。"""
    match = _VERSION_RE.match(str(text))
    if not match:
        raise ValueError(f"无法识别的版本号: {text!r}")
    numbers = tuple(int(part) for part in match.group(1).split("."))
    return numbers, match.group(2)


def is_newer(latest: str, current: str) -> bool:
    """latest 是否比 current 新;支持 0.1.0.0 == 0.1.0 与预发布后缀。"""
    latest_nums, latest_suffix = parse_version(latest)
    current_nums, current_suffix = parse_version(current)
    width = max(len(latest_nums), len(current_nums))
    left = latest_nums + (0,) * (width - len(latest_nums))
    right = current_nums + (0,) * (width - len(current_nums))
    if left != right:
        return left > right
    if latest_suffix is None and current_suffix is not None:
        return True
    if latest_suffix is not None and current_suffix is None:
        return False
    if latest_suffix and current_suffix:
        return latest_suffix > current_suffix
    return False


def configured_urls() -> list[tuple[str, str]]:
    override = os.environ.get("CLEVERCALC_UPDATE_URL", "").strip()
    if override:
        return [(url.strip(), "自定义更新源")
                for url in override.split(",") if url.strip()]
    # jsDelivr 缓存较久,时间戳确保拿到最新 version.json
    mirror = f"{MIRROR_VERSION_URL}?t={int(time.time())}"
    return [
        (mirror, "jsDelivr 镜像"),
        (RAW_VERSION_URL, "GitHub Raw"),
        (PROXY_VERSION_URL, "gh-proxy 镜像"),
    ]


def _read_json(url: str, timeout: float) -> dict:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": f"CleverCalculator/{_safe_version()}",
            "Accept": "application/json",
            "Cache-Control": "no-cache",
        },
    )
    context = ssl.create_default_context()
    with urllib.request.urlopen(request, timeout=timeout,
                                context=context) as response:
        payload = response.read(64 * 1024)
    data = json.loads(payload.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("version.json 顶层必须是对象")
    return data


def _safe_version() -> str:
    try:
        from .. import __version__
        return __version__
    except Exception:  # noqa: BLE001
        return "0.0.0"


def _notes(value) -> tuple[str, ...]:
    if isinstance(value, list):
        return tuple(str(item).strip() for item in value if str(item).strip())
    if isinstance(value, str):
        lines = []
        for line in value.splitlines():
            text = line.strip().lstrip("-*• ").strip()
            if text:
                lines.append(text)
        return tuple(lines)
    return ()


def _info_from_payload(payload: dict, source: str) -> UpdateInfo:
    version = str(payload.get("version", "")).strip()
    if not version:
        raise ValueError("version.json 缺少 version")
    parse_version(version)  # 提前校验

    release_url = str(payload.get("release_url", "")).strip()
    direct = str(payload.get("download_url", "")).strip()
    mirror = str(payload.get("mirror_download_url", "")).strip()
    download_urls = tuple(
        dict.fromkeys(url for url in (mirror, direct) if url))
    if not download_urls and release_url:
        download_urls = (release_url,)

    return UpdateInfo(
        version=version,
        notes=_notes(payload.get("notes", "")),
        download_urls=download_urls,
        release_url=release_url or RELEASE_PAGE,
        source=source,
    )


def fetch_update_info(timeout: float = 6.0) -> UpdateInfo:
    """按镜像顺序读取 version.json;全部失败时抛 UpdateError。"""
    errors: list[str] = []
    for url, label in configured_urls():
        try:
            payload = _read_json(url, timeout)
            return _info_from_payload(payload, label)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{label}: {type(exc).__name__}: {exc}")
    detail = " | ".join(errors[-3:])
    raise UpdateError(f"无法获取更新信息({detail})")


def latest_release_page() -> str:
    return RELEASE_PAGE
