"""统一对话框:占位符填写、历史记录、帮助、求解条件、求导/矩阵参数。

合并过程中对交互做了几处统一:
- 占位符窗一次列出**所有**未填写项(矩阵会显示"第 1 行 第 2 列"),回车逐个跳转,
  并带一个实时手写预览 —— 原来微积分/矩阵一次只能填一个、微分方程没有预览;
- 历史窗统一显示三个模块的记录,可按模块筛选,选中即可回填或重算;
- 帮助窗用选项卡组织三个模块 + 快捷键,内容与当前功能一致。
"""

from __future__ import annotations

import re

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QFrame, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
    QPushButton, QScrollArea, QSpinBox, QTableWidget, QTableWidgetItem,
    QTabWidget, QTextBrowser, QVBoxLayout, QWidget,
)

from .. import __app_title__, __version__
from ..core.display import parse_calculus, parse_ode
from ..core.history import (
    MODE_LABELS, HistoryStore, default_history_path, entry_final_text,
    entry_result, entry_summary, entry_text,
)
from .icons import app_icon
from .mathtex import MathPreview
from .widgets import hint, hsep

# 占位符名字 -> 填写示例
_EXAMPLES = {
    "被积函数": "x**2 + sin(x)",
    "积分变量": "x",
    "积分变量1": "x",
    "积分变量2": "y",
    "积分变量3": "z",
    "积分下限": "0",
    "积分上限": "pi",
    "下限1": "0",
    "上限1": "1",
    "下限2": "0",
    "上限2": "x",
    "下限3": "0",
    "上限3": "y",
    "真数": "8",
    "底数": "2",
    "函数表达式": "x**3 + sin(x)",
    "求导变量": "x",
    "求导阶数": "2",
    "阶数": "3",
    "f(u)": "u**2+1 (u=y/x)",
    "分子(ax+by+c)": "2*x+y-1",
    "分母(a1x+b1y+c1)": "x-2*y+1",
    "P(x)": "2*x 或 1/x",
    "Q(x)": "sin(x) 或 x**2",
    "n": "3 或 -1/2",
    "f(x)": "exp(2*x) 或 x**2+1",
    "p": "3 (常数)",
    "q": "2 (常数)",
    "λ": "2 (常数)",
    "Pm(x)": "x**2+1 (多项式)",
    "Pl(x)": "x (多项式)",
    "Qn(x)": "1 (多项式)",
    "w": "1 (常数)",
}

_CELL_RE = re.compile(r"^(\d+),(\d+)$")


def _friendly_name(name: str) -> str:
    match = _CELL_RE.match(name)
    if match:
        return f"第 {match.group(1)} 行 · 第 {match.group(2)} 列"
    return name


def _example_for(name: str) -> str:
    if _CELL_RE.match(name):
        return "数字或分数,如 1、-2、1/3"
    if re.fullmatch(r"p\d+", name):
        return "常数,如 3"
    return _EXAMPLES.get(name, "输入一个数学表达式")


def _ok_cancel(ok_text: str = "确定", cancel_text: str = "取消") -> QDialogButtonBox:
    """Qt 默认按钮是英文;统一成中文,避免界面中英混杂。"""
    box = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    box.button(QDialogButtonBox.StandardButton.Ok).setText(ok_text)
    box.button(QDialogButtonBox.StandardButton.Cancel).setText(cancel_text)
    return box


def _info(parent, text: str, title: str = "提示") -> None:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setIcon(QMessageBox.Icon.Information)
    box.setText(text)
    box.setStandardButtons(QMessageBox.StandardButton.Ok)
    box.button(QMessageBox.StandardButton.Ok).setText("知道了")
    box.exec()


def _confirm(parent, title: str, text: str, ok_text: str = "清空") -> bool:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setIcon(QMessageBox.Icon.Question)
    box.setText(text)
    box.setStandardButtons(
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
    box.setDefaultButton(QMessageBox.StandardButton.No)
    box.button(QMessageBox.StandardButton.Yes).setText(ok_text)
    box.button(QMessageBox.StandardButton.No).setText("取消")
    return box.exec() == QMessageBox.StandardButton.Yes


# ---------------------------------------------------------------- 占位符填写

class PlaceholderDialog(QDialog):
    """非模态填写窗:列出全部占位符,回车逐个填完。"""

    committed = Signal(list)          # [(pid, 文本), ...]

    def __init__(self, colors: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("填写参数")
        self.setWindowFlag(Qt.WindowType.Tool, True)
        self.setModal(False)
        self.setMinimumWidth(500)
        self._colors = colors
        self.rows: list[tuple[int, str, QLineEdit]] = []
        self._active_pid: int | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(9)
        self.tip = QLabel("填写参数")
        self.tip.setObjectName("titleLabel")
        layout.addWidget(self.tip)
        self._sub = hint("点击「确定」或按回车提交;留空的项目会保留为可点击的输入框。")
        layout.addWidget(self._sub)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setMinimumHeight(90)
        self._scroll.setMaximumHeight(300)
        self._body: QWidget | None = None
        layout.addWidget(self._scroll)

        preview_frame = QFrame()
        preview_frame.setObjectName("previewBox")
        preview_frame.setFixedHeight(100)
        preview_layout = QVBoxLayout(preview_frame)
        preview_layout.setContentsMargins(10, 5, 10, 6)
        preview_layout.setSpacing(0)
        preview_caption = QLabel("当前项 · 手写格式")
        preview_caption.setObjectName("previewCaption")
        preview_layout.addWidget(preview_caption)
        self.preview = MathPreview(colors, fixed_text_color="#f2f4ff")
        self.preview.setMinimumHeight(58)
        self.preview.setMaximumHeight(66)
        self.preview.flush()
        preview_layout.addWidget(self.preview)
        layout.addWidget(preview_frame)

        self._hint = QLabel("")
        self._hint.setObjectName("hintLabel")
        self._hint.setWordWrap(True)
        layout.addWidget(self._hint)

        buttons = QHBoxLayout()
        self._counter = QLabel("")
        self._counter.setObjectName("hintLabel")
        buttons.addWidget(self._counter)
        buttons.addStretch(1)
        cancel = QPushButton("取消 (Esc)")
        cancel.setObjectName("fnBtn")
        cancel.clicked.connect(self.hide)
        ok = QPushButton("确定 (Enter)")
        ok.setObjectName("accentBtn")
        ok.clicked.connect(self.commit_all)
        buttons.addWidget(cancel)
        buttons.addWidget(ok)
        layout.addLayout(buttons)

    # ---------------------------------------------------------- 打开

    def open_for(self, placeholders: list[tuple[int, str]],
                 focus_pid: int | None = None,
                 initial: dict[int, str] | None = None) -> None:
        """重建所有输入行;placeholders: [(pid, 名字), ...]。"""
        self._rebuild(placeholders, initial or {})
        self.tip.setText("填写参数" if len(placeholders) > 1 else
                         f"填写「{_friendly_name(placeholders[0][1])}」"
                         if placeholders else "填写参数")
        self.show()
        self.raise_()
        self.activateWindow()
        target = None
        for pid, _name, edit in self.rows:
            if focus_pid is not None and pid == focus_pid:
                target = edit
                break
        if target is None:
            target = next((edit for _p, _n, edit in self.rows
                           if not edit.text().strip()), None)
        if target is None and self.rows:
            target = self.rows[0][2]
        if target is not None:
            target.setFocus()
            target.selectAll()
            for pid, _name, edit in self.rows:
                if edit is target:
                    self._active_pid = pid
                    self.preview.set_expression(target.text())
                    break
        self.adjustSize()
        self._update_counter()

    def _rebuild(self, placeholders: list[tuple[int, str]],
                 initial: dict[int, str]) -> None:
        body = QWidget()
        form = QVBoxLayout(body)
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(6)
        self.rows = []
        for pid, name in placeholders:
            row = QHBoxLayout()
            row.setSpacing(8)
            label = QLabel(_friendly_name(name))
            label.setObjectName("caption")
            label.setMinimumWidth(130)
            edit = QLineEdit(initial.get(pid, ""))
            edit.setObjectName("inputEdit")
            edit.setPlaceholderText(_example_for(name))
            edit.returnPressed.connect(lambda e=edit: self._enter(e))
            edit.textChanged.connect(lambda _t, e=edit: self._on_edit_changed(e))
            edit.installEventFilter(self)
            row.addWidget(label)
            row.addWidget(edit, 1)
            form.addLayout(row)
            self.rows.append((pid, name, edit))
        form.addStretch(1)
        self._scroll.setWidget(body)
        self._body = body

    # ---------------------------------------------------------- 键盘路由

    def insert(self, text: str) -> None:
        edit = self._active_edit()
        if edit is not None:
            edit.insert(text)
            edit.setFocus()

    def wrap(self, prefix: str, suffix: str) -> None:
        edit = self._active_edit()
        if edit is not None:
            edit.setText(prefix + edit.text() + suffix)
            edit.setFocus()

    def backspace(self) -> None:
        edit = self._active_edit()
        if edit is not None:
            edit.backspace()
            edit.setFocus()

    def clear_active(self) -> None:
        edit = self._active_edit()
        if edit is not None:
            edit.clear()
            edit.setFocus()

    def focus_next_empty(self) -> None:
        for _pid, _name, edit in self.rows:
            if not edit.text().strip():
                edit.setFocus()
                edit.selectAll()
                return

    # ---------------------------------------------------------- 提交

    def _enter(self, edit: QLineEdit) -> None:
        if not edit.text().strip():
            self._flash("这一项还没有填写")
            return
        remaining = [e for _p, _n, e in self.rows if not e.text().strip()]
        if remaining:
            remaining[0].setFocus()
            remaining[0].selectAll()
            self._update_counter()
        else:
            self.commit_all()

    def commit_all(self) -> None:
        items: list[tuple[int, str]] = []
        missing: list[str] = []
        for pid, name, edit in self.rows:
            text = edit.text().strip()
            if text:
                items.append((pid, text))
            else:
                missing.append(_friendly_name(name))
        if not items:
            self._flash("请至少填写一项,或点击「取消」关闭")
            return
        self.committed.emit(items)
        if missing:
            self._hint.setText("还有未填写项(保留为可点击的输入框): " +
                               "、".join(missing[:4]))
        else:
            self.hide()

    def _flash(self, message: str) -> None:
        self._hint.setText(message)
        edit = self._active_edit()
        if edit is not None:
            edit.setStyleSheet(
                f"border: 2px solid {self._colors.get('error', '#d64545')};")
            QTimer.singleShot(1300, lambda e=edit: e.setStyleSheet(""))

    # ---------------------------------------------------------- 状态

    def refresh_colors(self, colors: dict) -> None:
        self._colors = colors
        self.preview.refresh_style(colors)

    def is_open(self) -> bool:
        return self.isVisible()

    def _active_edit(self) -> QLineEdit | None:
        if self._active_pid is not None:
            for pid, _name, edit in self.rows:
                if pid == self._active_pid:
                    return edit
        return self.rows[0][2] if self.rows else None

    def _active_name(self) -> str:
        for pid, name, _edit in self.rows:
            if pid == self._active_pid:
                return name
        return ""

    def _on_edit_changed(self, edit: QLineEdit) -> None:
        if edit is self._active_edit() or self._active_pid is None:
            self.preview.set_expression(edit.text())
        self._update_counter()

    def _update_counter(self) -> None:
        total = len(self.rows)
        filled = sum(1 for _p, _n, e in self.rows if e.text().strip())
        self._counter.setText(f"已填写 {filled} / {total}")

    def eventFilter(self, obj, event):  # noqa: N802
        if event.type() == event.Type.FocusIn and isinstance(obj, QLineEdit):
            for pid, _name, edit in self.rows:
                if edit is obj:
                    self._active_pid = pid
                    self.preview.set_expression(edit.text())
                    break
        return super().eventFilter(obj, event)

    def closeEvent(self, event):  # noqa: N802
        self.hide()
        event.ignore()


# ---------------------------------------------------------------- 历史记录

class HistoryDialog(QDialog):
    """三个模块共用的历史记录窗口。"""

    fillRequested = Signal(str, str)      # (文本, 模块)
    recalcRequested = Signal(str, str)    # (表达式, 模块)

    def __init__(self, history: HistoryStore, colors: dict, parent=None,
                 current_mode: str = "calculus"):
        super().__init__(parent)
        self.history = history
        self._colors = colors
        self._current_mode = current_mode
        self._rows: list[dict] = []
        self.setWindowTitle("历史记录")
        self.resize(980, 620)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(9)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.search_edit = QLineEdit()
        self.search_edit.setObjectName("inputEdit")
        self.search_edit.setPlaceholderText("搜索表达式、结果或变换标记…")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self.refresh)
        top.addWidget(self.search_edit, 1)
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("全部模块", "all")
        for mode, label in MODE_LABELS.items():
            self.mode_combo.addItem(label, mode)
        self.mode_combo.currentIndexChanged.connect(self.refresh)
        top.addWidget(self.mode_combo)
        layout.addLayout(top)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["时间", "模块", "输入", "结果"])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.table.doubleClicked.connect(lambda *_: self._fill_selected())
        self.table.itemSelectionChanged.connect(self._update_preview)
        layout.addWidget(self.table, 1)

        preview_frame = QFrame()
        preview_frame.setObjectName("previewBox")
        preview_layout = QHBoxLayout(preview_frame)
        preview_layout.setContentsMargins(10, 6, 10, 6)
        preview_layout.setSpacing(10)
        preview_caption = QLabel("手写记录")
        preview_caption.setObjectName("previewCaption")
        preview_layout.addWidget(preview_caption)
        self.preview = MathPreview(colors, fixed_text_color="#f2f4ff")
        self.preview.setMinimumHeight(72)
        preview_layout.addWidget(self.preview, 1)
        layout.addWidget(preview_frame, 0)

        footer = QHBoxLayout()
        self.count_label = QLabel("")
        self.count_label.setObjectName("hintLabel")
        footer.addWidget(self.count_label)
        footer.addStretch(1)
        path_label = QLabel(f"存储位置:{history.path}")
        path_label.setObjectName("hintLabel")
        path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        footer.addWidget(path_label)
        layout.addLayout(footer)

        buttons = QHBoxLayout()
        self.fill_btn = QPushButton("回填到输入框")
        self.fill_btn.setObjectName("accentBtn")
        self.fill_btn.clicked.connect(self._fill_selected)
        self.recalc_btn = QPushButton("重新计算")
        self.recalc_btn.setObjectName("fnBtn")
        self.recalc_btn.clicked.connect(self._recalc_selected)
        self.delete_btn = QPushButton("删除选中")
        self.delete_btn.setObjectName("fnBtn")
        self.delete_btn.clicked.connect(self._delete_selected)
        self.clear_btn = QPushButton("清空全部")
        self.clear_btn.setObjectName("dangerBtn")
        self.clear_btn.clicked.connect(self._clear_all)
        close_btn = QPushButton("关闭")
        close_btn.setObjectName("fnBtn")
        close_btn.clicked.connect(self.accept)
        buttons.addWidget(self.fill_btn)
        buttons.addWidget(self.recalc_btn)
        buttons.addWidget(self.delete_btn)
        buttons.addWidget(self.clear_btn)
        buttons.addStretch(1)
        buttons.addWidget(close_btn)
        layout.addLayout(buttons)

        index = self.mode_combo.findData(current_mode)
        if index > 0:
            self.mode_combo.setCurrentIndex(index)
        self.refresh()

    # ---------------------------------------------------------- 数据

    def _mode(self) -> str:
        return str(self.mode_combo.currentData() or "all")

    def refresh(self) -> None:
        rows = self.history.search(self.search_edit.text(), self._mode())
        self._rows = rows
        self.table.setRowCount(len(rows))
        for r, entry in enumerate(rows):
            mode = entry.get("mode", "calculus")
            time_item = QTableWidgetItem(str(entry.get("time", "")))
            mode_item = QTableWidgetItem(MODE_LABELS.get(mode, mode))
            source = entry_summary(entry) if entry.get("steps") else entry_text(entry)
            result = entry_result(entry).replace("\n", "  ")
            self.table.setItem(r, 0, time_item)
            self.table.setItem(r, 1, mode_item)
            self.table.setItem(r, 2, QTableWidgetItem(source))
            self.table.setItem(r, 3, QTableWidgetItem(result))
            self.table.setRowHeight(r, 32)
        self.count_label.setText(f"共 {len(rows)} 条记录(全部 {len(self.history)} 条)")
        if rows:
            self.table.selectRow(0)
        else:
            self.preview.set_expression("")
        self._update_buttons()

    def _selected_entry(self) -> dict | None:
        selected = self.table.selectionModel().selectedRows()
        if not selected:
            return None
        row = selected[0].row()
        if 0 <= row < len(self._rows):
            return self._rows[row]
        return None

    def _update_buttons(self) -> None:
        entry = self._selected_entry()
        self.fill_btn.setEnabled(entry is not None)
        self.delete_btn.setEnabled(entry is not None)
        mode = (entry or {}).get("mode", "")
        self.recalc_btn.setEnabled(entry is not None and mode in ("calculus", "ode"))

    def _update_preview(self) -> None:
        entry = self._selected_entry()
        self._update_buttons()
        if entry is None:
            self.preview.set_expression("")
            return
        steps = entry.get("steps") or []
        if steps:
            self.preview.set_chain(steps)
        else:
            result = entry_result(entry)
            mode = str(entry.get("mode", "calculus"))
            math_text = result
            if mode == "matrix":
                # 矩阵历史存的是文本,没有 CalcResult;去掉 "结果 =" 前缀,
                # 矩阵/标量/判断文本都能交给 MathPreview 显示
                if result.startswith("结果 ="):
                    math_text = result[len("结果 ="):].strip()
            else:
                try:
                    parser = {"calculus": parse_calculus,
                              "ode": parse_ode}.get(mode)
                    display = parser(result) if parser else None
                    math_text = (display.math or display.text) if display else result
                except Exception:  # noqa: BLE001
                    math_text = result
            self.preview.set_expression(math_text)
        # 选中即渲染,避免预览区短暂空白
        self.preview.flush()

    # ---------------------------------------------------------- 操作

    def _fill_selected(self) -> None:
        entry = self._selected_entry()
        if entry is None:
            _info(self, "请先选择一条记录。")
            return
        text = entry_final_text(entry) if entry.get("steps") else entry_text(entry)
        if not text.strip():
            return
        self.fillRequested.emit(text, str(entry.get("mode", "calculus")))
        self.accept()

    def _recalc_selected(self) -> None:
        entry = self._selected_entry()
        if entry is None:
            return
        self.recalcRequested.emit(entry_text(entry), str(entry.get("mode", "calculus")))
        self.accept()

    def _delete_selected(self) -> None:
        selected = self.table.selectionModel().selectedRows()
        if not selected:
            _info(self, "请先选择一条记录。")
            return
        entry = self._selected_entry()
        if entry is None:
            return
        self.history.remove(str(entry.get("id", "")))
        self.refresh()

    def _clear_all(self) -> None:
        if not self.history.entries:
            return
        if _confirm(self, "确认清空",
                    "真的要清空全部历史记录吗?此操作无法撤销。"):
            self.history.clear()
            self.refresh()

    def refresh_theme(self, colors: dict) -> None:
        self._colors = colors
        self.preview.refresh_style(colors)


# ---------------------------------------------------------------- 求解条件

class ConditionsDialog(QDialog):
    """初值/边值条件:添加 / 删除 / 清空。"""

    _PATTERNS = (
        re.compile(r"^\s*([A-Za-z]'*)\s*\|\s*([A-Za-z]\w*)\s*=\s*(.+?)\s*=\s*(.+?)\s*$"),
        re.compile(r"^\s*([A-Za-z]'*)\s*\(([^()]+)\)\s*=\s*(.+?)\s*$"),
    )

    def __init__(self, conditions: list[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle("求解条件")
        self.setModal(True)
        self.resize(560, 440)
        self._conditions = list(conditions)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(9)
        layout.addWidget(hint(
            "输入初值/边值条件,格式 y'|x=0=1(也可写 y'(0)=1)。\n"
            "不添加条件求通解;添加条件求特解,条件个数少于阶数时保留未定常数。"))
        add_row = QHBoxLayout()
        self.add_edit = QLineEdit()
        self.add_edit.setObjectName("inputEdit")
        self.add_edit.setPlaceholderText("例如 y'|x=0=1 或 y|x=1=2")
        self.add_edit.returnPressed.connect(self._add)
        add_row.addWidget(self.add_edit, 1)
        add_btn = QPushButton("添加")
        add_btn.setObjectName("accentBtn")
        add_btn.clicked.connect(self._add)
        add_row.addWidget(add_btn)
        layout.addLayout(add_row)
        self._hint = QLabel("")
        self._hint.setObjectName("hintLabel")
        layout.addWidget(self._hint)

        self.listw = QListWidget()
        self.listw.setObjectName("plainList")
        layout.addWidget(self.listw, 1)

        buttons = QHBoxLayout()
        delete_btn = QPushButton("删除选中")
        delete_btn.setObjectName("fnBtn")
        delete_btn.clicked.connect(self._delete)
        clear_btn = QPushButton("清空全部")
        clear_btn.setObjectName("dangerBtn")
        clear_btn.clicked.connect(self._clear)
        buttons.addWidget(delete_btn)
        buttons.addWidget(clear_btn)
        buttons.addStretch(1)
        cancel_btn = QPushButton("取消")
        cancel_btn.setObjectName("fnBtn")
        cancel_btn.clicked.connect(self.reject)
        ok_btn = QPushButton("确定")
        ok_btn.setObjectName("accentBtn")
        ok_btn.clicked.connect(self.accept)
        buttons.addWidget(cancel_btn)
        buttons.addWidget(ok_btn)
        layout.addLayout(buttons)
        self._refresh()

    def _valid(self, text: str) -> bool:
        return any(pattern.match(text) for pattern in self._PATTERNS)

    def _add(self) -> None:
        text = self.add_edit.text().strip()
        if not text:
            self._hint.setText("请先输入条件")
            return
        if not self._valid(text):
            self._hint.setText("格式不正确,应为 y'|x=0=1 或 y'(0)=1")
            return
        if text in self._conditions:
            self._hint.setText("该条件已存在")
            return
        self._conditions.append(text)
        self.add_edit.clear()
        self._hint.setText(f"已添加:{text}")
        self._refresh()

    def accept(self) -> None:
        """允许用户输入后直接点"确定",不必先点"添加"。"""
        pending = self.add_edit.text().strip()
        if pending:
            before = len(self._conditions)
            self._add()
            if len(self._conditions) == before and pending not in self._conditions:
                return
        super().accept()

    def _delete(self) -> None:
        row = self.listw.currentRow()
        if row < 0:
            self._hint.setText("请先选择一条条件")
            return
        del self._conditions[row]
        self._refresh()

    def _clear(self) -> None:
        if not self._conditions:
            return
        if _confirm(self, "确认", "清空全部求解条件?", "清空"):
            self._conditions = []
            self._refresh()

    def _refresh(self) -> None:
        self.listw.clear()
        for cond in self._conditions:
            item = QListWidgetItem(_friendly_condition(cond))
            item.setToolTip(cond)
            self.listw.addItem(item)
        if not self._hint.text().startswith("已添加"):
            self._hint.setText(f"当前共 {len(self._conditions)} 个条件")

    def conditions(self) -> list[str]:
        return list(self._conditions)


def _friendly_condition(text: str) -> str:
    match = re.match(r"^\s*([A-Za-z]'*)\s*\|\s*([A-Za-z]\w*)\s*=\s*(.+?)\s*=\s*(.+?)\s*$", text)
    if match:
        func, var, x0, value = match.groups()
        return f"{func}({var} = {x0}) = {value}"
    match = re.match(r"^\s*([A-Za-z]'*)\s*\(([^()]+)\)\s*=\s*(.+?)\s*$", text)
    if match:
        func, x0, value = match.groups()
        return f"{func}({x0}) = {value}"
    return text


# ---------------------------------------------------------------- 参数对话框

class DerivativeDialog(QDialog):
    """求导设置:函数 / 变量 / 阶数。"""

    def __init__(self, current_expr: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("求导")
        self.setModal(True)
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(9)
        form = QFormLayout()
        self.func_edit = QLineEdit(current_expr)
        self.func_edit.setObjectName("inputEdit")
        self.func_edit.setPlaceholderText("例如 x**3 + sin(x)")
        self.var_edit = QLineEdit("x")
        self.var_edit.setObjectName("inputEdit")
        self.order_spin = QSpinBox()
        self.order_spin.setRange(1, 999)
        self.order_spin.setValue(1)
        form.addRow("函数 f(x):", self.func_edit)
        form.addRow("求导变量:", self.var_edit)
        form.addRow("阶数 n:", self.order_spin)
        layout.addLayout(form)
        layout.addWidget(hint("支持任意正整数阶,例如 n=2 表示 d²f/dx²。"))
        buttons = _ok_cancel()
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def build_template(self) -> str:
        func = self.func_edit.text().strip() or "〔函数表达式〕"
        var = self.var_edit.text().strip() or "x"
        return f"d({func}, {var}, {self.order_spin.value()})"


class OrderDialog(QDialog):
    """欧拉方程阶数。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("欧拉方程 · 阶数")
        self.setModal(True)
        self.setMinimumWidth(380)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(9)
        layout.addWidget(hint(
            "欧拉方程:xⁿy⁽ⁿ⁾ + p₁xⁿ⁻¹y⁽ⁿ⁻¹⁾ + … + pₙy = f(x)\n请选择阶数 n:"))
        self.spin = QSpinBox()
        self.spin.setRange(1, 6)
        self.spin.setValue(2)
        layout.addWidget(self.spin)
        buttons = _ok_cancel()
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def value(self) -> int:
        return self.spin.value()


class ArgDialog(QDialog):
    """初等变换等操作的参数输入:按 labels 生成输入框。"""

    def __init__(self, title: str, labels: list[str], examples: list[str],
                 tip: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(9)
        form = QFormLayout()
        self.edits: list[QLineEdit] = []
        for label, example in zip(labels, examples):
            edit = QLineEdit()
            edit.setObjectName("inputEdit")
            edit.setPlaceholderText(example)
            self.edits.append(edit)
            form.addRow(label, edit)
        layout.addLayout(form)
        layout.addWidget(hint(tip))
        buttons = _ok_cancel()
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self) -> list[str]:
        return [edit.text().strip() for edit in self.edits]


class CustomMatrixDialog(QDialog):
    """自定义矩阵尺寸。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("自定义矩阵")
        self.setModal(True)
        self.setMinimumWidth(360)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(9)
        form = QFormLayout()
        self.rows_spin = QSpinBox()
        self.rows_spin.setRange(1, 12)
        self.rows_spin.setValue(3)
        self.cols_spin = QSpinBox()
        self.cols_spin.setRange(1, 12)
        self.cols_spin.setValue(3)
        form.addRow("行数:", self.rows_spin)
        form.addRow("列数:", self.cols_spin)
        layout.addLayout(form)
        layout.addWidget(hint("确定后输入框会替换为该尺寸的矩阵,回车逐个填写元素。"))
        buttons = _ok_cancel()
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def shape(self) -> tuple[int, int]:
        return self.rows_spin.value(), self.cols_spin.value()


# ---------------------------------------------------------------- 帮助

class HelpDialog(QDialog):
    """使用帮助:三个模块 + 快捷键。"""

    def __init__(self, parent=None, colors: dict | None = None):
        super().__init__(parent)
        if colors is None and parent is not None and hasattr(parent, "theme"):
            colors = parent.theme.colors
        self.setWindowTitle(f"帮助 · {__app_title__}")
        self.resize(900, 680)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)
        tabs = QTabWidget()
        accent = (colors or {}).get("accent", "#5566f0")
        for title, html in _HELP_TABS:
            browser = QTextBrowser()
            browser.setOpenExternalLinks(True)
            browser.document().setDefaultStyleSheet(
                f"code {{ color: {accent}; font-family: Consolas, 'Microsoft YaHei'; }}"
                f"body, p, li {{ line-height: 132%; }}"
                f"h2, h3 {{ color: {(colors or {}).get('text', '#1c2333')}; }}")
            browser.setHtml(html)
            tabs.addTab(browser, title)
        layout.addWidget(tabs, 1)
        close_btn = QPushButton("关闭")
        close_btn.setObjectName("accentBtn")
        close_btn.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(close_btn)
        layout.addLayout(row)


class AboutDialog(QDialog):
    def __init__(self, parent=None, colors: dict | None = None):
        super().__init__(parent)
        self.setWindowTitle("关于 CleverCalculator")
        self.setModal(True)
        self.setMinimumWidth(540)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(14)
        icon = QLabel()
        icon.setPixmap(app_icon().pixmap(54, 54))
        icon.setFixedSize(54, 54)
        top.addWidget(icon)
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("CleverCalculator")
        title.setObjectName("appTitle")
        subtitle = QLabel("微积分 · 矩阵 · 微分方程 三合一")
        subtitle.setObjectName("appSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        top.addLayout(title_box, 1)
        version = QLabel(f"v{__version__}")
        version.setObjectName("badge")
        top.addWidget(version, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(top)
        layout.addWidget(hsep())

        path = default_history_path()
        accent = (colors or {}).get("accent", "#5566f0")
        body = QLabel(
            "<p style='line-height:150%;'>"
            "引擎 <b>SymPy</b> · 界面 <b>PySide6</b> · 手写排版 "
            "<b>Matplotlib mathtext</b><br>"
            "原三个独立计算器已合并:共享主题、历史记录、键盘与手写预览。<br>"
            "计算在后台线程执行,长积分不会卡住界面。<br>"
            f"历史记录:<code style='color:{accent};'>data/hiscal.json</code>"
            "(鼠标悬停查看完整路径)"
            "</p>")
        body.setToolTip(str(path))
        body.setWordWrap(True)
        body.setTextFormat(Qt.TextFormat.RichText)
        body.setStyleSheet("font-size: 13px;")
        layout.addWidget(body)
        layout.addStretch(1)

        row = QHBoxLayout()
        row.addStretch(1)
        close_btn = QPushButton("关闭")
        close_btn.setObjectName("accentBtn")
        close_btn.clicked.connect(self.accept)
        row.addWidget(close_btn)
        layout.addLayout(row)
        self.resize(560, 280)


# ---------------------------------------------------------------- 帮助内容

_HELP_TABS = [
    ("总览", """
<h2>CleverCalculator 使用帮助</h2>
<p>这是一个把<b>微积分</b>、<b>矩阵</b>、<b>微分方程</b>三个计算器合并后的应用:
同一个窗口、同一套键盘与手写预览,数据与主题共享。</p>
<h3>模块切换</h3>
<ul>
<li>顶部三个标签,或快捷键 <code>Ctrl+1 / Ctrl+2 / Ctrl+3</code>;</li>
<li>每个模块保留各自的输入与结果,来回切换不会丢失;上次使用的模块会被记住。</li>
</ul>
<h3>输入与计算</h3>
<ul>
<li>中间是输入框,下方深色区域实时显示<b>手写格式</b>;按 <b>Enter</b> 或点击
<code>= 计算</code>,<code>F5</code> 也可以;</li>
<li>点击键盘按键输入,<code>←</code> 退格,<code>清除</code> 清空(矩阵模块同时结束当前操作链);</li>
<li>带 <code>∫</code>、<code>d</code>、矩阵格子等模板时,高亮的小方块就是待填参数,
点击它(或按 <code>Tab</code>)打开<b>填写窗</b>,回车逐个填完;</li>
<li>计算在后台执行,状态栏会显示"计算中…",长积分不会冻结窗口。</li>
</ul>
<h3>结果区</h3>
<ul>
<li>左栏是引擎原文(含数值近似、解法名称),右栏是手写排版;</li>
<li><b>复制</b>把结果放进剪贴板,<b>插入输入框</b>把结果作为下一次计算的起点;</li>
<li>出错时卡片变红并给出中文原因。</li>
</ul>
<h3>主题与外观</h3>
<ul>
<li>菜单「视图 → 主题」或 <code>Ctrl+T</code> 循环切换<b>白天 / 夜间 / 护眼</b>;</li>
<li>「视图 → 字号」可切换小/中/大三档,窗口大小与位置会被记住;</li>
<li>每个模块有专属强调色:微积分靛蓝、矩阵青绿、微分方程琥珀。</li>
</ul>
<h3>历史记录</h3>
<p><code>Ctrl+H</code> 打开,三个模块的记录在一起,可按模块筛选、搜索、回填、
重新计算或删除。数据保存在项目的 <code>data/hiscal.json</code>(不可写时自动
存到用户数据目录),首次启动会导入原三个计算器的旧记录。</p>
"""),
    ("微积分", """
<h2>微积分模块</h2>
<h3>积分</h3>
<ul>
<li>左侧预设:<b>不定积分</b> <code>∫(f, x)</code>、<b>定积分</b> <code>∫(f, x, a, b)</code>、
<b>二重</b> <code>∫∫(f, x, a, b, y, c, d)</code>、<b>三重</b> <code>∫∫∫(…)</code>;</li>
<li>变量对按<b>内层到外层</b>排列,内层上下限可以引用外层变量,用来描述积分区域。
例:∬<sub>D</sub>x·y dA,D 为 y=x² 到 y=x、x 从 0 到 1 →
<code>∫∫(x*y, x, x**2, x, y, 0, 1)</code>;</li>
<li>积分结果会同时给出符号解与数值近似(若可求)。</li>
</ul>
<h3>求导</h3>
<p>左侧 <b>d/dx</b> 打开求导设置(函数、变量、阶数),也可直接输入
<code>d(x**4, x, 2)</code> 表示二阶导。</p>
<h3>函数与常量</h3>
<ul>
<li>常量:<code>pi</code>(π)、<code>e</code>;</li>
<li>函数:<code>sin cos tan csc sec cot</code>、<code>asin acos atan</code>、
<code>sinh cosh tanh</code>、<code>ln</code>、<code>lg</code>、<code>log(x, 底数)</code>、
<code>exp</code>、<code>sqrt</code>、<code>abs</code>;</li>
<li>支持 <code>5!</code>、<code>50%</code>、<code>|x-1|</code>、<code>x²</code>、<code>√x</code>、
<code>2x</code>(隐式乘法)、<code>sinx</code>(自动补括号);</li>
<li>中括号 <code>[]</code> 与大括号 <code>{}</code> 都按普通分组括号处理。</li>
</ul>
<h3>绘图</h3>
<p><code>Ctrl+P</code> 或「工具 → 绘图」:一元函数画 2D 曲线,二元函数画 3D 曲面,
输入定积分时还会填充积分区域。</p>
"""),
    ("矩阵", """
<h2>矩阵模块</h2>
<h3>生成与填写</h3>
<ul>
<li>左侧选择 <b>2×2 / 3×3 / 4×4 / 5×5 / 2×3 / 3×2</b> 或<b>自定义</b>,
输入框会替换为对应矩阵,每个元素是一个高亮格子(<code>□</code>);</li>
<li>点击格子或直接按回车打开填写窗,回车确认后自动跳到下一个格子;</li>
<li>也可以直接输入 <code>[[1, 2], [3, 4]]</code>。</li>
</ul>
<h3>运算</h3>
<ul>
<li>基本运算:<code>+ - * ^</code>、数乘;字母 <b>A B C D</b> 表示任意矩阵,
<code>a b c k α β</code> 为常数,支持符号运算;</li>
<li>右侧工具面板:<b>|A|</b> 行列式、<b>Aᵀ</b> 转置、<b>A⁻¹</b> 逆、<b>A*</b> 伴随、
<b>r(A)</b> 秩、<b>tr(A)</b> 迹、<b>diag</b> 对角化、<b>λ</b> 特征值、<b>Aξ=λξ</b> 特征向量;</li>
<li>子式:余子式、代数余子式、顺序主子式;</li>
<li>化简:行阶梯形、行最简形、二次型、标准形、规范形;</li>
<li>判断:可逆、对称、正交、正定、线性相关,以及 <code>≅</b> 等价、<code>~</code> 相似、
<code>≃</code> 合同(如 <code>A ≅ B</code> 按回车)。</li>
</ul>
<h3>初等变换与回退</h3>
<ul>
<li><b>↔</b> 交换两行/列、<b>×k</b> 某行/列乘 k、<b>rᵢ+krⱼ</b> 行/列加 k 倍;</li>
<li>变换和矩阵结果(转置/求逆/伴随/行阶梯/行最简)会把输入框更新为新矩阵,
可以连续操作;行列式/秩/迹等标量结果只显示,保留原矩阵;</li>
<li><b>回退</b>撤销上一步(任意步数),操作链同步回退。</li>
</ul>
<h3>操作链</h3>
<p>从「清除」到下一条「清除」之间的所有操作记为一条历史,变换用大箭头
<code>r₁↔r₂</code> 标注,基本运算用 <code>=</code>,判断写成
<code>A --(可逆?)--> 可逆</code>。滚轮可在链上左右滚动。</p>
"""),
    ("微分方程", """
<h2>微分方程模块</h2>
<h3>输入</h3>
<ul>
<li>导数记号:<code>y'</code> 一阶、<code>y''</code> 二阶、<code>y'''</code> 三阶,
也支持 <code>y^(n)</code>、<code>y^((n))</code>、<code>dy/dx</code>;</li>
<li>方程可含等号(<code>y''+3*y'+2*y=0</code>),也可省略(视为 = 0);</li>
<li>键盘上的 <b>'</b> 键快速输入撇号。</li>
</ul>
<h3>左侧预设</h3>
<p>齐次方程、可化为齐次、一阶线性、伯努利、二阶线性、常系数齐次、
常系数非齐次(指数型/三角型)、欧拉方程(先选阶数)。点击即生成模板,
高亮小框可一次填完。</p>
<h3>求解条件</h3>
<p>工具栏「条件」或 <code>Ctrl+E</code>:可添加多个初值/边值条件,
格式 <code>y'|x=0=1</code> 或 <code>y'(0)=1</code>。不添加得到<b>通解</b>,
添加后得到<b>特解</b>;条件不足时会保留未定常数并提示。条件以胶囊形式显示在输入框上方。</p>
<h3>支持的方程类型</h3>
<ul>
<li>一阶:可分离变量、齐次方程(含可化为齐次)、一阶线性(积分因子法)、
伯努利、<code>y'=f(ax+by)</code> 代换型;</li>
<li>可降阶:y⁽ⁿ⁾=f(x) 逐次积分、缺因变量、缺自变量;</li>
<li>高阶线性:常系数齐次(特征根法)、常系数非齐次(待定系数法两类)、
欧拉方程(<code>x=e^t</code>)、常数变易法;</li>
<li>其它类型由 SymPy dsolve 兜底,隐式解会显示等号两边。</li>
</ul>
<h3>普通计算</h3>
<p>不含导数记号时自动按普通表达式计算:化简、积分、求导,与微积分模块一致。</p>
"""),
    ("快捷键", """
<h2>快捷键</h2>
<table cellpadding="6" cellspacing="0" border="0">
<tr><td><b>Enter</b></td><td>计算(填写窗打开时逐个确认参数)</td></tr>
<tr><td><b>F5</b></td><td>计算</td></tr>
<tr><td><b>Esc</b></td><td>关闭填写窗 / 收起提示</td></tr>
<tr><td><b>Ctrl+1 / 2 / 3</b></td><td>切换到 微积分 / 矩阵 / 微分方程</td></tr>
<tr><td><b>Ctrl+T</b></td><td>循环切换 白天 / 夜间 / 护眼 主题</td></tr>
<tr><td><b>Ctrl+H</b></td><td>历史记录</td></tr>
<tr><td><b>Ctrl+L</b></td><td>清空当前输入</td></tr>
<tr><td><b>Ctrl+Shift+C</b></td><td>复制结果</td></tr>
<tr><td><b>Ctrl+P</b></td><td>绘图(微积分模块)</td></tr>
<tr><td><b>Ctrl+E</b></td><td>求解条件(微分方程模块)</td></tr>
<tr><td><b>Ctrl+D</b></td><td>求导设置(微积分模块)</td></tr>
<tr><td><b>F1</b></td><td>帮助</td></tr>
<tr><td><b>Ctrl+Q</b></td><td>退出</td></tr>
</table>
<p>输入框内仍可使用常规编辑快捷键:<code>Ctrl+Z</code> 撤销、<code>Ctrl+A</code> 全选、
<code>Ctrl+C / V / X</code> 复制粘贴。</p>
"""),
]
