"""统一手写格式渲染:标量 / 积分 / 求导 / 方程 / 矩阵 / 操作链。

原三个子项目各有一份 mathtex.py:
- 微积分版只有标量 + ∫/d 模板;
- 矩阵版多了矩阵手绘、Composer 拼接、操作链;
- 微分方程版需要 C₁、y′、等号,但解析器都不认识,实际总是退化成纯文本。

合并后一套实现,并补齐了原来缺失的能力:
- y′ / y″ / y^(n) 导数记号、`=` 与 ≅ ≃ 关系符号、unicode 下标 C₁;
- 占位符绘制成高亮小胶囊(模板未填完时预览不再消失);
- 矩阵字面量 + 中文混排(操作链、特征值等说明文字);
- mathtext 结果 LRU 缓存 + 画布复用,连续击键不再反复创建 Figure;
- MathPreview 带防抖与自适应缩放,长公式不会被裁掉。
"""

from __future__ import annotations

import json
import re
from collections import OrderedDict

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor, QFont, QFontMetrics, QImage, QPainter, QPen, QPixmap,
)
from PySide6.QtWidgets import QLabel, QScrollArea, QSizePolicy

# ---------------------------------------------------------------- 常量

_CN_FONT = "Microsoft YaHei"
_CN_FONT_SIZE = 11
_PREVIEW_MAX_W = 4000
_PREVIEW_MAX_H = 1200

_CJK_RE = re.compile(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]")
# 混排时按"文字"处理的分隔字符(中文标点、冒号分号等)
_TEXT_MARK_RE = re.compile(
    r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef:;，。；：、（）【】《》—“”…]")

_SYMBOLS = {
    "pi": r"\pi", "theta": r"\theta", "phi": r"\phi", "Phi": r"\Phi",
    "alpha": r"\alpha", "beta": r"\beta", "lambda": r"\lambda",
    "mu": r"\mu", "omega": r"\omega", "infty": r"\infty", "oo": r"\infty",
    "e": "e",
}

_FUNCS1 = {
    "sin": r"\sin", "cos": r"\cos", "tan": r"\tan",
    "csc": r"\csc", "sec": r"\sec", "cot": r"\cot",
    "asin": r"\arcsin", "acos": r"\arccos", "atan": r"\arctan",
    "sinh": r"\sinh", "cosh": r"\cosh", "tanh": r"\tanh",
    "ln": r"\ln",
}

_REL_TEX = {"≅": r"\cong", "≃": r"\simeq", "≈": r"\approx",
            "≤": r"\leq", "≥": r"\geq", "≠": r"\neq", "→": r"\rightarrow"}

_GREEK_MAP = {
    "π": "pi", "θ": "theta", "φ": "phi", "Φ": "Phi", "α": "alpha",
    "β": "beta", "λ": "lambda", "μ": "mu", "∞": "infty", "ω": "omega",
}

# unicode 下标 -> "_n":C₁ 渲染为 C_{1}(直接转成 C1 会被当成隐式乘法)
_SUBSCR_TO_ASCII = {0x2080 + i: "_" + str(i) for i in range(10)}


class TexError(Exception):
    """内部使用:排版失败时抛出,由外层降级为文本显示。"""


# ---------------------------------------------------------------- 渲染画布

class _Canvas:
    """复用一个足够大的 Figure/Canvas,避免每次击键都新建画布。"""

    def __init__(self, dpi: int = 160):
        self.dpi = dpi
        self.fig = Figure(figsize=(18, 3.6), dpi=dpi)
        self.fig.patch.set_alpha(0.0)
        self.canvas = FigureCanvasAgg(self.fig)
        self.art = self.fig.text(0, 0.5, r"$\,$", color="#000000", fontsize=14,
                                 va="center", ha="left")

    def render(self, tex: str, color: str, fontsize: int) -> QPixmap | None:
        try:
            if not tex.strip():
                return None
            self.art.set_color(color)
            self.art.set_fontsize(fontsize)
            self.art.set_text(f"${tex}$")
            self.canvas.draw()
            bb = self.art.get_window_extent()
            width, height = self.canvas.get_width_height()
            if bb.width <= 0 or bb.height <= 0:
                return None
            if bb.x0 < 0 or bb.y0 < 0 or bb.x1 > width or bb.y1 > height:
                return None
            x0, y0 = int(bb.x0), int(bb.y0)
            x1, y1 = int(np.ceil(bb.x1)), int(np.ceil(bb.y1))
            buf = np.asarray(self.canvas.buffer_rgba())
            row0, row1 = max(height - y1, 0), min(height - y0, height)
            crop = np.ascontiguousarray(buf[row0:row1, x0:x1])
            if crop.size == 0:
                return None
            h, w = crop.shape[:2]
            image = QImage(crop.data, w, h, w * 4,
                           QImage.Format.Format_RGBA8888).copy()
            return QPixmap.fromImage(image)
        except Exception:  # noqa: BLE001 - mathtext 内部异常种类繁多
            return None


_CANVAS: _Canvas | None = None
_TEX_CACHE: "OrderedDict[tuple, QPixmap]" = OrderedDict()
_TEX_CACHE_MAX = 512


def _canvas() -> _Canvas:
    global _CANVAS
    if _CANVAS is None:
        _CANVAS = _Canvas()
    return _CANVAS


def tex_to_pixmap(tex: str, color: str = "#1e2430", fontsize: int = 15,
                  dpi: int = 160) -> QPixmap | None:
    """把 mathtext LaTeX 渲染成透明背景 QPixmap(带缓存)。"""
    if not tex or not tex.strip():
        return None
    key = (tex, color, fontsize, dpi)
    cached = _TEX_CACHE.get(key)
    if cached is not None:
        _TEX_CACHE.move_to_end(key)
        return cached
    pix = _canvas().render(tex, color, fontsize)
    if pix is not None and not pix.isNull():
        _TEX_CACHE[key] = pix
        if len(_TEX_CACHE) > _TEX_CACHE_MAX:
            _TEX_CACHE.popitem(last=False)
    return pix


def clear_caches() -> None:
    _TEX_CACHE.clear()


# ---------------------------------------------------------------- 词法

_TOKEN_RE = re.compile(r"""
    (?P<star>\*\*) |
    (?P<num>\d+(?:\.\d+)?) |
    (?P<integ>∫+) |
    (?P<prime>'{1,3}) |
    (?P<rel>[≅≃≈≤≥≠→]) |
    (?P<ident>[A-Za-z]+) |
    (?P<sub>_[0-9A-Za-z]+) |
    (?P<op>[+\-*/^!%,()|=|\[\]])
""", re.VERBOSE)


def _tokenize(s: str) -> list[tuple[str, str]]:
    tokens: list[tuple[str, str]] = []
    pos = 0
    while pos < len(s):
        m = _TOKEN_RE.match(s, pos)
        if not m:
            raise TexError(f"无法识别的字符: {s[pos]!r}")
        tokens.append((m.lastgroup or "", m.group()))
        pos = m.end()
    return tokens


# ---------------------------------------------------------------- 语法 -> LaTeX

class _Parser:
    """递归下降解析,输出 mathtext 兼容的 LaTeX。

    支持:四则运算、隐式乘法、乘方、阶乘、百分号、绝对值、
    函数调用(log 底数)、关系符号(= / ≅ …)、导数撇号与 y^(n)、
    ∫ / ∫∫ / ∫∫∫ 与 d(f, x, n) 模板。
    """

    def __init__(self, tokens: list[tuple[str, str]]):
        self.toks = tokens
        self.i = 0

    # ------------------------------------------------------ 基础

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else None

    def next(self):
        tok = self.peek()
        if tok is None:
            raise TexError("表达式意外结束")
        self.i += 1
        return tok

    def _expect_op(self, ch: str) -> None:
        tok = self.next()
        if not (tok[0] == "op" and tok[1] == ch):
            raise TexError(f"缺少 {ch!r}")

    # ------------------------------------------------------ 语法

    def parse(self) -> str:
        out = self.parse_relation()
        if self.peek() is not None:
            raise TexError("表达式有多余内容")
        return out

    def parse_relation(self) -> str:
        out = self.parse_expr()
        tok = self.peek()
        if tok and tok[0] == "op" and tok[1] == "=":
            self.next()
            out = out + " = " + self.parse_expr()
        elif tok and tok[0] == "rel":
            self.next()
            out = out + " " + _REL_TEX.get(tok[1], tok[1]) + " " + self.parse_expr()
        return out

    def parse_expr(self) -> str:
        out = self.parse_term()
        while True:
            tok = self.peek()
            if tok and tok[0] == "op" and tok[1] in "+-":
                self.next()
                out = out + " " + tok[1] + " " + self.parse_term()
            else:
                return out

    def parse_term(self) -> str:
        out = self.parse_factor()
        while True:
            tok = self.peek()
            if tok is None:
                return out
            if tok[0] == "op" and tok[1] == "/":
                self.next()
                out = r"\frac{" + out + "}{" + self.parse_factor() + "}"
            elif tok[0] == "op" and tok[1] == "*":
                self.next()
                out = out + r" \cdot " + self.parse_factor()
            elif (tok[0] in ("num", "ident", "integ", "sub")
                  or (tok[0] == "op" and tok[1] in "([")):
                # 隐式乘法:2x、(x+1)(x-1)、2∫…
                out = out + self.parse_factor()
            else:
                return out

    def parse_factor(self) -> str:
        atom = self.parse_atom()
        while True:
            tok = self.peek()
            if tok and (tok[0] == "star" or (tok[0] == "op" and tok[1] == "^")):
                self.next()
                atom = atom + "^{" + self.parse_factor() + "}"
            elif tok and tok[0] == "op" and tok[1] == "!":
                self.next()
                atom = atom + "!"
            elif tok and tok[0] == "op" and tok[1] == "%":
                self.next()
                atom = atom + r"\%"
            else:
                return atom

    def parse_atom(self) -> str:
        kind, val = self.next()
        if kind == "num":
            return val
        if kind == "integ":
            self._expect_op("(")
            args = self._parse_args_until(")")
            return self._render_integral(len(val), args)
        if kind == "op":
            if val in "([":
                inner = self.parse_relation()
                self._expect_op(")" if val == "(" else "]")
                return r"\left(" + inner + r"\right)"
            if val == "|":
                inner = self.parse_relation()
                self._expect_op("|")
                return r"\left|" + inner + r"\right|"
            if val in "+-":                    # 一元正负号
                return val + self.parse_atom()
            raise TexError(f"意外的符号 {val!r}")
        if kind == "rel":
            raise TexError("关系符号位置不对")
        if kind == "sub":
            return val[0] + "_{" + val[1:] + "}"
        # ident
        if val in _SYMBOLS:
            return _SYMBOLS[val]
        nxt = self.peek()
        if nxt and nxt[0] == "op" and nxt[1] in "([":   # 函数调用
            self.next()
            args = self._parse_args_until(")" if nxt[1] == "(" else "]")
            base = self._render_func(val, args)
            return self._postfix(base)
        return self._postfix(val)

    def _postfix(self, atom: str) -> str:
        """导数撇号 / 下标:y' -> y^{\\prime}, C_1 -> C_{1}。"""
        while True:
            tok = self.peek()
            if tok and tok[0] == "prime" and tok[1]:
                self.next()
                n = len(tok[1])
                atom = atom + "^{" + (r"\prime" * n) + "}"
            elif tok and tok[0] == "sub":
                self.next()
                atom = atom + "_{" + tok[1][1:] + "}"
            else:
                return atom

    # ------------------------------------------------------ 参数 / 模板

    def _parse_args_until(self, close: str) -> list[str]:
        args = [self.parse_relation()]
        while True:
            tok = self.next()
            if tok[0] == "op" and tok[1] == ",":
                args.append(self.parse_relation())
            elif tok[0] == "op" and tok[1] == close:
                return args
            else:
                raise TexError("函数参数括号不配对")

    def _render_func(self, name: str, args: list[str]) -> str:
        if not args:
            raise TexError("函数缺少参数")
        if name == "sqrt":
            return r"\sqrt{" + args[0] + "}"
        if name == "abs":
            return r"\left|" + args[0] + r"\right|"
        if name == "exp":
            return "e^{" + args[0] + "}"
        if name == "log":
            if len(args) >= 2:
                return r"\log_{" + args[1] + r"}\left(" + args[0] + r"\right)"
            return r"\log\left(" + args[0] + r"\right)"
        if name == "lg":
            return r"\log_{10}\left(" + args[0] + r"\right)"
        if name == "d" and len(args) >= 2:       # d(f, x[, n])
            return self._render_derivative(args)
        if name in _FUNCS1:
            return _FUNCS1[name] + r"\left(" + args[0] + r"\right)"
        return name + r"\left(" + ", ".join(args) + r"\right)"

    @staticmethod
    def _render_derivative(args: list[str]) -> str:
        f, var = args[0], args[1]
        n = 1
        if len(args) >= 3:
            order = args[2].strip()
            if order.isdigit():
                n = int(order)
            else:
                return (r"\frac{d}{d" + var + r"}\left(" + f + r"\right)")
        if n > 1:
            top = r"d^{" + str(n) + "}"
            bottom = "d" + var + r"^{" + str(n) + "}"
            return r"\frac{" + top + "}{" + bottom + r"}\left(" + f + r"\right)"
        return r"\frac{d}{d" + var + r"}\left(" + f + r"\right)"

    @staticmethod
    def _render_integral(count: int, args: list[str]) -> str:
        if len(args) < 2:
            raise TexError("积分格式不正确")
        f, rest = args[0], args[1:]
        if count == 1 and len(rest) == 1:
            return r"\int " + f + r"\, d" + rest[0]
        if count == 1 and len(rest) == 3:
            return (r"\int_{" + rest[1] + "}^{" + rest[2] + "} " + f +
                    r"\, d" + rest[0])
        if count in (2, 3):
            if len(rest) != count * 3:
                raise TexError("多重积分参数不完整")
            ints, diffs = [], []
            for k in range(count):
                var, lo, hi = rest[k * 3:k * 3 + 3]
                ints.append(r"\int_{" + lo + "}^{" + hi + "}")
                diffs.append("d" + var)
            return "".join(ints) + " " + f + " " + r"\, ".join(diffs)
        raise TexError("积分格式不正确")


# ---------------------------------------------------------------- 文本 -> LaTeX

def _normalise(raw: str) -> str:
    s = raw.replace(" ", "").replace("\t", "")
    if not s:
        raise TexError("空表达式")
    if _CJK_RE.search(s):
        raise TexError("含中文,按文本处理")
    # 运算符别名
    s = s.replace("×", "*").replace("·", "*").replace("÷", "/")
    # 括号统一(中括号/大括号均按分组括号)
    s = s.replace("[", "(").replace("]", ")")
    s = s.replace("{", "(").replace("}", ")")
    s = s.replace("（", "(").replace("）", ")")
    s = s.replace("［", "(").replace("］", ")")
    s = s.replace("｛", "(").replace("｝", ")")
    # 根号
    s = re.sub(r"√\s*\(([^()]*)\)", r"sqrt(\1)", s)
    s = re.sub(r"√\s*([A-Za-z][A-Za-z0-9_]*|[0-9]+)", r"sqrt(\1)", s)
    s = s.replace("√", "sqrt")
    # 上标 / 下标 / 希腊字母
    s = s.replace("²", "^2").replace("³", "^3").replace("⁴", "^4")
    s = s.translate(_SUBSCR_TO_ASCII)
    for ch, name in _GREEK_MAP.items():
        s = s.replace(ch, name)
    # 绝对值 |...| -> 解析器可识别的竖线
    s = s.replace("｜", "|").replace("∣", "|")
    return s


def text_to_latex(raw: str) -> str | None:
    """把一段普通表达式文本转成 mathtext;失败返回 None。"""
    try:
        s = _normalise(raw)
        return _Parser(_tokenize(s)).parse()
    except Exception:  # noqa: BLE001
        return None


def split_matrix(text: str) -> list[tuple[str, object]]:
    """把文本拆成 [("matrix", [[..]]), ("text", "..."), ...]。"""
    parts: list[tuple[str, object]] = []
    i, n = 0, len(text)
    while i < n:
        m = _MATRIX_RE.match(text, i)
        if m:
            rows = _parse_matrix_rows(m.group(0))
            if rows is not None:
                parts.append(("matrix", rows))
                i = m.end()
                continue
            i = m.end()
        nxt = None
        pos = i
        while pos < n:
            cand = _MATRIX_RE.search(text, pos)
            if cand is None:
                break
            if _parse_matrix_rows(cand.group(0)) is not None:
                nxt = cand
                break
            pos = cand.end()
        j = nxt.start() if nxt else n
        seg = text[i:j]
        if seg:
            parts.append(("text", seg))
        i = j if nxt else n
    return parts


_MATRIX_RE = re.compile(r"\[\[.*?\]\]", re.DOTALL)


def _split_top_level(s: str) -> list[str]:
    parts, depth, cur = [], 0, ""
    for ch in s:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur.strip())
            cur = ""
        else:
            cur += ch
    parts.append(cur.strip())
    return parts


def _parse_matrix_rows(body: str) -> list[list[str]] | None:
    """[[a, b], [c, d]] -> [["a","b"],["c","d"]];格式不对返回 None。"""
    s = body.strip()
    if not (s.startswith("[[") and s.endswith("]]")):
        return None
    inner = s[1:-1]
    rows: list[str] = []
    depth = 0
    cur = ""
    for ch in inner:
        if ch == "[":
            depth += 1
            cur += ch
        elif ch == "]":
            depth -= 1
            cur += ch
        elif ch == "," and depth == 0:
            rows.append(cur.strip())
            cur = ""
        else:
            cur += ch
    rows.append(cur.strip())
    elems: list[list[str]] = []
    for row in rows:
        row = row.strip()
        if not (row.startswith("[") and row.endswith("]")):
            return None
        if not row[1:-1].strip():
            return None
        elems.append([e.strip() for e in _split_top_level(row[1:-1])])
    if not elems:
        return None
    width = len(elems[0])
    if any(len(r) != width for r in elems):
        return None
    return elems


# ---------------------------------------------------------------- 矩阵手绘

_ELEM_CACHE: "OrderedDict[tuple, QPixmap]" = OrderedDict()
_ELEM_CACHE_MAX = 256
_MATRIX_CACHE: "OrderedDict[tuple, QPixmap]" = OrderedDict()
_MATRIX_CACHE_MAX = 48


def _chip_pixmap(text: str, colors: dict | None = None,
                 font_size: int = 10) -> QPixmap:
    """占位符小胶囊(未填写的"输入框")。"""
    colors = colors or {}
    bg = QColor(colors.get("placeholder_bg", "#fff1b8"))
    fg = QColor(colors.get("placeholder_text", "#6b4e00"))
    border = QColor(colors.get("placeholder_border", "#e3b400"))
    font = QFont(_CN_FONT, font_size)
    font.setBold(True)
    metrics = QFontMetrics(font)
    label = text if text not in ("", "□") else " "
    width = max(metrics.horizontalAdvance(label) + 12, 22)
    height = max(metrics.height() + 6, 18)
    pix = QPixmap(width, height)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(border, 1))
    painter.setBrush(bg)
    painter.drawRoundedRect(QRectF(0.5, 0.5, width - 1, height - 1), 5, 5)
    painter.setPen(fg)
    painter.setFont(font)
    painter.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, label)
    painter.end()
    return pix


def _placeholder_name(elem: str) -> str | None:
    if elem.startswith("〔") and elem.endswith("〕"):
        return elem[1:-1]
    if elem == "□":
        return "□"
    return None


def _render_element(elem: str, color: str, fontsize: int = 13,
                    colors: dict | None = None) -> QPixmap:
    """渲染一个矩阵元素;占位符画成小方块,符号元素走 mathtext。"""
    name = _placeholder_name(elem)
    if name is not None:
        if name in ("", "□"):
            # 空位:浅色小方框
            fill = QColor((colors or {}).get("key_fn", "#e3e8f7"))
            border = QColor((colors or {}).get("placeholder_border", "#b9c3dd"))
            pix = QPixmap(20, 22)
            pix.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pix)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QPen(border, 1))
            painter.setBrush(fill)
            painter.drawRoundedRect(QRectF(0.5, 1.5, pix.width() - 1, pix.height() - 4),
                                    4, 4)
            painter.end()
            return pix
        return _chip_pixmap(name, colors)
    key = (elem, color, fontsize)
    cached = _ELEM_CACHE.get(key)
    if cached is not None:
        _ELEM_CACHE.move_to_end(key)
        return cached
    tex = text_to_latex(elem)
    pix = tex_to_pixmap(tex, color=color, fontsize=fontsize) if tex else None
    if pix is None or pix.isNull():
        # 降级:直接绘制原文
        font = QFont(_CN_FONT, max(fontsize - 1, 9))
        metrics = QFontMetrics(font)
        pix = QPixmap(metrics.horizontalAdvance(elem) + 8, metrics.height() + 6)
        pix.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pix)
        painter.setPen(QColor(color))
        painter.setFont(font)
        painter.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, elem)
        painter.end()
    _ELEM_CACHE[key] = pix
    if len(_ELEM_CACHE) > _ELEM_CACHE_MAX:
        _ELEM_CACHE.popitem(last=False)
    return pix


def render_matrix(elems: list[list[str]], color: str = "#1e2430",
                  pad: int = 9, fontsize: int = 13,
                  colors: dict | None = None) -> QPixmap:
    """把元素网格渲染成带方括号的矩阵图。"""
    rows = len(elems)
    cols = len(elems[0]) if rows else 0
    if rows == 0 or cols == 0:
        return QPixmap()
    key = (tuple(tuple(row) for row in elems), color, fontsize, pad,
           json.dumps(colors or {}, sort_keys=True, default=str))
    cached = _MATRIX_CACHE.get(key)
    if cached is not None:
        _MATRIX_CACHE.move_to_end(key)
        return cached
    cells = [[_render_element(e, color, fontsize, colors) for e in row]
             for row in elems]
    col_w = [max(cells[r][c].width() for r in range(rows)) for c in range(cols)]
    row_h = [max(cells[r][c].height() for c in range(cols)) for r in range(rows)]
    grid_w = sum(col_w) + (cols - 1) * pad
    grid_h = sum(row_h) + (rows - 1) * (pad // 2)
    bracket = 11
    pix = QPixmap(grid_w + bracket * 2 + 4, grid_h + 10)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    for r in range(rows):
        y = 5 + sum(row_h[:r]) + r * (pad // 2)
        for c in range(cols):
            x = bracket + 2 + sum(col_w[:c]) + c * pad
            painter.drawPixmap(x, y + (row_h[r] - cells[r][c].height()) // 2,
                               cells[r][c])
    pen = QPen(QColor(color), 2)
    pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    top, bottom = 4, pix.height() - 4
    left_x, left_end = bracket - 6, bracket + 1
    painter.drawLine(left_end, top, left_x, top)
    painter.drawLine(left_x, top, left_x, bottom)
    painter.drawLine(left_x, bottom, left_end, bottom)
    right_x = bracket + 2 + grid_w
    right_end = right_x + 7
    painter.drawLine(right_x, top, right_end, top)
    painter.drawLine(right_end, top, right_end, bottom)
    painter.drawLine(right_end, bottom, right_x, bottom)
    painter.end()
    _MATRIX_CACHE[key] = pix
    if len(_MATRIX_CACHE) > _MATRIX_CACHE_MAX:
        _MATRIX_CACHE.popitem(last=False)
    return pix


# ---------------------------------------------------------------- 混排与箭头

def _text_pixmap(text: str, color: str, fontsize: int = _CN_FONT_SIZE) -> QPixmap:
    font = QFont(_CN_FONT, fontsize)
    metrics = QFontMetrics(font)
    pix = QPixmap(metrics.horizontalAdvance(text) + 6, metrics.height() + 6)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    painter.setPen(QColor(color))
    painter.setFont(font)
    painter.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, text)
    painter.end()
    return pix


def _split_mixed(text: str) -> list[tuple[bool, str]]:
    """按 中文文字(True) / 数学(False) 拆分。"""
    chunks: list[tuple[bool, str]] = []
    cur = ""
    cur_is_text = None
    for ch in text:
        is_text = bool(_TEXT_MARK_RE.match(ch))
        if cur_is_text is None:
            cur_is_text = is_text
        if is_text != cur_is_text:
            if cur:
                chunks.append((bool(cur_is_text), cur))
            cur = ""
            cur_is_text = is_text
        cur += ch
    if cur:
        chunks.append((bool(cur_is_text), cur))
    # 合并相邻同类,并去掉首尾空白
    merged: list[tuple[bool, str]] = []
    for is_text, chunk in chunks:
        if merged and merged[-1][0] == is_text:
            merged[-1] = (is_text, merged[-1][1] + chunk)
        else:
            merged.append((is_text, chunk))
    return [(t, s) for t, s in merged if s.strip()]


class Arrow:
    """横向大箭头,上方带变换/判断标签(mathtext 或中文)。"""

    def __init__(self, label: str, color: str = "#1e2430"):
        self.label = label
        self.color = color

    def to_pixmap(self, fontsize: int = 11) -> QPixmap:
        label = (self.label or "").strip()
        label_pix: QPixmap | None = None
        is_math = "\\" in label or bool(
            re.search(r"[A-Za-z0-9_^{}]", label)) and not _CJK_RE.search(label)
        if label:
            if is_math:
                label_pix = tex_to_pixmap(label, color=self.color,
                                          fontsize=fontsize)
            if label_pix is None:
                label_pix = _text_pixmap(label, self.color, fontsize=fontsize - 1)
        label_w = label_pix.width() if label_pix else 0
        label_h = label_pix.height() if label_pix else 0
        arrow_h = 13
        gap = 3
        width = max(label_w + 10, 58)
        height = label_h + gap + arrow_h + 4
        pix = QPixmap(width, height)
        pix.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if label_pix is not None:
            painter.drawPixmap((width - label_pix.width()) // 2, 2, label_pix)
        y = label_h + gap + 4
        pen = QPen(QColor(self.color), 2)
        painter.setPen(pen)
        painter.drawLine(4, y, width - 9, y)
        painter.drawLine(width - 14, y - 4, width - 9, y)
        painter.drawLine(width - 14, y + 4, width - 9, y)
        painter.end()
        return pix


class Composer:
    """把矩阵图 / 公式图 / 箭头 / 中文 排成若干行。"""

    def __init__(self, color: str = "#1e2430", colors: dict | None = None,
                 fontsize: int = 14):
        self.color = color
        self.colors = colors or {}
        self.fontsize = fontsize
        self.rows: list[list[QPixmap]] = [[]]

    def add_pixmap(self, pix: QPixmap | None) -> None:
        if pix is not None and not pix.isNull():
            self.rows[-1].append(pix)

    def newline(self) -> None:
        self.rows.append([])

    def add_space(self, width: int = 7) -> None:
        pix = QPixmap(width, 4)
        pix.fill(Qt.GlobalColor.transparent)
        self.add_pixmap(pix)

    def add_chip(self, name: str) -> None:
        self.add_pixmap(_chip_pixmap(name, self.colors))

    def add_text(self, text: str, fontsize: int | None = None) -> None:
        size = fontsize or self.fontsize
        for is_text, chunk in _split_mixed(text):
            if is_text:
                self.add_pixmap(_text_pixmap(chunk, self.color,
                                             max(size - 3, 9)))
                continue
            tex = text_to_latex(chunk.strip())
            pix = tex_to_pixmap(tex, color=self.color, fontsize=size) if tex else None
            if pix is not None and not pix.isNull():
                self.add_pixmap(pix)
            elif chunk.strip():
                self.add_pixmap(_text_pixmap(chunk, self.color,
                                             max(size - 3, 9)))

    def add_math(self, text: str, fontsize: int | None = None) -> None:
        size = fontsize or self.fontsize
        tex = text_to_latex(text.strip())
        pix = tex_to_pixmap(tex, color=self.color, fontsize=size) if tex else None
        if pix is not None and not pix.isNull():
            self.add_pixmap(pix)
        else:
            self.add_text(text, fontsize=size)

    def add_matrix(self, elems: list[list[str]], fontsize: int | None = None) -> None:
        self.add_pixmap(render_matrix(elems, color=self.color,
                                      fontsize=(fontsize or self.fontsize) - 1,
                                      colors=self.colors))

    def add_arrow(self, label: str = "", fontsize: int = 11) -> None:
        self.add_pixmap(Arrow(label, self.color).to_pixmap(fontsize=fontsize))

    def add_segments(self, text: str) -> None:
        """表达式文本(可能含矩阵/占位符/中文)。"""
        for kind, seg in split_matrix(text):
            if kind == "matrix":
                self.add_matrix(seg)  # type: ignore[arg-type]
            else:
                self._add_rich_text(str(seg))

    def _add_rich_text(self, text: str) -> None:
        pos = 0
        for match in re.finditer(r"〔([^〕]*)〕", text):
            if match.start() > pos:
                self.add_text(text[pos:match.start()])
            self.add_chip(match.group(1))
            pos = match.end()
        if pos < len(text):
            self.add_text(text[pos:])

    def render(self, max_width: int = _PREVIEW_MAX_W,
               max_height: int = _PREVIEW_MAX_H) -> QPixmap:
        row_pix: list[QPixmap] = []
        for items in self.rows:
            if not items:
                continue
            width = sum(it.width() for it in items) + (len(items) - 1) * 5
            height = max(it.height() for it in items)
            pix = QPixmap(max(width, 1), max(height, 1))
            pix.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pix)
            x = 0
            for item in items:
                painter.drawPixmap(x, (height - item.height()) // 2, item)
                x += item.width() + 5
            painter.end()
            row_pix.append(pix)
        if not row_pix:
            return QPixmap()
        width = max(p.width() for p in row_pix)
        height = sum(p.height() for p in row_pix) + (len(row_pix) - 1) * 4
        scale = min(1.0, max_width / width if width else 1.0,
                    max_height / height if height else 1.0)
        if scale >= 1.0:
            out = QPixmap(width, height)
            out.fill(Qt.GlobalColor.transparent)
            painter = QPainter(out)
            y = 0
            for pix in row_pix:
                painter.drawPixmap((width - pix.width()) // 2, y, pix)
                y += pix.height() + 4
            painter.end()
            return out
        scaled_w, scaled_h = max(int(width * scale), 1), max(int(height * scale), 1)
        out = QPixmap(scaled_w, scaled_h)
        out.fill(Qt.GlobalColor.transparent)
        painter = QPainter(out)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        y = 0
        for pix in row_pix:
            scaled = pix.scaled(max(int(pix.width() * scale), 1),
                                max(int(pix.height() * scale), 1),
                                Qt.AspectRatioMode.KeepAspectRatio,
                                Qt.TransformationMode.SmoothTransformation)
            painter.drawPixmap((scaled_w - scaled.width()) // 2, y, scaled)
            y += scaled.height() + int(4 * scale)
        painter.end()
        return out


# ---------------------------------------------------------------- 对外渲染接口

def render_expression(text: str, color: str = "#1e2430",
                      colors: dict | None = None,
                      fontsize: int = 14) -> QPixmap:
    """把任意输入文本(可含矩阵、占位符、多行、中文)渲染成手写图。"""
    composer = Composer(color, colors, fontsize)
    c = composer
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if i > 0:
            c.newline()
        c.add_segments(line)
    return c.render()


_CHAIN_CACHE: "OrderedDict[tuple, QPixmap]" = OrderedDict()
_CHAIN_CACHE_MAX = 12


def render_chain(steps: list[dict], color: str = "#1e2430",
                 colors: dict | None = None,
                 matrix_fs: int = 11, text_fs: int = 12,
                 arrow_fs: int = 11) -> QPixmap:
    """把历史操作链渲染成一张手写图(由调用方提供滚动区)。"""
    key = (json.dumps(steps, sort_keys=True, ensure_ascii=False), color,
           matrix_fs, text_fs, arrow_fs)
    cached = _CHAIN_CACHE.get(key)
    if cached is not None:
        _CHAIN_CACHE.move_to_end(key)
        return cached
    composer = Composer(color, colors, text_fs)
    first = True
    for step in steps:
        kind = step.get("kind")
        if kind == "start":
            composer.add_segments(step.get("text", ""))
        elif kind in ("transform", "op"):
            composer.add_arrow(step.get("label", ""), fontsize=arrow_fs)
            composer.add_segments(step.get("result", ""))
        elif kind == "judge":
            composer.add_arrow(step.get("label", "?"), fontsize=arrow_fs)
            composer.add_text(step.get("result", ""), fontsize=text_fs + 1)
        elif kind == "normal":
            if not first:
                composer.add_space(4)
            composer.add_segments(step.get("text", ""))
            composer.add_text("=", fontsize=text_fs + 2)
            composer.add_segments(step.get("result", ""))
        first = False
    pix = composer.render(max_width=6000, max_height=3000)
    _CHAIN_CACHE[key] = pix
    if len(_CHAIN_CACHE) > _CHAIN_CACHE_MAX:
        _CHAIN_CACHE.popitem(last=False)
    return pix


def chain_to_text(steps: list[dict]) -> str:
    """操作链的纯文本描述(历史表/复制用)。"""
    out: list[str] = []
    for step in steps:
        kind = step.get("kind")
        if kind == "start":
            out.append(str(step.get("text", "")))
        elif kind in ("transform", "op"):
            out.append(f"→[{step.get('label', '')}] {step.get('result', '')}")
        elif kind == "judge":
            out.append(f"→[{step.get('label', '?')}] {step.get('result', '')}")
        elif kind == "normal":
            out.append(f"{step.get('text', '')} = {step.get('result', '')}")
    return " ".join(out)


# ---------------------------------------------------------------- QLabel 封装

class MathPreview(QLabel):
    """手写格式预览:防抖渲染、自适应缩放、主题切换后自动重绘。"""

    def __init__(self, colors: dict, fixed_text_color: str | None = None,
                 parent=None, debounce_ms: int = 90):
        super().__init__(parent)
        self._colors = colors
        self._fixed_color = fixed_text_color
        self._last: tuple[str, object] | None = None
        self._pending = ""
        self._full: QPixmap | None = None
        self._rendered_key: tuple | None = None
        self.fit_max_h = 116
        self.setMinimumHeight(28)
        # 横向策略设为 Ignored:长公式不会撑大布局,而是由 _apply_fit 缩放到实际宽度
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setWordWrap(False)
        self.setText("手写格式")
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(debounce_ms)
        self._timer.timeout.connect(self._render_now)

    # ---------------------------------------------------------- 对外

    def set_expression(self, raw_text: str) -> None:
        self._last = ("expr", raw_text)
        self._pending = raw_text
        self._timer.start()

    def set_chain(self, steps: list[dict]) -> None:
        self._last = ("chain", list(steps))
        self._pending = ""
        self._timer.stop()
        self._render_chain(list(steps))

    def flush(self) -> None:
        """立即渲染(测试/切换主题/窗口缩放前调用)。"""
        if self._timer.isActive():
            self._timer.stop()
            self._render_now()

    def refresh_style(self, colors: dict) -> None:
        self._colors = colors
        if self._last is not None:
            kind, data = self._last
            if kind == "expr":
                self._timer.stop()
                self._render_now()
            else:
                self._render_chain(data)

    def has_pixmap(self) -> bool:
        return self._full is not None and not self._full.isNull()

    # ---------------------------------------------------------- 内部

    def _color(self) -> str:
        if self._fixed_color:
            return self._fixed_color
        return self._colors.get("text", "#1e2430")

    def _render_now(self) -> None:
        raw = self._pending
        key = (raw, self._color())
        if key == self._rendered_key:
            return
        self._rendered_key = key
        text = raw.strip()
        if not text:
            self._full = None
            self.setPixmap(QPixmap())
            self.setText("手写格式")
            return
        pix = render_expression(raw, self._color(), self._colors)
        if pix is not None and not pix.isNull():
            self._full = pix
            self.setText("")
            self._apply_fit()
        else:
            self._full = None
            self.setPixmap(QPixmap())
            self.setText(text)

    def _render_chain(self, steps: list[dict]) -> None:
        pix = render_chain(steps, self._color(), self._colors)
        if pix is not None and not pix.isNull():
            self._full = pix
            self.setText("")
            self._apply_fit()
        else:
            self._full = None
            self.setPixmap(QPixmap())
            self.setText("历史记录")

    def _apply_fit(self) -> None:
        if self._full is None or self._full.isNull():
            return
        pix = self._full
        width = max(self.width() - 6, 40)
        height = max(min(self.height() - 4, self.fit_max_h), 24)
        if pix.width() > width or pix.height() > height:
            pix = pix.scaled(width, height, Qt.AspectRatioMode.KeepAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)
        self.setPixmap(pix)

    def resizeEvent(self, event):  # noqa: N802 - Qt 命名
        super().resizeEvent(event)
        if self._full is not None and not self._full.isNull():
            self._apply_fit()


class ChainScrollArea(QScrollArea):
    """操作链滚动区:鼠标滚轮左右滚动(上滚向左、下滚向右)。"""

    def wheelEvent(self, event):  # noqa: N802
        delta = event.angleDelta().y()
        if delta:
            bar = self.horizontalScrollBar()
            bar.setValue(bar.value() - delta)
            event.accept()
            return
        super().wheelEvent(event)
