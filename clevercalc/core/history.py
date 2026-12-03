"""统一历史存储:三个模块共用一份 hiscal.json,按 mode 区分。

相比原三个子项目各写一份 HistoryManager,这里解决了几个实际问题:
- 数据不再写在程序目录(只读安装会失败),优先写到 <项目>/data,
  不可写时回退到用户数据目录,并可用 CLEVERCALC_DATA_DIR 覆盖;
- 原子写入(临时文件 + os.replace),避免异常退出时 JSON 被截断;
- 统一的条目结构(id/mode/time/expr/result[/steps]),矩阵的"操作链"与
  微积分的单条结果可以放在同一个表格里搜索、回填、删除;
- 首次运行时自动迁移三个旧子项目的 hiscal.json。
"""

from __future__ import annotations

import json
import os
import sys
import time
import uuid
from pathlib import Path

MAX_ENTRIES = 800
SCHEMA_VERSION = 2

MODE_LABELS = {
    "calculus": "微积分",
    "matrix": "矩阵",
    "ode": "微分方程",
}


# ---------------------------------------------------------------- 存储位置

def _app_root() -> Path:
    # 打包后 __file__ 位于 _internal/clevercalc/core,不能当作项目根;
    # 便携版把数据放在 exe 同目录,安装版目录不可写时会自动回退到用户目录。
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    # clevercalc/core/history.py -> 项目根目录
    return Path(__file__).resolve().parents[2]


def default_storage_dir() -> Path:
    """数据目录:环境变量 > 项目 data/ (可写时) > 用户数据目录。"""
    env = os.environ.get("CLEVERCALC_DATA_DIR")
    if env:
        path = Path(env)
        path.mkdir(parents=True, exist_ok=True)
        return path

    candidate = _app_root() / "data"
    try:
        candidate.mkdir(parents=True, exist_ok=True)
        probe = candidate / ".write-test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return candidate
    except OSError:
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
        path = (Path(base) if base else Path.home() / ".local" / "share") / "CleverCalculator"
        path.mkdir(parents=True, exist_ok=True)
        return path


def default_history_path() -> Path:
    return default_storage_dir() / "hiscal.json"


# ---------------------------------------------------------------- 文本工具

def entry_text(entry: dict) -> str:
    """条目的输入文本(矩阵条目的起点)。"""
    if entry.get("expr"):
        return str(entry["expr"])
    steps = entry.get("steps") or []
    for st in steps:
        if st.get("kind") == "start":
            return str(st.get("text", ""))
    return ""


def entry_result(entry: dict) -> str:
    """条目的结果概要文本。"""
    if entry.get("result"):
        return str(entry["result"])
    steps = entry.get("steps") or []
    for st in reversed(steps):
        if st.get("result"):
            return str(st["result"])
        if st.get("kind") == "start":
            return str(st.get("text", ""))
    return ""


def entry_final_text(entry: dict) -> str:
    """回填到输入框时使用的文本(矩阵操作链取最终矩阵)。"""
    steps = entry.get("steps") or []
    final = entry_text(entry)
    for st in steps:
        kind = st.get("kind")
        if kind in ("start", "transform", "normal"):
            final = st.get("result") or st.get("text") or final
    return final


def entry_summary(entry: dict) -> str:
    """列表里的一行文字描述。"""
    steps = entry.get("steps") or []
    if not steps:
        return f"{entry_text(entry)}  →  {entry_result(entry)}"
    parts: list[str] = []
    for st in steps:
        kind = st.get("kind")
        if kind == "start":
            parts.append(entry_text(entry))
        elif kind in ("transform", "op"):
            parts.append(f"→[{st.get('label', '')}] {st.get('result', '')}")
        elif kind == "judge":
            parts.append(f"→[{st.get('label', '?')}] {st.get('result', '')}")
        elif kind == "normal":
            parts.append(f"= {st.get('result', '')}")
    return " ".join(parts)


def _now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _new_id() -> str:
    return uuid.uuid4().hex[:12]


# ---------------------------------------------------------------- 存储

class HistoryStore:
    """历史记录读写。所有公开方法都不抛异常(写失败只降级为内存记录)。"""

    def __init__(self, path: Path | str | None = None):
        self.path = Path(path) if path else default_history_path()
        self.entries: list[dict] = []
        self._current: dict | None = None
        self._migrated: list[str] = []
        self.load()

    # ---------------------------------------------------------- 读写

    def load(self) -> None:
        self.entries = []
        self._migrated = []
        if not self.path.exists():
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError, UnicodeDecodeError):
            return
        if isinstance(raw, dict):
            self._migrated = [str(x) for x in raw.get("migrated", [])]
            raw = raw.get("entries", [])
        if not isinstance(raw, list):
            return
        for item in raw:
            entry = self._normalise(item)
            if entry is not None:
                self.entries.append(entry)
        unique = self._dedupe(self.entries)
        if len(unique) != len(self.entries):
            self.entries = unique
            self.save()
        self.entries = self.entries[:MAX_ENTRIES]

    @staticmethod
    def _signature(entry: dict) -> tuple:
        def dump(value) -> str:
            return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)

        return (
            str(entry.get("mode", "")),
            str(entry.get("time", "")),
            dump(entry.get("expr", "")),
            dump(entry.get("result", "")),
            dump(entry.get("steps", [])),
        )

    @classmethod
    def _dedupe(cls, entries: list[dict]) -> list[dict]:
        """去掉完全重复的条目(旧版迁移被触发两次时会产生)。"""
        seen: set[tuple] = set()
        unique: list[dict] = []
        for entry in entries:
            signature = cls._signature(entry)
            if signature in seen:
                continue
            seen.add(signature)
            unique.append(entry)
        return unique

    @staticmethod
    def _normalise(item) -> dict | None:
        """兼容旧格式(expr/result 或 steps)并补齐统一字段。"""
        if not isinstance(item, dict):
            return None
        steps = item.get("steps")
        if isinstance(steps, list) and steps:
            mode = item.get("mode") or "matrix"
            entry = {
                "id": str(item.get("id") or _new_id()),
                "mode": str(mode),
                "time": str(item.get("time") or _now()),
                "expr": str(item.get("expr") or ""),
                "result": str(item.get("result") or ""),
                "steps": [st for st in steps if isinstance(st, dict)],
            }
            entry["expr"] = entry["expr"] or entry_text(entry)
            entry["result"] = entry["result"] or entry_result(entry)
            return entry
        expr = item.get("expr")
        result = item.get("result")
        if isinstance(expr, str) and isinstance(result, str):
            mode = str(item.get("mode") or "calculus")
            if mode not in MODE_LABELS:
                mode = "calculus"
            return {
                "id": str(item.get("id") or _new_id()),
                "mode": mode,
                "time": str(item.get("time") or _now()),
                "expr": expr,
                "result": result,
            }
        return None

    def save(self) -> None:
        payload = {
            "version": SCHEMA_VERSION,
            "migrated": self._migrated,
            "entries": self.entries,
        }
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                           encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass

    # ---------------------------------------------------------- 单条记录

    def add(self, mode: str, expr: str, result: str) -> dict:
        entry = {
            "id": _new_id(),
            "mode": mode,
            "time": _now(),
            "expr": expr,
            "result": result,
        }
        self.entries.insert(0, entry)
        del self.entries[MAX_ENTRIES:]
        self.save()
        return entry

    # ---------------------------------------------------------- 操作链(矩阵)

    def begin_chain(self, mode: str, text: str) -> None:
        self._current = {
            "id": _new_id(),
            "mode": mode,
            "time": _now(),
            "expr": text,
            "result": "",
            "steps": [{"kind": "start", "text": text}],
        }

    def add_step(self, kind: str, **kw) -> None:
        if self._current is None:
            return
        step = {"kind": kind}
        step.update(kw)
        self._current["steps"].append(step)
        if kw.get("result"):
            self._current["result"] = str(kw["result"])

    def current_steps(self) -> list[dict]:
        return list(self._current["steps"]) if self._current else []

    def has_current(self) -> bool:
        return self._current is not None

    def truncate_current(self, length: int) -> None:
        if self._current is None:
            return
        if length <= 0:
            self._current = None
        else:
            self._current["steps"] = self._current["steps"][:length]

    def finish_chain(self) -> dict | None:
        """结束当前链并保存(至少两步才保存)。"""
        current = self._current
        self._current = None
        if not current:
            return None
        steps = current.get("steps") or []
        if len(steps) <= 1:
            return None
        current["expr"] = entry_text(current)
        current["result"] = entry_result(current)
        self.entries.insert(0, current)
        del self.entries[MAX_ENTRIES:]
        self.save()
        return current

    # ---------------------------------------------------------- 查询

    def search(self, keyword: str = "", mode: str | None = None) -> list[dict]:
        kw = keyword.strip().lower()
        out = []
        for entry in self.entries:
            if mode and mode != "all" and entry.get("mode") != mode:
                continue
            if not kw:
                out.append(entry)
                continue
            blob = " ".join([
                entry_text(entry), entry_result(entry),
                " ".join(str(st.get("label", "")) + " " + str(st.get("result", "")) +
                         " " + str(st.get("text", "")) for st in entry.get("steps") or []),
            ]).lower()
            if kw in blob:
                out.append(entry)
        return out

    def count(self, mode: str | None = None) -> int:
        if not mode or mode == "all":
            return len(self.entries)
        return sum(1 for e in self.entries if e.get("mode") == mode)

    def remove(self, entry_id: str) -> bool:
        for i, entry in enumerate(self.entries):
            if entry.get("id") == entry_id:
                del self.entries[i]
                self.save()
                return True
        return False

    def clear(self, mode: str | None = None) -> int:
        if not mode or mode == "all":
            n = len(self.entries)
            self.entries = []
        else:
            keep = [e for e in self.entries if e.get("mode") != mode]
            n = len(self.entries) - len(keep)
            self.entries = keep
        self.save()
        return n

    def __len__(self) -> int:
        return len(self.entries)

    # ---------------------------------------------------------- 旧数据迁移

    def migrate_legacy(self, sources: dict[str, Path]) -> int:
        """把三个旧子项目的 hiscal.json 合并进来,返回导入条数。

        sources: {mode: 旧文件路径};已迁移过的来源会跳过(记录在文件里)。
        """
        added = 0
        seen = {self._signature(entry) for entry in self.entries}
        for mode, path in sources.items():
            path = Path(path)
            # 用"模块+固定文件名"作为迁移标记:即使 legacy 目录被移动,
            # 也不会重复导入同一份旧历史。
            key = f"legacy:{mode}:{path.name}"
            if key in self._migrated or not path.exists():
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError, UnicodeDecodeError):
                self._migrated.append(key)
                continue
            items = data if isinstance(data, list) else data.get("entries", [])
            for item in items[::-1]:          # 旧文件新的在前,反转后按时间追加
                entry = self._normalise(item)
                if entry is None:
                    continue
                entry["mode"] = mode
                if not entry.get("expr"):
                    entry["expr"] = entry_text(entry)
                if not entry.get("result"):
                    entry["result"] = entry_result(entry)
                signature = self._signature(entry)
                if signature in seen:
                    continue
                seen.add(signature)
                self.entries.append(entry)
                added += 1
            self._migrated.append(key)
        # 新数据统一按时间倒序(迁移进来的旧记录时间较早,会自动排在后面)
        self.entries.sort(key=lambda e: e.get("time", ""), reverse=True)
        del self.entries[MAX_ENTRIES:]
        if added:
            self.save()
        elif len(self._migrated):
            self.save()
        return added
