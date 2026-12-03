"""对话框:矩阵格子填写窗、自定义矩阵、历史记录(手写链)、帮助。"""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox, QTableWidget,
    QTableWidgetItem, QTextBrowser, QVBoxLayout,
)

from .history import HistoryManager
from .mathtex import MathPreview, render_chain

_PLACEHOLDER_EXAMPLES = {
    "1,1": "1", "1,2": "2", "2,1": "3", "2,2": "4",
    "阶数": "3(正整数)",
    "函数表达式": "x**2 + sin(x)", "求导变量": "x", "求导阶数": "2",
    "被积函数": "x**2", "积分下限": "0", "积分上限": "pi",
    "真数": "8", "底数": "2",
}


class PlaceholderWindow(QDialog):
    """点击矩阵"格子"(或模板输入框)后弹出的**非模态**填写窗。

    不阻塞主窗口,主键盘仍可点击输入(文本插入到本窗口的输入框);
    确定后发出 committed(pid, 文本);主窗口可借此自动打开下一个格子。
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

        from .mathtex import MathPreview as MP

        lay = QVBoxLayout(self)
        self.tip = QLabel("请填写: ")
        self.tip.setObjectName("titleLabel")
        lay.addWidget(self.tip)

        self.edit = QLineEdit()
        self.edit.setObjectName("inputEdit")
        self.edit.setPlaceholderText("输入数字或表达式, 或直接使用主界面键盘…")
        self.edit.textChanged.connect(self._on_text_changed)
        self.edit.returnPressed.connect(self.commit)
        lay.addWidget(self.edit)

        self.preview = MP(colors)
        self.preview.setMinimumHeight(44)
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
        self.tip.setText(f"填写: 「{name}」(回车自动跳下一个格子)")
        self._hint.setText(f"例如: {_PLACEHOLDER_EXAMPLES.get(name, '输入一个数或表达式')}")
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

    def commit(self) -> None:
        text = self.edit.text().strip()
        if self._pid is None:
            return
        if not text:
            self._flash_hint("内容不能为空, 请先输入或点击「取消」")
            return
        pid = self._pid
        # 延迟到当前键盘事件栈完全结束后再通知主窗口跳格,
        # 避免 Qt 在 Enter 事件链中(C++ 层)先隐藏窗口再重新显示产生竞态。
        QTimer.singleShot(0, lambda: self.committed.emit(pid, text))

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
        self.hide()
        event.ignore()


class CustomMatrixDialog(QDialog):
    """自定义矩阵:行数 × 列数。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("自定义矩阵")
        self.setModal(True)
        self.setMinimumWidth(340)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.rows_spin = QSpinBox()
        self.rows_spin.setRange(1, 12)
        self.rows_spin.setValue(3)
        self.cols_spin = QSpinBox()
        self.cols_spin.setRange(1, 12)
        self.cols_spin.setValue(3)
        form.addRow("行数:", self.rows_spin)
        form.addRow("列数:", self.cols_spin)
        lay.addLayout(form)
        tip = QLabel("点击确定后在输入框生成矩阵, 依次填入每个元素(回车跳下一格)。")
        tip.setObjectName("hintLabel")
        tip.setWordWrap(True)
        lay.addWidget(tip)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def shape(self) -> tuple[int, int]:
        return self.rows_spin.value(), self.cols_spin.value()


class HistoryDialog(QDialog):
    """历史记录窗口:每行显示 时间 + 手写操作链(大箭头/变换标记) + 文本。

    支持搜索、回填(链的最终矩阵)、删除、清空。
    """

    fillRequested = Signal(str)  # 回填最终矩阵/表达式到输入框

    def __init__(self, history: HistoryManager, colors: dict | None = None, parent=None):
        super().__init__(parent)
        self.history = history
        self._text_color = (colors or {}).get("text", "#1e2430")
        self.setWindowTitle("计算历史记录 (hiscal.json)")
        self.resize(880, 520)
        lay = QVBoxLayout(self)

        search_row = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setObjectName("inputEdit")
        self.search_edit.setPlaceholderText("搜索矩阵、变换标记或结果…(回车确认)")
        self.search_edit.returnPressed.connect(self.refresh)
        search_row.addWidget(self.search_edit)
        clear_btn = QPushButton("清空全部")
        clear_btn.setObjectName("fnBtn")
        clear_btn.clicked.connect(self._clear_all)
        search_row.addWidget(clear_btn)
        lay.addLayout(search_row)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["时间", "手写记录", "文本"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.doubleClicked.connect(self._fill_selected)
        lay.addWidget(self.table)

        btn_row = QHBoxLayout()
        fill_btn = QPushButton("回填到输入框")
        fill_btn.setObjectName("accentBtn")
        fill_btn.clicked.connect(self._fill_selected)
        del_btn = QPushButton("删除选中")
        del_btn.setObjectName("fnBtn")
        del_btn.clicked.connect(self._delete_selected)
        close_btn = QPushButton("关闭")
        close_btn.setObjectName("fnBtn")
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(fill_btn)
        btn_row.addWidget(del_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(close_btn)
        lay.addLayout(btn_row)
        self.refresh()

    # ------------------------------------------------------------- 数据

    def refresh(self) -> None:
        rows = self.history.search(self.search_edit.text())
        self.table.setRowCount(len(rows))
        for r, e in enumerate(rows):
            self.table.setItem(r, 0, QTableWidgetItem(e["time"]))
            steps = e.get("steps", [])
            # 手写链(用当前主题文字色, 避免夜间模式下深色文字看不见)
            pix = render_chain(steps, self._text_color)
            label = QLabel()
            label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            label.setMargin(4)
            if pix is not None and not pix.isNull():
                label.setPixmap(pix.scaledToHeight(min(pix.height(), 96),
                                                   Qt.TransformationMode.SmoothTransformation))
                self.table.setRowHeight(r, min(pix.height(), 96) + 10)
            else:
                label.setText("(无法渲染)")
                self.table.setRowHeight(r, 40)
            self.table.setCellWidget(r, 1, label)
            # 文本描述
            desc = _steps_to_text(steps)
            self.table.setItem(r, 2, QTableWidgetItem(desc))
        self._rows = rows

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
        final = _final_text(self._rows[idx].get("steps", []))
        if final:
            self.fillRequested.emit(final)
        self.accept()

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


def _steps_to_text(steps: list[dict]) -> str:
    """把操作链转成可读文本描述。"""
    out = []
    for st in steps:
        kind = st.get("kind")
        if kind == "start":
            out.append(st.get("text", ""))
        elif kind == "transform":
            out.append(f"--({st.get('label', '')})--> {st.get('result', '')}")
        elif kind == "judge":
            out.append(f"--({st.get('label', '?')})--> {st.get('result', '')}")
        elif kind == "normal":
            out.append(f"{st.get('text', '')} = {st.get('result', '')}")
    return " ".join(out)


def _final_text(steps: list[dict]) -> str:
    """返回操作链的最终矩阵/表达式文本(最后一个非判断步骤的状态)。"""
    final = ""
    for st in steps:
        kind = st.get("kind")
        if kind == "start":
            final = st.get("text", "")
        elif kind == "transform":
            final = st.get("result", "")
        elif kind == "normal":
            final = st.get("result", "")
        # judge 不改变输入状态
    return final


class HelpDialog(QDialog):
    """帮助窗口:重要用法与功能介绍。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("帮助 - 矩阵计算器")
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
<h2>矩阵计算器 使用帮助</h2>
<h3>一、输入矩阵</h3>
<p>点击左侧边栏的 <b>2x2 / 3x3 / 4x4 / 5x5 / 2x3 / 3x2</b> 或 <b>自定义</b>,
输入框会生成对应大小的矩阵,每个元素是一个<b>高亮格子</b>。
点击格子(或直接回车)弹出<b>填写窗</b>,输入数字后按 <b>回车</b> 自动跳到下一个格子;
全部填完后再按回车(或点「=」键)执行计算。</p>
<p>也可以直接输入矩阵文本:<code>[[1, 2], [3, 4]]</code>。
字母 <b>A B C D</b> 表示任意矩阵,<b>a b c k α β</b> 表示常数,可参与符号运算(如 <code>A+B</code>、<code>2*A</code>、<code>det(A)</code>)。</p>
<h3>二、键盘操作</h3>
<ul>
<li><b>|A|</b> 行列式(也可写 <code>det(A)</code> 或 <code>|A|</code>);<b>Aᵀ</b> 转置;<b>A⁻¹</b> 逆矩阵;<b>A*</b> 伴随矩阵</li>
<li><b>r(A)</b> 秩;<b>tr(A)</b> 迹;<b>E</b> 单位矩阵(旁边输入阶数, 缺省 2);<b>^</b> 幂</li>
<li><b>diag</b> 对角化(不可对角化时提示);<b>λ</b> 特征值;<b>Aξ=λξ</b> 特征向量</li>
<li><b>余子式 / 代数余子式</b>: 分别输入行 i、列 j;<b>顺序主子式</b>: 输入阶数 k</li>
<li><b>行阶梯 / 行最简</b>: 化为行阶梯形 / 行最简形;<b>二次型 / 标准形 / 规范形</b>: 二次型化简</li>
<li><b>↔</b> 交换两行/两列(输入 r1 r2 或 c1 c2);<b>×k</b> 某行/列乘 k;<b>ri+krj</b> 某行/列加 k 倍另一行/列</li>
<li><b>可逆性 / 对称性 / 正交性 / 正定性 / 线性相关性</b>: 判断并输出结果</li>
<li><b>≅ / ~ / ≃</b>: 判断等价 / 相似 / 合同,如 <code>A ≅ B</code> 按「=」,输出 等价/不等价</li>
<li><b>回退</b>: 撤销上一步操作(任意操作均可回退, 不限次数, 可连续回退; 历史仍保留该操作记录)</li>
</ul>
<h3>三、初等变换与历史</h3>
<p>点击 <b>↔ / ×k / ri+krj</b> 后,输入框中的矩阵会被<b>替换为新矩阵</b>,可继续做下一次变换。
历史记录中,变换用<b>大箭头 →</b> 表示,箭头上标注具体变换(<code>r₁↔r₂</code>、<code>r₂×k</code>、<code>r₂+kr₁</code>);
加、减、数乘、乘法等基本运算用 <b>=</b> 表示;
判断写作 <code>A --(可逆?)--> 可逆</code>、<code>A ≅? B --> 等价</code>。</p>
<p>从<b>清除</b>到下一次<b>清除</b>之间的所有操作记在同一条历史中(即使回退也保留)。</p>
<h3>四、界面</h3>
<ul>
<li>输入框下方是<b>手写格式</b>实时预览,结果区右侧同样显示手写排版</li>
<li><b>主题切换</b>: 菜单「视图」或工具栏 ☀/🌙 按钮,白天/夜间模式</li>
<li><b>历史记录</b>: 菜单「工具 → 历史记录」或工具栏 📋 按钮,显示手写操作链,可搜索 / 回填 / 删除</li>
</ul>
<h3>五、错误提示</h3>
<ul>
<li><b>表达式格式不正确: …</b> —— 括号不全、格子未填写、下标越界等,按提示修正</li>
<li><b>该操作需要具体的数值矩阵</b> —— 判断/变换类操作要求填入数字</li>
<li><b>矩阵不可对角化</b> —— 对角化失败</li>
</ul>
"""
