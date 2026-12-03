"""矩阵页面:尺寸生成、元素填写、运算与工具面板、初等变换、回退、操作链。"""

from __future__ import annotations

import re
from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QLabel, QPushButton, QScrollArea,
    QVBoxLayout, QWidget,
)

from ...core.display import Display, format_duration, parse_matrix
from ...core import matrix_engine
from ..dialogs import ArgDialog, CustomMatrixDialog
from ..widgets import (
    ChainView, KeySpec, Keypad, Sidebar,
)
from .base import BasePage

# 工具面板:分组 -> [(显示文字, 提示, 动作键)]
TOOL_GROUPS: list[tuple[str, list[tuple[str, str, str]]]] = [
    ("矩阵运算", [
        ("|A| 行列式", "det(A)", "det"),
        ("Aᵀ 转置", "transpose(A)", "transpose"),
        ("A⁻¹ 逆", "inverse(A)", "inverse"),
        ("A* 伴随", "adjugate(A)", "adjugate"),
        ("r(A) 秩", "rank(A)", "rank"),
        ("tr(A) 迹", "trace(A)", "trace"),
    ]),
    ("特征 / 化简", [
        ("对角化", "diag(A) —— 不可对角化会提示", "diag"),
        ("特征值 λ", "eigenval(A)", "eigenval"),
        ("特征向量", "eigenvect(A)", "eigenvect"),
        ("行阶梯形", "echelon(A)", "echelon"),
        ("行最简形", "rref(A)", "rref"),
    ]),
    ("二次型", [
        ("二次型", "quadratic(A)", "quadratic"),
        ("标准形", "standard(A)", "standard"),
        ("规范形", "normal(A)", "normal"),
    ]),
    ("子式", [
        ("余子式 Mᵢⱼ", "minor(A, i, j)", "minor"),
        ("代数余子式 Aᵢⱼ", "cofactor(A, i, j)", "cofactor"),
        ("顺序主子式", "leading_minor(A, k)", "leading"),
    ]),
    ("初等变换", [
        ("↔ 交换行", "swap(A, i, j)", "swapr"),
        ("↔ 交换列", "swapc(A, i, j)", "swapc"),
        ("×k 行乘 k", "mulrow(A, i, k)", "mulrow"),
        ("×k 列乘 k", "mulcol(A, i, k)", "mulcol"),
        ("rᵢ+krⱼ 行", "addrow(A, i, k, j)", "addrow"),
        ("cᵢ+kcⱼ 列", "addcol(A, i, k, j)", "addcol"),
    ]),
    ("判断", [
        ("可逆性", "invertible(A)", "invertible"),
        ("对称性", "symmetric(A)", "symmetric"),
        ("正交性", "orthogonal(A)", "orthogonal"),
        ("正定性", "posdef(A)", "posdef"),
        ("线性相关", "dependent(A)", "dependent"),
    ]),
    ("关系判断", [
        ("≅ 等价", "equivalent(A, B)", "equivalent"),
        ("~ 相似", "similar(A, B)", "similar"),
        ("≃ 合同", "congruent(A, B)", "congruent"),
    ]),
    ("插入符号", [
        ("≅", "插入 ≅(等价)", "sym:≅"),
        ("~", "插入 ~(相似)", "sym:~"),
        ("≃", "插入 ≃(合同)", "sym:≃"),
    ]),
]

_SHAPE_BUTTONS = [
    ("2×2", 2, 2), ("3×3", 3, 3), ("4×4", 4, 4),
    ("5×5", 5, 5), ("2×3", 2, 3), ("3×2", 3, 2),
]

_TRANSFORM_ACTIONS: dict[str, tuple[str, str, list[str], list[str]]] = {
    # 动作键 -> (引擎函数, 标题, 参数标签, 示例)
    "swapr": ("swap", "交换两行", ["行号 i", "行号 j"], ["1", "2"]),
    "swapc": ("swapc", "交换两列", ["列号 i", "列号 j"], ["1", "2"]),
    "mulrow": ("mulrow", "某行乘 k", ["行号 i", "倍数 k"], ["2", "3"]),
    "mulcol": ("mulcol", "某列乘 k", ["列号 i", "倍数 k"], ["1", "2"]),
    "addrow": ("addrow", "第 i 行加 k 倍第 j 行",
               ["目标行 i", "倍数 k", "来源行 j"], ["2", "2", "1"]),
    "addcol": ("addcol", "第 i 列加 k 倍第 j 列",
               ["目标列 i", "倍数 k", "来源列 j"], ["2", "2", "1"]),
}


@dataclass
class _Snapshot:
    """回退快照:输入、结果展示、操作链长度。"""

    input: str
    display: Display | None
    elapsed: str
    chain_len: int
    answer: str
    chain_is_matrix: bool


def _compact(text: str) -> str:
    return re.sub(r"\s+", "", text)


class MatrixPage(BasePage):
    mode = "matrix"
    module_title = "矩阵"
    module_subtitle = "矩阵运算 · 初等变换 · 特征理论 · 行阶梯"
    input_caption = "矩阵或表达式"
    input_placeholder = "输入矩阵 [[1,2],[3,4]]、矩阵表达式 A+B,或从左侧生成矩阵"
    keypad_columns = 7
    input_max_height = 88

    def __init__(self, ctx, parent=None):
        self._undo_stack: list[_Snapshot] = []
        self._last_display: Display | None = None
        self._last_elapsed = ""
        self._chain_is_matrix = True
        super().__init__(ctx, parent)

    # ---------------------------------------------------------- 侧栏

    def build_sidebar(self) -> Sidebar:
        sidebar = Sidebar(self.sidebar_width)
        sidebar.add_title("矩阵尺寸")
        for text, rows, cols in _SHAPE_BUTTONS:
            sidebar.add_button(text, f"生成 {rows}×{cols} 矩阵",
                               lambda r=rows, c=cols: self.insert_matrix(r, c),
                               height=34)
        sidebar.add_button("自定义…", "自定义行数与列数",
                           self.custom_matrix, height=34)
        sidebar.add_group("常用")
        sidebar.add_button("单位阵 E", "插入 eye(n) 模板",
                           self.insert_eye, height=34)
        sidebar.add_button("回退", "撤销上一步操作(操作链同步回退)",
                           self.undo, height=34)
        sidebar.add_hint("点格子或按回车逐个填写;右侧工具面板可做行列式、逆、秩、"
                         "特征值、初等变换等操作。")
        sidebar.finish()
        return sidebar

    # ---------------------------------------------------------- 顶部按钮

    def build_header_actions(self) -> list[QWidget]:
        undo = QPushButton("回退")
        undo.setObjectName("iconBtn")
        undo.setToolTip("撤销上一步操作(操作链同步回退)")
        undo.clicked.connect(self.undo)
        return [undo]

    # ---------------------------------------------------------- 输入区

    def build_input_extras(self) -> list[QWidget]:
        # 矩阵页不再重复显示手写预览:操作链与结果卡片已经把矩阵画得很清楚,
        # 省下的高度留给更完整的操作链。
        self.chain_view = ChainView(self.colors, height=132)
        return [self.chain_view]

    # ---------------------------------------------------------- 键盘

    def build_keypad(self, keypad: Keypad) -> None:
        def k(text: str, kind: str = "key", tooltip: str = "",
              handler=None, colspan: int = 1) -> KeySpec:
            return KeySpec(text, handler or (lambda: self.type_text(text)),
                           kind=kind, tooltip=tooltip, colspan=colspan)

        keypad.add_keys([
            KeySpec("清除", self.clear_input, "danger", "清空输入并结束当前操作链"),
            KeySpec("←", self.backspace, "fn", "退格删除"),
            k("(", handler=lambda: self.type_pair("(", ")")),
            k(")"),
            k("[", tooltip="矩阵字面量/分组括号", handler=lambda: self.type_pair("[", "]")),
            k("]"),
            k("{", handler=lambda: self.type_pair("{", "}")),
        ])
        keypad.add_keys([
            k("7"), k("8"), k("9"),
            k("+"), k("-"),
            k("×", tooltip="乘号 ×"),
            k("÷", tooltip="除号 ÷"),
        ])
        keypad.add_keys([
            k("4"), k("5"), k("6"),
            k("A", tooltip="矩阵 A(符号运算)"),
            k("B", tooltip="矩阵 B"),
            k("C", tooltip="矩阵 C"),
            k("D", tooltip="矩阵 D"),
        ])
        keypad.add_keys([
            k("1"), k("2"), k("3"),
            k("a", tooltip="常数 a"),
            k("b", tooltip="常数 b"),
            k("c", tooltip="常数 c"),
            k("k", tooltip="常数 k"),
        ])
        keypad.add_keys([
            k("0"), k("."),
            k("^", tooltip="乘方,如 A^2"),
            KeySpec("E", self.insert_eye, "fn", "插入单位阵 eye(n)"),
            KeySpec("ANS", self.insert_ans, "fn", "插入上一次的结果"),
            k("空格", handler=lambda: self.type_text(" ")),
            KeySpec("回退", self.undo, "fn", "回退上一步"),
        ])
        keypad.add_keys([
            KeySpec("= 计算", self.calculate, "accent", "计算 (Enter)", colspan=7),
        ])

    # ---------------------------------------------------------- 工具面板

    def build_toolbox(self) -> QWidget:
        frame = QFrame()
        frame.setObjectName("toolbox")
        frame.setFixedWidth(198)
        outer = QVBoxLayout(frame)
        outer.setContentsMargins(8, 9, 8, 9)
        outer.setSpacing(4)
        title = QLabel("矩阵工具")
        title.setObjectName("titleLabel")
        outer.addWidget(title)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        for group_title, items in TOOL_GROUPS:
            label = QLabel(group_title)
            label.setObjectName("groupTitle")
            layout.addWidget(label)
            grid = QGridLayout()
            grid.setContentsMargins(0, 0, 0, 0)
            grid.setHorizontalSpacing(4)
            grid.setVerticalSpacing(2)
            # 插入符号只有 3 个短按钮,排成一行可以少占一行高度
            columns = 3 if group_title == "插入符号" else 2
            for index, (text, tooltip, action) in enumerate(items):
                button = QPushButton(text)
                button.setObjectName("toolBtn")
                button.setToolTip(tooltip + "\n作用对象:当前输入框中的矩阵")
                button.setMinimumHeight(26)
                button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                button.setCursor(Qt.CursorShape.PointingHandCursor)
                button.clicked.connect(
                    lambda _=False, act=action: self.tool_action(act))
                grid.addWidget(button, index // columns, index % columns)
            wrapper = QWidget()
            wrapper.setLayout(grid)
            layout.addWidget(wrapper)
        layout.addStretch(1)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        return frame

    # ---------------------------------------------------------- 生成矩阵

    def insert_matrix(self, rows: int, cols: int) -> None:
        if self.ctx.history.has_current():
            self.ctx.history.finish_chain()
            self.chain_view.clear()
        self.input.setPlainText("")
        ids = self.input.insert_matrix(rows, cols)
        self.update_preview()
        if ids:
            self.open_placeholder(focus_pid=ids[0])
        self.set_status(f"已生成 {rows}×{cols} 矩阵,回车逐个填写元素")

    def custom_matrix(self) -> None:
        dialog = CustomMatrixDialog(self)
        if dialog.exec():
            rows, cols = dialog.shape()
            self.insert_matrix(rows, cols)

    def insert_eye(self) -> None:
        self.input.setPlainText("")
        self.input.insert_template("eye(〔阶数〕)")
        self.update_preview()
        placeholders = self.input.scan_placeholders()
        if placeholders:
            self.open_placeholder(focus_pid=placeholders[0][0])
        self.set_status("填写单位阵阶数,如 3")

    # ---------------------------------------------------------- 工具动作

    def tool_action(self, action: str) -> None:
        if action.startswith("sym:"):
            self.type_text(action[4:])
            return
        current = self.input.toPlainText().strip()
        if not current:
            self.set_status("请先在输入框中生成或输入一个矩阵")
            return
        if self.input.unfinished_placeholders():
            self.show_error("请先填完矩阵的所有元素,再执行操作。")
            self.open_placeholder()
            return

        if action in ("det", "transpose", "inverse", "adjugate", "rank",
                      "trace", "diag", "eigenval", "eigenvect", "echelon",
                      "rref", "quadratic", "standard", "normal",
                      "invertible", "symmetric", "orthogonal", "posdef",
                      "dependent"):
            self.run_expression(f"{action}({current})")
            return
        if action in ("minor", "cofactor"):
            labels = ["行号 i", "列号 j"]
            examples = ["1", "2"]
            tip = "余子式/代数余子式要求 i、j 为正整数"
            dialog = ArgDialog("子式参数", labels, examples, tip, self)
            if dialog.exec():
                values = dialog.values()
                self.run_expression(f"{action}({current}, {values[0]}, {values[1]})")
            return
        if action == "leading":
            dialog = ArgDialog("顺序主子式", ["阶数 k"], ["1"],
                              "k 从 1 到矩阵阶数", self)
            if dialog.exec():
                self.run_expression(f"leading_minor({current}, {dialog.values()[0]})")
            return
        if action in ("swapr", "swapc", "mulrow", "mulcol", "addrow", "addcol"):
            self._transform(action, current)
            return
        if action in ("equivalent", "similar", "congruent"):
            dialog = ArgDialog("关系判断", ["第二个矩阵 B"],
                              ["[[1, 0], [0, 0]]"],
                              "输入或粘贴另一个矩阵字面量", self)
            if dialog.exec():
                other = dialog.values()[0]
                self.run_expression(f"{action}({current}, {other})")

    def _transform(self, action: str, current: str) -> None:
        func, title, labels, examples = _TRANSFORM_ACTIONS[action]
        tip = ("参数为 1 开始的正整数;倍数 k 可以是分数(如 1/2),不能为 0。"
               if action in ("mulrow", "mulcol")
               else "参数为 1 开始的正整数,且不能超出矩阵大小。")
        dialog = ArgDialog(title, labels, examples, tip, self)
        if not dialog.exec():
            return
        args = ", ".join(dialog.values())
        self.run_expression(f"{func}({current}, {args})")

    # ---------------------------------------------------------- 回退

    def _push_undo(self) -> None:
        self._undo_stack.append(_Snapshot(
            input=self.input.toPlainText(),
            display=self._last_display,
            elapsed=self._last_elapsed,
            chain_len=len(self.ctx.history.current_steps()),
            answer=self.answer,
            chain_is_matrix=self._chain_is_matrix,
        ))
        if len(self._undo_stack) > 200:
            self._undo_stack = self._undo_stack[-200:]

    def undo(self) -> None:
        if not self._undo_stack:
            self.set_status("没有可回退的操作")
            return
        snapshot = self._undo_stack.pop()
        self.input.setPlainText(snapshot.input)
        if self.ctx.history.has_current():
            self.ctx.history.truncate_current(snapshot.chain_len)
        self.chain_view.set_steps(self.ctx.history.current_steps())
        if snapshot.display is not None:
            self.result.show_display(snapshot.display, snapshot.elapsed)
        else:
            self.result.clear()
        self._last_display = snapshot.display
        self._last_elapsed = snapshot.elapsed
        self.answer = snapshot.answer
        self._chain_is_matrix = snapshot.chain_is_matrix
        self.update_preview()
        self.set_status("已回退一步")

    # ---------------------------------------------------------- 引擎/结果

    def engine_compute(self, raw: str):
        return matrix_engine.compute(raw)

    def apply_result(self, value, elapsed: float) -> None:
        display = parse_matrix(value)
        elapsed_text = format_duration(elapsed)
        base_text = self.input.toPlainText().strip()
        self._push_undo()
        self._record(value, base_text)
        if getattr(value, "is_matrix", False) and value.matrix_text:
            self.input.setPlainText(value.matrix_text)
        self._last_display = display
        self._last_elapsed = elapsed_text
        self.answer = display.copy_text
        self._chain_is_matrix = bool(getattr(value, "is_matrix", False))
        self.result.show_display(display, elapsed_text)
        self.historyChanged.emit()
        self.set_status(f"计算完成 · 用时 {elapsed_text}")

    def _record(self, value, base_text: str) -> None:
        history = self.ctx.history
        if not history.has_current():
            history.begin_chain("matrix", base_text or self._current_raw)
        kind = getattr(value, "kind", "normal")
        if kind == "transform":
            history.add_step("transform", label=value.label,
                             result=value.matrix_text or value.text)
        elif kind == "op":
            history.add_step("op", label=value.label or "运算",
                             result=value.matrix_text or value.text)
        elif kind == "judge":
            history.add_step("judge", label=value.label or "判断",
                             result=value.judge_result)
        else:
            result_text = value.matrix_text or value.text
            if (getattr(value, "is_matrix", False)
                    and _compact(result_text) == _compact(base_text)):
                # 输入本身就是同形矩阵:只保留链首,不再重复记一步
                self.chain_view.set_steps(history.current_steps())
                return
            history.add_step("normal", text=base_text or self._current_raw,
                             result=result_text)
        self.chain_view.set_steps(history.current_steps())

    # ---------------------------------------------------------- 清除/主题

    def _finish_terminal_chain(self) -> None:
        """标量/判断结果是一条链的终点;再输入新矩阵时另起一条链。

        否则会出现 "矩阵 → 行列式 = -2 → 转置" 这种把标量接到矩阵链上的
        误导性操作链。
        """
        if self.ctx.history.has_current() and not self._chain_is_matrix:
            self.ctx.history.finish_chain()
            self.chain_view.clear()
            self._chain_is_matrix = True

    def calculate(self) -> None:
        if self.input.toPlainText().strip():
            self._finish_terminal_chain()
        super().calculate()

    def compute_now(self) -> object | None:
        if self.input.toPlainText().strip():
            self._finish_terminal_chain()
        return super().compute_now()

    def on_before_clear(self) -> None:
        self.ctx.history.finish_chain()
        self.chain_view.clear()
        self._undo_stack.clear()
        self._last_display = None
        self._last_elapsed = ""
        self.answer = ""
        self._chain_is_matrix = True

    def on_theme_changed_extra(self) -> None:
        self.chain_view.set_colors(self.colors)
        self.chain_view.set_steps(self.ctx.history.current_steps())

    def menu_state(self) -> dict[str, bool]:
        return {"plot": False, "conditions": False, "derivative": False}

    def dispose(self) -> None:
        if self.ctx.history.has_current():
            self.ctx.history.finish_chain()
