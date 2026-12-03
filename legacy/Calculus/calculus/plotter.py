"""绘图功能:一元函数 2D 曲线(定积分填充区域)、二元函数 3D 曲面。"""

from __future__ import annotations

import matplotlib

matplotlib.use("QtAgg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas  # noqa: E402
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT as NavToolbar  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QVBoxLayout,
)
from sympy import N, lambdify  # noqa: E402

from .engine import _clean, _expr_of, _find_ops, classify_plot_expr  # noqa: E402

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


class PlotDialog(QDialog):
    """绘图窗口:传入原始表达式文本,自动判断 1D / 2D(曲面)并绘图。"""

    def __init__(self, raw: str, colors: dict, parent=None):
        super().__init__(parent)
        self.raw = raw
        self.colors = colors
        self.setWindowTitle("绘图")
        self.resize(820, 640)
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel("x 范围:"))
        self.x_edit = QLineEdit("-10, 10")
        self.x_edit.setObjectName("inputEdit")
        self.x_edit.setMaximumWidth(120)
        top.addWidget(self.x_edit)
        top.addWidget(QLabel("y 范围(3D):"))
        self.y_edit = QLineEdit("-10, 10")
        self.y_edit.setObjectName("inputEdit")
        self.y_edit.setMaximumWidth(120)
        top.addWidget(self.y_edit)
        top.addStretch(1)
        redraw = QPushButton("重新绘图")
        redraw.setObjectName("accentBtn")
        redraw.clicked.connect(self._render)
        top.addWidget(redraw)
        lay.addLayout(top)

        self.figure = Figure(figsize=(7, 5), dpi=100, facecolor=colors.get("panel", "#fff"))
        self.canvas = FigureCanvas(self.figure)
        self.toolbar = NavToolbar(self.canvas, self)
        lay.addWidget(self.toolbar)
        lay.addWidget(self.canvas)
        self._render()

    # ------------------------------------------------------------- 解析

    def _parse(self) -> tuple:
        """返回 (kind, data)。kind: '2d' | '3d' | 'integral' | 'error'"""
        try:
            cleaned = _clean(self.raw)
        except Exception as exc:
            return "error", str(exc)
        ops = _find_ops(cleaned)
        if ops:
            kind, _start, _end, body = ops[0]
            if kind.startswith("∫"):
                return self._parse_integral(kind, body)
            return "error", "求导结果不便于绘图,请先计算"
        expr, symbols = classify_plot_expr(self.raw)
        if expr is None:
            return "error", "无法解析要绘图的表达式"
        if len(symbols) == 1:
            return "2d", (expr, symbols[0])
        if len(symbols) == 2:
            return "3d", (expr, symbols[0], symbols[1])
        if len(symbols) == 0:
            return "error", "表达式不含变量,无法绘图(如 2+3)"
        return "error", f"自由变量过多({len(symbols)} 个),只能绘制 1~2 个变量的函数"

    def _parse_integral(self, kind: str, body: str):
        from .engine import _split_top

        args = _split_top(body)
        count = len(kind)
        if count != 1 or len(args) != 4:
            return "error", "绘图仅支持形如 ∫(f, x, a, b) 的定积分"
        f, var_s, lo_s, hi_s = args
        try:
            f_expr = _expr_of(f)
            lo, hi = _expr_of(lo_s), _expr_of(hi_s)
        except Exception as exc:
            return "error", f"解析失败: {exc}"
        return "integral", (f_expr, var_s, lo, hi)

    # ------------------------------------------------------------- 渲染

    def _render(self) -> None:
        kind, data = self._parse()
        self.figure.clear()
        if kind == "error":
            self.figure.text(0.5, 0.5, f"无法绘图: {data}", ha="center", va="center",
                             color="#d64545", fontsize=12)
            self.canvas.draw()
            return
        try:
            if kind == "2d":
                self._plot_2d(*data)
            elif kind == "3d":
                self._plot_3d(*data)
            elif kind == "integral":
                self._plot_integral(*data)
        except Exception as exc:
            self.figure.clear()
            self.figure.text(0.5, 0.5, f"绘图失败: {exc}", ha="center", va="center")
        self.canvas.draw()

    def _xrange(self):
        try:
            parts = self.x_edit.text().replace("，", ",").split(",")
            return float(parts[0]), float(parts[1])
        except Exception:
            return -10.0, 10.0

    def _yrange(self):
        try:
            parts = self.y_edit.text().replace("，", ",").split(",")
            return float(parts[0]), float(parts[1])
        except Exception:
            return -10.0, 10.0

    def _plot_2d(self, expr, var) -> None:
        xmin, xmax = self._xrange()
        xs = np.linspace(xmin, xmax, 600)
        f = lambdify(var, expr, modules=["numpy"])
        ys = np.array([f(float(x)) for x in xs], dtype=float)
        ax = self.figure.add_subplot(111)
        ax.plot(xs, ys, color=self.colors.get("accent", "#4a6cf7"), lw=2)
        ax.axhline(0, color="#888", lw=0.8)
        ax.axvline(0, color="#888", lw=0.8)
        ax.set_xlabel("x")
        ax.set_ylabel(str(var))
        ax.set_title(f"y = {expr}")
        ax.grid(True, alpha=0.3)

    def _plot_3d(self, expr, var1, var2) -> None:
        xmin, xmax = self._xrange()
        ymin, ymax = self._yrange()
        xs = np.linspace(xmin, xmax, 70)
        ys = np.linspace(ymin, ymax, 70)
        X, Y = np.meshgrid(xs, ys)
        f = lambdify((var1, var2), expr, modules=["numpy"])
        Z = np.array([[float(f(float(a), float(b))) for a in xs] for b in ys])
        ax = self.figure.add_subplot(111, projection="3d")
        ax.plot_surface(X, Y, Z, cmap="viridis", alpha=0.9, linewidth=0)
        ax.set_xlabel(str(var1))
        ax.set_ylabel(str(var2))
        ax.set_zlabel("z")
        ax.set_title(f"z = {expr}")

    def _plot_integral(self, f_expr, var_s, lo, hi) -> None:
        from sympy import Symbol

        var = Symbol(var_s)
        xmin, xmax = self._xrange()
        xs = np.linspace(xmin, xmax, 800)
        fn = lambdify(var, f_expr, modules=["numpy"])
        ys = np.array([float(fn(float(x))) for x in xs], dtype=float)
        a, b = float(N(lo)), float(N(hi))
        ax = self.figure.add_subplot(111)
        ax.plot(xs, ys, color=self.colors.get("accent", "#4a6cf7"), lw=2, label=f"f({var}) = {f_expr}")
        mask = (xs >= a) & (xs <= b)
        if mask.any():
            ax.fill_between(xs[mask], 0, ys[mask], color=self.colors.get("accent", "#4a6cf7"),
                            alpha=0.35, label=f"积分区域 [{a:.3g}, {b:.3g}]")
        ax.axhline(0, color="#888", lw=0.8)
        ax.axvline(a, color="#e0a020", ls="--", lw=1.2)
        ax.axvline(b, color="#e0a020", ls="--", lw=1.2)
        ax.set_xlabel(var_s)
        ax.set_ylabel("y")
        ax.set_title(f"定积分 ∫[{a:.3g},{b:.3g}] {f_expr} d{var_s}")
        ax.legend()
        ax.grid(True, alpha=0.3)
