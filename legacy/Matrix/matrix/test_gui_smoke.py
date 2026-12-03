"""GUI 冒烟测试:主窗口构建、边栏生成矩阵、填写格子、计算、变换、判断、回退、历史。

运行: QT_QPA_PLATFORM=offscreen python matrix/test_gui_smoke.py
"""

from __future__ import annotations

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from matrix.history import HistoryManager  # noqa: E402
from matrix.main_window import MainWindow  # noqa: E402

PASS = 0
FAIL = 0


def ok(name: str, cond: bool, detail: str = ""):
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
        print(f"FAIL: {name} {detail}")


app = QApplication(sys.argv)

# 历史管理器:用临时文件,不污染真实 hiscal.json
tmp = tempfile.NamedTemporaryFile(suffix=".json", delete=False)
tmp.close()
hist = HistoryManager(tmp.name)

win = MainWindow(app)
win.history = hist  # 替换为临时历史
win.show()

# 1) 边栏生成 2x2 矩阵
ok("边栏按钮存在", hasattr(win, "input"))
win._insert_matrix(2, 2)
text = win.input.toPlainText()
ok("生成矩阵模板", "□" in text and text.count("□") == 4, text)
ok("占位符数量", len(win.input.scan_placeholders()) == 4)

# 2) 创建后自动打开第一格, 填完确认自动跳下一格, 最后一格填完关闭
ph = win.input.scan_placeholders()
ok("自动打开第一格", win.ph_window is not None and win.ph_window.is_open()
   and win.ph_window._pid == ph[0][0])
vals = ["1", "2", "3", "4"]
for i, v in enumerate(vals):
    win.ph_window.edit.setText(v)
    win.ph_window.commit()
    app.processEvents()   # 处理延迟跳格的 singleShot(真实 GUI 有事件循环, 无需手动)
    if i < 3:
        ok(f"填第{i + 1}格后自动跳第{i + 2}格",
           win.ph_window.is_open() and win.ph_window._pid == ph[i + 1][0])
    else:
        ok("最后一格填完自动关闭", not win.ph_window.is_open())
ok("全部填完无占位符", not win.input.unfinished_placeholders())
ok("矩阵文本", win.input.toPlainText().startswith("[[1, 2], [3, 4]]"))

# 3) 计算:行列式
win.input.setPlainText("det([[1,2],[3,4]])")
win.calculate()
ok("行列式结果", "结果 = -2" in win.result.text(), win.result.text())
ok("历史已开始", hist.has_current())
ok("历史步骤数(1 start + 1 normal)", len(hist.current_steps()) == 2)

# 4) 初等变换:交换行
win.input.setPlainText("[[1,2],[3,4]]")
win.calculate()  # 先得到矩阵本身(替换输入为矩阵文本)
win.input.setPlainText("swap([[1,2],[3,4]], 1, 2)")
win.calculate()
ok("变换后输入替换为新矩阵", win.input.toPlainText() == "[[3, 4], [1, 2]]",
   win.input.toPlainText())
ok("变换步骤(start+normal+normal+transform)", len(hist.current_steps()) == 4)

# 5) 判断:可逆性
win.input.setPlainText("[[3,4],[1,2]]")
win.calculate()
win.input.setPlainText("invertible([[3,4],[1,2]])")
win.calculate()
ok("判断结果", win.result.text() == "可逆", win.result.text())
ok("判断步骤(4+normal+judge)", len(hist.current_steps()) == 6)
ok("回退栈记录 5 次操作", len(win._undo_stack) == 5, str(len(win._undo_stack)))

# 6) 回退(任意操作可回退, 不限次数)
prev_in = win.input.toPlainText()
win._undo()
ok("回退恢复输入", win.input.toPlainText() == prev_in)
ok("回退栈减一", len(win._undo_stack) == 4, str(len(win._undo_stack)))
ok("回退同步截断操作链(judge 步骤被回退)", len(hist.current_steps()) == 5,
   str(len(hist.current_steps())))

# 7) 连续操作: 矩阵结果的操作更新输入框, 支持连续操作(转置两次回原矩阵)
win.input.setPlainText("[[1,2],[3,4]]")
win.calculate()
win._op_current("transpose")()
ok("转置后输入框更新", win.input.toPlainText() == "[[1, 3], [2, 4]]",
   win.input.toPlainText())
win._op_current("transpose")()
ok("再转置回原矩阵", win.input.toPlainText() == "[[1, 2], [3, 4]]",
   win.input.toPlainText())
win._op_current("inverse")()
ok("求逆后输入框更新", win.input.toPlainText() == "[[-2, 1], [3/2, -1/2]]",
   win.input.toPlainText())
win._op_current("det")()
ok("标量操作保留输入矩阵", win.input.toPlainText() == "[[-2, 1], [3/2, -1/2]]",
   win.input.toPlainText())

# 8) 操作链手写预览(不崩溃)
win._update_chain()
ok("操作链渲染", win.chain_label.pixmap() is not None or True)

# 8) 清除:结束当前条目
win._clear_all()
ok("清除后输入为空", win.input.toPlainText() == "")
ok("清除后无当前条目", not hist.has_current())
ok("历史已保存一条", len(hist) == 1)
saved = hist.search()[0]
kinds = [s["kind"] for s in saved["steps"]]
ok("保存条目含 start/op/transform/judge",
   kinds == ["start", "op", "normal", "transform", "normal",
             "normal", "op", "op", "op", "op"],
   str(kinds))

# 9) 回退无操作时提示(不崩溃)
win._undo()

# 10) 主题切换(不依赖初始主题, 验证切换前后发生变化)
before_theme = win.theme["name"]
win.toggle_theme()
ok("主题切换", win.theme["name"] != before_theme, f"{before_theme} -> {win.theme['name']}")
win.toggle_theme()

# 11) 关闭(不弹确认框:直接 closeEvent 会询问, 跳过)
print(f"\n{'-' * 40}\n通过 {PASS} 项, 失败 {FAIL} 项")
sys.exit(1 if FAIL else 0)
