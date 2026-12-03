"""微分方程页面:方程预设、求解条件、通解/特解。"""

from __future__ import annotations

from PySide6.QtWidgets import QPushButton, QWidget

from ...core import ode_engine
from ...core.display import format_duration, parse_ode
from ..dialogs import ConditionsDialog, OrderDialog
from ..widgets import ConditionBar, KeySpec, Keypad, PreviewBox, Sidebar
from .base import BasePage

# 预设:名称 -> (提示公式, 模板;None 表示欧拉方程需先选阶数)
PRESETS: list[tuple[str, str, str | None]] = [
    ("齐次方程", "y' = f(u), u = y/x", "y'=〔f(u)〕"),
    ("可化为齐次", "y' = (ax+by+c)/(a₁x+b₁y+c₁)",
     "y'=〔分子(ax+by+c)〕/〔分母(a1x+b1y+c1)〕"),
    ("一阶线性", "y' + P(x)y = Q(x)", "y'+〔P(x)〕*y=〔Q(x)〕"),
    ("伯努利", "y' + P(x)y = Q(x)yⁿ", "y'+〔P(x)〕*y=〔Q(x)〕*y^〔n〕"),
    ("二阶线性", "y'' + P(x)y' + Q(x)y = f(x)",
     "y''+〔P(x)〕*y'+〔Q(x)〕*y=〔f(x)〕"),
    ("常系数齐次", "y'' + p y' + q y = 0(特征根法)", "y''+〔p〕*y'+〔q〕*y=0"),
    ("非齐次·指数型", "y'' + p y' + q y = e^(λx)Pm(x)",
     "y''+〔p〕*y'+〔q〕*y=exp(〔λ〕*x)*〔Pm(x)〕"),
    ("非齐次·三角型", "y'' + p y' + q y = e^(λx)[Plcos(wx)+Qnsin(wx)]",
     "y''+〔p〕*y'+〔q〕*y=exp(〔λ〕*x)*(〔Pl(x)〕*cos(〔w〕*x)+〔Qn(x)〕*sin(〔w〕*x))"),
    ("欧拉方程", "xⁿy⁽ⁿ⁾ + … + pₙy = f(x)", None),
]


def euler_template(n: int) -> str:
    """x^n*y^((n))+p1*x^(n-1)*y^((n-1))+…+pn*y=f(x)。"""
    parts = [f"x^{n}*y^(({n}))"]
    for k in range(n - 1, 0, -1):
        if k == 1:
            parts.append(f"〔p{n - 1}〕*x*y'")
        else:
            parts.append(f"〔p{n - k}〕*x^{k}*y^(({k}))")
    parts.append(f"〔p{n}〕*y")
    return "+".join(parts) + "=〔f(x)〕"


class OdePage(BasePage):
    mode = "ode"
    module_title = "微分方程"
    module_subtitle = "一阶到高阶 · 特征根法 · 待定系数法 · 初值条件"
    input_caption = "微分方程或表达式"
    input_placeholder = "输入 y'=y/x、y''+3*y'+2*y=0 等方程,或普通表达式"
    keypad_columns = 8
    sidebar_width = 158

    # ---------------------------------------------------------- 侧栏

    def build_sidebar(self) -> Sidebar:
        sidebar = Sidebar(self.sidebar_width)
        sidebar.add_title("方程类型")
        for name, formula, template in PRESETS:
            sidebar.add_button(
                name, f"{formula}\n点击生成模板", 
                lambda t=template, nm=name: self.insert_preset(nm, t),
                height=34)
        sidebar.add_hint("点击高亮方块填写参数;条件不足时保留任意常数。")
        sidebar.finish()
        return sidebar

    # ---------------------------------------------------------- 顶部

    def build_header_actions(self) -> list[QWidget]:
        conditions = QPushButton("条件")
        conditions.setObjectName("iconBtn")
        conditions.setToolTip("添加初值/边值条件,得到特解 (Ctrl+E)")
        conditions.clicked.connect(self.open_conditions)
        return [conditions]

    def build_input_prefix(self) -> list[QWidget]:
        self.condition_bar = ConditionBar()
        self.condition_bar.addRequested.connect(self.open_conditions)
        self.condition_bar.statusMessage.connect(self.set_status)
        return [self.condition_bar]

    def build_input_extras(self) -> list[QWidget]:
        preview = PreviewBox(self.colors)
        self._previews.append(preview)
        return [preview]

    # ---------------------------------------------------------- 键盘

    def build_keypad(self, keypad: Keypad) -> None:
        def k(text: str, kind: str = "key", tooltip: str = "",
              handler=None, colspan: int = 1) -> KeySpec:
            return KeySpec(text, handler or (lambda: self.type_text(text)),
                           kind=kind, tooltip=tooltip, colspan=colspan)

        keypad.add_keys([
            KeySpec("清除", self.clear_input, "danger", "清空输入"),
            KeySpec("←", self.backspace, "fn", "退格删除"),
            k("(", handler=lambda: self.type_pair("(", ")")),
            k(")"),
            k("[", handler=lambda: self.type_pair("[", "]")),
            k("]"),
            k("{", handler=lambda: self.type_pair("{", "}")),
            k("'", kind="symbol", tooltip="导数撇号,如 y'' 二阶导",
              handler=lambda: self.type_text("'")),
        ])
        keypad.add_keys([
            k("7"), k("8"), k("9"),
            k("÷"),
            KeySpec("√", lambda: self.wrap_selection("sqrt(", ")"), "symbol",
                    "对当前输入开平方"),
            KeySpec("exp", lambda: self.wrap_selection("exp(", ")"), "fn",
                    "指数函数"),
            k("x²", tooltip="平方"),
            k("x³", tooltip="立方"),
        ])
        keypad.add_keys([
            k("4"), k("5"), k("6"),
            k("×"),
            KeySpec("1/x", lambda: self.wrap_selection("1/(", ")"), "fn",
                    "取倒数"),
            KeySpec("|x|", lambda: self.wrap_selection("|", "|"), "fn", "绝对值"),
            k("asin", kind="fn", handler=lambda: self.type_func("asin")),
            k("sec", kind="fn", handler=lambda: self.type_func("sec")),
        ])
        keypad.add_keys([
            k("1"), k("2"), k("3"),
            k("-"), k("+"),
            k("π", handler=lambda: self.type_text("pi")),
            k("e"),
            k("sin", kind="fn", handler=lambda: self.type_func("sin")),
        ])
        keypad.add_keys([
            k("0"), k("."),
            k("x"), k("y"), k("z"),
            k("θ", handler=lambda: self.type_text("theta")),
            k("φ", handler=lambda: self.type_text("phi")),
            k("cos", kind="fn", handler=lambda: self.type_func("cos")),
        ])
        keypad.add_keys([
            k("tan", kind="fn", handler=lambda: self.type_func("tan")),
            k("cot", kind="fn", handler=lambda: self.type_func("cot")),
            k("log", kind="fn", handler=lambda: self.type_func("log")),
            k("lg", kind="fn", handler=lambda: self.type_func("lg")),
            k("ln", kind="fn", handler=lambda: self.type_func("ln")),
            k("d", kind="fn", tooltip="求导/微分记号",
              handler=lambda: self.type_func("d")),
            k("Φ", handler=lambda: self.type_text("Phi")),
            k("α", handler=lambda: self.type_text("alpha")),
        ])
        keypad.add_keys([
            k("空格", handler=lambda: self.type_text(" ")),
            KeySpec("ANS", self.insert_ans, "fn", "插入上一次解的表达式"),
            k("y'", tooltip="一阶导数 y'", handler=lambda: self.type_text("y'")),
            k("∫", tooltip="积分模板", handler=lambda: self.type_func("∫")),
            k("β", handler=lambda: self.type_text("beta")),
            KeySpec("= 求解", self.calculate, "accent", "求解 (Enter)",
                    colspan=3),
        ])

    # ---------------------------------------------------------- 预设/条件

    def insert_preset(self, name: str, template: str | None) -> None:
        if template is None:
            dialog = OrderDialog(self)
            if not dialog.exec():
                return
            template = euler_template(dialog.value())
        self.input.setPlainText("")
        self.input.insert_template(template)
        self.update_preview()
        placeholders = self.input.scan_placeholders()
        if placeholders:
            self.open_placeholder(focus_pid=placeholders[0][0])
        self.set_status(f"已生成「{name}」模板,请填写高亮方块")

    def open_conditions(self) -> None:
        dialog = ConditionsDialog(self.condition_bar.conditions(), self)
        if dialog.exec():
            self.condition_bar.set_conditions(dialog.conditions())
            count = len(dialog.conditions())
            self.set_status("未添加条件,将求通解" if count == 0 else
                            f"已设置 {count} 个条件,将求特解")

    # ---------------------------------------------------------- 引擎/结果

    def engine_compute(self, raw: str):
        return ode_engine.compute(raw, self.condition_bar.conditions())

    def apply_result(self, value, elapsed: float) -> None:
        display = parse_ode(value)
        # ANS 只插入可继续运算的表达式(显式解取右端;隐式解不插入)
        self.answer = display.insert_text
        self.ctx.history.add("ode", self._current_raw, value)
        self.result.show_display(display, format_duration(elapsed))
        self.historyChanged.emit()
        self.set_status(f"求解完成 · 用时 {format_duration(elapsed)}")

    def busy_text(self) -> str:
        return "求解中…"

    def menu_state(self) -> dict[str, bool]:
        return {"plot": False, "conditions": True, "derivative": False}
