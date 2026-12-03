"""手写格式渲染:矩阵计算器的手写排版。

matplotlib mathtext 不支持 matrix/array 环境,因此矩阵采用"手绘"方案:
每个矩阵元素用 mathtext 渲染成小图,再用 QPainter 画方括号并排列成网格;
标量表达式仍走 mathtext;历史链用 Composer 把 矩阵/箭头/文字 横向拼接成一整条。
"""

from __future__ import annotations

import re

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QLabel, QSizePolicy

# ------------------------------------------------------------- mathtext 标量渲染

_FONT_CN = "Microsoft YaHei"

_GREEK = {
    "pi": r"\pi", "theta": r"\theta", "phi": r"\phi", "Phi": r"\Phi",
    "alpha": r"\alpha", "beta": r"\beta",
}
_FUNCS1 = {
    "sin": r"\sin", "cos": r"\cos", "tan": r"\tan",
    "csc": r"\csc", "sec": r"\sec", "cot": r"\cot",
    "asin": r"\arcsin", "acos": r"\arccos", "atan": r"\arctan",
    "ln": r"\ln",
}

# 键盘符号 -> mathtext 可渲染
_SYMBOL_MAP = {
    "×": r"\times", "·": r"\cdot", "÷": r"\div",
    "π": r"\pi", "θ": r"\theta", "φ": r"\phi", "Φ": r"\Phi",
    "α": r"\alpha", "β": r"\beta", "λ": r"\lambda",
    "≅": r"\cong", "≃": r"\simeq",
    "²": "^{2}", "³": "^{3}",
    "→": r"\rightarrow",
}


class TexError(Exception):
    pass


_TOKEN_RE = re.compile(r"""
    (?P<star>\*\*) |
    (?P<num>\d+(?:\.\d+)?) |
    (?P<ident>[A-Za-zθφΦαβπλ]+) |
    (?P<op>[+\-*/^!%,()|])
""", re.VERBOSE)


def _tokenize(s: str) -> list[tuple[str, str]]:
    tokens = []
    pos = 0
    while pos < len(s):
        m = _TOKEN_RE.match(s, pos)
        if not m:
            raise TexError(f"无法识别的字符: {s[pos]!r}")
        tokens.append((m.lastgroup, m.group()))
        pos = m.end()
    return tokens


class _Parser:
    """递归下降:把 token 流渲染为 mathtext 兼容 LaTeX。"""

    def __init__(self, tokens):
        self.toks = tokens
        self.i = 0

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else None

    def next(self):
        t = self.peek()
        if t is None:
            raise TexError("表达式意外结束")
        self.i += 1
        return t

    def parse_expr(self) -> str:
        out = self.parse_term()
        while True:
            t = self.peek()
            if t and t[0] == "op" and t[1] in "+-":
                self.next()
                rhs = self.parse_term()
                out = out + " " + t[1] + " " + rhs
            else:
                return out

    def parse_term(self) -> str:
        out = self.parse_factor()
        while True:
            t = self.peek()
            if t is None:
                return out
            if t[0] == "op" and t[1] == "/":
                self.next()
                rhs = self.parse_factor()
                out = r"\frac{" + out + "}{" + rhs + "}"
            elif t[0] == "op" and t[1] == "*":
                self.next()
                rhs = self.parse_factor()
                out = out + r"\cdot " + rhs
            elif t[0] in ("num", "ident") or (t[0] == "op" and t[1] == "("):
                rhs = self.parse_factor()
                out = out + rhs
            else:
                return out

    def parse_factor(self) -> str:
        atom = self.parse_atom()
        while True:
            t = self.peek()
            if t and (t[0] == "star" or (t[0] == "op" and t[1] in ("**", "^"))):
                self.next()
                exp = self.parse_factor()
                atom = atom + "^{" + exp + "}"
            elif t and t[0] == "op" and t[1] == "!":
                self.next()
                atom = atom + "!"
            else:
                return atom

    def parse_atom(self) -> str:
        t = self.next()
        kind, val = t
        if kind == "num":
            return val
        if kind == "op":
            if val == "(":
                inner = self.parse_expr()
                self._expect(")")
                return r"\left(" + inner + r"\right)"
            if val == "|":
                inner = self.parse_expr()
                self._expect("|")
                return r"\left|" + inner + r"\right|"
            if val in "+-":
                return val + self.parse_atom()
            raise TexError(f"意外的符号 {val!r}")
        if val in _GREEK:
            return _GREEK[val]
        if val == "e":
            return "e"
        nxt = self.peek()
        if nxt and nxt[0] == "op" and nxt[1] == "(":
            self.next()
            args = self._parse_args_until(")")
            return self._render_func(val, args)
        return val

    def _parse_args_until(self, close: str) -> list[str]:
        args = [self.parse_expr()]
        while True:
            t = self.next()
            if t[0] == "op" and t[1] == ",":
                args.append(self.parse_expr())
            elif t[0] == "op" and t[1] == close:
                return args
            else:
                raise TexError("函数参数括号不配对")

    def _expect(self, ch: str) -> None:
        t = self.next()
        if not (t[0] == "op" and t[1] == ch):
            raise TexError(f"缺少 {ch!r}")

    def _render_func(self, name: str, args: list[str]) -> str:
        if name == "sqrt":
            return r"\sqrt{" + args[0] + "}"
        if name == "abs":
            return r"\left|" + args[0] + r"\right|"
        if name == "exp":
            return "e^{" + args[0] + "}"
        if name == "log":
            if len(args) == 2:
                return r"\log_{" + args[1] + r"}\left(" + args[0] + r"\right)"
            return r"\log\left(" + args[0] + r"\right)"
        if name in _FUNCS1:
            return _FUNCS1[name] + r"\left(" + args[0] + r"\right)"
        return name + r"\left(" + args[0] + r"\right)"


def scalar_to_tex(raw: str) -> str | None:
    """把一段普通表达式文本转为 mathtext LaTeX;失败返回 None。"""
    try:
        s = raw.replace(" ", "")
        if not s:
            raise TexError("空表达式")
        for k, v in _SYMBOL_MAP.items():
            s = s.replace(k, v)
        s = s.replace("√", "sqrt").replace("²", "**2").replace("³", "**3")
        s = s.replace("[", "(").replace("]", ")").replace("{", "(").replace("}", ")")
        s = s.replace("（", "(").replace("）", ")")
        s = s.replace("｜", "|").replace("∣", "|")
        if "∫" in s or "〔" in s:
            return None
        return _Parser(_tokenize(s)).parse_expr()
    except Exception:
        return None


def tex_to_pixmap(tex: str, color: str = "#1e2430", fontsize: int = 15,
                  dpi: int = 180) -> QPixmap | None:
    """用 mathtext 渲染 LaTeX 为 QPixmap;失败(含超长文本)返回 None。"""
    try:
        fig = Figure(figsize=(12, 3), dpi=dpi)
        fig.patch.set_alpha(0.0)
        canvas = FigureCanvasAgg(fig)
        t = fig.text(0, 0.5, f"${tex}$", color=color, fontsize=fontsize,
                     va="center", ha="left")
        canvas.draw()
        bb = t.get_window_extent()
        W, H = canvas.get_width_height()
        if bb.width <= 0 or bb.height <= 0:
            return None
        if bb.x0 < 0 or bb.y0 < 0 or bb.x1 > W or bb.y1 > H:
            return None
        x0, y0 = int(bb.x0), int(bb.y0)
        x1, y1 = int(np.ceil(bb.x1)), int(np.ceil(bb.y1))
        buf = np.asarray(canvas.buffer_rgba())
        row0, row1 = max(H - y1, 0), min(H - y0, H)
        crop = np.ascontiguousarray(buf[row0:row1, x0:x1])
        if crop.size == 0:
            return None
        h, w = crop.shape[:2]
        img = QImage(crop.data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
        return QPixmap.fromImage(img)
    except Exception:
        return None


# ------------------------------------------------------------- 矩阵解析

_MATRIX_RE = re.compile(r"\[\[.*?\]\]", re.DOTALL)


def split_matrix(text: str) -> list[tuple[str, object]]:
    """把文本拆成片段:[("matrix", [[e11, e12], ...]), ("text", "det("), ...]。

    矩阵字面量形如 [[a, b], [c, d]],元素可以是含括号/分数的普通表达式文本;
    不支持嵌套矩阵(嵌套会整体按文本处理, 由引擎负责报错)。
    """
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
            i = m.end()  # 形似矩阵但解析失败: 跳过该段当普通文本
        # 收集到下一个可解析的矩阵或结尾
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
        if nxt:
            i = j
        else:
            i = n
    return parts


def _parse_matrix_rows(body: str) -> list[list[str]] | None:
    """[[a, b], [c, d]] -> [["a","b"],["c","d"]];格式不对返回 None。"""
    s = body.strip()
    if not (s.startswith("[[") and s.endswith("]]")):
        return None
    inner = s[1:-1]  # 去掉最外层一对括号, 得 [a, b], [c, d]
    rows = []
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
    elems = []
    for row in rows:
        row = row.strip()
        if not row.startswith("[") or not row.endswith("]"):
            return None
        if not row[1:-1].strip():
            return None
        elems.append([e.strip() for e in _split_top_level(row[1:-1])])
    if not elems:
        return None
    w = len(elems[0])
    if any(len(r) != w for r in elems):
        return None
    return elems


def _split_top_level(s: str) -> list[str]:
    parts, depth, cur = [], 0, ""
    for ch in s:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur.strip())
            cur = ""
        else:
            cur += ch
    parts.append(cur.strip())
    return parts


# ------------------------------------------------------------- 矩阵手绘

_ELEM_BG = "#eef1f7"


def _render_element(elem: str, color: str, fontsize: int = 13,
                    fill: str | None = None) -> QPixmap:
    """渲染一个矩阵元素;元素含 LaTeX 反斜杠时直接当 tex, 否则先转换。"""
    if elem in ("□", ""):
        tex = None
    else:
        tex = elem if "\\" in elem else scalar_to_tex(elem)
    if tex is None:
        # 空元素/占位符:画一个浅色小框
        pm = QPixmap(18, 20)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(fill or "#b9c3dd"), 1))
        p.setBrush(QColor(fill or "#e3e8f7"))
        p.drawRoundedRect(0, 2, pm.width() - 1, pm.height() - 5, 4, 4)
        p.end()
        return pm
    pix = tex_to_pixmap(tex, color=color, fontsize=fontsize)
    if pix is None or pix.isNull():
        # 降级:直接画文本
        pm = QPixmap(30, 20)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setPen(QColor(color))
        p.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, elem)
        p.end()
        return pm
    return pix


def render_matrix(elems: list[list[str]], color: str = "#1e2430",
                  text_color: str | None = None, pad: int = 8,
                  fontsize: int = 13, filled: bool = False) -> QPixmap:
    """把矩阵元素文本网格渲染成带方括号的图片。filled=True 时空元素画浅色格子。"""
    text_color = text_color or color
    rows = len(elems)
    cols = len(elems[0]) if rows else 0
    if rows == 0 or cols == 0:
        return QPixmap()
    cell = [[_render_element(e, text_color, fontsize=fontsize,
                             fill="#e3e8f7" if filled else None)
             for e in row] for row in elems]
    col_w = [max(cell[r][c].width() for r in range(rows)) for c in range(cols)]
    row_h = [max(cell[r][c].height() for r in range(cols)) if False
             else max(cell[r][c].height() for c in range(cols)) for r in range(rows)]
    gw = sum(col_w) + (cols - 1) * pad
    gh = sum(row_h) + (rows - 1) * (pad // 2)
    bw = 10  # 括号宽度
    pm = QPixmap(gw + bw * 2, gh + 8)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    for r in range(rows):
        y = 4 + sum(row_h[:r]) + r * (pad // 2)
        for c in range(cols):
            x = bw + sum(col_w[:c]) + c * pad
            p.drawPixmap(x, y + (row_h[r] - cell[r][c].height()) // 2,
                         cell[r][c])
    pen = QPen(QColor(color), 2)
    pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    top, bot = 4, pm.height() - 4
    # 左括号 [ : 竖线靠矩阵左侧, 顶/底横线朝外(右)
    lx = bw - 8          # 竖线 x(靠矩阵一侧)
    l_end = bw - 1       # 横线端点(外侧)
    p.drawLine(l_end, top, lx, top)      # 顶横
    p.drawLine(lx, top, lx, bot)         # 竖线
    p.drawLine(lx, bot, l_end, bot)      # 底横
    # 右括号 ] : 竖线靠矩阵右侧, 顶/底横线朝外(右)
    rx = bw + gw         # 竖线 x(靠矩阵一侧)
    r_end = bw + gw + 7  # 横线端点(外侧)
    p.drawLine(rx, top, r_end, top)      # 顶横
    p.drawLine(r_end, top, r_end, bot)   # 竖线
    p.drawLine(r_end, bot, rx, bot)      # 底横
    p.end()
    return pm


# ------------------------------------------------------------- 历史链合成

class Arrow:
    """横向大箭头, 上方带变换/判断标签。label 含 '\\' 按 mathtext 渲染, 否则按中文文本。"""

    def __init__(self, label: str, color: str = "#1e2430"):
        self.label = label
        self.color = color

    def to_pixmap(self, fontsize: int = 13) -> QPixmap:
        label = self.label or ""
        is_math = "\\" in label or bool(re.search(r"[A-Za-z0-9_^{}]", label)) and not any(
            "\u4e00" <= ch <= "\u9fff" for ch in label)
        if is_math and "\\" in label:
            lpix = tex_to_pixmap(label, color=self.color, fontsize=fontsize)
            lw = lpix.width() if lpix else 0
            lh = lpix.height() if lpix else 0
        else:
            lpix = None
            lw, lh = 0, 0
            if label:
                f = QFont(_FONT_CN, 10)
                fm = QFontMetrics(f)
                lw, lh = fm.horizontalAdvance(label), fm.height()
        arrow_h = 12
        gap = 3
        W = max(lw + 8, 60)
        H = lh + gap + arrow_h + 4
        pm = QPixmap(W, H)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if lpix is not None:
            p.drawPixmap((W - lpix.width()) // 2, 2, lpix)
        elif label:
            p.setPen(QColor(self.color))
            p.setFont(QFont(_FONT_CN, 10))
            p.drawText(0, 2, W, lh, Qt.AlignmentFlag.AlignHCenter, label)
        y = lh + gap
        pen = QPen(QColor(self.color), 2)
        p.setPen(pen)
        p.drawLine(4, y, W - 10, y)
        p.drawLine(W - 14, y - 4, W - 10, y)
        p.drawLine(W - 14, y + 4, W - 10, y)
        p.end()
        return pm


_CJK_RE = re.compile(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef\u2014\u2026]")
_CN_FONT_SIZE = 11


def _split_math_chunks(text: str) -> list[tuple[bool, str]]:
    """把文本按 中文段(True)/数学段(False) 拆分, 便于中文 drawText + 数学 mathtext 混排。"""
    parts: list[tuple[bool, str]] = []
    cur = ""
    for ch in text:
        if _CJK_RE.match(ch):
            if cur:
                parts.append((False, cur))
                cur = ""
            parts.append((True, ch))
        else:
            cur += ch
    if cur:
        parts.append((False, cur))
    merged: list[tuple[bool, str]] = []
    for kind, s in parts:
        if merged and merged[-1][0] == kind:
            merged[-1] = (kind, merged[-1][1] + s)
        else:
            merged.append((kind, s))
    return merged


def _cn_pixmap(text: str, color: str, fontsize: int = _CN_FONT_SIZE) -> QPixmap:
    """中文文本 -> 直接绘制(微软雅黑)。"""
    f = QFont(_FONT_CN, fontsize)
    fm = QFontMetrics(f)
    pm = QPixmap(fm.horizontalAdvance(text) + 6, fm.height() + 6)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setPen(QColor(color))
    p.setFont(f)
    p.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, text)
    p.end()
    return pm


class Composer:
    """多行排版器:把矩阵图/标量图/箭头/中文 排成若干行, 行内横向拼接, 行间垂直堆叠。

    add_newline() 换行;render 时整体等比缩放(超宽/超高不裁剪)。
    """

    def __init__(self, color: str = "#1e2430"):
        self.color = color
        self.rows: list[list[QPixmap]] = [[]]
        self.cur = 0

    def add_pixmap(self, pix: QPixmap) -> None:
        if pix is not None and not pix.isNull():
            self.rows[self.cur].append(pix)

    def add_newline(self) -> None:
        self.rows.append([])
        self.cur += 1

    def add_cn_text(self, text: str, fontsize: int = _CN_FONT_SIZE) -> None:
        if text:
            self.add_pixmap(_cn_pixmap(text, self.color, fontsize))

    def add_text(self, text: str, fontsize: int = 14) -> None:
        """中文/数学混排文本: 中文段 drawText, 数学段 mathtext(失败降级 drawText)。"""
        for is_cn, chunk in _split_math_chunks(text):
            if is_cn:
                self.add_cn_text(chunk, fontsize=max(fontsize - 3, 9))
            else:
                tex = scalar_to_tex(chunk)
                pix = tex_to_pixmap(tex, color=self.color, fontsize=fontsize) if tex else None
                if pix is not None and not pix.isNull():
                    self.add_pixmap(pix)
                elif chunk.strip():
                    self.add_cn_text(chunk, fontsize=fontsize - 3)

    def add_matrix(self, elems: list[list[str]], fontsize: int = 13,
                   filled: bool = False) -> None:
        self.add_pixmap(render_matrix(elems, color=self.color, fontsize=fontsize,
                                      filled=filled))

    def add_arrow(self, label: str = "", fontsize: int = 12) -> None:
        self.add_pixmap(Arrow(label, self.color).to_pixmap(fontsize=fontsize))

    def add_space(self, w: int = 6) -> None:
        pm = QPixmap(w, 4)
        pm.fill(Qt.GlobalColor.transparent)
        self.add_pixmap(pm)

    def render(self, max_width: int = 1500, max_height: int = 800) -> QPixmap:
        # 每行横向拼接
        row_pix: list[QPixmap] = []
        for items in self.rows:
            if not items:
                continue
            W = sum(it.width() for it in items) + (len(items) - 1) * 4
            H = max(it.height() for it in items)
            pm = QPixmap(max(W, 1), max(H, 1))
            pm.fill(Qt.GlobalColor.transparent)
            p = QPainter(pm)
            x = 0
            for it in items:
                p.drawPixmap(x, (H - it.height()) // 2, it)
                x += it.width() + 4
            p.end()
            row_pix.append(pm)
        if not row_pix:
            return QPixmap()
        W = max(pm.width() for pm in row_pix)
        H = sum(pm.height() for pm in row_pix) + (len(row_pix) - 1) * 4
        scale = min(1.0, max_width / W if W else 1.0, max_height / H if H else 1.0)
        Ws, Hs = int(W * scale), int(H * scale)
        out = QPixmap(max(Ws, 1), max(Hs, 1))
        out.fill(Qt.GlobalColor.transparent)
        p = QPainter(out)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        y = 0
        for pm in row_pix:
            scaled = pm
            if scale < 1.0:
                scaled = pm.scaled(int(pm.width() * scale), int(pm.height() * scale),
                                   Qt.AspectRatioMode.KeepAspectRatio,
                                   Qt.TransformationMode.SmoothTransformation)
            p.drawPixmap((Ws - scaled.width()) // 2, y, scaled)
            y += scaled.height() + int(4 * scale)
        p.end()
        return out


# ------------------------------------------------------------- 对外接口

def render_text(text: str, color: str = "#1e2430") -> QPixmap:
    """把任意输入文本(可含矩阵字面量, 支持多行 \n)渲染成手写图。"""
    c = Composer(color)
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if i > 0:
            c.add_newline()
        for kind, seg in split_matrix(line):
            if kind == "matrix":
                c.add_matrix(seg)
            else:
                c.add_text(seg)
    return c.render(max_height=900)


def render_chain(steps: list[dict], color: str = "#1e2430",
                 matrix_fs: int = 11, text_fs: int = 12, arrow_fs: int = 11) -> QPixmap:
    """把历史操作链渲染成一张手写图(链内字体较小, 配合滚动区显示)。

    steps: [{"kind": "start", "text": ...} | {"kind": "transform", "label": ..., "result": ...}
            | {"kind": "op", "label": ..., "result": ...} | {"kind": "judge", "label": ..., "result": ...}
            | {"kind": "normal", "text": ..., "result": ...}]
    说明:
      start      -> 初始状态
      transform  -> 初等变换: 大箭头 →(标注 ri↔rj 等)
      op         -> 单矩阵操作(转置/求逆/伴随/秩/迹/行列式/…): 大箭头 →(标注 操作名)
      judge      -> 判断: 大箭头 →(标注 可逆? 等) + 结果
      normal     -> 基本运算: 用 = 连接
    """
    c = Composer(color)
    first = True
    for st in steps:
        kind = st.get("kind")
        if kind == "start":
            _add_expr_segments(c, st.get("text", ""), matrix_fs, text_fs)
        elif kind in ("transform", "op"):
            c.add_arrow(st.get("label", ""), fontsize=arrow_fs)
            _add_expr_segments(c, st.get("result", ""), matrix_fs, text_fs)
        elif kind == "judge":
            c.add_arrow(st.get("label", "?"), fontsize=arrow_fs)
            c.add_text(st.get("result", ""), fontsize=text_fs + 1)
        elif kind == "normal":
            if not first:
                c.add_text("=", fontsize=text_fs + 2)
            c.add_space(4)
            _add_expr_segments(c, st.get("text", ""), matrix_fs, text_fs)
            c.add_text("=", fontsize=text_fs + 2)
            _add_expr_segments(c, st.get("result", ""), matrix_fs, text_fs)
        first = False
    # 链保持原始尺寸(不缩小), 由调用方的滚动区提供滚动, 保证矩阵/数字完整显示
    return c.render(max_width=6000, max_height=3000)


def _add_expr_segments(c: Composer, text: str,
                       matrix_fs: int = 13, text_fs: int = 14) -> None:
    for kind, seg in split_matrix(text):
        if kind == "matrix":
            c.add_matrix(seg, fontsize=matrix_fs)
        else:
            c.add_text(seg, fontsize=text_fs)


# ------------------------------------------------------------- QLabel 封装

class MathPreview(QLabel):
    """手写格式:set_expression(原始文本) -> 渲染数学排版(矩阵/标量)。"""

    def __init__(self, colors: dict, parent=None):
        super().__init__(parent)
        self._colors = colors
        self.fit_max_h = 150          # 渲染图最大高度(超出按比例缩小, 保证完整显示)
        self.setMinimumHeight(24)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.setMaximumHeight(320)
        self.setText("手写格式")
        self._last: tuple[str, object] | None = None   # ("expr", 文本) 或 ("chain", steps)

    def set_expression(self, raw_text: str) -> None:
        self._last = ("expr", raw_text)
        pix = render_text(raw_text, self._colors["text"])
        if pix is not None and not pix.isNull():
            self.setPixmap(self._fit(pix))
            return
        self.setPixmap(QPixmap())
        self.setText(raw_text.strip() if raw_text.strip() else "手写格式")

    def set_chain(self, steps: list[dict]) -> None:
        self._last = ("chain", steps)
        pix = render_chain(steps, self._colors["text"])
        if pix is not None and not pix.isNull():
            self.setPixmap(self._fit(pix))
        else:
            self.setPixmap(QPixmap())
            self.setText("历史记录")

    def _fit(self, pix: QPixmap) -> QPixmap:
        mh = self.fit_max_h
        if pix.height() > mh or pix.width() > 1500:
            return pix.scaled(min(pix.width(), 1500), min(pix.height(), mh),
                              Qt.AspectRatioMode.KeepAspectRatio,
                              Qt.TransformationMode.SmoothTransformation)
        return pix

    def refresh_style(self, colors: dict) -> None:
        self._colors = colors
        # 用新主题颜色重新渲染当前内容(否则已显示的图仍是旧颜色)
        if self._last is not None:
            kind, data = self._last
            if kind == "expr":
                self.set_expression(data)
            else:
                self.set_chain(data)
