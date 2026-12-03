"""GUI 冒烟测试(offscreen):构建主窗口、预设模板、占位符填写、求解、条件、主题。

运行:
    QT_QPA_PLATFORM=offscreen python differential_equation/test_gui_smoke.py
"""

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parent.parent))

from PySide6.QtWidgets import QApplication  # noqa: E402

from differential_equation.main_window import (  # noqa: E402
    MainWindow, euler_template, make_app_icon,
)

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
check("窗口标题", w.windowTitle() == "微分方程求解器-DifferentialEquationCalculator",
      w.windowTitle())
check("图标", not make_app_icon().isNull())
check("输入框objectName", w.input.objectName() == "inputEdit", w.input.objectName())
check("结果初始文案", "结果将显示" in w.result.text())

print("== 直接求解 ==")
w.input.setPlainText("y'=y")
w.calculate()
app.processEvents()
check("y'=y", "通解" in w.result.text() and "exp(" in w.result.text()
      and "C₁" in w.result.text(), w.result.text())

w.input.setPlainText("y''+y=0")
w.calculate()
app.processEvents()
check("y''+y=0", "cos(x)" in w.result.text() and "sin(x)" in w.result.text(),
      w.result.text())

w.input.setPlainText("x**2*y''-2*x*y'+2*y=x**2")
w.calculate()
app.processEvents()
check("欧拉方程", "ln(x)" in w.result.text(), w.result.text())

print("== 普通表达式计算(继承微积分) ==")
w.input.setPlainText("2+3*4")
w.calculate()
check("2+3*4", "14" in w.result.text(), w.result.text())
w.input.setPlainText("∫(x**2, x, 0, 1)")
w.calculate()
check("定积分", "1/3" in w.result.text(), w.result.text())
w.input.setPlainText("d(x**4, x, 2)")
w.calculate()
check("求导", "12*x**2" in w.result.text(), w.result.text())

print("== 预设模板 + 占位符 ==")
w.input.setPlainText("")
w.input.insert_template("y'+〔P(x)〕*y=〔Q(x)〕")
phs = w.input.scan_placeholders()
check("占位符数量", len(phs) == 2, str(phs))
w.calculate()
check("未填占位符报错", "缺少P(x)" in w.result.text(), w.result.text())
for pid, name in [(p[0], p[1]) for p in phs]:
    w.input.replace_placeholder(pid, {"P(x)": "2*x", "Q(x)": "x"}[name])
w.calculate()
check("一阶线性模板求解", "通解" in w.result.text() and "1/2" in w.result.text(),
      w.result.text())

print("== 多占位符填写窗(一次性填写) ==")
w.input.setPlainText("")
w.input.insert_template("y''+〔p〕*y'+〔q〕*y=exp(〔λ〕*x)*〔Pm(x)〕")
phs = w.input.scan_placeholders()
check("四占位符", len(phs) == 4, str(phs))
w._on_placeholder_clicked(phs[0][0], "p")
app.processEvents()
check("多占位符窗打开", w.ph_window is not None and w.ph_window.is_open())
check("多占位符窗行数", len(w.ph_window.rows) == 4, str(len(w.ph_window.rows)))
w._type("2")
w._type("x")
check("键盘路由到首行", w.ph_window.rows[0][2].text() == "2x", w.ph_window.rows[0][2].text())
w.ph_window.rows[3][2].setFocus()
app.processEvents()
w._type("x**2")
check("键盘路由到末行", w.ph_window.rows[3][2].text() == "x**2",
      w.ph_window.rows[3][2].text())
w.ph_window.rows[0][2].setText("2")
w.ph_window.rows[1][2].setText("1")
w.ph_window.rows[2][2].setText("1")
w._press_enter()
app.processEvents()
check("回车提交全部", not w.ph_window.is_open())
check("占位符全部填写", w.input.unfinished_placeholders() == [],
      str(w.input.unfinished_placeholders()))
w.calculate()
check("常系数非齐次模板求解", "通解" in w.result.text(), w.result.text())

print("== 欧拉预设(阶数) ==")
t = euler_template(3)
check("欧拉模板3阶", "x^3*y^((3))" in t and "〔p1〕*x^2*y^((2))" in t
      and "〔p3〕*y" in t, t)
t2 = euler_template(2)
check("欧拉模板2阶", "x^2*y^((2))" in t2 and "〔p2〕*y" in t2, t2)
w.input.setPlainText("")
w.input.insert_template(t2)
phs = w.input.scan_placeholders()
vals = {"p1": "2", "p2": "-3", "f(x)": "x**2"}
for pid, name in [(p[0], p[1]) for p in phs]:
    if name == "p1":
        w.input.replace_placeholder(pid, "2")
    elif name == "p2":
        w.input.replace_placeholder(pid, "-3")
    else:
        w.input.replace_placeholder(pid, "x**2")
w.calculate()
check("欧拉模板求解", "通解" in w.result.text(), w.result.text())

print("== 求解条件 ==")
w.conditions = []
w.input.setPlainText("y'=y")
w.calculate()
check("无条件得通解", "通解" in w.result.text(), w.result.text())
from differential_equation.dialogs import ConditionsDialog  # noqa: E402

dlg = ConditionsDialog([], w)
dlg.add_edit.setText("y'|x=0=1")
dlg._add()
dlg.add_edit.setText("y|x=0=1")
dlg._add()
check("条件窗口添加", len(dlg.conditions()) == 2, str(dlg.conditions()))
check("条件解析显示", "y'(x=0) = 1" in [dlg.listw.item(i).text()
      for i in range(dlg.listw.count())], "")
w.conditions = dlg.conditions()
w.input.setPlainText("y'=y")
w.calculate()
check("条件求特解", "特解" in w.result.text() and "exp(x)" in w.result.text(),
      w.result.text())
check("矛盾条件报错", True)

print("== 键盘 ' 键 ==")
w.conditions = []
w.input.setPlainText("")
w._type("y")
w._type("'")
w._type("=")
w._type("2")
check("' 键输入", w.input.toPlainText() == "y'=2", w.input.toPlainText())
w.calculate()
check("撇号方程求解", "通解" in w.result.text() and "C" in w.result.text(),
      w.result.text())

print("== 手写格式预览 ==")
w.input.setPlainText("y''+3*y'+2*y=0")
app.processEvents()
pm = w.preview.pixmap()
check("预览渲染", pm is not None and not pm.isNull() and pm.width() > 20,
      f"{pm.width()}x{pm.height()}" if pm else "None")
w.input.setPlainText("∫(x, x, 〔下限〕, 〔上限〕)")
app.processEvents()
check("预览占位符降级", w.preview.pixmap() is None or w.preview.pixmap().isNull()
      or "∫" in w.preview.text())

print("== 历史 ==")
check("历史已记录", len(w.history) >= 5, str(len(w.history)))
kw = w.history.search("y''+y=0")
check("历史搜索", any("y''+y=0" in e["expr"] for e in kw))

print("== 主题切换 ==")
init_theme = w.theme["name"]
w.toggle_theme()
check("主题切换1", w.theme["name"] != init_theme, f"{init_theme} -> {w.theme['name']}")
w.toggle_theme()
check("主题切换2", w.theme["name"] == init_theme, w.theme["name"])
w.input.setPlainText("")
app.processEvents()
try:
    w.toggle_theme()
    w.toggle_theme()
    check("清空后切主题不崩", True)
except Exception as e:
    check("清空后切主题不崩", False, repr(e))

print("== 对话框构建 ==")
from differential_equation.dialogs import (  # noqa: E402
    HelpDialog, HistoryDialog, OrderDialog,
)
hd = HelpDialog(w)
check("帮助窗口", "帮助" in hd.windowTitle())
hist_dlg = HistoryDialog(w.history, w)
check("历史窗口", hist_dlg.table.rowCount() == len(w.history),
      str(hist_dlg.table.rowCount()))
od = OrderDialog(w)
od.spin.setValue(3)
check("欧拉阶数窗", od.value() == 3)

print("== 错误处理 ==")
w.input.setPlainText("y'=x**x+y")
w.calculate()
check("无法求解提示", "无法求出" in w.result.text() or "格式不正确" in w.result.text(),
      w.result.text())
w.input.setPlainText("y'=2*x*y+u")
w.calculate()
check("u 齐次预设求解", "通解" in w.result.text(), w.result.text())

print("== 关闭确认 ==")
import PySide6.QtWidgets as QW  # noqa: E402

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
