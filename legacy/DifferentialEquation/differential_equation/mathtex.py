"""手写格式(math-notation)渲染:把输入文本实时转换为 LaTeX 并用 mathtext 渲染成图片。

设计要点:
- 不要求表达式可完整解析(sympy),中间输入状态(如 "x**2+")也能排版;
- 转换失败(含占位符中文、不支持语法)时返回 None,由调用方降级显示原文;
- 渲染基于 matplotlib mathtext,输出 QPixmap 供 QLabel 显示。
"""

from __future__ import annotations

import re

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QLabel, QSizePolicy

# ------------------------------------------------------------- 常量

_GREEK = {
    "pi": r"\pi", "theta": r"\theta", "phi": r"\phi", "Phi": r"\Phi",
    "alpha": r"\alpha", "beta": r"\beta",
}
_FUNCS1 = {
    "sin": r"\sin", "cos": r"\cos", "tan": r"\tan",
    "csc": r"\csc", "sec": r"\sec", "cot": r"\cot",
    "asin": r"\arcsin", "acos": r"\arccos", "atan": r"\arctan",
    "sinh": r"\sinh", "cosh": r"\cosh", "tanh": r"\tanh",
    "ln": r"\ln",
}


class TexError(Exception):
    pass


# ------------------------------------------------------------- 词法

_TOKEN_RE = re.compile(r"""
    (?P<star>\*\*) |
    (?P<num>\d+(?:\.\d+)?) |
    (?P<ident>[A-Za-zθφΦαβπ]+) |
    (?P<op>[+\-*/^!%(),|'=])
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


# ------------------------------------------------------------- 语法 -> LaTeX

class _Parser:
    """递归下降:把 token 流渲染为 LaTeX(mathtext 兼容)。"""

    def __init__(self, tokens: list[tuple[str, str]]):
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

    def parse_expr(self) -> str:          # 加减(及方程等号)
        out = self.parse_term()
        while True:
            t = self.peek()
            if t and t[0] == "op" and t[1] in "+-":
                self.next()
                rhs = self.parse_term()
                out = out + " " + t[1] + " " + rhs
            elif t and t[0] == "op" and t[1] == "=":
                self.next()
                rhs = self.parse_expr()
                return out + " = " + rhs
            else:
                return out

    def parse_term(self) -> str:          # 乘除(含隐式乘)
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
                rhs = self.parse_factor()          # 隐式乘法: 2x、(x+1)(x-1)
                out = out + rhs
            else:
                return out

    def parse_factor(self) -> str:        # 幂 / 阶乘 / 百分号 / 撇号(导数)
        atom = self.parse_atom()
        while True:
            t = self.peek()
            if t and (t[0] == "star" or (t[0] == "op" and t[1] in ("**", "^"))):
                self.next()
                exp = self.parse_factor()
                atom = atom + "^{ " + exp + "}"
            elif t and t[0] == "op" and t[1] == "'":
                # 连续撇号 = 求导阶数:y' → y^{\prime}、y'' → y^{\prime\prime}
                n = 0
                while self.peek() and self.peek()[0] == "op" and self.peek()[1] == "'":
                    self.next()
                    n += 1
                atom = atom + "^{ " + "\\prime" * n + "}"
            elif t and t[0] == "op" and t[1] == "!":
                self.next()
                atom = atom + "!"
            elif t and t[0] == "op" and t[1] == "%":
                self.next()
                atom = atom + r"\%"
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
            if val in "+-":               # 一元正负号
                return val + self.parse_atom()
            raise TexError(f"意外的符号 {val!r}")
        # ident
        if val in _GREEK:
            return _GREEK[val]
        if val == "e":
            return "e"
        nxt = self.peek()
        if nxt and nxt[0] == "op" and nxt[1] == "(":
            self.next()
            args = self._parse_args_until(")")
            return self._render_func(val, args)
        if val == "C" and nxt and nxt[0] == "num":
            # 任意常数 C1、C2… → C_{1}(下标)
            self.next()
            return f"C_{{{nxt[1]}}}"
        return val                        # 普通变量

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
        if name == "lg":
            return r"\log_{10}\left(" + args[0] + r"\right)"
        if name in _FUNCS1:
            return _FUNCS1[name] + r"\left(" + args[0] + r"\right)"
        return name + r"\left(" + args[0] + r"\right)"


# ------------------------------------------------------------- 积分/求导模板

def _split_top(s: str) -> list[str]:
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


def _match_paren(s: str, start: int) -> int:
    depth = 0
    for i in range(start, len(s)):
        if s[i] == "(":
            depth += 1
        elif s[i] == ")":
            depth -= 1
            if depth == 0:
                return i
    raise TexError("括号不全")


def _latex_of(expr_text: str) -> str:
    """把一段普通表达式文本转为 LaTeX;失败抛 TexError。"""
    s = expr_text.replace(" ", "")
    if not s:
        raise TexError("空表达式")
    # 归一化键盘符号,让"能计算的都能预览"
    s = s.replace("×", "*").replace("÷", "/").replace("√", "sqrt")
    s = s.replace("²", "**2").replace("³", "**3")
    s = s.replace("[", "(").replace("]", ")").replace("{", "(").replace("}", ")")
    s = s.replace("（", "(").replace("）", ")").replace("［", "(").replace("］", ")")
    s = s.replace("｛", "(").replace("｝", ")")
    s = s.replace("π", "pi").replace("θ", "theta").replace("φ", "phi")
    s = s.replace("Φ", "Phi").replace("α", "alpha").replace("β", "beta")
    # 导数记号:dy/dx、d(y)/dx → y'
    s = re.sub(r"d\s*\(\s*y\s*\)\s*/\s*d\s*x", "y'", s)
    s = re.sub(r"d\s*y\s*/\s*d\s*x", "y'", s)
    # y^((n)) / y^(n) → y^{(n)}(n 阶导记号)
    s = re.sub(r"([A-Za-z])\^\s*\(\(\s*(\d+)\s*\)\)", r"\1^{(\2)}", s)
    s = re.sub(r"([A-Za-z])\^\s*\(\s*(\d+)\s*\)", r"\1^{(\2)}", s)
    if "∫" in s or re.search(r"(?<![A-Za-z0-9_])d\s*\(", s):
        raise TexError("嵌套操作模板暂不支持实时排版")
    return _Parser(_tokenize(s)).parse_expr()


def _convert_op(kind: str, body: str) -> str:
    args = _split_top(body)
    if kind == "d":
        if len(args) < 2:
            raise TexError("求导格式不正确")
        f = _latex_of(args[0])
        var = _latex_of(args[1])
        n = 1
        if len(args) >= 3 and args[2].strip().isdigit():
            n = int(args[2].strip())
        dtop = r"d^{" + str(n) + "}" if n > 1 else "d"
        dbot = "d" + var + r"^{" + str(n) + "}" if n > 1 else "d" + var
        return r"\frac{" + dtop + "}{" + dbot + r"}\left(" + f + r"\right)"
    count = len(kind)
    if len(args) < 2:
        raise TexError("积分格式不正确")
    f = _latex_of(args[0])
    rest = args[1:]
    if count == 1 and len(rest) == 1:                     # 不定积分
        var = _latex_of(rest[0])
        return r"\int " + f + r"\, d" + var
    if count == 1 and len(rest) == 3:                     # 定积分
        var, lo, hi = (_latex_of(x) for x in rest)
        return r"\int_{" + lo + "}^{" + hi + "} " + f + r"\, d" + var
    if count in (2, 3):                                   # 二重/三重(内层到外层)
        if len(rest) != count * 3:
            raise TexError("多重积分参数不完整")
        ints, diffs = [], []
        for k in range(count):
            var, lo, hi = (_latex_of(x) for x in rest[k * 3:k * 3 + 3])
            ints.append(r"\int_{" + lo + "}^{" + hi + "}")
            diffs.append("d" + var)
        return "".join(ints) + " " + f + " " + r"\, ".join(diffs)
    raise TexError("积分格式不正确")


def to_math_tex(raw: str) -> str | None:
    """把输入框全文转为 mathtext 可渲染的 LaTeX;失败返回 None(调用方显示原文)。"""
    try:
        s = raw.strip()
        if not s:
            return ""
        if "〔" in s or "〕" in s:          # 含占位符(中文)无法渲染
            return None
        # 拆分普通片段与 ∫/d 操作模板(保留符号种类)
        parts: list[tuple[str, str]] = []
        i, buf, n = 0, "", len(s)
        while i < n:
            ch = s[i]
            if ch == "∫":
                j = i
                while j < n and s[j] == "∫":
                    j += 1
                k = j
                while k < n and s[k] == " ":
                    k += 1
                if k >= n or s[k] != "(":
                    raise TexError("积分符号后缺少括号")
                end = _match_paren(s, k)
                if buf:
                    parts.append(("", buf))
                    buf = ""
                parts.append(("∫" * (j - i), s[k + 1:end]))
                i = end + 1
            elif ch == "d" and (i == 0 or not (s[i - 1].isalnum() or s[i - 1] in "_θφΦαβ")):
                j = i + 1
                while j < n and s[j] == " ":
                    j += 1
                if j < n and s[j] == "(":
                    end = _match_paren(s, j)
                    if buf:
                        parts.append(("", buf))
                        buf = ""
                    parts.append(("d", s[j + 1:end]))
                    i = end + 1
                else:
                    buf += ch
                    i += 1
            else:
                buf += ch
                i += 1
        if buf:
            parts.append(("", buf))
        texs = [_convert_op(kind, content) if kind else _latex_of(content)
                for kind, content in parts]
        out = ""
        for i, t in enumerate(texs):
            if i > 0:
                out += r"\cdot "
            out += t
        return out
    except Exception:
        return None


# ------------------------------------------------------------- 渲染成图片

def _crop_artist(canvas, artist) -> np.ndarray | None:
    """从已 draw 的画布中裁剪 text artist 的包围盒像素(RGBA, C 连续)。"""
    bb = artist.get_window_extent()
    W, H = canvas.get_width_height()
    if bb.width <= 0 or bb.height <= 0:
        return None
    if bb.x0 < 0 or bb.y0 < 0 or bb.x1 > W or bb.y1 > H:   # 超长表达式,降级
        return None
    x0, y0 = int(bb.x0), int(bb.y0)
    x1, y1 = int(np.ceil(bb.x1)), int(np.ceil(bb.y1))
    buf = np.asarray(canvas.buffer_rgba())
    row0, row1 = max(H - y1, 0), min(H - y0, H)
    crop = np.ascontiguousarray(buf[row0:row1, x0:x1])      # QImage 需要 C 连续
    if crop.size == 0:
        return None
    return crop


def _crop_to_pixmap(crop: np.ndarray) -> QPixmap | None:
    h, w = crop.shape[:2]
    img = QImage(crop.data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
    return QPixmap.fromImage(img)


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
        crop = _crop_artist(canvas, t)
        return _crop_to_pixmap(crop) if crop is not None else None
    except Exception:
        return None


class MathPreview(QLabel):
    """手写格式:set_expression(原始输入文本) -> 渲染数学排版。

    复用同一个 Figure/Canvas 渲染(避免每次击键创建大画布)。
    图片保持纵横比缩放(超高时缩小到预览框高度),绝不平铺拉伸。
    """

    PREVIEW_H = 52          # 图片适配高度(px)

    def __init__(self, colors: dict, fixed_text_color: str | None = None, parent=None):
        """fixed_text_color: 固定公式文字颜色(如黑底白字),None 表示跟随主题。"""
        super().__init__(parent)
        self._colors = colors
        self._fixed = fixed_text_color
        self._text_color = fixed_text_color or colors["text"]
        self._last_raw: str | None = None       # 当前显示的原始文本(用于主题切换后重渲染)
        self.setMinimumHeight(24)                  # 高度随内容自适应
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self._fig = Figure(figsize=(12, 3), dpi=160)
        self._fig.patch.set_alpha(0.0)
        self._canvas = FigureCanvasAgg(self._fig)
        self._art = self._fig.text(0, 0.5, "$", color=self._text_color, fontsize=14,
                                   va="center", ha="left")
        self._canvas.draw()
        self.setText("手写格式")

    def set_expression(self, raw_text: str) -> None:
        self._last_raw = raw_text
        tex = to_math_tex(raw_text)
        if tex is not None:
            pix = self._render_tex(tex)
            if pix is not None and not pix.isNull():
                self.setPixmap(self._fit(pix))
                return
        text = raw_text.strip()
        self.setPixmap(QPixmap())
        self.setText(text if text else "手写格式")

    def _fit(self, pix: QPixmap) -> QPixmap:
        """等比缩放:高度超过 PREVIEW_H 时缩小(保持纵横比,不拉伸)。"""
        if pix.height() > self.PREVIEW_H:
            return pix.scaledToHeight(self.PREVIEW_H, Qt.TransformationMode.SmoothTransformation)
        return pix

    def _render_tex(self, tex: str) -> QPixmap | None:
        try:
            if not tex.strip():
                return None                       # 空公式:不生成 "$$"(mathtext 解析空 $$ 会抛错)
            self._art.set_color(self._text_color)
            self._art.set_text(f"${tex}$")        # mathtext 需 $ 包裹才会解析
            self._canvas.draw()
            crop = _crop_artist(self._canvas, self._art)
            return _crop_to_pixmap(crop) if crop is not None else None
        except Exception:
            return None

    def refresh_style(self, colors: dict) -> None:
        """主题切换后更新颜色;通过重渲染当前表达式保证安全(避免对空公式 draw)。"""
        self._colors = colors
        if not self._fixed:                       # 固定色(黑底白字)不随主题变
            self._text_color = colors["text"]
        if self._last_raw is not None:
            self.set_expression(self._last_raw)
        else:
            try:
                self._canvas.draw()
            except Exception:
                pass
