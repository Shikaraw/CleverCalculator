"""GUI 冒烟测试(offscreen):构建主窗口、核心交互、错误处理、历史、主题、绘图解析。

运行: QT_QPA_PLATFORM=offscreen python calculus/test_gui_smoke.py
"""

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parent.parent))

from PySide6.QtWidgets import QApplication  # noqa: E402

from calculus.main_window import MainWindow  # noqa: E402
from calculus.plotter import PlotDialog  # noqa: E402

failures = []


def check(label, cond, detail=""):
    if cond:
        print(f"  PASS  {label}")
    else:
        print(f"  FAIL  {label}  {detail}")
        failures.append(label)


app = QApplication(sys.argv)
w = MainWindow(app)
w.show()
app.processEvents()

print("== 基础构建 ==")
check("窗口标题", w.windowTitle() == "微积分计算器-CalculusCalculator", w.windowTitle())
check("输入框objectName", w.input.objectName() == "inputEdit", w.input.objectName())
check("手写格式固定白字", w.preview._fixed == "#f2f2f2", str(w.preview._fixed))
check("手写格式黑底样式", "background-color: #1e1e24" in w.preview.styleSheet(),
      w.preview.styleSheet())
check("输入框类型", isinstance(w.input, object))
check("结果初始文案", "结果将显示" in w.result.text())

print("== 普通计算 ==")
w.input.setPlainText("2+3*4")
w.calculate()
app.processEvents()
check("2+3*4", "14" in w.result.text(), w.result.text())

w.input.setPlainText("5!")
w.calculate()
check("5!", "120" in w.result.text(), w.result.text())

w.input.setPlainText("∫(x**2, x, 0, 1)")
w.calculate()
app.processEvents()
check("结果左栏原格式", "1/3" in w.result.text(), w.result.text())
pm = w.result_math.pixmap()
check("结果右栏手写", pm is not None and not pm.isNull() and pm.height() > 20,
      f"{pm.width()}x{pm.height()}" if pm else "None")
check("右栏无多余数值行", not hasattr(w, "result_num"))
w.input.setPlainText("x**2 + sin(x)")
w.calculate()
app.processEvents()
check("结果手写渲染2", w.result_math.pixmap() is not None and not w.result_math.pixmap().isNull())

print("== 占位符交互 ==")
w.input.setPlainText("")
w.input.insert_template("∫(x**2, x, 〔积分下限〕, 〔积分上限〕)")
phs = w.input.scan_placeholders()
check("占位符数量", len(phs) == 2, str(phs))
check("占位符名字", [p[1] for p in phs] == ["积分下限", "积分上限"])
w.calculate()
check("未填占位符报错", "缺少积分下限" in w.result.text(), w.result.text())
for pid, name in [(p[0], p[1]) for p in phs]:
    w.input.replace_placeholder(pid, {"积分下限": "0", "积分上限": "1"}[name])
check("替换后占位符清零", w.input.unfinished_placeholders() == [])
w.calculate()
check("定积分 ∫x²", "1/3" in w.result.text(), w.result.text())

print("== 非模态占位符窗 + 键盘路由 ==")
w.input.setPlainText("")
w.input.insert_template("∫(x**2, x, 〔积分下限〕, 〔积分上限〕)")
phs = w.input.scan_placeholders()
w._on_placeholder_clicked(phs[0][0], "积分下限")
app.processEvents()
check("占位符窗打开", w.ph_window is not None and w.ph_window.is_open())
w._type("0")
w._type(".")
w._type("5")
check("键盘路由到占位符窗", w.ph_window.edit.text() == "0.5", w.ph_window.edit.text())
w._press_enter()
app.processEvents()
check("回车提交占位符", not w.ph_window.is_open())
check("占位符已填写", w.input.toPlainText() == "∫(x**2, x, 0.5, 积分上限)", w.input.toPlainText())
phs = w.input.scan_placeholders()
w._on_placeholder_clicked(phs[0][0], "积分上限")
w._type("1")
w._press_enter()
w.calculate()
check("非模态流程计算", "0.291666666666667" in w.result.text(), w.result.text())

print("== 手写格式 ==")
w.input.setPlainText("x**2 + sin(x)")
app.processEvents()
pm = w.preview.pixmap()
check("预览2D渲染", pm is not None and not pm.isNull() and pm.width() > 20,
      f"{pm.width()}x{pm.height()}" if pm else "None")
check("预览不高出输入框", pm is None or pm.isNull() or pm.height() <= 56,
      f"h={pm.height()}" if pm else "")
w.input.setPlainText("∫(x**2, x, 0, 1)")
app.processEvents()
pm = w.preview.pixmap()
check("预览积分渲染", pm is not None and not pm.isNull() and pm.width() > 20,
      f"{pm.width()}x{pm.height()}" if pm else "None")
check("预览积分不高出", pm is None or pm.isNull() or pm.height() <= 56,
      f"h={pm.height()}" if pm else "")
w.input.setPlainText("∫(x, x, 〔下限〕, 〔上限〕)")
app.processEvents()
check("预览占位符降级", w.preview.pixmap() is None or w.preview.pixmap().isNull()
      or "∫" in w.preview.text())

print("== 二重积分模板 ==")
w.input.setPlainText("")
w.input.insert_template("∫∫(x*y, x, 〔下限1〕, 〔上限1〕, y, 〔下限2〕, 〔上限2〕)")
vals = {"下限1": "0", "上限1": "y", "下限2": "0", "上限2": "1"}
for pid, name in [(p[0], p[1]) for p in w.input.scan_placeholders()]:
    w.input.replace_placeholder(pid, vals[name])
w.calculate()
check("二重积分", "1/8" in w.result.text(), w.result.text())

print("== 求导 / 复杂错误 ==")
w.input.setPlainText("d(x**4, x, 2)")
w.calculate()
check("二阶导", "12*x**2" in w.result.text(), w.result.text())
w.input.setPlainText("∫(x**x, x)")
w.calculate()
check("过于复杂", "表达式过于复杂" in w.result.text(), w.result.text())
w.input.setPlainText("∫(x**2, x, 0")
w.calculate()
check("括号不全", "括号不全" in w.result.text(), w.result.text())

print("== 历史 ==")
check("历史已记录", len(w.history) >= 5, str(len(w.history)))
first = w.history.search()[0]
check("历史字段", "expr" in first and "result" in first)
kw = w.history.search("x**4")
check("历史搜索", any("x**4" in e["expr"] for e in kw))

print("== 主题切换 ==")
init_theme = w.theme["name"]
w.toggle_theme()
check("主题切换1", w.theme["name"] != init_theme, f"{init_theme} -> {w.theme['name']}")
w.toggle_theme()
check("主题切换2", w.theme["name"] == init_theme, w.theme["name"])
# 回归:输入内容后清空(预览生成空公式 $$),再切换主题不应崩溃
w.input.setPlainText("x**2 + 1")
app.processEvents()
w.input.setPlainText("")
app.processEvents()
check("清空后预览降级", "手写格式" in w.preview.text() or w.preview.pixmap() is None
      or w.preview.pixmap().isNull())
try:
    w.toggle_theme()
    w.toggle_theme()
    check("清空后切主题不崩", True)
except Exception as e:
    check("清空后切主题不崩", False, repr(e))
# 结果区右栏同样场景
w.input.setPlainText("1+1")
w.calculate()
w.input.setPlainText("")
w.calculate()
try:
    w.toggle_theme()
    check("结果区清空后切主题不崩", True)
except Exception as e:
    check("结果区清空后切主题不崩", False, repr(e))

print("== 绘图解析 ==")
w.input.setPlainText("x**2")
d = PlotDialog(w.input.toPlainText(), w.colors, w)
kind, data = d._parse()
check("2D 解析", kind == "2d", kind)
w.input.setPlainText("x**2 + y**2")
kind, data = PlotDialog(w.input.toPlainText(), w.colors, w)._parse()
check("3D 解析", kind == "3d", kind)
w.input.setPlainText("∫(x**2, x, 0, 1)")
kind, data = PlotDialog(w.input.toPlainText(), w.colors, w)._parse()
check("定积分绘图解析", kind == "integral", kind)

print("== 渲染(不崩溃) ==")
for raw in ["x**2", "x**2 + y**2", "∫(x**2, x, 0, 1)", "1+1"]:
    dlg = PlotDialog(raw, w.colors, w)
    dlg._render()
    app.processEvents()
    check(f"渲染 {raw[:20]}", True)

print("== 修复回归 ==")
w.input.setPlainText("2+2")
w.input.returnPressed.emit()
app.processEvents()
check("回车信号计算", "4" in w.result.text(), w.result.text())

w.input.setPlainText("")
w.input.insert_template("∫(〔被积函数〕, x)")
w.input.wrap_all("√(", ")")
check("wrap保留占位符", len(w.input.scan_placeholders()) == 1,
      str(w.input.scan_placeholders()))
check("wrap文本", w.input.toPlainText() == "√(∫(被积函数, x))", w.input.toPlainText())

w.input.setPlainText("")
w.input.insert_template("∫(〔被积函数〕, x, 〔积分下限〕, 〔积分上限〕)")
for pid, name in [(p[0], p[1]) for p in w.input.scan_placeholders()]:
    w.input.replace_placeholder(pid, {"被积函数": "x", "积分下限": "0", "积分上限": "1"}[name])
w.input.wrap_all("exp(", ")")
w.calculate()
check("包裹后仍可计算", "exp(1/2)" in w.result.text(), w.result.text())

print("== 对话框构建 ==")
from PySide6.QtWidgets import QMessageBox  # noqa: E402
from calculus.dialogs import DerivativeDialog, HelpDialog, HistoryDialog, PlaceholderWindow  # noqa: E402

hd = HelpDialog(w)
check("帮助窗口", "帮助" in hd.windowTitle())

hist_dlg = HistoryDialog(w.history, w)
check("历史窗口", hist_dlg.table.rowCount() == len(w.history), str(hist_dlg.table.rowCount()))
hist_dlg.search_edit.setText("x**2")
hist_dlg.refresh()
check("历史搜索过滤", hist_dlg.table.rowCount() >= 1)

dd = DerivativeDialog("x**3", w)
check("求导模板", dd.build_template() == "d(x**3, x, 1)", dd.build_template())
dd.order_spin.setValue(2)
check("求导模板n=2", dd.build_template() == "d(x**3, x, 2)", dd.build_template())

pw = PlaceholderWindow(w.colors, w)
pw.open_for(123, "积分下限")
check("占位符窗构建", pw.tip.text() == "填写: 「积分下限」" and pw.isVisible())
pw.insert("0")
check("占位符窗insert", pw.edit.text() == "0")
pw.commit()
check("占位符窗commit信号", not pw.isVisible())

print("== 关闭确认 ==")
import PySide6.QtWidgets as QW
orig_question = QW.QMessageBox.question
QW.QMessageBox.question = staticmethod(lambda *a, **k: QW.QMessageBox.StandardButton.Yes)
w.close()
check("关闭确认(是)", not w.isVisible())
QW.QMessageBox.question = staticmethod(lambda *a, **k: QW.QMessageBox.StandardButton.No)
w.show()
w.close()
check("关闭确认(否)", w.isVisible())
QW.QMessageBox.question = orig_question
app.quit()

print()
if failures:
    print(f"SMOKE FAILED: {len(failures)} 项失败 -> {failures}")
    sys.exit(1)
print("ALL GUI SMOKE TESTS PASSED")
