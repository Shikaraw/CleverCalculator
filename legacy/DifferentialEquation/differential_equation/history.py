"""历史记忆功能:把过往计算保存到 hiscal.json,支持搜索/清除/回填。"""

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
        self.load()

    def load(self) -> None:
        if not self.path.exists():
            self._entries = []
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self._entries = [
                e for e in data
                if isinstance(e, dict)
                and isinstance(e.get("expr"), str)
                and isinstance(e.get("result"), str)
                and isinstance(e.get("time"), str)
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

    def add(self, expr: str, result: str) -> None:
        entry = {
            "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "expr": expr,
            "result": result,
        }
        self._entries.insert(0, entry)
        if len(self._entries) > MAX_ENTRIES:
            self._entries = self._entries[:MAX_ENTRIES]
        self.save()

    def search(self, keyword: str = "") -> list[dict]:
        kw = keyword.strip().lower()
        if not kw:
            return list(self._entries)
        return [
            e for e in self._entries
            if kw in e["expr"].lower() or kw in e["result"].lower()
        ]

    def remove_at(self, index: int) -> None:
        if 0 <= index < len(self._entries):
            del self._entries[index]
            self.save()

    def clear(self) -> None:
        self._entries = []
        self.save()

    def __len__(self) -> int:
        return len(self._entries)
