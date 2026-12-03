"""主窗口:菜单栏 / 边栏(积分模式) / 输入框 / 结果区 / 键盘 / 状态栏。"""

from __future__ import annotations

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QMainWindow,
    QMenu, QMessageBox, QPushButton, QSizePolicy, QStatusBar, QToolBar,
    QVBoxLayout, QWidget,
)

from .dialogs import DerivativeDialog, HelpDialog, HistoryDialog, PlaceholderWindow
from .engine import CalcError, TooComplexError, compute
from .history import HistoryManager
from .mathtex import MathPreview
from .plotter import PlotDialog
from .themes import THEMES, apply_theme
from .widgets import MathInput

# 边栏积分按钮 -> 插入的模板
INTEGRAL_TEMPLATES = {
    "indef": ("∫(〔被积函数〕, x)", "不定积分 ∫f(x)dx"),
    "def": ("∫(〔被积函数〕, x, 〔积分下限〕, 〔积分上限〕)", "定积分 ∫ₐᵇf(x)dx"),
    "double": ("∫∫(〔被积函数〕, x, 〔下限1〕, 〔上限1〕, y, 〔下限2〕, 〔上限2〕)", "二重积分 ∬f(x,y)dA"),
    "triple": ("∫∫∫(〔被积函数〕, x, 〔下限1〕, 〔上限1〕, y, 〔下限2〕, 〔上限2〕, z, 〔下限3〕, 〔上限3〕)", "三重积分 ∭f(x,y,z)dV"),
}


def make_app_icon() -> QIcon:
    """绘制一个简单的积分符号图标。"""
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor("#4a6cf7"))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(4, 4, 56, 56, 14, 14)
    p.setPen(QColor("white"))
    font = QFont("Microsoft YaHei", 34, QFont.Weight.Bold)
    p.setFont(font)
    p.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, "∫")
    p.end()
    return QIcon(pix)


class MainWindow(QMainWindow):
    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self.settings = QSettings("CleverCalculator", "Calculus")
        self.history = HistoryManager()
        self.ans: str | None = None
        self.ph_window: PlaceholderWindow | None = None   # 非模态占位符窗
        theme = self.settings.value("theme", "light")
        self.theme = apply_theme(app, theme)
        self.colors = self.theme["colors"]
        self._build_menu()
        self._build_toolbar()
        self._build_central()
        self._build_statusbar()
        self.setWindowTitle("微积分计算器-CalculusCalculator")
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
        plot_act = QAction("绘图(&P)", self)
        plot_act.setShortcut("Ctrl+P")
        plot_act.triggered.connect(self.open_plot)
        tool_menu.addAction(plot_act)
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
        hist_btn = QPushButton("📋 历史")
        hist_btn.setObjectName("fnBtn")
        hist_btn.clicked.connect(self.open_history)
        tb.addWidget(hist_btn)
        plot_btn = QPushButton("📈 绘图")
        plot_btn.setObjectName("fnBtn")
        plot_btn.clicked.connect(self.open_plot)
        tb.addWidget(plot_btn)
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
        side.setFixedWidth(120)
        lay = QVBoxLayout(side)
        lay.setContentsMargins(8, 12, 8, 12)
        lay.setSpacing(8)
        title = QLabel("微积分")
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
            b.clicked.connect(slot)
            return b

        lay.addWidget(side_btn("∫", INTEGRAL_TEMPLATES["indef"][1],
                               lambda: self._insert_integral("indef")))
        lay.addWidget(side_btn("∫ₐᵇ", INTEGRAL_TEMPLATES["def"][1],
                               lambda: self._insert_integral("def")))
        lay.addWidget(side_btn("∫∫", INTEGRAL_TEMPLATES["double"][1],
                               lambda: self._insert_integral("double")))
        lay.addWidget(side_btn("∫∫∫", INTEGRAL_TEMPLATES["triple"][1],
                               lambda: self._insert_integral("triple")))
        lay.addWidget(side_btn("d/dx", "求导(一阶/二阶/多阶)",
                               self._open_derivative))
        lay.addStretch(1)
        tip = QLabel("点击积分按钮后,\n模板中的高亮\n输入框可点击填写")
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
        title = QLabel("表达式")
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
        # 手写图高度随内容自适应(数值近似已含在左栏原格式中,右侧不再重复显示)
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
        # 行2-5: 数字与运算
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
        # 行10: 空格 / ANS / 回车
        add("空格", lambda: self._type(" "), "fnBtn", colspan=1)
        add("ANS", self._insert_ans, "fnBtn", colspan=1,
            tooltip="插入上一次计算结果")
        add("=(Enter)", self._press_enter, "accentBtn", colspan=4,
            tooltip="执行计算(或确认占位符填写)")
        return pad

    def _build_statusbar(self) -> None:
        self.status = QStatusBar()
        self.setStatusBar(self.status)
        self.status.showMessage("就绪 - 输入表达式后按回车或点击「回车 = 计算」")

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
        """回车/=(Enter):占位符窗打开时确认填写,否则执行计算。"""
        if self._ph_open():
            self.ph_window.commit()
        else:
            self.calculate()

    # ------------------------------------------------------------- 行为

    def _insert_integral(self, mode: str) -> None:
        template, tip = INTEGRAL_TEMPLATES[mode]
        current = self.input.toPlainText().strip()
        if current:
            template = template.replace("〔被积函数〕", current)
        self.input.insert_template(template)
        self.status.showMessage(f"已插入{tip};点击高亮输入框填写内容")

    def _open_derivative(self) -> None:
        dlg = DerivativeDialog(self.input.toPlainText(), self)
        if dlg.exec():
            self.input.insert_plain(dlg.build_template())
            self.calculate()

    def _on_placeholder_clicked(self, pid: int, name: str) -> None:
        # 非模态占位符窗口:主键盘仍可点击输入
        if self.ph_window is None:
            self.ph_window = PlaceholderWindow(self.colors, self)
            self.ph_window.committed.connect(self._apply_placeholder)
        self.ph_window.open_for(pid, name)

    def _apply_placeholder(self, pid: int, text: str) -> None:
        self.input.replace_placeholder(pid, text)
        self.status.showMessage(f"已填写: {text}")

    def _on_text_changed(self) -> None:
        self.preview.set_expression(self.input.toPlainText())
        self.status.showMessage(
            f"输入 {len(self.input.toPlainText())} 个字符 - 回车执行计算")

    def _clear_input(self) -> None:
        if self._ph_open():
            self.ph_window.edit.clear()
            self.ph_window.edit.setFocus()
            return
        self.input.clear()
        self.input.setFocus()

    def _backspace(self) -> None:
        if self._ph_open():
            self.ph_window.edit.backspace()
            self.ph_window.edit.setFocus()
            return
        cursor = self.input.textCursor()
        cursor.deletePreviousChar()
        self.input.setTextCursor(cursor)

    def _insert_ans(self) -> None:
        if not self.ans:
            self.status.showMessage("暂无上一次计算结果")
            return
        self._type(self.ans)

    def calculate(self) -> None:
        raw = self.input.toPlainText().strip()
        # 1) 未填写的占位符(输入框)
        unfinished = self.input.unfinished_placeholders()
        if unfinished:
            names = "、".join(unfinished[:3]) + ("" if len(unfinished) <= 3 else " 等")
            self._show_error(f"表达式格式不正确: 缺少{names}, 请重新输入!")
            return
        # 2) 引擎计算
        try:
            out = compute(raw)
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
        # 解析 ANS(取符号形式第一行)
        for line in out.splitlines():
            if line.startswith("结果 ="):
                self.ans = line[len("结果 ="):].strip()
                break
        self.status.showMessage("计算完成,已保存到历史记录")

    def _show_result(self, out: str) -> None:
        """结果分两栏显示:左原格式(含数值近似),右手写格式。"""
        self.result.setText(out)
        symbolic = ""
        for line in out.splitlines():
            if line.startswith("结果 ="):
                symbolic = line[len("结果 ="):].strip()
                break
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
            out = compute(expr)
        except CalcError as exc:
            QMessageBox.warning(self, "无法重新计算", f"表达式格式不正确: {exc}")
            return
        except TooComplexError:
            QMessageBox.warning(self, "无法重新计算", "表达式过于复杂, 无法求出!")
            return
        self.history.add(expr, out)
        self.input.setPlainText(expr)
        self._show_result(out)

    def open_plot(self) -> None:
        raw = self.input.toPlainText().strip()
        if not raw:
            QMessageBox.information(self, "提示", "请先在输入框中输入要绘图的表达式。")
            return
        PlotDialog(raw, self.colors, self).exec()

    def open_help(self) -> None:
        HelpDialog(self).exec()

    def _about(self) -> None:
        QMessageBox.about(
            self, "关于",
            "<h3>微积分计算器</h3>"
            "<p>CleverCalculator 多功能计算器的子项目(当前独立运行)</p>"
            "<p>支持:定积分 / 不定积分 / 二重三重积分 / 多阶求导 / 绘图 / 历史记忆</p>"
            "<p>引擎:SymPy · 界面:PySide6 · 绘图:Matplotlib</p>")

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
