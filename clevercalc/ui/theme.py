"""统一主题系统:白天 / 夜间 / 护眼 三套配色 + 模块专属强调色。

三个子项目原来各有一份 themes.py(内容 95% 相同、细节各不相同),
矩阵版额外写了 symbolBtn 样式,微积分/微分方程版则没有,导致同一套
主题在不同窗口里观感不一致。这里合并为唯一来源:

- PALETTES    : 背景/面板/文字等基础色(三套)
- MODULE_ACCENTS: 微积分(靛蓝) / 矩阵(青绿) / 微分方程(琥珀) 的强调色
- build_qss() : 由基础色 + 强调色 + 字号缩放生成完整 QSS
- ThemeManager: 负责应用样式、切换主题/模块/字号,并发出 changed 信号

切换模块时只重新生成样式表(几十毫秒),就能让按钮、焦点边框、结果卡片
都变成该模块的强调色,视觉上立刻知道"我在哪个计算器里"。
"""

from __future__ import annotations

from copy import deepcopy
from string import Template

from PySide6.QtCore import QObject, Signal

# ---------------------------------------------------------------- 基础配色

PALETTES: dict[str, dict] = {
    "light": {
        "label": "白天",
        "dark": False,
        "bg": "#eef2f9",
        "panel": "#ffffff",
        "panel2": "#f6f8fd",
        "panel3": "#eaeff9",
        "header": "#ffffff",
        "text": "#1c2333",
        "text_dim": "#66708a",
        "text_faint": "#98a1b8",
        "border": "#dde3f0",
        "border_strong": "#c8d1e6",
        "key": "#ffffff",
        "key_hover": "#eef3ff",
        "key_pressed": "#dde7ff",
        "key_fn": "#f2f5fd",
        "sidebar": "#f7f9fe",
        "result_bg": "#f7faff",
        "placeholder_bg": "#fff1b8",
        "placeholder_border": "#e3b400",
        "placeholder_text": "#6b4e00",
        "error": "#d64545",
        "error_bg": "#fff3f3",
        "success": "#1f9d6a",
        "selection": "#c9d6ff",
        "menu_bg": "#ffffff",
        "preview_bg": "#1b1e28",
        "preview_text": "#f4f6ff",
        "shadow": "rgba(24, 39, 75, 0.10)",
        "chip_bg": "#eef3ff",
    },
    "dark": {
        "label": "夜间",
        "dark": True,
        "bg": "#141720",
        "panel": "#1e2330",
        "panel2": "#191d28",
        "panel3": "#232936",
        "header": "#1b202b",
        "text": "#e9ecf5",
        "text_dim": "#9aa4bd",
        "text_faint": "#6f7a94",
        "border": "#333b4e",
        "border_strong": "#46506a",
        "key": "#262d3d",
        "key_hover": "#313b52",
        "key_pressed": "#3b4764",
        "key_fn": "#2a3248",
        "sidebar": "#191e29",
        "result_bg": "#1a2030",
        "placeholder_bg": "#4d4718",
        "placeholder_border": "#d9c352",
        "placeholder_text": "#f5ecb0",
        "error": "#ff8080",
        "error_bg": "#2a1e22",
        "success": "#4ecb8f",
        "selection": "#3a4c8f",
        "menu_bg": "#1e2330",
        "preview_bg": "#12151d",
        "preview_text": "#f2f4ff",
        "shadow": "rgba(0, 0, 0, 0.45)",
        "chip_bg": "#262f44",
    },
    "eye": {
        "label": "护眼",
        "dark": False,
        "bg": "#eaf1e3",
        "panel": "#fbfdf7",
        "panel2": "#f2f7ec",
        "panel3": "#e7f0de",
        "header": "#fbfdf7",
        "text": "#23301f",
        "text_dim": "#5f7057",
        "text_faint": "#8b9a83",
        "border": "#d8e3cf",
        "border_strong": "#c1d1b6",
        "key": "#fbfdf7",
        "key_hover": "#ecf5e5",
        "key_pressed": "#dcecd3",
        "key_fn": "#eff6e9",
        "sidebar": "#f3f8ee",
        "result_bg": "#f6fbf2",
        "placeholder_bg": "#ffedb0",
        "placeholder_border": "#d7a800",
        "placeholder_text": "#5f4600",
        "error": "#c4453f",
        "error_bg": "#fdf1ef",
        "success": "#2c8a52",
        "selection": "#cfe4bf",
        "menu_bg": "#fbfdf7",
        "preview_bg": "#1e241b",
        "preview_text": "#f2f6ea",
        "shadow": "rgba(46, 72, 36, 0.10)",
        "chip_bg": "#e9f3e1",
    },
}

# 模块强调色:白天/护眼 用深一档,夜间用亮一档
MODULE_ACCENTS: dict[str, dict[str, dict[str, str]]] = {
    "calculus": {
        "light": {"accent": "#5566f0", "hover": "#6f7ffb", "pressed": "#4151d6"},
        "eye": {"accent": "#5566f0", "hover": "#6f7ffb", "pressed": "#4151d6"},
        "dark": {"accent": "#7d8cff", "hover": "#96a3ff", "pressed": "#6474e8"},
    },
    "matrix": {
        "light": {"accent": "#0e9d8b", "hover": "#22b5a2", "pressed": "#0a8375"},
        "eye": {"accent": "#0e9d8b", "hover": "#22b5a2", "pressed": "#0a8375"},
        "dark": {"accent": "#37d1bb", "hover": "#55e0cb", "pressed": "#25b5a1"},
    },
    "ode": {
        "light": {"accent": "#d97a24", "hover": "#ee9140", "pressed": "#b96414"},
        "eye": {"accent": "#c97722", "hover": "#e28f3c", "pressed": "#ab6312"},
        "dark": {"accent": "#f0a95e", "hover": "#f7bd7e", "pressed": "#d38f44"},
    },
}

MODULE_LABELS = {"calculus": "微积分", "matrix": "矩阵", "ode": "微分方程"}
MODULE_GLYPHS = {"calculus": "∫", "matrix": "[]", "ode": "y′"}

SCALES = {"small": 0.92, "medium": 1.0, "large": 1.12}
SCALE_LABELS = {"small": "小", "medium": "中", "large": "大"}


# ---------------------------------------------------------------- 颜色工具

def _to_rgb(color: str) -> tuple[int, int, int]:
    color = color.strip()
    if color.startswith("#"):
        color = color[1:]
    if len(color) == 3:
        color = "".join(ch * 2 for ch in color)
    return int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)


def mix(color_a: str, color_b: str, ratio: float) -> str:
    """把 color_b 按 ratio 混入 color_a(ratio=0 返回 a,1 返回 b)。"""
    ra, ga, ba = _to_rgb(color_a)
    rb, gb, bb = _to_rgb(color_b)
    r = round(ra + (rb - ra) * ratio)
    g = round(ga + (gb - ga) * ratio)
    b = round(ba + (bb - ba) * ratio)
    return f"#{r:02x}{g:02x}{b:02x}"


def text_on(bg: str) -> str:
    """在给定底色上选择可读的文字颜色。"""
    r, g, b = _to_rgb(bg)
    luminance = 0.299 * r + 0.587 * g + 0.114 * b
    return "#1c2333" if luminance > 150 else "#ffffff"


# ---------------------------------------------------------------- QSS 模板

_QSS = Template(
    """
* { font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI", sans-serif; }
QWidget { color: $text; font-size: ${font_base}px; }
QMainWindow, QDialog { background: $bg; }
QToolTip { background: $menu_bg; color: $text; border: 1px solid $border;
  border-radius: 6px; padding: 6px 9px; font-size: ${font_small}px; }

/* ---------------- 顶部标题与模块切换 ---------------- */
QFrame#header { background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
  stop:0 $header, stop:1 $panel3); border-bottom: 1px solid $border; }
QLabel#appTitle { font-size: ${font_title}px; font-weight: 700; color: $text; }
QLabel#appSubtitle { font-size: ${font_small}px; color: $text_faint; }
QLabel#moduleTitle { font-size: ${font_title}px; font-weight: 700; color: $text; }
QLabel#moduleSubtitle { font-size: ${font_small}px; color: $text_dim; }
QLabel#moduleBadge { background: $accent_soft; color: $accent; border-radius: 9px;
  padding: 3px 9px; font-size: ${font_small}px; font-weight: 700; }
QPushButton#segBtn { background: transparent; border: 1px solid transparent;
  border-radius: 9px; padding: 6px 13px; color: $text_dim;
  font-size: ${font_base}px; font-weight: 600; }
QPushButton#segBtn:hover { background: $key_hover; color: $text; }
QPushButton#segBtn:checked { background: $accent_soft; border: 1px solid $accent;
  color: $accent; }
QPushButton#iconBtn { background: transparent; border: 1px solid transparent;
  border-radius: 8px; padding: 5px 9px; color: $text_dim; font-size: ${font_small}px; }
QPushButton#iconBtn:hover { background: $key_hover; color: $accent; }

/* ---------------- 菜单 / 工具栏 / 状态栏 ---------------- */
QMenuBar { background: $menu_bg; color: $text; border-bottom: 1px solid $border;
  padding: 2px 6px; }
QMenuBar::item { padding: 5px 10px; border-radius: 6px; background: transparent; }
QMenuBar::item:selected { background: $key_hover; color: $accent; }
QMenu { background: $menu_bg; color: $text; border: 1px solid $border;
  border-radius: 10px; padding: 6px; }
QMenu::item { padding: 6px 26px 6px 12px; border-radius: 6px; background: transparent; }
QMenu::item:selected { background: $accent_soft; color: $accent; }
QMenu::item:disabled { color: $text_faint; }
QMenu::separator { height: 1px; background: $border; margin: 5px 10px; }
QMenu::indicator { width: 14px; height: 14px; }
QToolBar { background: $panel; border: none; border-bottom: 1px solid $border;
  padding: 4px; spacing: 6px; }
QToolButton { background: $key; color: $text; border: 1px solid $border;
  border-radius: 8px; padding: 5px 10px; }
QToolButton:hover { background: $key_hover; color: $accent; border-color: $accent; }
QStatusBar { background: $panel; color: $text_dim; border-top: 1px solid $border; }
QStatusBar::item { border: none; }
QStatusBar QLabel { color: $text_dim; font-size: ${font_small}px; padding: 0 5px; }

/* ---------------- 卡片与标签 ---------------- */
QFrame#card { background: $panel; border: 1px solid $border; border-radius: 14px; }
QFrame#sidebar { background: $sidebar; border: 1px solid $border; border-radius: 14px; }
QFrame#keypad { background: $panel; border: 1px solid $border; border-radius: 14px; }
QFrame#toolbox { background: $sidebar; border: 1px solid $border; border-radius: 14px; }
QFrame#headerCard { background: transparent; }
QFrame#hsep { background: $border; max-height: 1px; border: none; }
QFrame#vsep { background: $border; max-width: 1px; border: none; }
QLabel { background: transparent; }
QLabel#caption { color: $text_dim; font-size: ${font_small}px; font-weight: 600; }
QLabel#titleLabel { color: $text; font-size: ${font_base}px; font-weight: 700; }
QLabel#hintLabel { color: $text_faint; font-size: ${font_small}px; }
QLabel#groupTitle { color: $text_faint; font-size: ${font_small}px;
  font-weight: 700; padding: 4px 2px 2px 2px; }
QLabel#emptyHint { color: $text_faint; font-size: ${font_base}px; }
QTextBrowser#resultText { color: $text; font-size: ${font_result}px;
    background: transparent; border: none; padding: 0; }
QTextBrowser#resultText[state="error"] { color: $error; }
QLabel#resultMethod { color: $text_dim; font-size: ${font_small}px; }
QLabel#badge { background: $accent_soft; color: $accent; border-radius: 8px;
  padding: 2px 8px; font-size: ${font_small}px; font-weight: 600; }
QLabel#errorIcon { font-size: ${font_title}px; color: $error; }

QFrame#resultCard { background: $result_bg; border: 1px solid $border;
  border-radius: 14px; }
QFrame#resultCard[state="error"] { background: $error_bg; border-color: $error; }
QFrame#previewBox { background: $preview_bg; border: 1px solid $preview_bg;
  border-radius: 10px; }
QLabel#previewCaption { color: #8f98ad; font-size: ${font_small}px; }
QLabel#previewPlaceholder { color: #8f98ad; font-size: ${font_small}px;
  background: transparent; }

/* ---------------- 按钮 ---------------- */
QPushButton { background: $key; color: $text; border: 1px solid $border;
  border-radius: 9px; padding: 6px 12px; }
QPushButton:hover { background: $key_hover; border-color: $accent; color: $accent; }
QPushButton:pressed { background: $key_pressed; }
QPushButton:disabled { color: $text_faint; background: $panel2; border-color: $border; }

QPushButton#keyBtn { background: $key; color: $text; border: 1px solid $border;
  border-radius: 10px; font-size: ${font_key}px; font-weight: 600; }
QPushButton#keyBtn:hover { background: $key_hover; border-color: $accent; color: $accent; }
QPushButton#keyBtn:pressed { background: $key_pressed; }
QPushButton#fnBtn { background: $key_fn; color: $text; border: 1px solid $border;
  border-radius: 10px; font-size: ${font_fn}px; }
QPushButton#fnBtn:hover { background: $key_hover; border-color: $accent; color: $accent; }
QPushButton#fnBtn:pressed { background: $key_pressed; }
QPushButton#symbolBtn { background: $key_fn; color: $text; border: 1px solid $border;
  border-radius: 10px; font-size: ${font_symbol}px; font-weight: 600; }
QPushButton#symbolBtn:hover { background: $key_hover; border-color: $accent; color: $accent; }
QPushButton#symbolBtn:pressed { background: $key_pressed; }
QPushButton#accentBtn { background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
  stop:0 $accent, stop:1 $accent_hover); color: white; border: none;
  border-radius: 10px; font-size: ${font_fn}px; font-weight: 700; }
QPushButton#accentBtn:hover { background: $accent_hover; }
QPushButton#accentBtn:pressed { background: $accent_pressed; }
QPushButton#accentBtn:disabled { background: $border; color: $text_faint; }
QPushButton#dangerBtn { background: transparent; color: $error;
  border: 1px solid transparent; border-radius: 9px; font-size: ${font_small}px; }
QPushButton#dangerBtn:hover { background: $error_bg; border-color: $error; }
QPushButton#linkBtn { background: transparent; color: $accent; border: none;
  padding: 3px 6px; font-size: ${font_small}px; font-weight: 600; }
QPushButton#linkBtn:hover { color: $accent_hover; text-decoration: underline; }
QPushButton#sideBtn { background: transparent; color: $text; border: 1px solid transparent;
  border-radius: 9px; padding: 8px 10px; font-size: ${font_base}px;
  text-align: left; }
QPushButton#sideBtn:hover { background: $key_hover; color: $accent; }
QPushButton#sideBtn:checked { background: $accent_soft; border: 1px solid $accent;
  color: $accent; font-weight: 600; }
QPushButton#toolBtn { background: transparent; color: $text; border: 1px solid transparent;
  border-radius: 8px; padding: 6px 8px; font-size: ${font_small}px;
  text-align: left; }
QPushButton#toolBtn:hover { background: $key_hover; border-color: $accent; color: $accent; }
QPushButton#toolBtn:pressed { background: $key_pressed; }
QPushButton#chipBtn { background: $chip_bg; color: $accent; border: 1px solid $accent;
  border-radius: 11px; padding: 3px 9px; font-size: ${font_small}px; }
QPushButton#chipBtn:hover { background: $accent_soft; }

/* ---------------- 输入控件 ---------------- */
QTextEdit#inputEdit, QLineEdit, QTextEdit#plainEdit {
  background: $panel; color: $text; border: 2px solid $border;
  border-radius: 11px; padding: 7px 9px; font-size: ${font_input}px;
  selection-background-color: $selection; selection-color: $text; }
QTextEdit#inputEdit:focus, QLineEdit:focus { border: 2px solid $accent; }
QLineEdit:disabled { color: $text_faint; background: $panel2; }
QSpinBox, QComboBox, QDoubleSpinBox { background: $panel; color: $text;
  border: 1px solid $border; border-radius: 8px; padding: 4px 6px;
  font-size: ${font_base}px; }
QSpinBox:focus, QComboBox:focus { border-color: $accent; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView { background: $menu_bg; color: $text;
  border: 1px solid $border; border-radius: 8px; selection-background-color: $accent_soft;
  selection-color: $accent; outline: none; }
QCheckBox, QRadioButton { color: $text; spacing: 7px; font-size: ${font_base}px; }
QCheckBox::indicator, QRadioButton::indicator { width: 15px; height: 15px; }

/* ---------------- 列表 / 表格 / 滚动区 ---------------- */
QListWidget, QTableWidget { background: $panel; color: $text;
  border: 1px solid $border; border-radius: 10px; outline: none;
  alternate-background-color: $panel2; }
QListWidget::item { padding: 6px 8px; border-radius: 6px; }
QListWidget::item:selected { background: $accent_soft; color: $accent; }
QTableWidget::item { padding: 4px 6px; }
QTableWidget::item:selected { background: $accent_soft; color: $text; }
QHeaderView::section { background: $panel2; color: $text_dim; border: none;
  border-bottom: 1px solid $border; padding: 6px 8px; font-weight: 600;
  font-size: ${font_small}px; }
QTableCornerButton::section { background: $panel2; border: none; }
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollArea#scrollFrame { background: $panel2; border: 1px solid $border;
  border-radius: 10px; }
QScrollBar:vertical { background: transparent; width: 11px; margin: 2px; }
QScrollBar::handle:vertical { background: $border_strong; border-radius: 5px;
  min-height: 28px; }
QScrollBar::handle:vertical:hover { background: $text_faint; }
QScrollBar:horizontal { background: transparent; height: 11px; margin: 2px; }
QScrollBar::handle:horizontal { background: $border_strong; border-radius: 5px;
  min-width: 28px; }
QScrollBar::handle:horizontal:hover { background: $text_faint; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

/* ---------------- 选项卡 / 分组框 ---------------- */
QTabWidget::pane { border: 1px solid $border; border-radius: 10px;
  background: $panel; top: -1px; }
QTabBar::tab { background: transparent; color: $text_dim; border: 1px solid transparent;
  padding: 7px 14px; margin-right: 4px; border-radius: 8px;
  font-size: ${font_base}px; }
QTabBar::tab:hover { background: $key_hover; color: $text; }
QTabBar::tab:selected { background: $accent_soft; color: $accent; border-color: $accent;
  font-weight: 600; }
QGroupBox { color: $text; border: 1px solid $border; border-radius: 10px;
  margin-top: 14px; font-weight: 600; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 6px;
  color: $accent; }

/* ---------------- 消息框 ---------------- */
QMessageBox { background: $panel; }
QMessageBox QLabel { color: $text; font-size: ${font_base}px; }
QMessageBox QPushButton { min-width: 72px; }
QDialogButtonBox QPushButton { min-width: 76px; }
QTextBrowser { background: $panel; color: $text; border: 1px solid $border;
  border-radius: 10px; padding: 6px; font-size: ${font_base}px; }
QSplitter::handle { background: $border; }
"""
)


def build_qss(colors: dict, scale: float = 1.0) -> str:
    """由调色板生成完整 QSS(字号随 scale 缩放)。"""
    px = {
        "font_base": round(13 * scale),
        "font_small": round(11 * scale),
        "font_title": round(17 * scale),
        "font_key": round(16 * scale),
        "font_fn": round(13 * scale),
        "font_symbol": round(19 * scale),
        "font_input": round(15 * scale),
        "font_result": round(14 * scale),
    }
    values = dict(colors)
    values.update({k: str(v) for k, v in px.items()})
    return _QSS.substitute(values)


def compose_colors(theme: str, module: str) -> dict:
    """基础调色板 + 模块强调色 + 由强调色派生的背景色。"""
    key = theme if theme in PALETTES else "light"
    base = deepcopy(PALETTES[key])
    variant = "dark" if base["dark"] else key
    accent_set = MODULE_ACCENTS.get(module, MODULE_ACCENTS["calculus"])[variant]
    accent = accent_set["accent"]
    colors = {**base}
    colors["accent"] = accent_set["accent"]
    colors["accent_hover"] = accent_set["hover"]
    colors["accent_pressed"] = accent_set["pressed"]
    colors["accent_soft"] = mix(base["panel"], accent, 0.12)
    colors["sidebar_active"] = mix(base["panel"], accent, 0.16)
    colors["result_bg"] = mix(base["result_bg"], accent, 0.06)
    colors["chip_bg"] = mix(base["panel"], accent, 0.10)
    colors["selection"] = mix(base["panel"], accent, 0.30)
    colors["theme"] = key
    colors["module"] = module
    return colors


# ---------------------------------------------------------------- 管理器

class ThemeManager(QObject):
    """应用级主题状态(唯一实例,由 MainWindow 持有并注入各页面)。"""

    changed = Signal()

    def __init__(self, app, settings=None, theme: str = "light",
                 module: str = "calculus", scale_name: str = "medium"):
        super().__init__()
        self.app = app
        self.settings = settings
        self.theme_name = theme if theme in PALETTES else "light"
        self.module = module if module in MODULE_LABELS else "calculus"
        self.scale_name = scale_name if scale_name in SCALES else "medium"
        self.colors: dict = {}
        self.refresh()

    # ---------------------------------------------------------- 状态

    @property
    def scale(self) -> float:
        return SCALES[self.scale_name]

    @property
    def label(self) -> str:
        return PALETTES[self.theme_name]["label"]

    def is_dark(self) -> bool:
        return bool(PALETTES[self.theme_name]["dark"])

    def color(self, name: str, fallback: str = "#000000") -> str:
        return self.colors.get(name, fallback)

    # ---------------------------------------------------------- 操作

    def refresh(self) -> None:
        """重新合成颜色并应用样式表(切换主题/模块/字号后调用)。"""
        self.colors = compose_colors(self.theme_name, self.module)
        self.app.setStyleSheet(build_qss(self.colors, self.scale))
        self._persist()
        self.changed.emit()

    def set_theme(self, name: str) -> None:
        if name in PALETTES and name != self.theme_name:
            self.theme_name = name
            self.refresh()

    def cycle_theme(self) -> None:
        order = list(PALETTES)
        idx = order.index(self.theme_name)
        self.set_theme(order[(idx + 1) % len(order)])

    def set_module(self, module: str) -> None:
        if module in MODULE_LABELS and module != self.module:
            self.module = module
            self.refresh()

    def set_scale(self, name: str) -> None:
        if name in SCALES and name != self.scale_name:
            self.scale_name = name
            self.refresh()

    # ---------------------------------------------------------- 度量

    def key_height(self) -> int:
        return max(32, round(37 * self.scale))

    def row_spacing(self) -> int:
        return max(4, round(5 * self.scale))

    def modal_size(self) -> int:
        """键区基准字号(用于按键上的文字,如 16px)。"""
        return round(16 * self.scale)

    # ---------------------------------------------------------- 持久化

    def _persist(self) -> None:
        if self.settings is None:
            return
        self.settings.setValue("theme", self.theme_name)
        self.settings.setValue("font_scale", self.scale_name)
