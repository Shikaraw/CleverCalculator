"""主窗口:菜单栏 / 边栏(矩阵尺寸) / 输入框 / 结果区 / 键盘 / 状态栏。

与微积分计算器同风格:
- 菜单:文件 / 工具 / 视图 / 帮助(无绘图功能)
- 边栏:矩阵 2x2 3x3 4x4 5x5 2x3 3x2 与自定义
- 键盘:数字/矩阵字母/常数/括号/运算符/单位阵/行列式/转置/逆/伴随/秩/迹/
  对角化/特征值/特征向量/余子式/代数余子式/顺序主子式/行阶梯/行最简/
  二次型/标准形/规范形/初等变换(↔ ×k ri+krj)/判断(可逆性 对称性 正交性
  正定性 线性相关性 等价 相似 合同)/回退
- 历史:从"清除"到下一次"清除"记作同一条操作链,变换用大箭头→(标注 ri↔rj 等)
"""

from __future__ import annotations

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QFormLayout, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox,
    QPushButton, QScrollArea, QSizePolicy, QStatusBar, QToolBar, QVBoxLayout, QWidget,
)

from .dialogs import (
    CustomMatrixDialog, HelpDialog, HistoryDialog, PlaceholderWindow,
)
from .engine import CalcError, TooComplexError, compute
from .history import HistoryManager
from .mathtex import MathPreview, render_chain
from .themes import THEMES, apply_theme
from .widgets import ChainScrollArea, MatrixInput

# ---------------------------------------------------------------- 变换参数对话框

class _ArgDialog(QDialog):
    """初等变换参数对话框:按 labels 生成输入框,返回填好的值列表。"""

    def __init__(self, title: str, labels: list[str], examples: list[str],
                 tip: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(380)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.edits: list[QLineEdit] = []
        for label, ex in zip(labels, examples):
            e = QLineEdit()
            e.setObjectName("inputEdit")
            e.setPlaceholderText(ex)
            self.edits.append(e)
            form.addRow(label, e)
        lay.addLayout(form)
        t = QLabel(tip)
        t.setObjectName("hintLabel")
        t.setWordWrap(True)
        lay.addWidget(t)
        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def values(self) -> list[str]:
        return [e.text().strip() for e in self.edits]


def make_app_icon() -> QIcon:
    """绘制一个简单的矩阵符号图标。"""
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor("#4a6cf7"))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(4, 4, 56, 56, 14, 14)
    p.setPen(QColor("white"))
    font = QFont("Microsoft YaHei", 24, QFont.Weight.Bold)
    p.setFont(font)
    p.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, "[ ]")
    p.end()
    return QIcon(pix)


class MainWindow(QMainWindow):
    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self.settings = QSettings("CleverCalculator", "Matrix")
        self.history = HistoryManager()
        self.ans: str | None = None
        self.ph_window: PlaceholderWindow | None = None   # 非模态占位符窗
        self._undo_stack: list[tuple[str, str]] = []      # 回退栈 (操作前的输入, 结果), 不限次数
        self._result_kind = "normal"                      # 结果框样式状态(normal/error)
        theme = self.settings.value("theme", "light")
        self.theme = apply_theme(app, theme)
        self.colors = self.theme["colors"]
        self._build_menu()
        self._build_toolbar()
        self._build_central()
        self._build_statusbar()
        self.setWindowTitle("矩阵计算器-MatrixCalculator")
        self.setWindowIcon(make_app_icon())
        self.resize(1150, 1100)
        self.setMinimumSize(1000, 960)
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
        hist_act = QAction("历史记录(&H)", self)
        hist_act.setShortcut("Ctrl+H")
        hist_act.triggered.connect(self.open_history)
        tool_menu.addAction(hist_act)
        tool_menu.addSeparator()
        clear_act = QAction("清空输入", self)
        clear_act.triggered.connect(self._clear_all)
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

    # ------------------------------------------------------------- 左边栏

    def _build_sidebar(self) -> QFrame:
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(120)
        lay = QVBoxLayout(side)
        lay.setContentsMargins(8, 12, 8, 12)
        lay.setSpacing(8)
        title = QLabel("矩阵")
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

        lay.addWidget(side_btn("自定义", "自定义行数与列数", self._open_custom))
        for rows, cols in [(2, 2), (3, 3), (4, 4), (5, 5), (2, 3), (3, 2)]:
            lay.addWidget(side_btn(
                f"{rows}x{cols}",
                f"生成 {rows}×{cols} 矩阵, 回车依次填写元素",
                lambda _=False, r=rows, c=cols: self._insert_matrix(r, c)))
        lay.addStretch(1)
        tip = QLabel("点击尺寸后\n输入框生成矩阵,\n回车依次填写\n每个元素")
        tip.setObjectName("hintLabel")
        tip.setWordWrap(True)
        lay.addWidget(tip)
        return side

    # ------------------------------------------------------------- 输入区

    def _build_input_area(self) -> QFrame:
        box = QFrame()
        box.setObjectName("keypad")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(6)
        # 输入框(仅此一个, 手写格式只在结果区显示, 避免功能重复)
        title = QLabel("矩阵/表达式")
        title.setObjectName("titleLabel")
        lay.addWidget(title)
        self.input = MatrixInput(self.colors)
        self.input.setMinimumHeight(72)
        self.input.setMaximumHeight(96)
        self.input.placeholderClicked.connect(self._on_placeholder_clicked)
        self.input.returnPressed.connect(self._press_enter)
        self.input.textChanged.connect(self._on_text_changed)
        lay.addWidget(self.input)
        # 操作链:当前历史条目的手写链(变换 → 等),加大框 + 滚动条(鼠标滚轮可上下/左右滚动)
        chain_title = QLabel("操作链(直到点「清除」记为一条, 可滚动)")
        chain_title.setObjectName("hintLabel")
        lay.addWidget(chain_title)
        self.chain_scroll = ChainScrollArea()
        self.chain_scroll.setWidgetResizable(False)
        self.chain_scroll.setFixedHeight(150)
        self.chain_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.chain_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.chain_scroll.setStyleSheet(
            f"QScrollArea {{ background: {self.colors['panel2']};"
            f" border: 1px solid {self.colors['border']}; border-radius: 8px; }}")
        self.chain_label = QLabel()
        self.chain_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.chain_label.setMargin(4)
        self.chain_scroll.setWidget(self.chain_label)
        lay.addWidget(self.chain_scroll)
        # 结果区:左原格式,右手写格式
        self.result_frame = QFrame()
        self.result_frame.setMinimumHeight(140)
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
        self.result_math.fit_max_h = 120
        right_box.addWidget(self.result_math)
        row.addWidget(self.result, 1)
        row.addWidget(vline)
        row.addLayout(right_box, 1)
        self._style_result_frame("normal")
        lay.addWidget(self.result_frame)
        return box

    # ------------------------------------------------------------- 键盘

    def _build_keypad(self) -> QFrame:
        pad = QFrame()
        pad.setObjectName("keypad")
        grid = QGridLayout(pad)
        grid.setContentsMargins(12, 8, 12, 8)
        grid.setSpacing(5)

        def add(text: str, slot, obj: str = "keyBtn",
                colspan: int = 1, tooltip: str = ""):
            b = QPushButton(text)
            b.setObjectName(obj)
            b.setMinimumHeight(40)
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

        def add_widget(w: QWidget, colspan: int = 1):  # 保留: 供未来扩展(当前未使用)
            grid.addWidget(w, self._krow, self._kcol, 1, colspan)
            self._kcol += colspan
            if self._kcol >= 6:
                self._kcol = 0
                self._krow += 1

        self._krow, self._kcol = 0, 0
        # 行1: 编辑与括号
        add("清除", self._clear_all, "fnBtn", tooltip="结束本条历史并清空输入")
        add("←", self._backspace, "fnBtn", tooltip="退格删除")
        add("(", lambda: self._type("("), "fnBtn")
        add(")", lambda: self._type(")"), "fnBtn")
        add("[ ]", lambda: self._type_pair("[", "]"), "fnBtn", tooltip="中括号")
        add("{ }", lambda: self._type_pair("{", "}"), "fnBtn", tooltip="大括号")
        # 行2-5: 数字 / 运算符 / 矩阵字母 A B C D / 常数 a b c k α β
        for item in [
            ("7", lambda: self._type("7"), "keyBtn", "", ""),
            ("8", lambda: self._type("8"), "keyBtn", "", ""),
            ("9", lambda: self._type("9"), "keyBtn", "", ""),
            ("+", lambda: self._type("+"), "symbolBtn", "", "加"),
            ("-", lambda: self._type("-"), "symbolBtn", "", "减"),
            ("×", lambda: self._type("×"), "symbolBtn", "", "乘(引擎按 * 处理)"),
            ("4", lambda: self._type("4"), "keyBtn", "", ""),
            ("5", lambda: self._type("5"), "keyBtn", "", ""),
            ("6", lambda: self._type("6"), "keyBtn", "", ""),
            ("A", lambda: self._type("A"), "keyBtn", "任意矩阵 A", ""),
            ("B", lambda: self._type("B"), "keyBtn", "任意矩阵 B", ""),
            ("C", lambda: self._type("C"), "keyBtn", "任意矩阵 C", ""),
            ("1", lambda: self._type("1"), "keyBtn", "", ""),
            ("2", lambda: self._type("2"), "keyBtn", "", ""),
            ("3", lambda: self._type("3"), "keyBtn", "", ""),
            ("D", lambda: self._type("D"), "keyBtn", "任意矩阵 D", ""),
            ("a", lambda: self._type("a"), "keyBtn", "常数 a", ""),
            ("b", lambda: self._type("b"), "keyBtn", "常数 b", ""),
            ("0", lambda: self._type("0"), "keyBtn", "", ""),
            (".", lambda: self._type("."), "keyBtn", "", ""),
            ("/", lambda: self._type("/"), "symbolBtn", "", "除"),
            ("c", lambda: self._type("c"), "keyBtn", "常数 c", ""),
            ("k", lambda: self._type("k"), "keyBtn", "常数 k", ""),
            ("α", lambda: self._type("α"), "keyBtn", "常数 α", ""),
        ]:
            if len(item) == 5:
                text, slot, obj, tip, _t2 = item
            else:
                text, slot, obj = item
                tip = ""
            add(text, slot, obj, tooltip=tip)
        # 行6: 常数 β / 单位阵 / 幂 / 经典操作(直接对当前输入执行)
        add("β", lambda: self._type("β"), "keyBtn", tooltip="常数 β")
        add("E", self._insert_eye, "fnBtn", tooltip="单位矩阵 E(阶数在输入框中填写)")
        add("^", lambda: self._type("^"), "fnBtn", tooltip="求幂")
        add("|A|", self._op_current("det"), "fnBtn", tooltip="行列式(对当前输入)")
        add("Aᵀ", self._op_current("transpose"), "fnBtn", tooltip="转置(对当前输入)")
        add("A⁻¹", self._op_current("inverse"), "fnBtn", tooltip="逆矩阵(对当前输入)")
        # 行7
        add("A*", self._op_current("adjugate"), "fnBtn", tooltip="伴随矩阵(对当前输入)")
        add("r(A)", self._op_current("rank"), "fnBtn", tooltip="矩阵的秩(对当前输入)")
        add("tr(A)", self._op_current("trace"), "fnBtn", tooltip="矩阵的迹(对当前输入)")
        add("diag", self._op_current("diag"), "fnBtn",
            tooltip="对角化(对当前输入, 不可对角化时提示)")
        add("Aξ=λξ", self._op_current("eigenvect"), "fnBtn",
            tooltip="特征向量(对当前输入)")
        add("λ", self._op_current("eigenval"), "fnBtn", tooltip="特征值(对当前输入)")
        # 行8
        add("余子式", self._open_minor("minor"), "fnBtn",
            tooltip="余子式 M_ij(输入行 i 列 j)")
        add("代数余子式", self._open_minor("cofactor"), "fnBtn",
            tooltip="代数余子式 C_ij(输入行 i 列 j)")
        add("顺序主子式", self._open_leading(), "fnBtn", tooltip="k 阶顺序主子式")
        add("行阶梯", self._op_current("echelon"), "fnBtn", tooltip="行阶梯形(对当前输入)")
        add("行最简", self._op_current("rref"), "fnBtn", tooltip="行最简形(对当前输入)")
        add("空格", lambda: self._type(" "), "fnBtn")
        # 行9
        add("二次型", self._op_current("quadratic"), "fnBtn",
            tooltip="二次型 xᵀAx(对当前输入)")
        add("标准形", self._op_current("standard"), "fnBtn",
            tooltip="二次型的标准形(对当前输入)")
        add("规范形", self._op_current("normal"), "fnBtn",
            tooltip="二次型的规范形(对当前输入)")
        add("↔", self._open_swap, "symbolBtn", tooltip="交换两行/两列")
        add("×k", self._open_mulk, "symbolBtn", tooltip="某行/列乘常数 k")
        add("rᵢ+krⱼ", self._open_addrow, "symbolBtn", tooltip="ri + k*rj(行/列)")
        # 行10: 判断类
        add("可逆性", self._judge_current("invertible"), "fnBtn", tooltip="判断是否可逆")
        add("对称性", self._judge_current("symmetric"), "fnBtn", tooltip="对称/反对称/不对称")
        add("正交性", self._judge_current("orthogonal"), "fnBtn", tooltip="正交/不正交")
        add("正定性", self._judge_current("posdef"), "fnBtn", tooltip="正定/半正定/不正定")
        add("线性相关性", self._judge_current("dependent"), "fnBtn",
            tooltip="线性相关/线性无关")
        add("回退", self._undo, "fnBtn", tooltip="撤销上一步操作(任意操作均可回退, 可连续回退)")
        # 行11: 关系判断 + ANS + 回车
        add("≅", lambda: self._type("≅"), "symbolBtnXl", tooltip="是否等价于(如 A≅B 按=)")
        add("~", lambda: self._type("~"), "symbolBtnXl", tooltip="是否相似于(如 A~B 按=)")
        add("≃", lambda: self._type("≃"), "symbolBtnXl", tooltip="是否合同于(如 A≃B 按=)")
        add("ANS", self._insert_ans, "fnBtn", tooltip="插入上一次计算结果")
        add("=(Enter)", self._press_enter, "accentBtn", colspan=2,
            tooltip="执行计算(填写窗打开时确认填写并跳下一格)")
        return pad

    def _build_statusbar(self) -> None:
        self.status = QStatusBar()
        self.setStatusBar(self.status)
        self.status.showMessage("就绪 - 用左边栏生成矩阵, 回车填元素, 再按「=」计算")

    # ------------------------------------------------------------- 键盘路由

    def _ph_open(self) -> bool:
        return self.ph_window is not None and self.ph_window.is_open()

    def _type(self, text: str) -> None:
        if self._ph_open():
            self.ph_window.insert(text)
        else:
            self.input.insert_plain(text)

    def _type_pair(self, open_ch: str, close_ch: str) -> None:
        if self._ph_open():
            self.ph_window.insert(open_ch + close_ch)
        else:
            self.input.insert_pair(open_ch, close_ch)

    def _template(self, template: str) -> None:
        if self._ph_open():
            self.status.showMessage("请先完成当前格子的填写(或按取消)")
            return
        self.input.insert_template(template)

    def _press_enter(self) -> None:
        """回车/=(Enter):占位符窗打开时确认填写,否则执行计算。"""
        if self._ph_open():
            self.ph_window.commit()
        else:
            self.calculate()

    # ------------------------------------------------------------- 边栏/操作

    def _open_custom(self) -> None:
        dlg = CustomMatrixDialog(self)
        if dlg.exec():
            rows, cols = dlg.shape()
            self._insert_matrix(rows, cols)

    def _insert_matrix(self, rows: int, cols: int) -> None:
        ids = self.input.insert_matrix(rows, cols)
        self.status.showMessage(
            f"已生成 {rows}×{cols} 矩阵, 回车/点击格子依次填写元素")
        if ids:
            # 自动打开第一个格子
            self._open_placeholder(ids[0])

    def _insert_eye(self) -> None:
        """单位矩阵 E: 阶数在输入框中填写(占位符格子)。"""
        if self._ph_open():
            self.status.showMessage("请先完成当前格子的填写(或按取消)")
            return
        self.input.insert_template("eye(〔阶数〕)")
        pid = self.input.next_placeholder_id(None)
        if pid is not None:
            self._open_placeholder(pid)
        self.status.showMessage("单位矩阵 E: 填写阶数(正整数), 回车确认")

    def _judge_current(self, fn: str):
        def run():
            raw = self.input.toPlainText().strip()
            if not raw:
                QMessageBox.information(self, "提示", "请先输入要判断的矩阵。")
                return
            self._run_compute(f"{fn}({raw})")
        return run

    def _op_current(self, fn: str):
        """无参操作键: 直接对当前输入框中的最新矩阵执行, 如 |A| -> det(当前)。"""
        def run():
            raw = self.input.toPlainText().strip()
            if not raw:
                QMessageBox.information(self, "提示", "请先生成或输入矩阵。")
                return
            self._run_compute(f"{fn}({raw})")
        return run

    def _open_minor(self, fn: str):
        """余子式/代数余子式: 弹窗输入行 i 列 j, 对当前输入矩阵执行。"""
        def run():
            title = "代数余子式" if fn == "cofactor" else "余子式"
            dlg = _ArgDialog(title, ["行 i", "列 j"], ["1", "1"],
                             f"对当前输入矩阵求{title} M_ij / C_ij。", self)
            if not dlg.exec():
                return
            i, j = dlg.values()
            if not i or not j:
                self.status.showMessage("请填写行 i 与列 j")
                return
            self._run_compute(f"{fn}({self._cur()}, {i}, {j})")
        return run

    def _open_leading(self):
        """顺序主子式: 弹窗输入阶数 k, 对当前输入矩阵执行。"""
        def run():
            dlg = _ArgDialog("顺序主子式", ["阶数 k"], ["1"],
                             "对当前输入矩阵求 k 阶顺序主子式。", self)
            if not dlg.exec():
                return
            k = dlg.values()[0]
            if not k:
                self.status.showMessage("请填写阶数 k")
                return
            self._run_compute(f"leading_minor({self._cur()}, {k})")
        return run

    def _open_swap(self) -> None:
        dlg = _ArgDialog("交换两行或两列", ["行/列 1", "行/列 2"],
                         ["r1 或 c1", "r2 或 c2"],
                         "输入 r1 r2 交换两行, 或 c1 c2 交换两列(也可直接填数字 1 2 表示交换行)。",
                         self)
        if not dlg.exec():
            return
        a, b = dlg.values()
        if not a or not b:
            self.status.showMessage("请填写两个下标")
            return
        col = (a.lower().startswith("c") or b.lower().startswith("c"))
        i = _strip_prefix(a)
        j = _strip_prefix(b)
        fn = "swapc" if col else "swap"
        self._run_compute(f"{fn}({self._cur()}, {i}, {j})")

    def _open_mulk(self) -> None:
        dlg = _ArgDialog("某行/列乘常数 k", ["行/列", "常数 k"],
                         ["r1 或 c1", "3"],
                         "输入 r1 表示第 1 行乘 k, c1 表示第 1 列乘 k;k 为非零常数。",
                         self)
        if not dlg.exec():
            return
        rc, k = dlg.values()
        if not rc or not k:
            self.status.showMessage("请填写行/列 与 常数 k")
            return
        fn = "mulcol" if rc.lower().startswith("c") else "mulrow"
        self._run_compute(f"{fn}({self._cur()}, {_strip_prefix(rc)}, {k})")

    def _open_addrow(self) -> None:
        dlg = _ArgDialog("ri + k·rj (行/列)", ["行/列 i", "常数 k", "行/列 j"],
                         ["r2 或 c2", "3", "r1 或 c1"],
                         "把第 j 行/列的 k 倍加到第 i 行/列, 如 r2 + 3r1。",
                         self)
        if not dlg.exec():
            return
        rc_i, k, rc_j = dlg.values()
        if not rc_i or not k or not rc_j:
            self.status.showMessage("请填写行/列 i、常数 k、行/列 j")
            return
        col = (rc_i.lower().startswith("c") or rc_j.lower().startswith("c"))
        fn = "addcol" if col else "addrow"
        self._run_compute(
            f"{fn}({self._cur()}, {_strip_prefix(rc_i)}, {k}, {_strip_prefix(rc_j)})")

    def _cur(self) -> str:
        """当前输入框内容(作为变换参数);空/含占位符时返回 'A' 并提示。"""
        raw = self.input.toPlainText().strip()
        if not raw:
            QMessageBox.information(self, "提示", "请先生成或输入矩阵。")
            return "A"
        if self.input.unfinished_placeholders():
            QMessageBox.information(self, "提示", "请先填完矩阵中的所有元素。")
            return "A"
        return raw

    def _run_compute(self, expr: str) -> None:
        """对指定表达式执行计算并应用结果(不预先修改输入框)。

        变换类结果(kind=transform)会自动把输入框替换为新矩阵;
        判断/普通运算保留输入框内容, 仅显示结果。
        """
        if self.input.unfinished_placeholders():
            self._show_error("表达式格式不正确: 请先填完矩阵元素, 再执行操作!")
            return
        try:
            res = compute(expr)
        except CalcError as exc:
            self._show_error(f"表达式格式不正确: {exc}, 请重新输入!")
            return
        except TooComplexError:
            self._show_error("表达式过于复杂, 无法求出!")
            return
        except Exception as exc:
            self._show_error(f"表达式格式不正确: {exc}, 请重新输入!")
            return
        self._apply_result(res, expr)

    # ------------------------------------------------------------- 占位符填写

    def _on_placeholder_clicked(self, pid: int, name: str) -> None:
        self._open_placeholder(pid)

    def _open_placeholder(self, pid: int) -> None:
        if self.ph_window is None:
            self.ph_window = PlaceholderWindow(self.colors, self)
            self.ph_window.committed.connect(self._apply_placeholder)
        name = next((n for p, n, _s, _e in self.input.scan_placeholders() if p == pid), "输入框")
        self.ph_window.open_for(pid, name)

    def _apply_placeholder(self, pid: int, text: str) -> None:
        self.input.replace_placeholder(pid, text)
        # 回车/确定后自动跳到下一个格子; 全部填完则隐藏填写窗
        nxt = self.input.next_placeholder_id(pid)
        if nxt is not None:
            self.status.showMessage("已填写, 跳到下一个格子")
            self._open_placeholder(nxt)
        else:
            if self.ph_window is not None:
                self.ph_window.hide()
            self.status.showMessage("矩阵元素已全部填完, 按「=」执行计算")

    # ------------------------------------------------------------- 编辑

    def _on_text_changed(self) -> None:
        self.status.showMessage(
            f"输入 {len(self.input.toPlainText())} 个字符 - 回车执行计算")

    def _clear_all(self) -> None:
        """结束当前历史条目并清空输入/结果。"""
        self.history.finish_entry()
        if self._ph_open():
            self.ph_window.hide()
        self.input.clear()
        self.input.setFocus()
        self.result.setText("结果将显示在这里")
        self.result_math.set_expression("")
        self._update_chain()
        self._undo_stack.clear()
        self._style_result_frame("normal")
        self.status.showMessage("已清空, 本条历史已保存, 下次操作开始新一条")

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

    # ------------------------------------------------------------- 计算

    def calculate(self) -> None:
        raw = self.input.toPlainText().strip()
        unfinished = self.input.unfinished_placeholders()
        if unfinished:
            names = "、".join(unfinished[:3]) + ("" if len(unfinished) <= 3 else " 等")
            self._show_error(f"表达式格式不正确: 缺少{names}, 请重新输入!")
            return
        try:
            res = compute(raw)
        except CalcError as exc:
            self._show_error(f"表达式格式不正确: {exc}, 请重新输入!")
            return
        except TooComplexError:
            self._show_error("表达式过于复杂, 无法求出!")
            return
        except Exception as exc:
            self._show_error(f"表达式格式不正确: {exc}, 请重新输入!")
            return
        self._apply_result(res, raw)

    @staticmethod
    def _disp(text: str) -> str:
        """显示层友好化: sqrt(x) -> √(x) (ANS/历史仍用原始文本)。"""
        return text.replace("sqrt(", "√(")

    def _apply_result(self, res, raw: str) -> None:
        # 回退快照: 记录本次操作前的状态(输入 + 结果 + 链长度), 支持任意操作不限次数回退
        self._undo_stack.append((
            self.input.toPlainText(), self.result.text(),
            len(self.history.current_steps())))
        # 首次操作:以当前输入作为历史链起点
        if not self.history.has_current():
            self.history.begin_entry(self.input.toPlainText().strip())
        disp = self._disp(res.text)
        if res.kind == "transform":
            self.input.setPlainText(res.matrix_text)
            self.result.setText(disp)
            self.result_math.set_expression(res.matrix_text)
            self.history.add_step("transform", label=res.label, result=res.matrix_text)
            self._style_result_frame("normal")
            self.status.showMessage(f"变换 {res.label} 完成, 可继续下一次变换")
        elif res.kind == "judge":
            self.result.setText(res.judge_result)
            self.result_math.set_expression(res.judge_result)
            self.history.add_step("judge", label=res.label, result=res.judge_result)
            self._style_result_frame("normal")
            self.status.showMessage(f"判断结果: {res.judge_result}")
        else:
            self.result.setText(disp)
            self.result_math.set_expression(disp)
            if res.kind == "op":
                # 单矩阵操作(转置/求逆/伴随/行阶梯/行最简…): 历史链用箭头+操作名
                self.history.add_step("op", label=res.label, result=res.text)
                if res.is_matrix and res.matrix_text:
                    # 矩阵结果: 更新输入框为最新矩阵, 支持连续操作
                    # (det/秩/迹/特征值等标量结果不替换, 保留原矩阵)
                    self.input.setPlainText(res.matrix_text)
                    self.status.showMessage(f"操作完成: {res.label}, 输入框已更新为结果矩阵")
                else:
                    self.status.showMessage(f"操作完成: {res.label}")
            else:
                self.history.add_step("normal", text=raw, result=res.text)
                self.status.showMessage("计算完成, 已记入操作链")
            self._style_result_frame("normal")
        # ANS:取结果首行的符号部分
        for line in res.text.splitlines():
            if line.startswith("结果 ="):
                self.ans = line[len("结果 ="):].strip()
                break
        else:
            if res.is_matrix:
                self.ans = res.matrix_text
            elif res.text and not res.text.startswith("对角化") and not res.text.startswith("特征"):
                self.ans = res.text
        # 更新操作链手写预览
        self._update_chain()

    def _update_chain(self) -> None:
        """刷新操作链手写图(置于滚动区, 超宽超高可滚动;右侧留空防右括号被遮)。"""
        pix = render_chain(self.history.current_steps(), self.colors["text"])
        if pix is not None and not pix.isNull():
            # 右侧留 24px 空余: 滚动到最右端时矩阵右半边的括号仍完整可见
            padded = QPixmap(pix.width() + 24, pix.height())
            padded.fill(Qt.GlobalColor.transparent)
            p = QPainter(padded)
            p.drawPixmap(0, 0, pix)
            p.end()
            self.chain_label.setPixmap(padded)
            self.chain_label.setMinimumSize(padded.size())
        else:
            self.chain_label.setPixmap(QPixmap())
            self.chain_label.setMinimumSize(10, 10)

    def _undo(self) -> None:
        """回退:恢复上一步操作前的输入与结果, 并回退操作链(任意操作均可回退, 不限次数)。"""
        if not self._undo_stack:
            self.status.showMessage("没有可回退的操作")
            return
        inp, out, chain_len = self._undo_stack.pop()
        self.input.setPlainText(inp)
        self.result.setText(self._disp(out))
        self.result_math.set_expression(self._disp(out))
        self.history.truncate_current(chain_len)   # 操作链同步回退
        self._update_chain()
        self._style_result_frame("normal")
        self.status.showMessage(f"已回退上一步操作(还剩 {len(self._undo_stack)} 步可回退, 链已同步)")

    # ------------------------------------------------------------- 显示

    def _show_result(self, out: str) -> None:
        out = self._disp(out)
        self.result.setText(out)
        self.result_math.set_expression(out)
        self._style_result_frame("normal")

    def _show_error(self, msg: str) -> None:
        self.result.setText(msg)
        self.result_math.set_expression("")
        self._style_result_frame("error")

    def _style_result_frame(self, kind: str) -> None:
        self._result_kind = kind
        color = self.colors["error"] if kind == "error" else self.colors["border"]
        bg = self.colors["result_bg"]
        self.result_frame.setStyleSheet(
            f"QFrame {{ background: {bg}; border: 1px solid {color};"
            f" border-radius: 10px; }}"
            f"QLabel {{ color: {self.colors['text']}; font-size: 14px; background: transparent; }}")

    # ------------------------------------------------------------- 菜单行为

    def open_history(self) -> None:
        dlg = HistoryDialog(self.history, self.colors, self)
        dlg.fillRequested.connect(lambda expr: self.input.setPlainText(expr))
        dlg.exec()

    def open_help(self) -> None:
        HelpDialog(self).exec()

    def _about(self) -> None:
        QMessageBox.about(
            self, "关于",
            "<h3>矩阵计算器</h3>"
            "<p>CleverCalculator 多功能计算器的子项目(当前独立运行)</p>"
            "<p>支持:矩阵运算 / 行列式 / 逆矩阵 / 特征值特征向量 / 初等行变换 / "
            "秩 迹 对角化 / 二次型化简 / 等价 相似 合同判断 / 操作链历史</p>"
            "<p>引擎:SymPy · 界面:PySide6 · 手写渲染:matplotlib mathtext</p>")

    def toggle_theme(self) -> None:
        new = "dark" if self.theme["name"] == "白天" else "light"
        self.theme = apply_theme(self.app, new)
        self.colors = self.theme["colors"]
        self.settings.setValue("theme", new)
        self.input.refresh_placeholder_style(self.colors)
        self._style_result_frame(self._result_kind)   # 结果框内联样式也要随主题更新
        self.chain_scroll.setStyleSheet(
            f"QScrollArea {{ background: {self.colors['panel2']};"
            f" border: 1px solid {self.colors['border']}; border-radius: 8px; }}")
        self._update_chain()
        self.result_math.refresh_style(self.colors)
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
            self.history.finish_entry()   # 确认关闭才保存当前操作链
            event.accept()
        else:
            event.ignore()


def _strip_prefix(s: str) -> str:
    """去掉 r/c 前缀: 'r1' -> '1', 'c2' -> '2', '1' -> '1'。"""
    s = s.strip().lower()
    if s and s[0] in "rc":
        return s[1:].strip()
    return s
