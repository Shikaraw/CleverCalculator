"""主窗口:菜单栏 / 边栏(微分方程预设) / 输入框 / 结果区 / 键盘 / 状态栏。

界面布局、颜色、风格与微积分计算器(Calculus)完全一致:
- 相同的菜单栏(无绘图)、工具栏、输入区(上框原式+下框手写格式)、结果双栏
- 键盘继承微积分计算器的全部按键与功能,新增 ' (一撇)求导符号键
- 左侧边栏为微分方程预设(点击生成带占位符的模板,点击小框一次性填写)
- 工具栏「🧷 条件」可添加多个求解条件(初值条件)得到特解
"""

from __future__ import annotations

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QMainWindow,
    QMenu, QMessageBox, QPushButton, QSizePolicy, QStatusBar, QToolBar,
    QVBoxLayout, QWidget,
)

from .dialogs import (
    ConditionsDialog, HelpDialog, HistoryDialog, MultiPlaceholderWindow,
    OrderDialog,
)
from .engine import CalcError, TooComplexError, compute
from .history import HistoryManager
from .mathtex import MathPreview
from .themes import THEMES, apply_theme
from .widgets import MathInput

# unicode 下标 → ASCII(结果手写格式需要:mathtex 不识别 ₁ 等字符)
_UNICODE_SUBSCR = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")


# 边栏预设:名称 -> (模板, 提示)。〔…〕 为可点击填写的占位符输入框。
PRESETS = [
    ("齐次方程", "y'=f(u), u=y/x",
     "y'=〔f(u)〕"),
    ("可化为齐次", "y'=(ax+by+c)/(a1x+b1y+c1)",
     "y'=〔分子(ax+by+c)〕/〔分母(a1x+b1y+c1)〕"),
    ("一阶线性", "y'+P(x)y=Q(x)",
     "y'+〔P(x)〕*y=〔Q(x)〕"),
    ("伯努利", "y'+P(x)y=Q(x)y^n",
     "y'+〔P(x)〕*y=〔Q(x)〕*y^〔n〕"),
    ("二阶线性", "y''+P(x)y'+Q(x)y=f(x)",
     "y''+〔P(x)〕*y'+〔Q(x)〕*y=〔f(x)〕"),
    ("常系数齐次", "y''+p y'+q y=0(特征根法)",
     "y''+〔p〕*y'+〔q〕*y=0"),
    ("非齐次·指数型", "y''+p y'+q y=e^(λx)Pm(x)",
     "y''+〔p〕*y'+〔q〕*y=exp(〔λ〕*x)*〔Pm(x)〕"),
    ("非齐次·三角型", "y''+p y'+q y=e^(λx)[Plcos(wx)+Qnsin(wx)]",
     "y''+〔p〕*y'+〔q〕*y=exp(〔λ〕*x)*(〔Pl(x)〕*cos(〔w〕*x)+〔Qn(x)〕*sin(〔w〕*x))"),
    ("欧拉方程", "x^n y^(n)+…+p(n)y=f(x)", None),   # None:特殊处理(先选阶数)
]

# 占位符名字 -> 填写示例(填写窗提示)
_PLACEHOLDER_EXAMPLES = {
    "f(u)": "u**2+1 (其中 u=y/x)",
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
    "f(x) 欧拉": "x**2 或 cos(ln(x))",
}


def euler_template(n: int) -> str:
    """生成 n 阶欧拉方程模板:x^n*y^((n))+p1*x^(n-1)*y^((n-1))+…+pn*y=f(x)。"""
    parts = [f"x^{n}*y^(({n}))"]
    for k in range(n - 1, 0, -1):
        if k == 1:
            parts.append(f"〔p{n - 1}〕*x*y'")
        else:
            parts.append(f"〔p{n - k}〕*x^{k}*y^(({k}))")
    parts.append(f"〔p{n}〕*y")
    return "+".join(parts) + "=〔f(x)〕"


def make_app_icon() -> QIcon:
    """绘制一个简单的求导符号图标(y')。"""
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor("#4a6cf7"))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(4, 4, 56, 56, 14, 14)
    p.setPen(QColor("white"))
    font = QFont("Microsoft YaHei", 30, QFont.Weight.Bold)
    p.setFont(font)
    p.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, "y′")
    p.end()
    return QIcon(pix)


class MainWindow(QMainWindow):
    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self.settings = QSettings("CleverCalculator", "DifferentialEquation")
        self.history = HistoryManager()
        self.ans: str | None = None
        self.conditions: list[str] = []            # 求解条件(初值条件)
        self.ph_window: MultiPlaceholderWindow | None = None
        theme = self.settings.value("theme", "light")
        self.theme = apply_theme(app, theme)
        self.colors = self.theme["colors"]
        self._build_menu()
        self._build_toolbar()
        self._build_central()
        self._build_statusbar()
        self.setWindowTitle("微分方程求解器-DifferentialEquationCalculator")
        self.setWindowIcon(make_app_icon())
        self.resize(1020, 780)
        self.setMinimumSize(900, 700)
        self._update_theme_button()

    # ------------------------------------------------------------- 界面搭建

    def _build_menu(self) -> None:
        bar = self.menuBar()
        file_menu = bar.addMenu("文件(&F)")
        quit_act = QAction("退出(&X)", self)
        quit_act.setShortcut("Ctrl+Q")
        quit_act.triggered.connect(self.close)
        file_menu.addAction(quit_act)

        tool_menu = bar.addMenu("工具(&T)")
        cond_act = QAction("求解条件(&C)", self)
        cond_act.setShortcut("Ctrl+E")
        cond_act.triggered.connect(self.open_conditions)
        tool_menu.addAction(cond_act)
        hist_act = QAction("历史记录(&H)", self)
        hist_act.setShortcut("Ctrl+H")
        hist_act.triggered.connect(self.open_history)
        tool_menu.addAction(hist_act)
        tool_menu.addSeparator()
        clear_act = QAction("清空输入", self)
        clear_act.triggered.connect(self._clear_input)
        tool_menu.addAction(clear_act)

        view_menu = bar.addMenu("视图(&V)")
        theme_act = QAction("切换主题(白天/夜间)", self)
        theme_act.setShortcut("Ctrl+T")
        theme_act.triggered.connect(self.toggle_theme)
        view_menu.addAction(theme_act)

        help_menu = bar.addMenu("帮助(&H)")
        help_act = QAction("使用帮助(&U)", self)
        help_act.setShortcut("F1")
        help_act.triggered.connect(self.open_help)
        help_menu.addAction(help_act)
        about_act = QAction("关于(&A)", self)
        about_act.triggered.connect(self._about)
        help_menu.addAction(about_act)

    def _build_toolbar(self) -> None:
        tb = QToolBar("工具栏", self)
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.theme_btn = QPushButton("🌙 夜间")
        self.theme_btn.setObjectName("fnBtn")
        self.theme_btn.clicked.connect(self.toggle_theme)
        tb.addWidget(self.theme_btn)
        cond_btn = QPushButton("🧷 条件")
        cond_btn.setObjectName("fnBtn")
        cond_btn.clicked.connect(self.open_conditions)
        tb.addWidget(cond_btn)
        hist_btn = QPushButton("📋 历史")
        hist_btn.setObjectName("fnBtn")
        hist_btn.clicked.connect(self.open_history)
        tb.addWidget(hist_btn)
        help_btn = QPushButton("❓ 帮助")
        help_btn.setObjectName("fnBtn")
        help_btn.clicked.connect(self.open_help)
        tb.addWidget(help_btn)
        self.addToolBar(tb)

    def _build_central(self) -> None:
        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(10)

        root.addWidget(self._build_sidebar(), 0)
        right = QVBoxLayout()
        right.setSpacing(8)
        right.addWidget(self._build_input_area(), 2)
        right.addWidget(self._build_keypad(), 3)
        root.addLayout(right, 1)
        self.setCentralWidget(central)

    def _build_sidebar(self) -> QFrame:
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(128)
        lay = QVBoxLayout(side)
        lay.setContentsMargins(8, 12, 8, 12)
        lay.setSpacing(6)
        title = QLabel("微分方程")
        title.setObjectName("titleLabel")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_row = QHBoxLayout()
        title_row.setSpacing(4)
        icon_label = QLabel()
        icon_label.setPixmap(make_app_icon().pixmap(20, 20))
        title_row.addWidget(icon_label)
        title_row.addWidget(title)
        title_row.addStretch(1)
        lay.addLayout(title_row)

        def side_btn(text: str, tooltip: str, slot):
            b = QPushButton(text)
            b.setObjectName("sideBtn")
            b.setToolTip(tooltip)
            # clicked 信号带 checked 参数,包装丢弃,避免污染槽函数参数
            b.clicked.connect(lambda *_: slot())
            b.setMinimumHeight(38)
            return b

        for name, tip, template in PRESETS:
            if template is None:
                lay.addWidget(side_btn(name, tip, self._insert_euler))
            else:
                lay.addWidget(side_btn(
                    name, tip, lambda t=template: self._insert_preset(t)))
        lay.addStretch(1)
        tip = QLabel("点击预设生成模板,\n点击高亮输入框\n一次性填写参数")
        tip.setObjectName("hintLabel")
        tip.setWordWrap(True)
        lay.addWidget(tip)
        return side

    def _build_input_area(self) -> QFrame:
        box = QFrame()
        box.setObjectName("keypad")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(8)
        title = QLabel("微分方程")
        title.setObjectName("titleLabel")
        lay.addWidget(title)
        self.input = MathInput(self.colors)
        self.input.setMinimumHeight(88)
        self.input.setMaximumHeight(120)
        self.input.placeholderClicked.connect(self._on_placeholder_clicked)
        self.input.returnPressed.connect(self._press_enter)
        self.input.textChanged.connect(self._on_text_changed)
        lay.addWidget(self.input)
        # 手写格式(下框):实时渲染用户输入为数学排版(固定黑底白字,内容始终清晰)
        preview_title = QLabel("手写格式")
        preview_title.setObjectName("hintLabel")
        lay.addWidget(preview_title)
        self.preview = MathPreview(self.colors, fixed_text_color="#f2f2f2")
        self.preview.setMinimumHeight(56)
        self.preview.setStyleSheet(
            "background-color: #1e1e24; border-radius: 8px; padding: 2px 6px;")
        lay.addWidget(self.preview)
        # 结果区:左半边原格式,右半边手写格式
        self.result_frame = QFrame()
        self.result_frame.setMinimumHeight(72)
        row = QHBoxLayout(self.result_frame)
        row.setContentsMargins(8, 6, 8, 6)
        row.setSpacing(8)
        self.result = QLabel("结果将显示在这里")
        self.result.setWordWrap(True)
        self.result.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        vline = QFrame()
        vline.setFrameShape(QFrame.Shape.VLine)
        vline.setFrameShadow(QFrame.Shadow.Sunken)
        right_box = QVBoxLayout()
        right_box.setContentsMargins(0, 0, 0, 0)
        right_box.setSpacing(0)
        self.result_math = MathPreview(self.colors)
        self.result_math.setMinimumHeight(24)
        right_box.addWidget(self.result_math)
        row.addWidget(self.result, 1)
        row.addWidget(vline)
        row.addLayout(right_box, 1)
        self._style_result_frame("normal")
        lay.addWidget(self.result_frame)
        return box

    def _build_keypad(self) -> QFrame:
        pad = QFrame()
        pad.setObjectName("keypad")
        grid = QGridLayout(pad)
        grid.setContentsMargins(12, 10, 12, 10)
        grid.setSpacing(6)

        def add(text: str, slot, obj: str = "keyBtn",
                colspan: int = 1, tooltip: str = ""):
            b = QPushButton(text)
            b.setObjectName(obj)
            b.setMinimumHeight(44)
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
            if tooltip:
                b.setToolTip(tooltip)
            b.clicked.connect(slot)
            grid.addWidget(b, self._krow, self._kcol, 1, colspan)
            self._kcol += colspan
            if self._kcol >= 6:
                self._kcol = 0
                self._krow += 1
            return b

        self._krow, self._kcol = 0, 0
        # 行1: 编辑与括号
        add("清除", self._clear_input, "fnBtn", tooltip="清空输入框")
        add("←", self._backspace, "fnBtn", tooltip="退格删除")
        add("(", lambda: self._type("("), "fnBtn")
        add(")", lambda: self._type(")"), "fnBtn")
        add("[ ]", lambda: self._type_pair("[", "]"), "fnBtn", tooltip="中括号(与括号等效)")
        add("{ }", lambda: self._type_pair("{", "}"), "fnBtn", tooltip="大括号(与括号等效)")
        # 行2-5: 数字与运算(继承微积分计算器)
        for text, slot, obj in [
            ("7", lambda: self._type("7"), "keyBtn"),
            ("8", lambda: self._type("8"), "keyBtn"),
            ("9", lambda: self._type("9"), "keyBtn"),
            ("÷", lambda: self._type("÷"), "keyBtn"),
            ("√", lambda: self._wrap("√(", ")"), "fnBtn", ),
            ("exp", lambda: self._wrap("exp(", ")"), "fnBtn"),
            ("4", lambda: self._type("4"), "keyBtn"),
            ("5", lambda: self._type("5"), "keyBtn"),
            ("6", lambda: self._type("6"), "keyBtn"),
            ("×", lambda: self._type("×"), "keyBtn"),
            ("1/x", lambda: self._wrap("1/(", ")"), "fnBtn"),
            ("|x|", lambda: self._wrap("|", "|"), "fnBtn"),
            ("1", lambda: self._type("1"), "keyBtn"),
            ("2", lambda: self._type("2"), "keyBtn"),
            ("3", lambda: self._type("3"), "keyBtn"),
            ("-", lambda: self._type("-"), "keyBtn"),
            ("!", lambda: self._type("!"), "fnBtn"),
            ("%", lambda: self._type("%"), "fnBtn"),
            ("0", lambda: self._type("0"), "keyBtn"),
            (".", lambda: self._type("."), "keyBtn"),
            ("π", lambda: self._type("pi"), "keyBtn"),
            ("+", lambda: self._type("+"), "keyBtn"),
            ("²", lambda: self._type("**2"), "fnBtn"),
            ("³", lambda: self._type("**3"), "fnBtn"),
        ]:
            add(text, slot, obj)
        # 行6: 常量与变量
        for text, slot, obj in [
            ("e", lambda: self._type("e"), "keyBtn"),
            ("x", lambda: self._type("x"), "keyBtn"),
            ("y", lambda: self._type("y"), "keyBtn"),
            ("z", lambda: self._type("z"), "keyBtn"),
            ("r", lambda: self._type("r"), "fnBtn"),
            ("t", lambda: self._type("t"), "fnBtn"),
        ]:
            add(text, slot, obj)
        # 行7: 希腊字母与微分符号
        for text, slot, obj in [
            ("θ", lambda: self._type("θ"), "fnBtn"),
            ("φ", lambda: self._type("φ"), "fnBtn"),
            ("Φ", lambda: self._type("Φ"), "fnBtn"),
            ("α", lambda: self._type("α"), "fnBtn"),
            ("β", lambda: self._type("β"), "fnBtn"),
            ("d", lambda: self.input.insert_template(
                "d(〔函数表达式〕, 〔求导变量〕, 〔求导阶数〕)"), "fnBtn"),
        ]:
            add(text, slot, obj)
        # 行8-9: 函数键
        for text, slot, obj in [
            ("sin", lambda: self._type_func("sin"), "fnBtn"),
            ("cos", lambda: self._type_func("cos"), "fnBtn"),
            ("tan", lambda: self._type_func("tan"), "fnBtn"),
            ("csc", lambda: self._type_func("csc"), "fnBtn"),
            ("sec", lambda: self._type_func("sec"), "fnBtn"),
            ("cot", lambda: self._type_func("cot"), "fnBtn"),
        ]:
            add(text, slot, obj)
        for text, slot, obj in [
            ("log", lambda: self.input.insert_template("log(〔真数〕, 〔底数〕)"), "fnBtn"),
            ("lg", lambda: self._type_func("lg"), "fnBtn"),
            ("ln", lambda: self._type_func("ln"), "fnBtn"),
            ("asin", lambda: self._type_func("asin"), "fnBtn"),
            ("acos", lambda: self._type_func("acos"), "fnBtn"),
            ("atan", lambda: self._type_func("atan"), "fnBtn"),
        ]:
            add(text, slot, obj)
        # 行10: 空格 / ANS / '(求导) / 回车(继承微积分并新增 ' 键)
        add("空格", lambda: self._type(" "), "fnBtn", colspan=1)
        add("ANS", self._insert_ans, "fnBtn", colspan=1,
            tooltip="插入上一次求解结果")
        add("'", lambda: self._type("'"), "fnBtn", colspan=1,
            tooltip="求导符号:y' 一阶、y'' 二阶…(变量后加几个即几阶导)")
        add("=(Enter)", self._press_enter, "accentBtn", colspan=3,
            tooltip="执行求解(或确认占位符填写)")
        return pad

    def _build_statusbar(self) -> None:
        self.status = QStatusBar()
        self.setStatusBar(self.status)
        self.status.showMessage("就绪 - 输入微分方程后按回车或点击「回车 = 求解」")

    # ------------------------------------------------------------- 键盘路由

    def _ph_open(self) -> bool:
        return self.ph_window is not None and self.ph_window.is_open()

    def _type(self, text: str) -> None:
        """普通字符插入:占位符窗打开时插入到它,否则插入主输入框。"""
        if self._ph_open():
            self.ph_window.insert(text)
        else:
            self.input.insert_plain(text)

    def _type_pair(self, open_ch: str, close_ch: str) -> None:
        if self._ph_open():
            self.ph_window.insert(open_ch + close_ch)
        else:
            self.input.insert_pair(open_ch, close_ch)

    def _type_func(self, name: str) -> None:
        if self._ph_open():
            self.ph_window.insert(name + "()")
        else:
            self.input.insert_func(name)

    def _wrap(self, prefix: str, suffix: str) -> None:
        if self._ph_open():
            self.ph_window.wrap(prefix, suffix)
        else:
            self.input.wrap_all(prefix, suffix)

    def _press_enter(self) -> None:
        """回车/=(Enter):占位符窗打开时确认填写,否则执行求解。"""
        if self._ph_open():
            self.ph_window.commit()
        else:
            self.calculate()

    # ------------------------------------------------------------- 行为

    def _insert_preset(self, template: str) -> None:
        # 预设是完整方程模板:点击即替换当前输入(避免旧占位符残留)
        self.input.clear()
        self.input.insert_template(template)
        self.status.showMessage("已插入模板;点击高亮输入框一次性填写参数")

    def _insert_euler(self) -> None:
        dlg = OrderDialog(self)
        if dlg.exec():
            template = euler_template(dlg.value())
            self.input.clear()
            self.input.insert_template(template)
            self.status.showMessage(
                f"已插入 {dlg.value()} 阶欧拉方程模板;点击高亮输入框填写参数")

    def _on_placeholder_clicked(self, pid: int, name: str) -> None:
        # 非模态多占位符窗口:一次显示所有未填写的输入框,主键盘仍可点击输入
        phs = [(p[0], p[1]) for p in self.input.scan_placeholders()]
        if not phs:
            return
        if self.ph_window is None:
            self.ph_window = MultiPlaceholderWindow(self.colors, self)
            self.ph_window.committed.connect(self._apply_placeholders)
        self.ph_window.open_for(phs)

    def _apply_placeholders(self, items: list[tuple[int, str]]) -> None:
        names = []
        for pid, text in items:
            self.input.replace_placeholder(pid, text)
            names.append(text)
        self.status.showMessage("已填写: " + "、".join(names))

    def _on_text_changed(self) -> None:
        self.preview.set_expression(self.input.toPlainText())
        self.status.showMessage(
            f"输入 {len(self.input.toPlainText())} 个字符 - 回车执行求解")

    def _clear_input(self) -> None:
        if self._ph_open():
            self.ph_window.clear_active()
            return
        self.input.clear()
        self.input.setFocus()

    def _backspace(self) -> None:
        if self._ph_open():
            self.ph_window.backspace()
            return
        cursor = self.input.textCursor()
        cursor.deletePreviousChar()
        self.input.setTextCursor(cursor)

    def _insert_ans(self) -> None:
        if not self.ans:
            self.status.showMessage("暂无上一次求解结果")
            return
        self._type(self.ans)

    def open_conditions(self) -> None:
        dlg = ConditionsDialog(self.conditions, self)
        if dlg.exec():
            self.conditions = dlg.conditions()
            n = len(self.conditions)
            self.status.showMessage(
                f"当前求解条件: {n} 个" if n else "已清空求解条件(将得到通解)")

    def calculate(self) -> None:
        raw = self.input.toPlainText().strip()
        # 1) 未填写的占位符(输入框)
        unfinished = self.input.unfinished_placeholders()
        if unfinished:
            names = "、".join(unfinished[:3]) + ("" if len(unfinished) <= 3 else " 等")
            self._show_error(f"表达式格式不正确: 缺少{names}, 请重新输入!")
            return
        # 2) 引擎求解
        try:
            out = compute(raw, self.conditions)
        except CalcError as exc:
            self._show_error(f"表达式格式不正确: {exc}, 请重新输入!")
            return
        except TooComplexError:
            self._show_error("表达式过于复杂, 无法求出!")
            return
        except Exception as exc:  # 兜底
            self._show_error(f"表达式格式不正确: {exc}, 请重新输入!")
            return
        self._show_result(out)
        self.history.add(raw, out)
        # 解析 ANS(取通解/特解行的符号形式)
        for line in out.splitlines():
            if " = " in line and ("通解" in line or "特解" in line):
                self.ans = line.split(" = ", 1)[1].strip()
                break
        cond_note = f", 应用 {len(self.conditions)} 个求解条件" if self.conditions else ""
        self.status.showMessage(f"求解完成{cond_note},已保存到历史记录")

    def _show_result(self, out: str) -> None:
        """结果分两栏显示:左原格式,右手写格式(数学排版)。"""
        self.result.setText(out)
        symbolic = ""
        for line in out.splitlines():
            if line.startswith("通解") or line.startswith("特解"):
                symbolic = line.split(" = ", 1)[1].strip()
                break
        # 还原 unicode 下标(C₁→C1 等),否则 mathtex 无法解析,手写格式会降级为纯文本
        symbolic = symbolic.translate(_UNICODE_SUBSCR)
        self.result_math.set_expression(symbolic)
        self._style_result_frame("normal")

    def _show_error(self, msg: str) -> None:
        self.result.setText(msg)
        self.result_math.set_expression("")
        self._style_result_frame("error")

    def _style_result_frame(self, kind: str) -> None:
        color = self.colors["error"] if kind == "error" else self.colors["border"]
        bg = self.colors["result_bg"]
        self.result_frame.setStyleSheet(
            f"QFrame {{ background: {bg}; border: 1px solid {color};"
            f" border-radius: 10px; }}"
            f"QLabel {{ color: {self.colors['text']}; font-size: 14px; background: transparent; }}")

    def open_history(self) -> None:
        dlg = HistoryDialog(self.history, self)
        dlg.exprSelected.connect(lambda expr: self.input.setPlainText(expr))
        dlg.recalcRequested.connect(self._recalc_from_history)
        dlg.exec()

    def _recalc_from_history(self, expr: str) -> None:
        try:
            out = compute(expr, self.conditions)
        except CalcError as exc:
            QMessageBox.warning(self, "无法重新计算", f"表达式格式不正确: {exc}")
            return
        except TooComplexError:
            QMessageBox.warning(self, "无法重新计算", "表达式过于复杂, 无法求出!")
            return
        self.history.add(expr, out)
        self.input.setPlainText(expr)
        self._show_result(out)

    def open_help(self) -> None:
        HelpDialog(self).exec()

    def _about(self) -> None:
        QMessageBox.about(
            self, "关于",
            "<h3>微分方程求解器</h3>"
            "<p>CleverCalculator 多功能计算器的子项目(当前独立运行)</p>"
            "<p>按《高等数学》(同济版)方法求解:齐次方程 / 可化为齐次 / "
            "一阶线性 / 伯努利 / 可降阶高阶方程 / 常系数(齐次与非齐次) / 欧拉方程</p>"
            "<p>支持多个求解条件(初值条件)求特解 · 历史记忆 · 手写格式预览</p>"
            "<p>引擎:SymPy · 界面:PySide6 · 排版:Matplotlib</p>")

    def toggle_theme(self) -> None:
        new = "dark" if self.theme["name"] == "白天" else "light"
        self.theme = apply_theme(self.app, new)
        self.colors = self.theme["colors"]
        self.settings.setValue("theme", new)
        self.input.refresh_placeholder_style(self.colors)
        self.preview.refresh_style(self.colors)          # 内部按当前内容安全重渲染
        self.result_math.refresh_style(self.colors)      # 结果区右栏手写图同步换色
        if self.ph_window is not None:
            self.ph_window.refresh_colors(self.colors)
        self._update_theme_button()
        self.status.showMessage(f"已切换到{self.theme['name']}模式")

    def _update_theme_button(self) -> None:
        if self.theme["name"] == "白天":
            self.theme_btn.setText("🌙 夜间")
            self.theme_btn.setToolTip("切换到夜间模式")
        else:
            self.theme_btn.setText("☀ 白天")
            self.theme_btn.setToolTip("切换到白天模式")

    def closeEvent(self, event) -> None:
        ret = QMessageBox.question(
            self, "确认退出", "真的要关闭计算器吗?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if ret == QMessageBox.StandardButton.Yes:
            event.accept()
        else:
            event.ignore()
