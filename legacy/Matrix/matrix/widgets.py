"""自定义控件:矩阵输入框(支持可点击的矩阵元素"格子"占位符)。

用户点击边栏尺寸按钮(2x2/3x3/自定义…)后,输入框插入形如
  [[□, □], [□, □]]
的矩阵模板,每个 □ 是一个高亮"格子"占位符:
- 点击格子 -> 发出 placeholderClicked(id, 名字) 信号,由主窗口弹出非模态填写窗;
- 填写后 replace_placeholder 把格子替换为普通文本;
- 回车跳格:next_placeholder_id 返回下一个格子,主窗口据此自动打开下一个填写窗。
"""

from __future__ import annotations

import re

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor, QTextFormat
from PySide6.QtWidgets import QScrollArea, QTextEdit

PH_ID_PROP = QTextFormat.UserProperty + 1    # 占位符唯一 id(int)
PH_NAME_PROP = QTextFormat.UserProperty + 2  # 占位符名字(str,如 "1,1")

_PLACEHOLDER_TOKEN_RE = re.compile(r"(〔[^〕]*〕)")


class ChainScrollArea(QScrollArea):
    """操作链滚动区:鼠标位于框内滚轮时控制**水平**滚动条。

    上滚 -> 向左划, 下滚 -> 向右划(操作链很长, 主要横向滚动)。
    """

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if delta:
            hbar = self.horizontalScrollBar()
            hbar.setValue(hbar.value() - delta)
            event.accept()
            return
        super().wheelEvent(event)


class MatrixInput(QTextEdit):
    """计算器主输入框:支持矩阵"格子"占位符与普通表达式输入。

    占位符以 〔名字〕 形式出现在模板文本中,插入时渲染成高亮格子(显示 □);
    点击格子发出 placeholderClicked(id, 名字);填写后 replace_placeholder 替换;
    回车发出 returnPressed(主窗口决定:确认填写窗 or 执行计算)。
    """

    placeholderClicked = Signal(int, str)   # (占位符id, 名字)
    returnPressed = Signal()                # 回车 -> 执行计算

    def __init__(self, colors: dict, parent=None):
        super().__init__(parent)
        self._colors = colors
        self._next_id = 1
        self.setAcceptRichText(False)
        self.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self.setPlaceholderText("在此输入矩阵或表达式, 或使用下方键盘与左边栏…")
        self.document().setDocumentMargin(8)

    # ------------------------------------------------------------- 插入

    def insert_pair(self, open_ch: str, close_ch: str) -> None:
        """插入成对符号,光标放到两者之间。"""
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
        """插入 sin() / log() 等函数调用,并把光标放到括号内。"""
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
        """在光标处插入普通文本(替换当前选区)。"""
        cursor = self.textCursor()
        if cursor.hasSelection():
            cursor.insertText("")
        cursor.setCharFormat(QTextCharFormat())  # 避免继承占位符格式
        cursor.insertText(text)
        self.setTextCursor(cursor)
        self.setFocus()

    def insert_template(self, template: str) -> None:
        """在光标处插入模板,模板中的 〔名字〕 为占位符输入框。"""
        cursor = self.textCursor()
        if cursor.hasSelection():
            cursor.insertText("")
        for seg in _PLACEHOLDER_TOKEN_RE.split(template):
            if not seg:
                continue
            m = _PLACEHOLDER_TOKEN_RE.fullmatch(seg)
            if m:
                name = m.group(1)[1:-1]
                pid = self._next_id
                self._next_id += 1
                cursor.insertText("□", self._placeholder_format(pid, name))
            else:
                cursor.setCharFormat(QTextCharFormat())
                cursor.insertText(seg)
        self.setTextCursor(cursor)
        self.setFocus()

    def insert_matrix(self, rows: int, cols: int) -> list[int]:
        """插入 rows×cols 的矩阵模板 [[□, □], [□, □]],返回**实际插入**的占位符 id 列表(按行优先)。

        生成后光标移到第一个格子处,便于用户直接回车开始填写。
        """
        row_texts = []
        for r in range(1, rows + 1):
            cells = [f"〔{r},{c}〕" for c in range(1, cols + 1)]
            row_texts.append("[" + ", ".join(cells) + "]")
        template = "[" + ", ".join(row_texts) + "]"
        self.insert_template(template)
        # 返回实际插入的占位符 id(文档顺序)
        phs = self.scan_placeholders()
        ids = [pid for pid, _n, _s, _e in phs]
        if phs:
            cursor = QTextCursor(self.document())
            cursor.setPosition(phs[0][2])
            self.setTextCursor(cursor)
        self.setFocus()
        return ids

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
                    result.append((int(pid), str(fmt.property(PH_NAME_PROP)),
                                   start, start + frag.length()))
                it += 1
            block = block.next()
        return result

    def unfinished_placeholders(self) -> list[str]:
        """返回所有仍处于占位符状态的片段名字(未填写的输入项)。"""
        return [name for _, name, _, _ in self.scan_placeholders()]

    def next_placeholder_id(self, after_pid: int | None = None) -> int | None:
        """返回 after_pid 之后的第一个占位符 id;没有则返回 None。"""
        phs = self.scan_placeholders()
        if after_pid is None:
            return phs[0][0] if phs else None
        for pid, _name, _s, _e in phs:
            if pid > after_pid:
                return pid
        return None

    def placeholder_id_at(self, pos: int) -> int | None:
        """返回文档位置 pos 所在占位符 id(用于点击定位)。"""
        for pid, _name, start, end in self.scan_placeholders():
            if start <= pos < end:
                return pid
        return None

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
            pid = self.placeholder_id_at(cursor.position())
            if pid is not None:
                name = self._name_of(pid)
                self.placeholderClicked.emit(pid, name)
                event.accept()
                return
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        # 回车在输入框内不换行,转交主窗口处理(填写窗确认 or 计算)
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.returnPressed.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    # ------------------------------------------------------------- 内部

    def _name_of(self, pid: int) -> str:
        for p_id, name, _s, _e in self.scan_placeholders():
            if p_id == pid:
                return name
        return "输入框"

    def _placeholder_format(self, pid: int, name: str) -> QTextCharFormat:
        fmt = QTextCharFormat()
        c = self._colors
        fmt.setBackground(QColor(c["placeholder_bg"]))
        fmt.setForeground(QColor(c["placeholder_text"]))
        fmt.setFontWeight(700)
        fmt.setProperty(PH_ID_PROP, pid)
        fmt.setProperty(PH_NAME_PROP, name)
        return fmt
