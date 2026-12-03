"""页面运行上下文:把应用级对象(设置/历史/主题/后台执行器)注入各页面。"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from ..core.history import HistoryStore
from .async_runner import TaskRunner
from .theme import ThemeManager


@dataclass
class AppContext:
    app: QApplication
    settings: QSettings
    history: HistoryStore
    theme: ThemeManager
    runner: TaskRunner
