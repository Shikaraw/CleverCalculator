"""对话框:多占位符填写窗、求解条件、欧拉方程阶数、历史记录、帮助窗口。"""

from __future__ import annotations

import re

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMessageBox, QPushButton, QScrollArea,
    QSpinBox, QTableWidget, QTableWidgetItem, QTextBrowser, QVBoxLayout,
    QWidget,
)

from .history import HistoryManager

# 条件格式:y'|x=0=1 或 y'(0)=1(与引擎一致)
_COND_RE = re.compile(r"^\s*([A-Za-z]'*)\s*\|\s*([A-Za-z]\w*)\s*=\s*(.+?)\s*=\s*(.+?)\s*$")
_COND_RE2 = re.compile(r"^\s*([A-Za-z]'*)\s*\(([^()]+)\)\s*=\s*(.+?)\s*$")


class MultiPlaceholderWindow(QDialog):
    """点击占位符"输入框"后弹出的**非模态**填写窗。

    与微积分计算器不同的是:一次显示输入框中**所有**未填写的占位符,
    允许用户一次性填完多个输入框;主键盘仍可点击输入(插入到当前聚焦行)。
    确定后发出 committed([(pid, 文本), ...])。
    """

    committed = Signal(list)

    def __init__(self, colors: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("填写参数")
        self.setWindowFlag(Qt.WindowType.Tool)     # 不占任务栏
        self.setModal(False)                        # 非模态
        self.setMinimumWidth(460)
        self._colors = colors
        self.rows: list[tuple[int, str, QLineEdit]] = []
        self._active_pid: int | None = None

        from .mathtex import MathPreview

        lay = QVBoxLayout(self)
        self.tip = QLabel("请填写以下参数(可直接使用主界面键盘):")
        self.tip.setObjectName("titleLabel")
        lay.addWidget(self.tip)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self._body = QWidget()
        self._form = QVBoxLayout(self._body)
        self._form.setContentsMargins(0, 0, 0, 0)
        self._form.setSpacing(8)
        self._scroll.setWidget(self._body)
        lay.addWidget(self._scroll, 1)

        btn_row = QHBoxLayout()
        ok_btn = QPushButton("确定 (Enter)")
        ok_btn.setObjectName("accentBtn")
        ok_btn.clicked.connect(self.commit)
        cancel_btn = QPushButton("取消")
        cancel_btn.setObjectName("fnBtn")
        cancel_btn.clicked.connect(self.hide)
        btn_row.addStretch(1)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(ok_btn)
        lay.addLayout(btn_row)
        self._hint = QLabel("")
        self._hint.setObjectName("hintLabel")
        lay.addWidget(self._hint)

    # ------------------------------------------------------------- 对外接口

    def open_for(self, placeholders: list[tuple[int, str]]) -> None:
        """placeholders: [(pid, 名字), ...],重建所有输入行(彻底清掉旧行,防止残留)。"""
        # 在容器 widget 上查找(QLayout.findChildren 不可靠),旧行全部移除并删除
        for w in self._body.findChildren(QLineEdit):
            w.setParent(None)
            w.deleteLater()
        for w in self._body.findChildren(QLabel):
            if w is self.tip or w is self._hint:
                continue
            w.setParent(None)
            w.deleteLater()
        self.rows = []
        for pid, name in placeholders:
            row = QHBoxLayout()
            label = QLabel(name)
            label.setObjectName("hintLabel")
            label.setMinimumWidth(120)
            edit = QLineEdit()
            edit.setObjectName("inputEdit")
            edit.setPlaceholderText(f"填写「{name}」")
            edit.returnPressed.connect(self.commit)
            edit.textChanged.connect(self._on_row_focus)
            edit.textChanged.connect(self._on_text_changed)
            edit.installEventFilter(self)
            row.addWidget(label)
            row.addWidget(edit, 1)
            self._form.addLayout(row)
            self.rows.append((pid, name, edit))
        if self.rows:
            self.rows[0][2].setFocus()
            self._active_pid = self.rows[0][0]
        self._hint.setText("可输入数学表达式;点击输入框后主界面键盘会输入到对应位置")
        self.show()
        self.raise_()
        self.activateWindow()

    def eventFilter(self, obj, event):
        # 记录最后聚焦的输入框,主键盘路由到它
        if event.type() == event.Type.FocusIn and isinstance(obj, QLineEdit):
            for pid, _name, edit in self.rows:
                if edit is obj:
                    self._active_pid = pid
                    break
        return super().eventFilter(obj, event)

    def _active_edit(self) -> QLineEdit | None:
        if self._active_pid is not None:
            for pid, _name, edit in self.rows:
                if pid == self._active_pid:
                    return edit
        return self.rows[0][2] if self.rows else None

    def insert(self, text: str) -> None:
        """主键盘路由:把文本插入当前聚焦行。"""
        edit = self._active_edit()
        if edit is not None:
            edit.insert(text)
            edit.setFocus()

    def wrap(self, prefix: str, suffix: str) -> None:
        edit = self._active_edit()
        if edit is not None:
            cur = edit.text()
            edit.setText(prefix + cur + suffix)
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

    def commit(self) -> None:
        items = []
        missing = []
        for pid, name, edit in self.rows:
            text = edit.text().strip()
            if text:
                items.append((pid, text))
            else:
                missing.append(name)
        if items:
            self.committed.emit(items)
        if missing:
            self._hint.setText("以下项未填写,将保留为可点击的输入框: " + "、".join(missing))
        else:
            self.hide()

    def _on_row_focus(self) -> None:
        pass

    def _on_text_changed(self) -> None:
        self._hint.setText("可输入数学表达式;点击输入框后主界面键盘会输入到对应位置")

    def refresh_colors(self, colors: dict) -> None:
        self._colors = colors

    def is_open(self) -> bool:
        return self.isVisible()

    def closeEvent(self, event) -> None:
        # 非模态:关闭即隐藏,下次点击占位符继续复用
        self.hide()
        event.ignore()


class ConditionsDialog(QDialog):
    """求解条件窗口:添加 / 删除 / 清空多个初值条件。

    条件格式: y'|x=0=1、y|x=1=2、y''|x=0=0 (也可写作 y'(0)=1)。
    不添加条件 → 得到通解;添加条件 → 得到特解。
    """

    def __init__(self, conditions: list[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle("求解条件(初值条件)")
        self.setModal(True)
        self.resize(520, 420)
        self._conds: list[str] = list(conditions)
        lay = QVBoxLayout(self)

        tip = QLabel(
            "输入初值/边值条件,格式: y'|x=0=1(或 y'(0)=1)。\n"
            "多个条件可分别添加;不添加条件则求通解,添加条件则求特解。")
        tip.setObjectName("hintLabel")
        lay.addWidget(tip)

        add_row = QHBoxLayout()
        self.add_edit = QLineEdit()
        self.add_edit.setObjectName("inputEdit")
        self.add_edit.setPlaceholderText("例如 y'|x=0=1 或 y|x=1=2…")
        self.add_edit.returnPressed.connect(self._add)
        add_row.addWidget(self.add_edit, 1)
        add_btn = QPushButton("添加条件")
        add_btn.setObjectName("accentBtn")
        add_btn.clicked.connect(self._add)
        add_row.addWidget(add_btn)
        lay.addLayout(add_row)
        self._add_hint = QLabel("")
        self._add_hint.setObjectName("hintLabel")
        lay.addWidget(self._add_hint)

        self.listw = QListWidget()
        self.listw.setObjectName("inputEdit")
        lay.addWidget(self.listw, 1)

        btn_row = QHBoxLayout()
        del_btn = QPushButton("删除选中")
        del_btn.setObjectName("fnBtn")
        del_btn.clicked.connect(self._delete)
        clear_btn = QPushButton("清空全部")
        clear_btn.setObjectName("fnBtn")
        clear_btn.clicked.connect(self._clear)
        btn_row.addWidget(del_btn)
        btn_row.addWidget(clear_btn)
        btn_row.addStretch(1)
        ok_btn = QPushButton("确定")
        ok_btn.setObjectName("accentBtn")
        ok_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton("取消")
        cancel_btn.setObjectName("fnBtn")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(ok_btn)
        lay.addLayout(btn_row)
        self._refresh()

    # ------------------------------------------------------------- 内部

    def _parse_ok(self, text: str) -> bool:
        return bool(_COND_RE.match(text) or _COND_RE2.match(text))

    def _add(self) -> None:
        text = self.add_edit.text().strip()
        if not text:
            self._add_hint.setText("请先输入条件")
            return
        if not self._parse_ok(text):
            self._add_hint.setText(f"格式不正确: {text!r},应为 y'|x=0=1 或 y'(0)=1")
            return
        if text in self._conds:
            self._add_hint.setText("该条件已存在")
            return
        self._conds.append(text)
        self.add_edit.clear()
        self._add_hint.setText(f"已添加: {text}")
        self._refresh()

    def _delete(self) -> None:
        row = self.listw.currentRow()
        if row < 0:
            QMessageBox.information(self, "提示", "请先选择一条条件。")
            return
        del self._conds[row]
        self._refresh()

    def _clear(self) -> None:
        if not self._conds:
            return
        ret = QMessageBox.question(self, "确认", "真的要清空全部求解条件吗?")
        if ret == QMessageBox.StandardButton.Yes:
            self._conds = []
            self._refresh()

    def _refresh(self) -> None:
        self.listw.clear()
        for c in self._conds:
            item = QListWidgetItem(self._friendly(c))
            item.setToolTip(c)
            self.listw.addItem(item)
        self._add_hint.setText(f"当前共 {len(self._conds)} 个条件")

    @staticmethod
    def _friendly(text: str) -> str:
        m = _COND_RE.match(text)
        if m:
            func, var, x0, val = m.groups()
            return f"{func}({var}={x0}) = {val}"
        m2 = _COND_RE2.match(text)
        if m2:
            func, x0, val = m2.groups()
            return f"{func}({x0}) = {val}"
        return text

    def conditions(self) -> list[str]:
        return list(self._conds)


class OrderDialog(QDialog):
    """欧拉方程预设:输入阶数 n。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("欧拉方程 - 阶数")
        self.setModal(True)
        self.setMinimumWidth(360)
        lay = QVBoxLayout(self)
        tip = QLabel(
            "欧拉方程: xⁿy⁽ⁿ⁾+p₁xⁿ⁻¹y⁽ⁿ⁻¹⁾+…+pₙ₋₁xy'+pₙy=f(x)\n"
            "请选择方程的阶数 n:")
        tip.setObjectName("hintLabel")
        lay.addWidget(tip)
        self.spin = QSpinBox()
        self.spin.setRange(1, 6)
        self.spin.setValue(2)
        self.spin.setObjectName("inputEdit")
        lay.addWidget(self.spin)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def value(self) -> int:
        return self.spin.value()


class HistoryDialog(QDialog):
    """历史记录窗口:搜索、回填、重算、删除、清空。"""

    exprSelected = Signal(str)     # 用户选择某条历史(回填)
    recalcRequested = Signal(str)  # 用户要求重新计算某表达式

    def __init__(self, history: HistoryManager, parent=None):
        super().__init__(parent)
        self.history = history
        self.setWindowTitle("求解历史记录 (hiscal.json)")
        self.resize(760, 480)
        lay = QVBoxLayout(self)

        search_row = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setObjectName("inputEdit")
        self.search_edit.setPlaceholderText("搜索方程或结果…(回车确认)")
        self.search_edit.returnPressed.connect(self.refresh)
        search_row.addWidget(self.search_edit)
        clear_btn = QPushButton("清空全部")
        clear_btn.setObjectName("fnBtn")
        clear_btn.clicked.connect(self._clear_all)
        search_row.addWidget(clear_btn)
        lay.addLayout(search_row)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["时间", "方程", "结果"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.doubleClicked.connect(self._fill_selected)
        lay.addWidget(self.table)

        btn_row = QHBoxLayout()
        fill_btn = QPushButton("回填到输入框")
        fill_btn.setObjectName("accentBtn")
        fill_btn.clicked.connect(self._fill_selected)
        recalc_btn = QPushButton("重新计算")
        recalc_btn.setObjectName("fnBtn")
        recalc_btn.clicked.connect(self._recalc_selected)
        del_btn = QPushButton("删除选中")
        del_btn.setObjectName("fnBtn")
        del_btn.clicked.connect(self._delete_selected)
        close_btn = QPushButton("关闭")
        close_btn.setObjectName("fnBtn")
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(fill_btn)
        btn_row.addWidget(recalc_btn)
        btn_row.addWidget(del_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(close_btn)
        lay.addLayout(btn_row)
        self.refresh()

    def refresh(self) -> None:
        rows = self.history.search(self.search_edit.text())
        self.table.setRowCount(len(rows))
        for r, e in enumerate(rows):
            self.table.setItem(r, 0, QTableWidgetItem(e["time"]))
            self.table.setItem(r, 1, QTableWidgetItem(e["expr"]))
            self.table.setItem(r, 2, QTableWidgetItem(e["result"]))
        self._rows = rows  # 记录当前行 -> 原始条目顺序

    def _selected_index(self) -> int | None:
        sel = self.table.selectionModel().selectedRows()
        if not sel:
            QMessageBox.information(self, "提示", "请先在列表中选择一条记录。")
            return None
        return sel[0].row()

    def _fill_selected(self, *_) -> None:
        idx = self._selected_index()
        if idx is None or idx >= len(self._rows):
            return
        self.exprSelected.emit(self._rows[idx]["expr"])
        self.accept()

    def _recalc_selected(self) -> None:
        idx = self._selected_index()
        if idx is None or idx >= len(self._rows):
            return
        self.recalcRequested.emit(self._rows[idx]["expr"])

    def _delete_selected(self) -> None:
        idx = self._selected_index()
        if idx is None:
            return
        entry = self._rows[idx]
        original = next(
            (i for i, e in enumerate(self.history.search()) if e is entry), -1
        )
        if original >= 0:
            self.history.remove_at(original)
            self.refresh()

    def _clear_all(self) -> None:
        if not self.history.search():
            return
        ret = QMessageBox.question(self, "确认", "真的要清空全部历史记录吗?")
        if ret == QMessageBox.StandardButton.Yes:
            self.history.clear()
            self.refresh()


class HelpDialog(QDialog):
    """帮助窗口:重要用法与功能介绍。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("帮助 - 微分方程求解器")
        self.resize(760, 600)
        lay = QVBoxLayout(self)
        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        browser.setHtml(_HELP_HTML)
        lay.addWidget(browser)
        close_btn = QPushButton("关闭")
        close_btn.setObjectName("accentBtn")
        close_btn.clicked.connect(self.accept)
        lay.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)


_HELP_HTML = """
<h2>微分方程求解器 使用帮助</h2>
<p>CleverCalculator 多功能计算器的子项目,按大学《高等数学》(同济版)
常微分方程章节的方法求解,界面风格与微积分计算器一致。</p>

<h3>一、输入方程</h3>
<ul>
<li>导数记号:<b>撇号</b>表示求导,<code>y'</code> 一阶、<code>y''</code> 二阶、
<code>y'''</code> 三阶(变量后几个撇号就是几阶导);也支持 <code>y^(n)</code>、<code>y^((n))</code></li>
<li>也支持 <code>dy/dx=…</code> 写法</li>
<li>方程可含等号:如 <code>y''+3*y'+2*y=0</code>、<code>y'=x**2+y</code>;
也可以不写等号,如 <code>y'-2*x*y</code>(视为等于 0)</li>
<li>常用函数:<code>sin cos tan csc sec cot ln lg log(x,底数) exp sqrt abs</code> 等;
常量 <code>pi</code>(π)、<code>e</code></li>
<li>按键盘 <b>=(Enter)</b>(或键盘回车)执行求解</li>
</ul>

<h3>二、左侧边栏预设(自动生成模板)</h3>
<ol>
<li><b>齐次方程</b>:y'=f(u),输入关于 u 的表达式(<b>u=y/x</b>)</li>
<li><b>可化为齐次的方程</b>:y'=(ax+by+c)/(a₁x+b₁y+c₁),分别输入分子、分母</li>
<li><b>一阶线性</b>:y'+P(x)y=Q(x),分别输入 P(x)、Q(x)</li>
<li><b>伯努利方程</b>:y'+P(x)y=Q(x)yⁿ,输入 P(x)、Q(x)、n</li>
<li><b>二阶线性</b>:y''+P(x)y'+Q(x)y=f(x);f(x) 填 0 或不填即齐次</li>
<li><b>常系数齐次</b>:y''+py'+qy=0,输入常数 p、q(特征根法)</li>
<li><b>常系数非齐次(指数型)</b>:y''+py'+qy=e^(λx)·Pm(x),输入 p、q、λ、Pm(x)</li>
<li><b>常系数非齐次(三角型)</b>:y''+py'+qy=e^(λx)[Pl(x)cos(wx)+Qn(x)sin(wx)],
输入 p、q、λ、Pl(x)、Qn(x)、w</li>
<li><b>欧拉方程</b>:xⁿy⁽ⁿ⁾+p₁xⁿ⁻¹y⁽ⁿ⁻¹⁾+…+pₙ₋₁xy'+pₙy=f(x),
先选择阶数 n,再依次输入 p₁…pₙ 与 f(x)</li>
</ol>
<p>点击模板中<b>高亮的小框</b>(占位符),会弹出填写窗口;
多个小框会在<b>同一个窗口</b>全部显示,可一次性填完(主界面键盘仍可输入)。</p>

<h3>三、求解条件(初值/边值条件)</h3>
<p>工具栏「🧷 条件」或菜单「工具 → 求解条件」,可添加多个条件,
格式:<code>y'|x=0=1</code>(即 y'(0)=1)、<code>y|x=1=2</code>、<code>y''|x=0=0</code>;
也支持括号写法 <code>y'(0)=1</code>。</p>
<ul>
<li>不添加条件 → 得到<b>通解</b>(含任意常数 C₁、C₂…)</li>
<li>添加条件 → 得到<b>特解</b>(把条件代入通解确定常数)</li>
<li>也可以先不加条件求出通解,再添加条件重新计算得特解</li>
</ul>

<h3>四、支持的方程类型(同济版教材)</h3>
<ul>
<li><b>一阶</b>:可分离变量、齐次方程(含可化为齐次的)、一阶线性、伯努利,
以及 y'=f(ax+by) 代换型、直接积分等</li>
<li><b>可降阶的高阶</b>:y⁽ⁿ⁾=f(x) 逐次积分、y''=f(x,y') 缺因变量型、
y''=f(y,y') 缺自变量型</li>
<li><b>高阶线性</b>:解的结构(齐次通解+非齐次特解)、常数变易法</li>
<li><b>常系数齐次</b>:特征根法(按实根/重根/复根分别构造解)</li>
<li><b>常系数非齐次</b>:待定系数法(f=e^(λx)Pm(x) 与
f=e^(λx)[Plcos(wx)+Qnsin(wx)] 两类)</li>
<li><b>欧拉方程</b>:x=eᵗ 化为常系数再求解</li>
</ul>

<h3>五、结果与界面</h3>
<ul>
<li>结果显示<b>解法名称</b>与<b>通解/特解</b>;右边为手写格式(数学排版)</li>
<li><b>主题切换</b>:菜单「视图」或工具栏 ☀/🌙 按钮</li>
<li><b>历史记忆</b>:每次求解自动保存到 hiscal.json,可搜索 / 回填 / 重算 / 删除</li>
<li><b>键盘</b>:与微积分计算器相同,新增 <b>'</b>(一撇)键输入求导符号</li>
</ul>
"""
