"""统一界面控件:输入框 / 键盘 / 侧栏 / 结果卡 / 手写预览 / 操作链 / 条件标签。

这些控件原来在三个子项目里各有一份(且细节已经出现分歧,例如矩阵版
漏掉了 setPlainText 的格式重置、没有手写预览)。合并后统一在这里实现,
页面只负责声明"有哪些键、哪些工具按钮"。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import (
    QColor, QFont, QIcon, QPainter, QPixmap, QTextCharFormat, QTextCursor,
    QTextFormat,
)
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QSizePolicy, QTextBrowser, QTextEdit, QVBoxLayout, QWidget,
)

from ..core.display import Display
from .mathtex import ChainScrollArea, MathPreview, render_chain

PH_ID_PROP = QTextFormat.UserProperty + 1      # 占位符唯一 id(int)
PH_NAME_PROP = QTextFormat.UserProperty + 2    # 占位符名字(str,如"积分下限")
PH_DISPLAY_PROP = QTextFormat.UserProperty + 3  # 占位符显示文本(如"□")

_PLACEHOLDER_TOKEN_RE = re.compile(r"(〔[^〕]*〕)")


# ---------------------------------------------------------------- 小工具

def repolish(widget: QWidget) -> None:
    """动态属性(如 state="error")改变后刷新样式。"""
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


def hsep() -> QFrame:
    line = QFrame()
    line.setObjectName("hsep")
    line.setFixedHeight(1)
    return line


def vsep() -> QFrame:
    line = QFrame()
    line.setObjectName("vsep")
    line.setFixedWidth(1)
    return line


def caption(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("caption")
    return label


def hint(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("hintLabel")
    label.setWordWrap(True)
    return label


def make_icon(glyph: str, bg: str, fg: str = "white", size: int = 64,
              font_ratio: float = 0.52) -> QIcon:
    """用 QPainter 画一个圆角方形图标(无需外部图片资源)。"""
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(bg))
    painter.drawRoundedRect(3, 3, size - 6, size - 6, size * 0.24, size * 0.24)
    painter.setPen(QColor(fg))
    font = QFont("Microsoft YaHei", max(8, round(size * font_ratio)),
                 QFont.Weight.Bold)
    painter.setFont(font)
    painter.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, glyph)
    painter.end()
    return QIcon(pix)


# ---------------------------------------------------------------- 输入框

class MathInput(QTextEdit):
    """计算器主输入框,支持可点击的高亮占位符。

    占位符以 〔名字〕 出现在模板文本里,插入时渲染成高亮"输入框";
    点击发出 placeholderClicked(id, 名字);填写后 replace_placeholder
    把占位符替换为普通文本。矩阵格子用 "□" 显示但保留 "行,列" 名字。
    """

    placeholderClicked = Signal(int, str)
    returnPressed = Signal()
    escapePressed = Signal()
    tabPressed = Signal()

    def __init__(self, colors: dict, parent=None, placeholder_text: str = ""):
        super().__init__(parent)
        self._colors = colors
        self._next_id = 1
        self.setObjectName("inputEdit")
        self.setAcceptRichText(False)
        self.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self.setPlaceholderText(placeholder_text or "在此输入表达式,或使用下方键盘…")
        self.document().setDocumentMargin(10)
        self.setTabChangesFocus(True)

    # ---------------------------------------------------------- 插入

    def setPlainText(self, text: str) -> None:  # noqa: N802 - Qt 命名
        """先重置光标格式再设文本,避免新文本继承占位符格式。"""
        cursor = self.textCursor()
        cursor.setCharFormat(QTextCharFormat())
        self.setTextCursor(cursor)
        super().setPlainText(text)

    def insert_pair(self, open_ch: str, close_ch: str) -> None:
        cursor = self.textCursor()
        if cursor.hasSelection():
            cursor.insertText("")
        cursor.setCharFormat(QTextCharFormat())
        cursor.insertText(open_ch + close_ch)
        cursor.movePosition(QTextCursor.MoveOperation.Left,
                            QTextCursor.MoveMode.MoveAnchor, len(close_ch))
        self.setTextCursor(cursor)
        self.setFocus()

    def insert_func(self, name: str) -> None:
        cursor = self.textCursor()
        if cursor.hasSelection():
            cursor.insertText("")
        cursor.setCharFormat(QTextCharFormat())
        cursor.insertText(name + "()")
        cursor.movePosition(QTextCursor.MoveOperation.Left,
                            QTextCursor.MoveMode.MoveAnchor, 1)
        self.setTextCursor(cursor)
        self.setFocus()

    def insert_plain(self, text: str) -> None:
        cursor = self.textCursor()
        if cursor.hasSelection():
            cursor.insertText("")
        cursor.setCharFormat(QTextCharFormat())
        cursor.insertText(text)
        self.setTextCursor(cursor)
        self.setFocus()

    def insert_template(self, template: str, token_display: str | None = None) -> None:
        """在光标处插入模板;〔名字〕 渲染为占位符(显示 token_display 或名字)。"""
        cursor = self.textCursor()
        if cursor.hasSelection():
            cursor.insertText("")
        for seg in _PLACEHOLDER_TOKEN_RE.split(template):
            if not seg:
                continue
            match = _PLACEHOLDER_TOKEN_RE.fullmatch(seg)
            if match:
                name = match.group(1)[1:-1]
                display = token_display or name
                pid = self._next_id
                self._next_id += 1
                cursor.insertText(display, self._placeholder_format(pid, name, display))
            else:
                cursor.setCharFormat(QTextCharFormat())
                cursor.insertText(seg)
        self.setTextCursor(cursor)
        self.setFocus()

    def insert_matrix(self, rows: int, cols: int) -> list[int]:
        """插入 rows×cols 矩阵模板(格子显示 □),返回占位符 id 列表。"""
        row_texts = []
        for r in range(1, rows + 1):
            cells = [f"〔{r},{c}〕" for c in range(1, cols + 1)]
            row_texts.append("[" + ", ".join(cells) + "]")
        template = "[" + ", ".join(row_texts) + "]"
        self.insert_template(template, token_display="□")
        placeholders = self.scan_placeholders()
        if placeholders:
            cursor = QTextCursor(self.document())
            cursor.setPosition(placeholders[0][2])
            self.setTextCursor(cursor)
        self.setFocus()
        return [pid for pid, _n, _s, _e in placeholders]

    # ---------------------------------------------------------- 查询

    def scan_placeholders(self) -> list[tuple[int, str, int, int]]:
        """[(id, 名字, 起始, 结束), ...],按文档顺序。"""
        result: list[tuple[int, str, int, int]] = []
        doc = self.document()
        block = doc.begin()
        while block.isValid():
            iterator = block.begin()
            base = block.position()
            while not iterator.atEnd():
                fragment = iterator.fragment()
                fmt = fragment.charFormat()
                pid = fmt.property(PH_ID_PROP)
                if pid is not None:
                    start = base + fragment.position()
                    result.append((int(pid), str(fmt.property(PH_NAME_PROP)),
                                   start, start + fragment.length()))
                iterator += 1
            block = block.next()
        return result

    def unfinished_placeholders(self) -> list[str]:
        return [name for _, name, _, _ in self.scan_placeholders()]

    def placeholder_at(self, pos: int) -> tuple[int, str] | None:
        for pid, name, start, end in self.scan_placeholders():
            if start <= pos < end:
                return pid, name
        return None

    def next_placeholder_id(self, after_pid: int | None = None) -> int | None:
        placeholders = self.scan_placeholders()
        if not placeholders:
            return None
        if after_pid is None:
            return placeholders[0][0]
        for pid, _name, _start, _end in placeholders:
            if pid > after_pid:
                return pid
        return None

    def rich_text(self) -> str:
        """把占位符还原成 〔名字〕,供手写预览使用。"""
        text = self.toPlainText()
        out: list[str] = []
        last = 0
        for _pid, _name, start, end in self.scan_placeholders():
            out.append(text[last:start])
            out.append("〔" + text[start:end] + "〕")
            last = end
        out.append(text[last:])
        return "".join(out)

    # ---------------------------------------------------------- 修改

    def replace_placeholder(self, pid: int, new_text: str) -> None:
        for p_id, _name, start, end in self.scan_placeholders():
            if p_id != pid:
                continue
            cursor = QTextCursor(self.document())
            cursor.setPosition(start)
            cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
            cursor.setCharFormat(QTextCharFormat())
            cursor.insertText(new_text)
            self.setTextCursor(cursor)
            return

    def wrap_all(self, prefix: str, suffix: str) -> None:
        """把当前全部内容包成 prefix + 原文 + suffix(保留占位符格式)。"""
        doc = self.document()
        cursor = QTextCursor(doc)
        cursor.movePosition(QTextCursor.MoveOperation.Start)
        cursor.setCharFormat(QTextCharFormat())
        cursor.insertText(prefix)
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.setCharFormat(QTextCharFormat())
        cursor.insertText(suffix)
        self.moveCursor(QTextCursor.MoveOperation.End)
        self.setFocus()

    def refresh_placeholder_style(self, colors: dict) -> None:
        self._colors = colors
        for _pid, _name, start, end in self.scan_placeholders():
            cursor = QTextCursor(self.document())
            cursor.setPosition(start)
            cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
            fmt = cursor.charFormat()
            pid = fmt.property(PH_ID_PROP)
            name = fmt.property(PH_NAME_PROP)
            display = fmt.property(PH_DISPLAY_PROP) or name
            if pid is not None and name is not None:
                cursor.setCharFormat(
                    self._placeholder_format(int(pid), str(name), str(display)))

    # ---------------------------------------------------------- 事件

    def mousePressEvent(self, event):  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            cursor = self.cursorForPosition(event.position().toPoint())
            pos = cursor.position()
            hit = self.placeholder_at(pos) or self.placeholder_at(max(pos - 1, 0))
            if hit is not None:
                self.placeholderClicked.emit(hit[0], hit[1])
                event.accept()
                return
        super().mousePressEvent(event)

    def keyPressEvent(self, event):  # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.returnPressed.emit()
            event.accept()
            return
        if event.key() == Qt.Key.Key_Escape:
            self.escapePressed.emit()
            event.accept()
            return
        if event.key() == Qt.Key.Key_Tab and self.scan_placeholders():
            self.tabPressed.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    # ---------------------------------------------------------- 内部

    def _placeholder_format(self, pid: int, name: str, display: str) -> QTextCharFormat:
        fmt = QTextCharFormat()
        colors = self._colors
        fmt.setBackground(QColor(colors.get("placeholder_bg", "#fff1b8")))
        fmt.setForeground(QColor(colors.get("placeholder_text", "#6b4e00")))
        fmt.setFontWeight(700)
        fmt.setUnderlineStyle(QTextCharFormat.UnderlineStyle.SingleUnderline)
        fmt.setProperty(PH_ID_PROP, pid)
        fmt.setProperty(PH_NAME_PROP, name)
        fmt.setProperty(PH_DISPLAY_PROP, display)
        return fmt


# ---------------------------------------------------------------- 键盘

@dataclass
class KeySpec:
    """一个键盘按键。kind: key / fn / symbol / accent / danger。"""

    text: str
    handler: Callable[[], None]
    kind: str = "key"
    tooltip: str = ""
    colspan: int = 1
    icon: QIcon | None = None


_OBJECT_NAMES = {
    "key": "keyBtn",
    "fn": "fnBtn",
    "symbol": "symbolBtn",
    "accent": "accentBtn",
    "danger": "dangerBtn",
}


class Keypad(QFrame):
    """网格键盘:按键固定高度、不抢焦点,回车始终交给输入框处理。"""

    def __init__(self, theme, columns: int = 7, parent=None):
        super().__init__(parent)
        self.setObjectName("keypad")
        self.columns = columns
        self.theme = theme
        self._row = 0
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(10, 8, 10, 8)
        self.grid.setHorizontalSpacing(theme.row_spacing())
        self.grid.setVerticalSpacing(theme.row_spacing())
        for column in range(columns):
            self.grid.setColumnStretch(column, 1)

    def add_caption(self, text: str) -> None:
        label = QLabel(text)
        label.setObjectName("groupTitle")
        self.grid.addWidget(label, self._row, 0, 1, self.columns)
        self._row += 1

    def add_keys(self, specs: list[KeySpec]) -> None:
        column = 0
        for spec in specs:
            span = max(1, spec.colspan)
            if column + span > self.columns:      # 自动换行
                column = 0
                self._row += 1
            button = QPushButton(spec.text)
            button.setObjectName(_OBJECT_NAMES.get(spec.kind, "keyBtn"))
            button.setMinimumHeight(self.theme.key_height())
            button.setMaximumHeight(self.theme.key_height() + 6)
            button.setSizePolicy(QSizePolicy.Policy.Expanding,
                                 QSizePolicy.Policy.Fixed)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            if spec.icon is not None:
                button.setIcon(spec.icon)
            if spec.tooltip:
                button.setToolTip(spec.tooltip)
            button.clicked.connect(lambda _=False, handler=spec.handler: handler())
            self.grid.addWidget(button, self._row, column, 1, span)
            column += span
            if column >= self.columns:
                column = 0
                self._row += 1
        if column != 0:
            self._row += 1

    def add_widget(self, widget: QWidget, colspan: int = 0) -> None:
        span = colspan or self.columns
        self.grid.addWidget(widget, self._row, 0, 1, span)
        self._row += 1


# ---------------------------------------------------------------- 侧栏

class Sidebar(QFrame):
    """可滚动的左侧工具栏:标题 + 分组 + 按钮 + 说明。"""

    def __init__(self, width: int = 150, parent=None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(width)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(7, 9, 7, 9)
        outer.setSpacing(0)
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._body = QWidget()
        self._layout = QVBoxLayout(self._body)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(4)
        self._scroll.setWidget(self._body)
        outer.addWidget(self._scroll)
        self._buttons: list[QPushButton] = []

    def add_title(self, text: str, icon: QIcon | None = None) -> None:
        label = QLabel(text)
        label.setObjectName("titleLabel")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet("font-size: 15px; font-weight: 700; padding: 2px 0 6px 0;")
        if icon is not None:
            row = QHBoxLayout()
            row.setSpacing(6)
            icon_label = QLabel()
            icon_label.setPixmap(icon.pixmap(18, 18))
            row.addWidget(icon_label)
            row.addWidget(label)
            row.addStretch(1)
            wrapper = QWidget()
            wrapper.setLayout(row)
            self._layout.addWidget(wrapper)
        else:
            self._layout.addWidget(label)

    def add_group(self, text: str) -> None:
        label = QLabel(text)
        label.setObjectName("groupTitle")
        self._layout.addWidget(label)

    def add_button(self, text: str, tooltip: str, slot: Callable[[], None],
                   checked: bool = False, height: int = 34) -> QPushButton:
        button = QPushButton(text)
        button.setObjectName("sideBtn")
        button.setToolTip(tooltip)
        button.setMinimumHeight(height)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setCheckable(checked)
        button.clicked.connect(lambda _=False: slot())
        self._layout.addWidget(button)
        self._buttons.append(button)
        return button

    def add_hint(self, text: str) -> None:
        label = QLabel(text)
        label.setObjectName("hintLabel")
        label.setWordWrap(True)
        self._layout.addSpacing(4)
        self._layout.addWidget(label)

    def finish(self) -> None:
        self._layout.addStretch(1)


# ---------------------------------------------------------------- 手写预览卡片

class PreviewBox(QFrame):
    """深色"手写格式"预览条(两种主题下都保持深色,保证公式清晰)。"""

    def __init__(self, colors: dict, parent=None, height: int = 72):
        super().__init__(parent)
        self.setObjectName("previewBox")
        self.setMinimumHeight(height)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 5, 10, 6)
        layout.setSpacing(0)
        self.caption = QLabel("手写格式")
        self.caption.setObjectName("previewCaption")
        layout.addWidget(self.caption)
        self.math = MathPreview(colors, fixed_text_color="#f2f4ff")
        self.math.setMinimumHeight(height - 26)
        layout.addWidget(self.math, 1)

    def set_text(self, text: str) -> None:
        self.math.set_expression(text)

    def flush(self) -> None:
        self.math.flush()

    def refresh_theme(self, colors: dict) -> None:
        self.math.refresh_style(colors)


# ---------------------------------------------------------------- 结果卡片

class ResultPanel(QFrame):
    """结果卡片:左栏原文 + 右栏手写公式 + 复制/插入按钮。"""

    insertRequested = Signal()
    statusMessage = Signal(str)

    def __init__(self, colors: dict, parent=None):
        super().__init__(parent)
        self.setObjectName("resultCard")
        self.setFixedHeight(172)
        self._colors = colors
        self._copy_text = ""
        self._insert_text = ""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 12)
        layout.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.caption = QLabel("结果")
        self.caption.setObjectName("caption")
        self.badge = QLabel("")
        self.badge.setObjectName("badge")
        self.badge.hide()
        top.addWidget(self.caption)
        top.addWidget(self.badge)
        top.addStretch(1)
        self.copy_btn = QPushButton("复制")
        self.copy_btn.setObjectName("linkBtn")
        self.copy_btn.setToolTip("复制结果 (Ctrl+Shift+C)")
        self.copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.copy_btn.clicked.connect(self.copy)
        self.insert_btn = QPushButton("插入输入框")
        self.insert_btn.setObjectName("linkBtn")
        self.insert_btn.setToolTip("把结果作为下一次计算的输入")
        self.insert_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.insert_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.insert_btn.clicked.connect(self.insertRequested.emit)
        top.addWidget(self.copy_btn)
        top.addWidget(self.insert_btn)
        layout.addLayout(top)

        body = QHBoxLayout()
        body.setSpacing(10)
        self.text = QTextBrowser()
        self.text.setObjectName("resultText")
        self.text.setFrameShape(QFrame.Shape.NoFrame)
        self.text.setOpenLinks(False)
        self.text.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse)
        self.text.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.text.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.text.setPlainText("输入表达式后按回车,结果会显示在这里。")
        self.text.setSizePolicy(QSizePolicy.Policy.Expanding,
                                QSizePolicy.Policy.Ignored)
        self.math = MathPreview(colors)
        self.math.setMinimumWidth(180)
        self.math.setMinimumHeight(86)
        self.math.setMaximumHeight(116)
        self.math.fit_max_h = 116
        body.addWidget(self.text, 3)
        self._vsep = vsep()
        body.addWidget(self._vsep)
        body.addWidget(self.math, 2)
        layout.addLayout(body, 1)
        self._set_math_visible(False)
        self.copy_btn.setEnabled(False)
        self.insert_btn.setEnabled(False)
        self._insert_text = ""
        self._state = "normal"

    # ---------------------------------------------------------- 状态

    def _set_math_visible(self, visible: bool) -> None:
        self.math.setVisible(visible)
        self._vsep.setVisible(visible)

    def _set_state(self, state: str) -> None:
        self._state = state
        self.setProperty("state", state)
        self.text.setProperty("state", state)
        repolish(self)
        repolish(self.text)

    def set_busy(self, text: str = "计算中…") -> None:
        self._set_state("normal")
        self.caption.setText("计算中")
        self.badge.hide()
        self.text.setPlainText(text)
        self.text.setStyleSheet("color: %s;" % self._colors.get("text_dim", "#667"))
        self._set_math_visible(False)
        self.math.set_expression("")
        self.copy_btn.setEnabled(False)
        self.insert_btn.setEnabled(False)
        self._insert_text = ""

    def show_display(self, display: Display, elapsed_text: str = "") -> None:
        self.text.setStyleSheet("")
        self._set_state("normal")
        self.caption.setText(display.headline or "结果")
        if display.method:
            self.badge.setText(display.method)
            self.badge.show()
        else:
            self.badge.hide()
        text = display.text.strip() or "—"
        self.text.setPlainText(text)
        self.text.setToolTip(text if "\n" in text or len(text) > 120 else "")
        self._copy_text = display.copy_text.strip() or text
        self._insert_text = display.insert_text.strip()
        if display.math.strip():
            self._set_math_visible(True)
            self.math.set_expression(display.math)
        else:
            self._set_math_visible(False)
            self.math.set_expression("")
        self.copy_btn.setEnabled(bool(self._copy_text))
        self.insert_btn.setEnabled(bool(self._insert_text))
        if elapsed_text:
            self.caption.setText(f"{display.headline or '结果'} · {elapsed_text}")

    def show_error(self, message: str) -> None:
        self.text.setStyleSheet("")
        self._set_state("error")
        self.caption.setText("无法计算")
        self.badge.hide()
        self.text.setPlainText(message)
        self._copy_text = message
        self._insert_text = ""
        self._set_math_visible(False)
        self.math.set_expression("")
        self.copy_btn.setEnabled(True)
        self.insert_btn.setEnabled(False)

    def clear(self) -> None:
        self.text.setStyleSheet("")
        self._set_state("normal")
        self.caption.setText("结果")
        self.badge.hide()
        self.text.setPlainText("输入表达式后按回车,结果会显示在这里。")
        self._copy_text = ""
        self._insert_text = ""
        self._set_math_visible(False)
        self.math.set_expression("")
        self.copy_btn.setEnabled(False)
        self.insert_btn.setEnabled(False)

    def refresh_theme(self, colors: dict) -> None:
        self._colors = colors
        self.math.refresh_style(colors)
        self._set_state(self._state)

    def insert_text(self) -> str:
        """可供「插入输入框」使用的干净表达式(判断结果/说明文字为空)。"""
        return self._insert_text

    # ---------------------------------------------------------- 行为

    def copy(self) -> None:
        if not self._copy_text:
            return
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(self._copy_text)
        self.statusMessage.emit("结果已复制到剪贴板")


# ---------------------------------------------------------------- 操作链

class ChainView(QFrame):
    """矩阵操作链卡片:左侧状态 + 右侧横向滚动的手写链。"""

    def __init__(self, colors: dict, parent=None, height: int = 62):
        super().__init__(parent)
        self.setObjectName("card")
        self._colors = colors
        self._steps: list[dict] = []
        self.setFixedHeight(height + 14)
        row = QHBoxLayout(self)
        row.setContentsMargins(10, 5, 10, 6)
        row.setSpacing(8)
        side = QVBoxLayout()
        side.setSpacing(0)
        side.addWidget(caption("操作链"))
        self.count = QLabel("0 步")
        self.count.setObjectName("hintLabel")
        side.addWidget(self.count)
        side.addStretch(1)
        row.addLayout(side)

        self.scroll = ChainScrollArea()
        self.scroll.setWidgetResizable(False)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.label = QLabel()
        self.label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.label.setMargin(2)
        self.label.setText("生成矩阵 → 填元素 → 变换/判断,操作链会显示在这里")
        self.scroll.setWidget(self.label)
        row.addWidget(self.scroll, 1)

    def set_colors(self, colors: dict) -> None:
        self._colors = colors

    def set_steps(self, steps: list[dict]) -> None:
        self._steps = list(steps)
        if not steps:
            self.label.setPixmap(QPixmap())
            self.label.setText("生成矩阵 → 填元素 → 变换/判断,操作链会显示在这里")
            self.label.setMinimumSize(10, 10)
            self.count.setText("0 步")
            return
        pix = render_chain(steps, self._colors.get("text", "#1e2430"), self._colors)
        if pix is None or pix.isNull():
            self.label.setText("无法渲染操作链")
            return
        # 右侧留白,滚动到最右时矩阵右括号不会被遮住
        padded = QPixmap(pix.width() + 18, pix.height())
        padded.fill(Qt.GlobalColor.transparent)
        painter = QPainter(padded)
        painter.drawPixmap(0, 0, pix)
        painter.end()
        self.label.setText("")
        self.label.setPixmap(padded)
        self.label.setMinimumSize(padded.size())
        self.count.setText(f"{len(steps)} 步")

    def clear(self) -> None:
        self.set_steps([])


# ---------------------------------------------------------------- 条件标签

class ConditionBar(QWidget):
    """微分方程的初值/边值条件:用小胶囊展示,点击可编辑。"""

    addRequested = Signal()
    statusMessage = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(6)
        self._conditions: list[str] = []
        self._build()

    def _build(self) -> None:
        self._clear_layout()
        if self._conditions:
            for index, cond in enumerate(self._conditions):
                chip = QPushButton(self._friendly(cond))
                chip.setObjectName("chipBtn")
                chip.setMinimumHeight(24)
                chip.setToolTip("点击修改该条件")
                chip.setCursor(Qt.CursorShape.PointingHandCursor)
                chip.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                chip.clicked.connect(lambda _=False, i=index: self._edit(i))
                self._layout.addWidget(chip)
        else:
            label = QLabel("未添加条件 → 求通解")
            label.setObjectName("hintLabel")
            self._layout.addWidget(label)
        add = QPushButton("＋ 条件")
        add.setObjectName("linkBtn")
        add.setCursor(Qt.CursorShape.PointingHandCursor)
        add.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        add.setToolTip("添加初值/边值条件,得到特解")
        add.clicked.connect(self.addRequested.emit)
        self._layout.addWidget(add)
        self._layout.addStretch(1)

    def _clear_layout(self) -> None:
        while self._layout.count():
            item = self._layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _edit(self, index: int) -> None:
        from .dialogs import ConditionsDialog
        dialog = ConditionsDialog(self._conditions, self)
        if dialog.exec():
            self.set_conditions(dialog.conditions())
            self.statusMessage.emit(f"已更新求解条件: {len(self._conditions)} 个")

    def set_conditions(self, conditions: list[str]) -> None:
        self._conditions = list(conditions)
        self._build()

    def conditions(self) -> list[str]:
        return list(self._conditions)

    @staticmethod
    def _friendly(text: str) -> str:
        match = re.match(r"^\s*([A-Za-z]'*)\s*\|\s*([A-Za-z]\w*)\s*=\s*(.+?)\s*=\s*(.+?)\s*$", text)
        if match:
            func, var, x0, value = match.groups()
            return f"{func}({var}={x0}) = {value}"
        match = re.match(r"^\s*([A-Za-z]'*)\s*\(([^()]+)\)\s*=\s*(.+?)\s*$", text)
        if match:
            func, x0, value = match.groups()
            return f"{func}({x0}) = {value}"
        return text
