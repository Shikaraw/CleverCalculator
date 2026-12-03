"""页面基类:统一三个模块的骨架(标题 / 输入 / 预览 / 结果 / 键盘 / 侧栏)。

原三个主窗口各自实现了菜单、工具栏、输入区、结果双栏、键盘路由、
占位符窗、主题切换和关闭确认(约 560 + 840 + 630 行,大部分重复)。
现在这些只写一次,子类只声明:
- 侧栏按钮、键盘按键、右侧工具面板;
- 引擎调用(engine_compute)与结果落地(apply_result)。
"""

from __future__ import annotations

import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget,
)

from ...core.errors import CalcError, TooComplexError
from ..async_runner import TaskOutcome
from ..context import AppContext
from ..dialogs import PlaceholderDialog
from ..theme import MODULE_GLYPHS
from ..widgets import (
    ChainView, Keypad, KeySpec, PreviewBox, ResultPanel, Sidebar, caption,
    hint, make_icon,
)


class BasePage(QWidget):
    """所有计算页面的公共骨架。"""

    statusMessage = Signal(str)
    busyChanged = Signal(bool)
    historyChanged = Signal()

    mode = "calculus"
    module_title = "计算"
    module_subtitle = ""
    input_caption = "表达式"
    input_placeholder = "在此输入表达式,或使用下方键盘…"
    keypad_columns = 7
    sidebar_width = 150
    input_max_height = 92
    preview_height = 72

    def __init__(self, ctx: AppContext, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.colors = ctx.theme.colors
        self.answer: str = ""
        self._busy = False
        self._pending_rid: int | None = None
        self._started = 0.0
        self._current_raw = ""
        self._previews: list[PreviewBox] = []
        self._result_state = "normal"
        self.placeholder_dialog: PlaceholderDialog | None = None

        self._build()
        self.ctx.theme.changed.connect(self.on_theme_changed)
        self.ctx.runner.finished.connect(self._on_task_finished)

    # ============================================================== 构建

    def _build(self) -> None:
        self.setObjectName("page")
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(10)

        self.sidebar = self.build_sidebar()
        if self.sidebar is not None:
            root.addWidget(self.sidebar, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._center_scroll = scroll
        center = QWidget()
        self._center_layout = QVBoxLayout(center)
        self._center_layout.setContentsMargins(0, 0, 0, 0)
        self._center_layout.setSpacing(10)
        self._center_layout.addWidget(self.build_header())
        self._center_layout.addWidget(self.build_input_card())
        self.result = ResultPanel(self.colors)
        self.result.insertRequested.connect(self.insert_result)
        self.result.statusMessage.connect(self.statusMessage.emit)
        self._center_layout.addWidget(self.result, 1)
        self._center_layout.addWidget(self.build_keypad_card())
        scroll.setWidget(center)
        root.addWidget(scroll, 1)

        toolbox = self.build_toolbox()
        if toolbox is not None:
            root.addWidget(toolbox, 0)

        self.update_preview()

    def build_header(self) -> QWidget:
        header = QWidget()
        header.setObjectName("headerCard")
        row = QHBoxLayout(header)
        row.setContentsMargins(4, 0, 4, 2)
        row.setSpacing(10)
        self._icon_label = QLabel()
        self._icon_label.setFixedSize(38, 38)
        row.addWidget(self._icon_label)
        text_box = QVBoxLayout()
        text_box.setSpacing(1)
        title = QLabel(self.module_title)
        title.setObjectName("moduleTitle")
        subtitle = QLabel(self.module_subtitle)
        subtitle.setObjectName("moduleSubtitle")
        subtitle.setWordWrap(True)
        text_box.addWidget(title)
        text_box.addWidget(subtitle)
        row.addLayout(text_box, 1)
        for action in self.build_header_actions():
            row.addWidget(action)
        self._refresh_icon()
        return header

    def build_input_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 10, 14, 11)
        layout.setSpacing(7)
        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(caption(self.input_caption))
        self._input_meta = QLabel("")
        self._input_meta.setObjectName("hintLabel")
        top.addStretch(1)
        top.addWidget(self._input_meta)
        layout.addLayout(top)
        for widget in self.build_input_prefix():
            layout.addWidget(widget)
        from ..widgets import MathInput
        self.input = MathInput(self.colors, placeholder_text=self.input_placeholder)
        self.input.setMinimumHeight(76)
        self.input.setMaximumHeight(self.input_max_height)
        self.input.placeholderClicked.connect(self._on_placeholder_clicked)
        self.input.tabPressed.connect(lambda: self.open_placeholder())
        self.input.returnPressed.connect(self.press_enter)
        self.input.escapePressed.connect(self._on_escape)
        self.input.textChanged.connect(self._on_text_changed)
        layout.addWidget(self.input)
        for widget in self.build_input_extras():
            layout.addWidget(widget)
        return card

    def build_keypad_card(self) -> QWidget:
        wrapper = QWidget()
        layout = QVBoxLayout(wrapper)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        row = QHBoxLayout()
        row.addWidget(caption("键盘"))
        row.addStretch(1)
        row.addWidget(hint("回车计算 · 点击高亮方块填写参数"))
        layout.addLayout(row)
        self.keypad = Keypad(self.ctx.theme, columns=self.keypad_columns)
        self.build_keypad(self.keypad)
        layout.addWidget(self.keypad)
        return wrapper

    def build_header_actions(self) -> list[QWidget]:
        return []

    def build_sidebar(self) -> Sidebar | None:
        return None

    def build_toolbox(self) -> QWidget | None:
        return None

    def build_input_prefix(self) -> list[QWidget]:
        return []

    def build_input_extras(self) -> list[QWidget]:
        preview = PreviewBox(self.colors, height=self.preview_height)
        self._previews.append(preview)
        return [preview]

    def build_keypad(self, keypad: Keypad) -> None:
        raise NotImplementedError

    # ============================================================== 输入路由

    def placeholder_open(self) -> bool:
        return (self.placeholder_dialog is not None
                and self.placeholder_dialog.is_open())

    def type_text(self, text: str) -> None:
        if self.placeholder_open():
            self.placeholder_dialog.insert(text)
        else:
            self.input.insert_plain(text)

    def type_pair(self, open_ch: str, close_ch: str) -> None:
        if self.placeholder_open():
            self.placeholder_dialog.insert(open_ch + close_ch)
        else:
            self.input.insert_pair(open_ch, close_ch)

    def type_func(self, name: str) -> None:
        if self.placeholder_open():
            self.placeholder_dialog.insert(name + "()")
        else:
            self.input.insert_func(name)

    def wrap_selection(self, prefix: str, suffix: str) -> None:
        if self.placeholder_open():
            self.placeholder_dialog.wrap(prefix, suffix)
        else:
            self.input.wrap_all(prefix, suffix)

    def backspace(self) -> None:
        if self.placeholder_open():
            self.placeholder_dialog.backspace()
            return
        cursor = self.input.textCursor()
        cursor.deletePreviousChar()
        self.input.setTextCursor(cursor)
        self.input.setFocus()

    def clear_input(self) -> None:
        if self.placeholder_open():
            self.placeholder_dialog.clear_active()
            return
        self.on_before_clear()
        self.input.clear()
        self.result.clear()
        self._result_state = "normal"
        self.update_preview()
        self.on_after_clear()
        self.input.setFocus()
        self.set_status("已清空输入")

    def insert_ans(self) -> None:
        if not self.answer:
            self.set_status("暂无上一次结果")
            return
        self.type_text(self.answer)
        self.set_status("已插入上一次的结果")

    def insert_result(self) -> None:
        text = self.result.insert_text()
        if not text:
            self.set_status("这个结果不能作为输入(判断/说明类结果)")
            return
        if self.placeholder_open():
            self.placeholder_dialog.insert(text)
        else:
            self.input.insert_plain(text)
        self.set_status("结果已插入输入框")

    def press_enter(self) -> None:
        if self.placeholder_open():
            self.placeholder_dialog.commit_all()
        else:
            self.calculate()

    def _on_escape(self) -> None:
        if self.placeholder_open():
            self.placeholder_dialog.hide()
            self.input.setFocus()

    def _on_text_changed(self) -> None:
        self.update_preview()
        length = len(self.input.toPlainText())
        self._input_meta.setText(f"{length} 字符" if length else "空")

    # ============================================================== 占位符

    def _on_placeholder_clicked(self, pid: int, _name: str) -> None:
        self.open_placeholder(focus_pid=pid)

    def open_placeholder(self, focus_pid: int | None = None) -> None:
        placeholders = [(p[0], p[1]) for p in self.input.scan_placeholders()]
        if not placeholders:
            return
        if self.placeholder_dialog is None:
            self.placeholder_dialog = PlaceholderDialog(self.colors, self)
            self.placeholder_dialog.committed.connect(self._apply_placeholders)
        initial: dict[int, str] = {}
        for pid, _name, edit in self.placeholder_dialog.rows:
            if edit.text().strip():
                initial[pid] = edit.text()
        self.placeholder_dialog.open_for(placeholders, focus_pid=focus_pid,
                                         initial=initial)

    def _apply_placeholders(self, items: list[tuple[int, str]]) -> None:
        for pid, text in items:
            self.input.replace_placeholder(pid, text)
        self.update_preview()
        remaining = self.input.scan_placeholders()
        if remaining:
            if self.placeholder_dialog is not None:
                self.placeholder_dialog.open_for(
                    [(p[0], p[1]) for p in remaining],
                    focus_pid=remaining[0][0])
        else:
            if self.placeholder_dialog is not None:
                self.placeholder_dialog.hide()
            self.input.setFocus()
        self.set_status(f"已填写 {len(items)} 项")

    # ============================================================== 计算

    def engine_compute(self, raw: str):
        """子类实现:调用对应引擎,返回结果对象。"""
        raise NotImplementedError

    def apply_result(self, value, elapsed: float) -> None:
        """子类实现:把引擎结果写入界面/历史。"""
        raise NotImplementedError

    def busy_text(self) -> str:
        return "计算中…"

    def validate_input(self, raw: str) -> str | None:
        if not raw:
            self.show_error("请先输入表达式")
            return None
        unfinished = self.input.unfinished_placeholders()
        if unfinished:
            names = "、".join(unfinished[:3])
            if len(unfinished) > 3:
                names += " 等"
            self.show_error(f"还有 {len(unfinished)} 项未填写:{names}。"
                            f"点击高亮方块填写,或按 Tab 打开填写窗。")
            self.open_placeholder()
            return None
        return raw

    def calculate(self) -> None:
        if self._busy:
            self.set_status("正在计算,请稍候…")
            return
        raw = self.validate_input(self.input.toPlainText().strip())
        if raw is None:
            return
        self._current_raw = raw
        self._submit(raw)

    def run_expression(self, expr: str) -> None:
        """对指定表达式执行计算(矩阵工具按钮用,不修改输入框)。"""
        if self._busy:
            self.set_status("正在计算,请稍候…")
            return
        if self.input.unfinished_placeholders():
            self.show_error("请先填完当前矩阵的所有元素,再执行操作。")
            self.open_placeholder()
            return
        self._current_raw = expr
        self._submit(expr)

    def _submit(self, raw: str) -> None:
        self._started = time.perf_counter()
        self._set_busy(True)
        self.result.set_busy(self.busy_text())
        self._pending_rid = self.ctx.runner.submit(lambda: self.engine_compute(raw))
        self.set_status(f"{self.busy_text()} 正在处理 {raw[:28]}")

    def _on_task_finished(self, request_id: int, outcome: TaskOutcome) -> None:
        if request_id != self._pending_rid:
            return
        self._pending_rid = None
        self._set_busy(False)
        elapsed = time.perf_counter() - self._started
        if not outcome.ok:
            self._show_outcome_error(outcome)
            return
        self.apply_result(outcome.value, elapsed)

    def compute_now(self) -> object | None:
        """同步计算(测试与需要立即结果的场景)。"""
        raw = self.validate_input(self.input.toPlainText().strip())
        if raw is None:
            return None
        return self.run_expression_now(raw)

    def run_expression_now(self, raw: str) -> object | None:
        self._current_raw = raw
        self._started = time.perf_counter()
        try:
            value = self.engine_compute(raw)
        except CalcError as exc:
            self.show_error(str(exc))
            return None
        except TooComplexError:
            self.show_error("表达式过于复杂, 无法求出!")
            return None
        except Exception as exc:  # noqa: BLE001
            self.show_error(f"计算出错:{type(exc).__name__}: {exc}")
            return None
        self.apply_result(value, time.perf_counter() - self._started)
        return value

    def _show_outcome_error(self, outcome: TaskOutcome) -> None:
        if outcome.kind == "calc":
            self.show_error(str(outcome.error))
        elif outcome.kind == "complex":
            self.show_error(outcome.error)
        else:
            self.show_error(f"计算出错:{outcome.error}")

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.busyChanged.emit(busy)

    def show_error(self, message: str) -> None:
        self.result.show_error(message)
        self._result_state = "error"
        self.set_status(message)
        self.historyChanged.emit()

    def set_status(self, message: str) -> None:
        self.statusMessage.emit(message)

    # ============================================================== 显示/主题

    def update_preview(self) -> None:
        text = self.input.rich_text() if hasattr(self, "input") else ""
        for preview in self._previews:
            preview.set_text(text)

    def _refresh_icon(self) -> None:
        accent = self.colors.get("accent", "#5566f0")
        icon = make_icon(MODULE_GLYPHS.get(self.mode, "="), accent, "white",
                         64, 0.44)
        if hasattr(self, "_icon_label"):
            self._icon_label.setPixmap(icon.pixmap(38, 38))

    def on_theme_changed(self) -> None:
        self.colors = self.ctx.theme.colors
        self.input.refresh_placeholder_style(self.colors)
        for preview in self._previews:
            preview.refresh_theme(self.colors)
        self.result.refresh_theme(self.colors)
        if self.placeholder_dialog is not None:
            self.placeholder_dialog.refresh_colors(self.colors)
        self._refresh_icon()
        self.on_theme_changed_extra()

    def on_theme_changed_extra(self) -> None:
        pass

    # ============================================================== 钩子

    def on_before_clear(self) -> None:
        pass

    def on_after_clear(self) -> None:
        pass

    def menu_state(self) -> dict[str, bool]:
        """主窗口据此启用/禁用 绘图、条件、求导 等菜单项。"""
        return {"plot": False, "conditions": False, "derivative": False}

    def focus_input(self) -> None:
        self.input.setFocus()

    def dispose(self) -> None:
        pass


# 说明:KeySpec / ChainView 在子类中使用,这里显式导出,便于 from base import *
__all__ = ["BasePage", "KeySpec", "ChainView", "Sidebar"]
