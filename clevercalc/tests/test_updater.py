"""更新检查的纯函数测试(不访问网络)。

运行:
    python -m clevercalc.tests.test_updater
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from clevercalc.core import updater  # noqa: E402

PASS = 0
FAIL = 0
FAILED: list[str] = []


def ok(label: str, cond: bool, detail: str = "") -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
        FAILED.append(label)
        print(f"  FAIL  {label}  {detail}")


def expect_value_error(label: str, func) -> None:
    try:
        func()
    except ValueError:
        ok(label, True)
    except Exception as exc:  # noqa: BLE001
        ok(label, False, f"期望 ValueError,得到 {exc!r}")
    else:
        ok(label, False, "没有抛 ValueError")


def main() -> int:
    ok("解析 v 前缀", updater.parse_version("v0.1.0") == ((0, 1, 0), None))
    ok("解析预发布", updater.parse_version("0.2.0-beta.1")
       == ((0, 2, 0), "beta.1"))
    ok("新版本", updater.is_newer("0.2.0", "0.1.9"))
    ok("补零版本相同", not updater.is_newer("0.1", "0.1.0"))
    ok("同版本", not updater.is_newer("v0.1.0", "0.1.0"))
    ok("正式版高于预发布",
       updater.is_newer("0.1.1", "0.1.1-beta"))
    ok("预发布之间比较",
       updater.is_newer("0.1.1-beta.2", "0.1.1-beta.1"))
    ok("旧版本不更新", not updater.is_newer("0.1.0", "0.2.0"))
    expect_value_error("拒绝非法版本", lambda: updater.is_newer("abc", "0.1.0"))

    payload = {
        "version": "v0.2.0",
        "notes": "- 新功能\n* 修复问题\n",
        "download_url": "https://example.com/direct.exe",
        "mirror_download_url": "https://mirror.example.com/setup.exe",
        "release_url": "https://example.com/release",
    }
    info = updater._info_from_payload(payload, "jsDelivr 镜像")
    ok("payload 版本", info.version == "v0.2.0")
    ok("payload 说明", info.notes == ("新功能", "修复问题"))
    ok("镜像优先",
       info.download_urls == ("https://mirror.example.com/setup.exe",
                              "https://example.com/direct.exe"))
    ok("发布页", info.release_url == "https://example.com/release")
    ok("更新源", info.source == "jsDelivr 镜像")

    no_download = updater._info_from_payload(
        {"version": "0.2.0", "release_url": "https://example.com/r"}, "test")
    ok("无下载地址回退发布页",
       no_download.download_urls == ("https://example.com/r",))
    ok("列表说明", updater._info_from_payload(
        {"version": "0.2.0", "notes": ["一", "二"]}, "x").notes == ("一", "二"))
    expect_value_error("缺少版本",
                       lambda: updater._info_from_payload({}, "x"))

    previous = os.environ.get("CLEVERCALC_UPDATE_URL")
    os.environ["CLEVERCALC_UPDATE_URL"] = "https://a/version.json, https://b/version.json"
    try:
        urls = updater.configured_urls()
        ok("自定义更新源数量", len(urls) == 2, repr(urls))
        ok("自定义更新源地址", urls[0][0] == "https://a/version.json")
        ok("自定义更新源标签", urls[1][1] == "自定义更新源")
    finally:
        if previous is None:
            os.environ.pop("CLEVERCALC_UPDATE_URL", None)
        else:
            os.environ["CLEVERCALC_UPDATE_URL"] = previous

    print(f"更新检查测试:通过 {PASS} 项,失败 {FAIL} 项")
    if FAIL:
        print("FAILED:", ", ".join(FAILED))
        return 1
    print("ALL UPDATER TESTS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
