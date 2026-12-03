"""在后台线程检查更新,避免网络请求阻塞界面或阻止程序退出。"""

from __future__ import annotations

import threading

from PySide6.QtCore import QObject, Signal

from ..core.updater import UpdateInfo, fetch_update_info


class UpdateSignals(QObject):
    checked = Signal(object, str)  # UpdateInfo | None, error


def start_update_check(callback, timeout: float = 6.0
                       ) -> tuple[UpdateSignals, threading.Thread]:
    signals = UpdateSignals()
    signals.checked.connect(callback)

    def work() -> None:
        try:
            info: UpdateInfo | None = fetch_update_info(timeout=timeout)
        except Exception as exc:  # noqa: BLE001
            signals.checked.emit(None, str(exc))
            return
        signals.checked.emit(info, "")

    thread = threading.Thread(target=work, name="update-check", daemon=True)
    thread.start()
    return signals, thread
