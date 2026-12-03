"""历史记忆功能:按"操作链"保存矩阵计算过程到 hiscal.json。

设计(与微积分计算器不同):
- 一次"清除"到下一次"清除"之间的所有操作属于同一条历史;
- 变换步骤用大箭头 →(箭头上标 ri↔rj / ri×k / ri+krj 等, i、j 为右下标);
- 加/减/数乘/乘法等基本运算用等号 =;
- 判断类步骤形如 A --(可逆?)--> 可逆, A ≅? B --> 等价;
- 回退不会删除已记录的步骤(回退也要正常记录);任意操作均可回退, 不限次数。
"""

from __future__ import annotations

import json
import time
from pathlib import Path

HISTORY_FILE = Path(__file__).resolve().parent.parent / "hiscal.json"
MAX_ENTRIES = 500


class HistoryManager:
    def __init__(self, path: Path | str | None = None):
        self.path = Path(path) if path else HISTORY_FILE
        self._entries: list[dict] = []
        self._current: dict | None = None
        self.load()

    # ------------------------------------------------------------ 持久化

    def load(self) -> None:
        if not self.path.exists():
            self._entries = []
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self._entries = [
                e for e in data
                if isinstance(e, dict)
                and isinstance(e.get("time"), str)
                and isinstance(e.get("steps"), list)
            ]
        except (json.JSONDecodeError, OSError, UnicodeDecodeError):
            self._entries = []

    def save(self) -> None:
        try:
            self.path.write_text(
                json.dumps(self._entries, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except OSError:
            pass  # 写失败不阻断使用

    # ------------------------------------------------------------ 当前条目

    def begin_entry(self, text: str) -> None:
        """开始一条新历史:记录初始输入(第一条 = 初始矩阵/表达式)。"""
        self._current = {
            "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "steps": [{"kind": "start", "text": text}],
        }

    def add_step(self, kind: str, **kw) -> None:
        """追加一个步骤到当前条目。

        kind:
          transform  -> label(变换标记, LaTeX), result(新矩阵文本)
          judge      -> label(判断标记, 如 "可逆?"/"\\cong ?"), result(结果文本)
          normal     -> text(表达式), result(结果文本)
        """
        if self._current is None:
            return
        step = {"kind": kind}
        step.update(kw)
        self._current["steps"].append(step)

    def current_steps(self) -> list[dict]:
        return self._current["steps"] if self._current else []

    def truncate_current(self, length: int) -> None:
        """把当前操作链截断到指定步骤数(回退操作时调用)。

        length=0 表示回退到首次操作之前(清空当前条目, 下次操作重新开始)。
        """
        if self._current is None:
            return
        if length <= 0:
            self._current = None
        else:
            self._current["steps"] = self._current["steps"][:length]

    def has_current(self) -> bool:
        return self._current is not None

    def finish_entry(self) -> None:
        """关闭当前条目并保存(点"清除"时调用),开始下一条。"""
        if self._current and len(self._current.get("steps", [])) > 1:
            self._entries.insert(0, self._current)
            if len(self._entries) > MAX_ENTRIES:
                self._entries = self._entries[:MAX_ENTRIES]
            self.save()
        self._current = None

    # ------------------------------------------------------------ 查询

    def search(self, keyword: str = "") -> list[dict]:
        kw = keyword.strip().lower()
        if not kw:
            return list(self._entries)
        out = []
        for e in self._entries:
            blob = " ".join(
                str(s.get("text", "")) + " " + str(s.get("label", "")) + " " +
                str(s.get("result", ""))
                for s in e.get("steps", [])
            ).lower()
            if kw in blob:
                out.append(e)
        return out

    def remove_at(self, index: int) -> None:
        if 0 <= index < len(self._entries):
            del self._entries[index]
            self.save()

    def clear(self) -> None:
        self._entries = []
        self.save()

    def __len__(self) -> int:
        return len(self._entries)
