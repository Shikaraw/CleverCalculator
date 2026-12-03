"""微积分页面:不定/定/二重/三重积分、求导、绘图。"""

from __future__ import annotations

from PySide6.QtWidgets import QPushButton, QWidget

from ...core.calculus_engine import compute as calculus_compute
from ...core.display import format_duration, parse_calculus
from ..dialogs import DerivativeDialog
from ..widgets import KeySpec, Keypad, Sidebar
from .base import BasePage

# 边栏积分按钮 -> 模板(〔…〕 为可点击填写的占位符)
INTEGRAL_TEMPLATES = {
    "indef": "∫(〔被积函数〕, 〔积分变量〕)",
    "def": "∫(〔被积函数〕, 〔积分变量〕, 〔积分下限〕, 〔积分上限〕)",
    "double": ("∫∫(〔被积函数〕, 〔积分变量1〕, 〔下限1〕, 〔上限1〕, "
               "〔积分变量2〕, 〔下限2〕, 〔上限2〕)"),
    "triple": ("∫∫∫(〔被积函数〕, 〔积分变量1〕, 〔下限1〕, 〔上限1〕, "
               "〔积分变量2〕, 〔下限2〕, 〔上限2〕, "
               "〔积分变量3〕, 〔下限3〕, 〔上限3〕)"),
}

SIDEBAR_ITEMS = [
    ("不定积分  ∫f(x)", "∫(f, x) —— 求原函数", "indef"),
    ("定积分  ∫ₐᵇf", "∫(f, x, a, b) —— 定积分与数值近似", "def"),
    ("二重积分  ∬f dA", "∫∫(f, x, a, b, y, c, d),内层在前", "double"),
    ("三重积分  ∭f dV", "∫∫∫(…),内层在前", "triple"),
]


class CalculusPage(BasePage):
    mode = "calculus"
    module_title = "微积分"
    module_subtitle = "积分 · 求导 · 绘图 · 手写排版"
    input_caption = "表达式"
    input_placeholder = "输入表达式、积分或求导式,例如 x**2+sin(x) 或 ∫(x**2, x, 0, 1)"
    keypad_columns = 8

    # ---------------------------------------------------------- 侧栏

    def build_sidebar(self) -> Sidebar:
        sidebar = Sidebar(self.sidebar_width)
        sidebar.add_title("积分")
        for text, tooltip, kind in SIDEBAR_ITEMS:
            sidebar.add_button(text, tooltip,
                               lambda k=kind: self._insert_integral(k),
                               height=38)
        sidebar.add_group("求导")
        sidebar.add_button("d/dx  求导", "打开求导设置(可指定阶数)",
                           self.open_derivative, height=36)
        sidebar.add_group("快捷")
        sidebar.add_button("绘图", "绘制当前表达式(Ctrl+P)", self.open_plot,
                           height=34)
        sidebar.add_hint("点击模板中的高亮方块即可填写参数,回车逐个确认。")
        sidebar.finish()
        return sidebar

    # ---------------------------------------------------------- 顶部按钮

    def build_header_actions(self) -> list[QWidget]:
        actions = []
        derivative = QPushButton("d/dx 求导")
        derivative.setObjectName("iconBtn")
        derivative.setToolTip("打开求导设置 (Ctrl+D)")
        derivative.clicked.connect(self.open_derivative)
        actions.append(derivative)
        plot = QPushButton("绘图")
        plot.setObjectName("iconBtn")
        plot.setToolTip("绘制 2D 曲线 / 3D 曲面 (Ctrl+P)")
        plot.clicked.connect(self.open_plot)
        actions.append(plot)
        return actions

    # ---------------------------------------------------------- 键盘

    def build_keypad(self, keypad: Keypad) -> None:
        def k(text: str, kind: str = "key", tooltip: str = "",
              handler=None, colspan: int = 1) -> KeySpec:
            return KeySpec(text, handler or (lambda: self.type_text(text)),
                           kind=kind, tooltip=tooltip, colspan=colspan)

        keypad.add_keys([
            KeySpec("清除", self.clear_input, "danger", "清空输入"),
            KeySpec("←", self.backspace, "fn", "退格删除"),
            k("(", tooltip="插入括号", handler=lambda: self.type_pair("(", ")")),
            k(")"),
            k("[", tooltip="分组括号", handler=lambda: self.type_pair("[", "]")),
            k("]"),
            k("{", tooltip="分组括号", handler=lambda: self.type_pair("{", "}")),
            k("d", kind="fn", tooltip="求导模板 d(f, x, n)",
              handler=lambda: self.type_func("d")),
        ])
        keypad.add_keys([
            k("7"), k("8"), k("9"),
            k("÷", tooltip="除号 ÷"),
            KeySpec("√", lambda: self.wrap_selection("sqrt(", ")"), "symbol",
                    "对当前输入开平方"),
            KeySpec("exp", lambda: self.wrap_selection("exp(", ")"), "fn",
                    "e 的指数函数"),
            k("x²", tooltip="插入平方"),
            k("x³", tooltip="插入立方"),
        ])
        keypad.add_keys([
            k("4"), k("5"), k("6"),
            k("×", tooltip="乘号 ×"),
            KeySpec("1/x", lambda: self.wrap_selection("1/(", ")"), "fn",
                    "对当前输入取倒数"),
            KeySpec("|x|", lambda: self.wrap_selection("|", "|"), "fn",
                    "对当前输入取绝对值"),
            k("asin", kind="fn", handler=lambda: self.type_func("asin")),
            k("acos", kind="fn", handler=lambda: self.type_func("acos")),
        ])
        keypad.add_keys([
            k("1"), k("2"), k("3"),
            k("-"), k("+"),
            k("π", tooltip="圆周率 π", handler=lambda: self.type_text("pi")),
            k("e", tooltip="自然常数 e"),
            k("sin", kind="fn", handler=lambda: self.type_func("sin")),
        ])
        keypad.add_keys([
            k("0"), k("."),
            k("x"), k("y"), k("z"),
            k("θ", tooltip="theta", handler=lambda: self.type_text("theta")),
            k("φ", tooltip="phi", handler=lambda: self.type_text("phi")),
            k("cos", kind="fn", handler=lambda: self.type_func("cos")),
        ])
        keypad.add_keys([
            k("tan", kind="fn", handler=lambda: self.type_func("tan")),
            k("csc", kind="fn", handler=lambda: self.type_func("csc")),
            k("sec", kind="fn", handler=lambda: self.type_func("sec")),
            k("cot", kind="fn", handler=lambda: self.type_func("cot")),
            k("log", kind="fn", tooltip="log(真数, 底数)",
              handler=lambda: self.type_func("log")),
            k("lg", kind="fn", tooltip="常用对数(底数 10)",
              handler=lambda: self.type_func("lg")),
            k("ln", kind="fn", tooltip="自然对数",
              handler=lambda: self.type_func("ln")),
            k("atan", kind="fn", handler=lambda: self.type_func("atan")),
        ])
        keypad.add_keys([
            k("空格", tooltip="插入空格", handler=lambda: self.type_text(" ")),
            k("ANS", tooltip="插入上一次的结果", handler=self.insert_ans),
            k("Φ", tooltip="Phi", handler=lambda: self.type_text("Phi")),
            k("α", tooltip="alpha", handler=lambda: self.type_text("alpha")),
            k("β", tooltip="beta", handler=lambda: self.type_text("beta")),
            KeySpec("= 计算", self.calculate, "accent", "计算 (Enter)",
                    colspan=3),
        ])

    # ---------------------------------------------------------- 操作

    def _insert_integral(self, kind: str) -> None:
        template = INTEGRAL_TEMPLATES[kind]
        current = self.input.toPlainText().strip()
        rich = self.input.rich_text()
        integrand = current if current and "〔" not in rich and "∫" not in current else ""
        if integrand:
            template = template.replace("〔被积函数〕", f"({integrand})")
        self.input.setPlainText("")
        self.input.insert_template(template)
        self.update_preview()
        self._focus_first_placeholder()
        if integrand:
            self.set_status("已把当前输入作为被积函数,请填写其余参数")

    def _focus_first_placeholder(self) -> None:
        placeholders = self.input.scan_placeholders()
        if placeholders:
            self.open_placeholder(focus_pid=placeholders[0][0])

    def open_derivative(self) -> None:
        current = self.input.toPlainText().strip()
        if "〔" in self.input.rich_text() or "∫" in current:
            current = ""
        dialog = DerivativeDialog(current, self)
        if not dialog.exec():
            return
        template = dialog.build_template()
        self.input.setPlainText("")
        self.input.insert_template(template)
        self.update_preview()
        self._focus_first_placeholder()
        self.set_status("已生成求导模板,可修改函数、变量或阶数")

    def open_plot(self) -> None:
        raw = self.input.toPlainText().strip()
        if not raw:
            self.set_status("请先输入要绘图的表达式")
            return
        if self.input.unfinished_placeholders():
            self.show_error("请先填完模板参数再绘图。")
            self.open_placeholder()
            return
        from ..plotter import PlotDialog
        dialog = PlotDialog(raw, self.colors, self)
        dialog.exec()

    # ---------------------------------------------------------- 引擎/结果

    def engine_compute(self, raw: str):
        return calculus_compute(raw)

    def apply_result(self, value, elapsed: float) -> None:
        display = parse_calculus(value)
        self.answer = display.copy_text
        self.ctx.history.add("calculus", self._current_raw, value)
        self.result.show_display(display, format_duration(elapsed))
        self.historyChanged.emit()
        self.set_status(f"计算完成 · 用时 {format_duration(elapsed)}")

    def menu_state(self) -> dict[str, bool]:
        return {"plot": True, "conditions": False, "derivative": True}
