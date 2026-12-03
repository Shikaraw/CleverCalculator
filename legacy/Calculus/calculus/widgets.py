"""自定义控件:富文本输入框(支持可点击的积分/对数占位"输入框")。"""

from __future__ import annotations

import re

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor, QTextFormat
from PySide6.QtWidgets import QTextEdit

PH_ID_PROP = QTextFormat.UserProperty + 1    # 占位符唯一 id(int)
PH_NAME_PROP = QTextFormat.UserProperty + 2  # 占位符名字(str,如"积分下限")

_PLACEHOLDER_TOKEN_RE = re.compile(r"(〔[^〕]*〕)")


class MathInput(QTextEdit):
    """计算器主输入框:支持富文本占位符"输入框"。

    占位符以 〔名字〕 形式出现在模板文本中,插入时渲染成高亮输入框;
    点击输入框发出 placeholderClicked(id, 名字) 信号,由外部弹出填写窗;
    填写后调用 replace_placeholder(id, 新文本) 把占位符替换为普通文本。
    """

    placeholderClicked = Signal(int, str)   # (占位符id, 名字)
    returnPressed = Signal()                # 回车 -> 执行计算

    def __init__(self, colors: dict, parent=None):
        super().__init__(parent)
        self._colors = colors
        self._next_id = 1
        self.setObjectName("inputEdit")     # 让 QSS QTextEdit#inputEdit 生效(白天深字/夜间浅字)
        self.setAcceptRichText(False)
        self.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self.setPlaceholderText("在此输入表达式,或使用下方键盘…")
        self.document().setDocumentMargin(8)

    # ------------------------------------------------------------- 插入

    def setPlainText(self, text: str) -> None:
        """重写:先重置光标字符格式再设文本。

        QTextEdit.setPlainText 内部用当前光标的 charFormat 插入全文,
        而 insert_template 后光标停在占位符段(带 PH_ID_PROP 属性),
        若不重置,新文本会继承占位符格式,导致 scan_placeholders 误报残留。
        """
        cur = self.textCursor()
        cur.setCharFormat(QTextCharFormat())
        self.setTextCursor(cur)
        super().setPlainText(text)

    def insert_pair(self, open_ch: str, close_ch: str) -> None:
        """插入成对符号,光标放到两者之间。"""
        cursor = self.textCursor()
        if cursor.hasSelection():
            cursor.insertText("")
        cursor.setCharFormat(QTextCharFormat())
        cursor.insertText(open_ch + close_ch)
        cursor.movePosition(QTextCursor.MoveOperation.Left, QTextCursor.MoveMode.MoveAnchor, len(close_ch))
        self.setTextCursor(cursor)
        self.setFocus()

    def insert_func(self, name: str) -> None:
        """插入 sin() / log() 等函数调用,并把光标放到括号内。"""
        cursor = self.textCursor()
        if cursor.hasSelection():
            cursor.insertText("")
        cursor.setCharFormat(QTextCharFormat())
        cursor.insertText(name + "()")
        cursor.movePosition(QTextCursor.MoveOperation.Left, QTextCursor.MoveMode.MoveAnchor, 1)
        self.setTextCursor(cursor)
        self.setFocus()

    def insert_plain(self, text: str) -> None:
        """在光标处插入普通文本(替换当前选区)。"""
        cursor = self.textCursor()
        if cursor.hasSelection():
            cursor.insertText("")
        cursor.setCharFormat(QTextCharFormat())  # 避免继承占位符格式
        cursor.insertText(text)
        self.setTextCursor(cursor)
        self.setFocus()

    def insert_template(self, template: str, default_after: str = "") -> None:
        """在光标处插入模板。模板中的 〔名字〕 为占位符输入框。

        插入后光标移到模板末尾;若给 default_after,则额外插入一段普通文本。
        """
        cursor = self.textCursor()
        if cursor.hasSelection():
            cursor.insertText("")
        base = cursor.position()
        for seg in _PLACEHOLDER_TOKEN_RE.split(template):
            if not seg:
                continue
            m = _PLACEHOLDER_TOKEN_RE.fullmatch(seg)
            if m:
                name = m.group(1)[1:-1]
                pid = self._next_id
                self._next_id += 1
                fmt = self._placeholder_format(pid, name)
                cursor.insertText(name, fmt)
            else:
                cursor.setCharFormat(QTextCharFormat())  # 普通段:重置格式
                cursor.insertText(seg)
        if default_after:
            cursor.setCharFormat(QTextCharFormat())
            cursor.insertText(default_after)
        self.setTextCursor(cursor)
        self.setFocus()

    # ------------------------------------------------------------- 查询/修改

    def scan_placeholders(self) -> list[tuple[int, str, int, int]]:
        """返回 [(id, 名字, 绝对起始, 绝对结束), ...],按文档顺序。"""
        result = []
        doc = self.document()
        block = doc.begin()
        while block.isValid():
            it = block.begin()
            base = block.position()
            while not it.atEnd():
                frag = it.fragment()
                fmt = frag.charFormat()
                pid = fmt.property(PH_ID_PROP)
                if pid is not None:
                    start = base + frag.position()
                    result.append((int(pid), str(fmt.property(PH_NAME_PROP)), start, start + frag.length()))
                it += 1
            block = block.next()
        return result

    def unfinished_placeholders(self) -> list[str]:
        """返回所有仍处于占位符状态的片段名字(未填写的输入项)。"""
        return [name for _, name, _, _ in self.scan_placeholders()]

    def replace_placeholder(self, pid: int, new_text: str) -> None:
        """把指定 id 的占位符替换为普通文本(光标移到最后)。"""
        for p_id, _name, start, end in self.scan_placeholders():
            if p_id == pid:
                cursor = QTextCursor(self.document())
                cursor.setPosition(start)
                cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
                cursor.setCharFormat(QTextCharFormat())  # 清除占位符格式
                cursor.insertText(new_text)
                self.setTextCursor(cursor)
                return

    def wrap_all(self, prefix: str, suffix: str) -> None:
        """把输入框当前全部内容包成 prefix + 原文 + suffix(保留占位符格式)。"""
        doc = self.document()
        cur = QTextCursor(doc)
        cur.movePosition(QTextCursor.MoveOperation.Start)
        cur.setCharFormat(QTextCharFormat())
        cur.insertText(prefix)
        cur.movePosition(QTextCursor.MoveOperation.End)
        cur.setCharFormat(QTextCharFormat())
        cur.insertText(suffix)
        self.moveCursor(QTextCursor.MoveOperation.End)
        self.setFocus()

    def refresh_placeholder_style(self, colors: dict) -> None:
        """主题切换后重刷占位符样式(保留 id/name 与内容)。"""
        self._colors = colors
        for _pid, _name, start, end in self.scan_placeholders():
            cursor = QTextCursor(self.document())
            cursor.setPosition(start)
            cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
            fmt = cursor.charFormat()
            pid = fmt.property(PH_ID_PROP)
            name = fmt.property(PH_NAME_PROP)
            if pid is not None and name is not None:
                cursor.setCharFormat(self._placeholder_format(int(pid), str(name)))

    # ------------------------------------------------------------- 事件

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            cursor = self.cursorForPosition(event.position().toPoint())
            click_pos = cursor.position()
            for pid, _name, start, end in self.scan_placeholders():
                if start <= click_pos < end:
                    self.placeholderClicked.emit(pid, _name)
                    event.accept()
                    return
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        # 回车在输入框内不换行,转交主窗口执行计算
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.returnPressed.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    # ------------------------------------------------------------- 内部

    def _placeholder_format(self, pid: int, name: str) -> QTextCharFormat:
        fmt = QTextCharFormat()
        c = self._colors
        fmt.setBackground(QColor(c["placeholder_bg"]))
        fmt.setForeground(QColor(c["placeholder_text"]))
        fmt.setFontWeight(700)
        fmt.setUnderlineStyle(QTextCharFormat.UnderlineStyle.SingleUnderline)
        fmt.setProperty(PH_ID_PROP, pid)
        fmt.setProperty(PH_NAME_PROP, name)
        return fmt
