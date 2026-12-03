"""把引擎输出的展示文本拆解成界面需要的几部分。

引擎返回的是给人看的纯文本(如 "结果 = 1/3\\n数值 ≈ 0.333…"),
界面需要:左栏完整文本、右栏可排版的公式、复制用的干净文本。
这里集中解析,避免三个页面各写一套 splitlines 逻辑。
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Display:
    """一条计算结果的展示信息。"""

    text: str = ""              # 左栏完整文本(含说明)
    math: str = ""              # 右手写格式(公式/矩阵/方程;空则右栏显示标题)
    copy_text: str = ""         # 复制到剪贴板的内容
    insert_text: str = ""       # "插入输入框"使用的干净表达式(空则禁用)
    numeric: str | None = None  # 数值近似
    method: str | None = None   # 解法名称(微分方程)
    headline: str = ""          # 结果卡片标题(如"结果""特解")
    extras: dict = field(default_factory=dict)


def _after(text: str, marker: str) -> str:
    idx = text.find(marker)
    if idx < 0:
        return ""
    return text[idx + len(marker):].strip()


def parse_calculus(out: str) -> Display:
    symbolic = ""
    numeric = None
    for line in out.splitlines():
        if line.startswith("结果 ="):
            symbolic = line[len("结果 ="):].strip()
        elif line.startswith("数值"):
            numeric = line.split("≈", 1)[1].strip() if "≈" in line else None
    return Display(
        text=out,
        math=symbolic,
        copy_text=symbolic or out.strip(),
        insert_text=symbolic,
        numeric=numeric,
        headline="结果",
    )


def parse_ode(out: str) -> Display:
    method = None
    solution = ""
    headline = "结果"
    for line in out.splitlines():
        if line.startswith("解法 ="):
            method = _after(line, "解法 =")
        elif line.startswith(("通解 =", "特解 =")):
            headline = "特解" if line.startswith("特解") else "通解"
            solution = _after(line, "=")
        elif line.startswith("结果 =") and not solution:
            # 微分方程页面也允许普通表达式/算术,结果卡同样要能预览与插入
            solution = _after(line, "结果 =")
            headline = "结果"
    # solution 形如 "y = C1*exp(-x)"、隐式 "sin(y/x) = ln(x) + C1" 或普通 "5"
    if solution.startswith("y = "):
        insert_text = solution.split(" = ", 1)[1].strip()
    elif " = " not in solution:
        insert_text = solution
    else:
        insert_text = ""
    return Display(
        text=out,
        math=solution,
        copy_text=solution or out.strip(),
        insert_text=insert_text,
        method=method,
        headline=headline,
    )


def parse_matrix(result) -> Display:
    """result: matrix_engine.CalcResult。"""
    text = result.text
    kind = getattr(result, "kind", "normal")
    if kind == "judge":
        return Display(text=text, math="", copy_text=text, insert_text="",
                       headline="判断结果", extras={"judge": result.judge_result})
    if getattr(result, "is_matrix", False) and result.matrix_text:
        return Display(text=text, math=result.matrix_text,
                       copy_text=result.matrix_text,
                       insert_text=result.matrix_text, headline="结果矩阵")
    if text.startswith("结果 ="):
        symbolic = text[len("结果 ="):].strip()
        return Display(text=text, math=symbolic, copy_text=symbolic,
                       insert_text=symbolic, headline="结果")
    # 多行说明(对角化/特征值/标准形…):整段交给手写排版器,中文按文本绘制
    return Display(text=text, math=text, copy_text=text, insert_text="",
                   headline="结果")


def parse_error(message: str) -> Display:
    return Display(text=message, math="", copy_text=message, insert_text="",
                   headline="无法计算")


def format_duration(seconds: float) -> str:
    if seconds < 0.001:
        return "<1 ms"
    if seconds < 1:
        return f"{seconds * 1000:.0f} ms"
    return f"{seconds:.2f} s"
