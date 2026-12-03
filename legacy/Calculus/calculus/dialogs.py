"""对话框:占位符编辑、求导设置、历史记录、帮助窗口。"""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox, QTableWidget,
    QTableWidgetItem, QTextBrowser, QVBoxLayout, QWidget,
)

from .history import HistoryManager


class PlaceholderWindow(QDialog):
    """点击积分/对数占位符"输入框"后弹出的**非模态**输入窗。

    不阻塞主窗口,主键盘仍可点击输入(文本插入到本窗口的输入框);
    带实时手写格式。确定后发出 committed(pid, 文本)。
    """

    committed = Signal(int, str)

    def __init__(self, colors: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("填写参数")
        self.setWindowFlag(Qt.WindowType.Tool)     # 不占任务栏
        self.setModal(False)                        # 非模态
        self.setMinimumWidth(400)
        self._pid: int | None = None
        self._colors = colors

        from .mathtex import MathPreview

        lay = QVBoxLayout(self)
        self.tip = QLabel("请填写: ")
        self.tip.setObjectName("titleLabel")
        lay.addWidget(self.tip)

        self.edit = QLineEdit()
        self.edit.setObjectName("inputEdit")
        self.edit.setPlaceholderText("输入表达式,或直接使用主界面键盘…")
        self.edit.textChanged.connect(self._on_text_changed)
        self.edit.returnPressed.connect(self.commit)
        lay.addWidget(self.edit)

        self.preview = MathPreview(colors)
        self.preview.setMinimumHeight(52)
        lay.addWidget(self.preview)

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
        self._hint = QLabel()
        self._hint.setObjectName("hintLabel")
        lay.addWidget(self._hint)

    # ------------------------------------------------------------- 对外接口

    def open_for(self, pid: int, name: str) -> None:
        self._pid = pid
        self.tip.setText(f"填写: 「{name}」")
        self._hint.setText(f"例如: {self._example(name)}")
        self.edit.clear()
        self.preview.set_expression("")
        self.show()
        self.raise_()
        self.activateWindow()
        self.edit.setFocus()

    def insert(self, text: str) -> None:
        """主键盘路由:把文本插入本窗口输入框光标处。"""
        self.edit.insert(text)
        self.edit.setFocus()

    def wrap(self, prefix: str, suffix: str) -> None:
        cur = self.edit.text()
        self.edit.setText(prefix + cur + suffix)
        self.edit.setFocus()

    def commit(self) -> None:
        text = self.edit.text().strip()
        if self._pid is None:
            return
        if not text:
            self._flash_hint("内容不能为空,请先输入或点击「取消」")
            return
        self.committed.emit(self._pid, text)
        self.hide()

    def _flash_hint(self, msg: str) -> None:
        self.edit.setStyleSheet(
            "border: 2px solid #d64545; border-radius: 10px; padding: 8px;")
        self._hint.setText(msg)
        QTimer.singleShot(1200, self._restore_hint)

    def _restore_hint(self) -> None:
        self.edit.setStyleSheet("")
        self._hint.setText("")

    def refresh_colors(self, colors: dict) -> None:
        self._colors = colors
        self.preview.refresh_style(colors)
        self.preview.set_expression(self.edit.text())

    def is_open(self) -> bool:
        return self.isVisible()

    # ------------------------------------------------------------- 内部

    def _on_text_changed(self) -> None:
        self.preview.set_expression(self.edit.text())

    def closeEvent(self, event) -> None:
        # 非模态:关闭即隐藏,下次点击占位符继续复用
        self.hide()
        event.ignore()

    @staticmethod
    def _example(name: str) -> str:
        examples = {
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
        }
        return examples.get(name, "输入一个数学表达式")


class DerivativeDialog(QDialog):
    """求导设置:函数 / 变量 / 阶数。"""

    def __init__(self, current_expr: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("求导设置")
        self.setModal(True)
        self.setMinimumWidth(420)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.func_edit = QLineEdit(current_expr)
        self.func_edit.setObjectName("inputEdit")
        self.func_edit.setPlaceholderText("例如: x**3 + sin(x)")
        self.var_edit = QLineEdit("x")
        self.var_edit.setObjectName("inputEdit")
        self.order_spin = QSpinBox()
        self.order_spin.setRange(1, 999)
        self.order_spin.setValue(1)
        form.addRow("函数 f(x):", self.func_edit)
        form.addRow("求导变量:", self.var_edit)
        form.addRow("求导阶数 n:", self.order_spin)
        lay.addLayout(form)
        tip = QLabel("支持一阶、二阶及任意正整数阶求导,例如 n=2 表示 d²f/dx²。")
        tip.setObjectName("hintLabel")
        lay.addWidget(tip)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def build_template(self) -> str:
        return f"d({self.func_edit.text().strip() or '〔被积函数〕'}, {self.var_edit.text().strip() or 'x'}, {self.order_spin.value()})"


class HistoryDialog(QDialog):
    """历史记录窗口:搜索、回填、重算、删除、清空。"""

    exprSelected = Signal(str)     # 用户选择某条历史(回填)
    recalcRequested = Signal(str)  # 用户要求重新计算某表达式

    def __init__(self, history: HistoryManager, parent=None):
        super().__init__(parent)
        self.history = history
        self.setWindowTitle("计算历史记录 (hiscal.json)")
        self.resize(760, 480)
        lay = QVBoxLayout(self)

        search_row = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setObjectName("inputEdit")
        self.search_edit.setPlaceholderText("搜索表达式或结果…(回车确认)")
        self.search_edit.returnPressed.connect(self.refresh)
        search_row.addWidget(self.search_edit)
        clear_btn = QPushButton("清空全部")
        clear_btn.setObjectName("fnBtn")
        clear_btn.clicked.connect(self._clear_all)
        search_row.addWidget(clear_btn)
        lay.addLayout(search_row)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["时间", "表达式", "结果"])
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
        self.setWindowTitle("帮助 - 微积分计算器")
        self.resize(720, 560)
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
<h2>微积分计算器 使用帮助</h2>
<h3>一、基本输入</h3>
<p>输入区为<b>上下两框</b>:上框是原始输入(可编辑,含积分/对数的高亮"输入框");
下框实时显示<b>手写格式</b>(数学排版预览),输入时即可看到排版效果。按 <b>=(Enter)</b>(或键盘回车)执行计算。</p>
<ul>
<li>运算符:<code>+ - * /</code> 与 <code>^</code>(乘方)、<code>**</code> 也可</li>
<li>常量:<code>pi</code>(π)、<code>e</code>(自然常数)</li>
<li>常用函数:<code>sin cos tan csc sec cot</code>、<code>asin acos atan</code>、<code>exp</code>、<code>sqrt</code>、<code>abs</code>、
<code>ln</code>(自然对数)、<code>lg</code>(常用对数)、<code>log(x, 底数)</code>(任意底数)、<code>sinh cosh tanh</code> 等</li>
<li>阶乘:<code>5!</code>;百分号:<code>50%</code>;绝对值:<code>|x-1|</code></li>
<li>平方/立方可直接用 <code>²</code> <code>³</code> 按键</li>
</ul>
<h3>二、括号规则</h3>
<p>圆括号 <code>()</code>、中括号 <code>[]</code>、大括号 <code>{}</code> 一律作为普通分组括号使用,<b>最内层括号优先级最高</b>。
例如 <code>[x+1]*[x-1]</code> 等价于 <code>(x+1)*(x-1)</code>。</p>
<h3>三、不定积分</h3>
<p>点击左侧边栏 <b>∫</b>,输入框会出现积分模板;被积函数与积分变量是<b>高亮输入框</b>,
点击输入框弹出<b>填写窗口</b>(非模态,主界面键盘仍可点击输入,窗口内同样有手写格式)。
也支持直接输入:<code>∫(x**2, x)</code> 表示 ∫x²dx。</p>
<h3>四、定积分</h3>
<p>点击边栏 <b>∫ (上下限)</b>,模板含四个输入框:被积函数、变量、下限、上限,分别点击填写。
例:∫₀¹ x²dx 写作 <code>∫(x**2, x, 0, 1)</code>。上下限可为任意表达式(如 pi、e、x**2)。</p>
<h3>五、二重 / 三重积分</h3>
<p>点击边栏 <b>∫∫</b> 或 <b>∫∫∫</b>。变量对按<b>内层到外层</b>排列(对应数学书写 ∫∫ f dx dy)。
内层积分的上下限可以是外层变量的函数,用来描述积分区域。
例:区域 y 从 x² 到 x、x 从 0 到 1 上的 ∬x·y dA 写作
<code>∫∫(x*y, x, x**2, x, y, 0, 1)</code>。</p>
<h3>六、求导</h3>
<p>点击边栏 <b>d/dx</b> 打开求导设置,可填函数、变量与阶数(1 阶、2 阶……任意正整数阶)。
也可直接输入:<code>d(x**4, x, 2)</code> 表示 d²x⁴/dx²。</p>
<h3>七、对数</h3>
<p><code>ln(x)</code> 自然对数;<code>lg(x)</code> 常用对数(底数 10);
键盘 <b>log</b> 键生成 <code>log(真数, 底数)</code> 模板,底数输入框可点击修改,如 <code>log(8, 2)=3</code>。</p>
<h3>八、绘图</h3>
<p>菜单栏「工具 → 绘图」或工具栏 📈 按钮:一元函数画 2D 曲线,二元函数画 3D 曲面;
若输入是定积分,会同时画出被积函数与积分区域填充。</p>
<h3>九、历史记忆</h3>
<p>每次计算结果自动保存在程序目录下 <code>hiscal.json</code>。点击工具栏「历史」或菜单「工具 → 历史记录」,
可搜索、回填、重新计算或删除记录。</p>
<h3>十、界面</h3>
<ul>
<li><b>主题切换</b>:菜单「视图」或工具栏 ☀/🌙 按钮,白天/夜间模式</li>
<li><b>清除</b> 键清空输入;<b>←</b> 退格;<b>空格</b> 插入空格</li>
<li><b>√ / 1/x / exp / |x|</b> 键把当前输入整体包裹(如先输入 x+1,再点 1/x 得 1/(x+1))</li>
</ul>
<h3>十一、错误提示</h3>
<ul>
<li><b>表达式格式不正确: …</b> —— 括号不全、积分缺少上下限、占位符未填写等,请按提示修正后重输</li>
<li><b>表达式过于复杂, 无法求出!</b> —— 该积分的解析解不存在(如 ∫xˣdx),可尝试改用定积分</li>
</ul>
"""
