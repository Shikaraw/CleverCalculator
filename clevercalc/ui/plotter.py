"""绘图窗口:一元函数 2D 曲线、定积分填充区域、二元函数 3D 曲面。

相对原实现的改进:
- 3D 曲面用 numpy 向量化求值(原来 70×70=4900 次 Python 循环,绘图要等数秒);
- 坐标轴/背景/曲线颜色跟随当前主题,夜间模式不再是刺眼白底;
- 范围输入非法时在窗口内提示,而不是悄悄退回 -10..10;
- 顶部显示当前表达式,并提供常用范围快捷按钮。
"""

from __future__ import annotations

import matplotlib

matplotlib.use("QtAgg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas  # noqa: E402
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT as NavToolbar  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout,
)
from sympy import N, Symbol, lambdify  # noqa: E402

from ..core.calculus_engine import (  # noqa: E402
    _clean, _expr_of, _find_ops, classify_plot_expr,
)
from ..core.mathutil import split_top  # noqa: E402
from .mathtex import text_to_latex  # noqa: E402


def _title_math(prefix: str, expr) -> str:
    """把 x**2 之类转成 mathtext 标题;含中文时退回原文本。"""
    expr = str(expr)
    if any(ord(ch) > 127 for ch in expr):
        return f"{prefix} {expr}"
    try:
        return rf"${prefix} {text_to_latex(expr)}$"
    except Exception:  # noqa: BLE001
        return f"{prefix} {expr}"

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


class PlotDialog(QDialog):
    """绘图窗口:传入原始表达式文本,自动判断 1D / 2D(曲面)并绘图。"""

    def __init__(self, raw: str, colors: dict, parent=None):
        super().__init__(parent)
        self.raw = raw
        self.colors = colors
        self.setWindowTitle(f"绘图 · {raw[:60]}")
        self.resize(900, 680)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.expression = QLabel(f"f(x) = {raw}" if len(raw) <= 60 else f"f(x) = {raw[:57]}…")
        self.expression.setObjectName("caption")
        self.expression.setToolTip(raw)
        top.addWidget(self.expression)
        top.addStretch(1)
        top.addWidget(QLabel("x ∈"))
        self.x_edit = QLineEdit("-10, 10")
        self.x_edit.setObjectName("inputEdit")
        self.x_edit.setMaximumWidth(110)
        self.x_edit.returnPressed.connect(self.render)
        top.addWidget(self.x_edit)
        self.y_label = QLabel("y ∈")
        top.addWidget(self.y_label)
        self.y_edit = QLineEdit("-10, 10")
        self.y_edit.setObjectName("inputEdit")
        self.y_edit.setMaximumWidth(110)
        self.y_edit.returnPressed.connect(self.render)
        top.addWidget(self.y_edit)
        for label, value in (("-2π, 2π", "-6.283, 6.283"), ("-5, 5", "-5, 5")):
            preset = QPushButton(label)
            preset.setObjectName("iconBtn")
            preset.clicked.connect(lambda _=False, v=value: self._apply_preset(v))
            top.addWidget(preset)
        redraw = QPushButton("重新绘图")
        redraw.setObjectName("accentBtn")
        redraw.clicked.connect(self.render)
        top.addWidget(redraw)
        layout.addLayout(top)

        self.message = QLabel("")
        self.message.setObjectName("hintLabel")
        layout.addWidget(self.message)

        self.figure = Figure(figsize=(8, 5.4), dpi=110,
                             facecolor=colors.get("panel", "#ffffff"))
        self.canvas = FigureCanvas(self.figure)
        self.toolbar = NavToolbar(self.canvas, self)
        toolbar = self.toolbar
        toolbar.setStyleSheet(
            f"background: {colors.get('panel', '#fff')}; "
            f"color: {colors.get('text', '#000')}; border: none;")
        layout.addWidget(toolbar)
        layout.addWidget(self.canvas, 1)
        self.render()

    # ---------------------------------------------------------- 辅助

    def _apply_preset(self, value: str) -> None:
        self.x_edit.setText(value)
        self.render()

    def _range(self, edit: QLineEdit, label: str) -> tuple[float, float] | None:
        text = edit.text().replace("，", ",").strip()
        parts = [p.strip() for p in text.split(",")]
        if len(parts) != 2:
            self.message.setText(f"{label} 范围格式应为 \"min, max\"(支持 pi)")
            return None
        try:
            low, high = self._bound(parts[0]), self._bound(parts[1])
            if low is None or high is None or not low < high:
                raise ValueError
            return low, high
        except ValueError:
            self.message.setText(f"{label} 范围无效,请输入两个递增的数字或 pi 表达式")
            return None

    @staticmethod
    def _bound(text: str) -> float | None:
        text = text.strip()
        if not text:
            return None
        try:
            value = float(text)
            return value
        except ValueError:
            pass
        try:
            return float(N(_expr_of(text)))
        except Exception:  # noqa: BLE001
            return None

    def _parse(self) -> tuple[str, object]:
        try:
            cleaned = _clean(self.raw)
        except Exception as exc:  # noqa: BLE001
            return "error", str(exc)
        ops = _find_ops(cleaned)
        if ops:
            kind, _start, _end, body = ops[0]
            if kind.startswith("∫"):
                return self._parse_integral(kind, body)
            return "error", "求导结果不便于直接绘图,请先计算"
        expr, symbols = classify_plot_expr(self.raw)
        if expr is None:
            return "error", "无法解析要绘图的表达式"
        if len(symbols) == 1:
            return "2d", (expr, symbols[0])
        if len(symbols) == 2:
            return "3d", (expr, symbols[0], symbols[1])
        if not symbols:
            return "error", "表达式不含变量,无法绘图(如 2+3)"
        return "error", f"自由变量过多({len(symbols)} 个),只能绘制 1~2 个变量的函数"

    def _parse_integral(self, kind: str, body: str) -> tuple[str, object]:
        args = split_top(body)
        if len(kind) != 1 or len(args) != 4:
            return "error", "绘图仅支持形如 ∫(f, x, a, b) 的定积分"
        func, var_s, lo_s, hi_s = args
        try:
            func_expr = _expr_of(func)
            low, high = _expr_of(lo_s), _expr_of(hi_s)
        except Exception as exc:  # noqa: BLE001
            return "error", f"解析失败: {exc}"
        return "integral", (func_expr, var_s, low, high)

    # ---------------------------------------------------------- 渲染

    def render(self) -> None:
        self.message.setText("")
        kind, data = self._parse()
        is_3d = kind == "3d"
        self.y_label.setVisible(is_3d)
        self.y_edit.setVisible(is_3d)
        self.figure.clear()
        self._style_axes()
        if kind == "error":
            self.expression.setText("表达式")
            self.figure.text(0.5, 0.5, f"无法绘图:{data}", ha="center",
                             va="center", color=self.colors.get("error", "#d64545"),
                             fontsize=12)
            self.canvas.draw()
            return
        if kind == "2d":
            self.expression.setText(f"y = {self.raw}")
        elif kind == "3d":
            self.expression.setText(f"z = {self.raw}")
        else:
            self.expression.setText("定积分区域")
        try:
            if kind == "2d":
                self._plot_2d(*data)
            elif kind == "3d":
                self._plot_3d(*data)
            elif kind == "integral":
                self._plot_integral(*data)
        except Exception as exc:  # noqa: BLE001
            self.figure.clear()
            self.figure.text(0.5, 0.5, f"绘图失败:{exc}", ha="center",
                             va="center", color=self.colors.get("error", "#d64545"))
        self.canvas.draw()

    def _style_axes(self) -> None:
        text = self.colors.get("text", "#1c2333")
        grid = self.colors.get("border", "#dde3f0")
        panel = self.colors.get("panel", "#ffffff")
        self.figure.set_facecolor(panel)
        for ax in self.figure.axes:
            ax.set_facecolor(panel)
            ax.tick_params(colors=text)
            for spine in ax.spines.values():
                spine.set_color(grid)
            ax.grid(True, alpha=0.35, color=grid)
            ax.xaxis.label.set_color(text)
            ax.yaxis.label.set_color(text)
            ax.title.set_color(text)

    def _plot_2d(self, expr, var) -> None:
        bounds = self._range(self.x_edit, "x")
        if bounds is None:
            return
        low, high = bounds
        xs = np.linspace(low, high, 900)
        f = lambdify(var, expr, modules=["numpy"])
        with np.errstate(all="ignore"):
            ys = np.asarray(f(xs), dtype=float)
        if ys.ndim == 0:
            ys = np.full_like(xs, float(ys))
        ax = self.figure.add_subplot(111)
        accent = self.colors.get("accent", "#5566f0")
        ax.plot(xs, ys, color=accent, lw=2.2)
        ax.axhline(0, color=self.colors.get("text_faint", "#98a1b8"), lw=0.9)
        ax.axvline(0, color=self.colors.get("text_faint", "#98a1b8"), lw=0.9)
        ax.set_xlabel("x")
        ax.set_ylabel("y")
        ax.set_title(_title_math("y =", expr))
        self._style_axes()

    def _plot_3d(self, expr, var1, var2) -> None:
        x_bounds = self._range(self.x_edit, "x")
        if x_bounds is None:
            return
        y_bounds = self._range(self.y_edit, "y")
        if y_bounds is None:
            return
        xs = np.linspace(*x_bounds, 90)
        ys = np.linspace(*y_bounds, 90)
        grid_x, grid_y = np.meshgrid(xs, ys)
        f = lambdify((var1, var2), expr, modules=["numpy"])
        with np.errstate(all="ignore"):
            values = np.asarray(f(grid_x, grid_y), dtype=complex)
            if np.iscomplexobj(values) and np.max(np.abs(values.imag)) > 1e-9:
                values = values.real
                self.message.setText("函数在部分区域取复值,3D 图只绘制实部")
            grid_z = values.real
        if grid_z.shape != grid_x.shape:
            grid_z = np.full_like(grid_x, float(np.asarray(grid_z).ravel()[0]))
        ax = self.figure.add_subplot(111, projection="3d")
        grid_z = np.ma.masked_invalid(grid_z)
        ax.plot_surface(grid_x, grid_y, grid_z, cmap="viridis", alpha=0.92,
                        linewidth=0, antialiased=True)
        ax.set_xlabel(str(var1))
        ax.set_ylabel(str(var2))
        ax.set_zlabel("z")
        ax.set_title(_title_math("z =", expr))
        self._style_axes()

    def _plot_integral(self, func_expr, var_s, low, high) -> None:
        bounds = self._range(self.x_edit, "x")
        if bounds is None:
            return
        xmin, xmax = bounds
        var = Symbol(var_s)
        xs = np.linspace(xmin, xmax, 1000)
        f = lambdify(var, func_expr, modules=["numpy"])
        with np.errstate(all="ignore"):
            ys = np.asarray(f(xs), dtype=float)
        ax = self.figure.add_subplot(111)
        accent = self.colors.get("accent", "#5566f0")
        a, b = float(N(low)), float(N(high))
        ax.plot(xs, ys, color=accent, lw=2.2,
                label=f"f({var_s}) = {func_expr}")
        mask = (xs >= a) & (xs <= b) & np.isfinite(ys)
        if mask.any():
            ax.fill_between(xs[mask], 0, ys[mask], color=accent, alpha=0.32,
                            label=f"积分区域 [{a:.4g}, {b:.4g}]")
        ax.axhline(0, color=self.colors.get("text_faint", "#98a1b8"), lw=0.9)
        for edge in (a, b):
            ax.axvline(edge, color=self.colors.get("accent_hover", "#6f7ffb"),
                       ls="--", lw=1.1)
        ax.set_xlabel(var_s)
        ax.set_ylabel("y")
        ax.set_title(f"定积分 ∫[{a:.4g}, {b:.4g}] {func_expr} d{var_s}")
        legend = ax.legend()
        legend.get_frame().set_facecolor(self.colors.get("panel", "#ffffff"))
        for text in legend.get_texts():
            text.set_color(self.colors.get("text", "#1c2333"))
        self._style_axes()
