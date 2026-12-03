"""后台计算执行器:把 SymPy 计算放到守护线程,避免界面冻结。

长积分/高阶方程可能耗时数秒,原来三个计算器都在 UI 线程里同步计算,
点击回车后整个窗口无响应。这里用一个轻量线程 + Qt 信号回传结果,
页面在等待时显示"计算中…"并禁用重复提交。
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Callable

from PySide6.QtCore import QObject, Signal

from ..core.errors import CalcError, TooComplexError


@dataclass
class TaskOutcome:
    """一次后台计算的结果。"""

    ok: bool
    value: object = None
    error: str = ""
    kind: str = ""          # calc / complex / other


class TaskRunner(QObject):
    """提交函数并在后台线程执行;finished(请求号, TaskOutcome) 回主线程。"""

    finished = Signal(int, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._seq = 0
        self._lock = threading.Lock()

    def submit(self, fn: Callable[[], object]) -> int:
        with self._lock:
            self._seq += 1
            request_id = self._seq
        thread = threading.Thread(target=self._run, args=(request_id, fn),
                                  name=f"calc-{request_id}", daemon=True)
        thread.start()
        return request_id

    def _run(self, request_id: int, fn: Callable[[], object]) -> None:
        try:
            value = fn()
            outcome = TaskOutcome(True, value)
        except CalcError as exc:
            outcome = TaskOutcome(False, None, str(exc), "calc")
        except TooComplexError:
            outcome = TaskOutcome(False, None, "表达式过于复杂, 无法求出!", "complex")
        except BaseException as exc:  # noqa: BLE001 - 兜底,避免线程崩溃无提示
            outcome = TaskOutcome(False, None, f"{type(exc).__name__}: {exc}", "other")
        try:
            self.finished.emit(request_id, outcome)
        except RuntimeError:
            pass  # 窗口已销毁,忽略
