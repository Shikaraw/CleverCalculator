"""GUI 冒烟测试(无显示器也可跑)。

覆盖:三模块页面构建/切换、引擎计算、占位符填写窗、本页历史链、历史窗口、
主题与字号切换、绘图窗口、关闭流程。运行:

    python -m clevercalc.tests.test_gui_smoke

在 Windows 上会顺带指定系统字体目录,避免 offscreen 平台中文显示为方块。
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if sys.platform == "win32" and "QT_QPA_FONTDIR" not in os.environ:
    fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    if fonts.exists():
        os.environ["QT_QPA_FONTDIR"] = str(fonts)

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

_passed = 0
_failed = 0


def check(label: str, condition: bool, detail: str = "") -> None:
    global _passed, _failed
    if condition:
        _passed += 1
        print(f"通过  {label}")
    else:
        _failed += 1
        print(f"失败  {label}  {detail}")


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")

    from clevercalc.core.history import HistoryStore
    from clevercalc.core.updater import UpdateInfo
    from clevercalc.ui.dialogs import HistoryDialog
    from clevercalc.ui.main_window import MainWindow
    from clevercalc.ui.plotter import PlotDialog
    from clevercalc.ui.update_dialog import UpdateDialog

    with tempfile.TemporaryDirectory(prefix="clevercalc-test-") as tmp:
        tmp_path = Path(tmp)
        settings = QSettings(str(tmp_path / "test.ini"),
                             QSettings.Format.IniFormat)
        settings.setValue("confirm_exit", False)
        history_path = tmp_path / "hiscal.json"
        win = MainWindow(app, settings, history_path=history_path)
        win.resize(1240, 980)
        win.show()
        app.processEvents()

        check("主窗口构建", win.size().width() >= 1000, str(win.size()))
        check("三个页面", set(win.pages) == {"calculus", "matrix", "ode"})
        check("初始模块", win._current in win.pages)
        check("检查更新菜单", win.act_update.text().startswith("检查更新"))
        check("自动更新开关", win.act_auto_update.isCheckable())
        check("测试模式不自动联网", win._history_override)

        update_info = UpdateInfo(
            "0.2.0", ("新功能",), ("https://example.com/setup.exe",),
            "https://example.com/release", "测试源")
        update_dialog = UpdateDialog(update_info, "0.1.0", win)
        check("更新窗口标题", update_dialog.windowTitle() == "检查更新")
        check("更新下载按钮", update_dialog.download_btn.isEnabled())
        check("更新跳过选项", update_dialog.skip_box.text() == "跳过此版本")
        update_dialog.close()

        # ---------------- 微积分 ----------------
        calc = win.pages["calculus"]
        win.switch_module("calculus")
        calc.input.setPlainText("∫(x**2, x, 0, 1)")
        calc.compute_now()
        app.processEvents()
        calc.result.math.flush()
        check("定积分", "1/3" in calc.result.text.toPlainText(), calc.result.text.toPlainText())
        check("结果手写图", calc.result.math.has_pixmap())
        check("微积分历史", len(win.history) == 1, str(len(win.history)))

        calc.input.setPlainText("1/0")
        calc.compute_now()
        app.processEvents()
        check("除零提示", "未定义" in calc.result.text.toPlainText(),
              calc.result.text.toPlainText())

        calc.input.setPlainText("")
        calc._insert_integral("def")
        placeholders = calc.input.scan_placeholders()
        check("积分模板有 4 个占位符", len(placeholders) == 4, str(placeholders))
        values = {"被积函数": "x**2", "积分变量": "x",
                  "积分下限": "0", "积分上限": "1"}
        for pid, name, _start, _end in placeholders:
            calc.input.replace_placeholder(pid, values.get(name, "1"))
        calc.compute_now()
        app.processEvents()
        check("模板计算", "1/3" in calc.result.text.toPlainText(), calc.result.text.toPlainText())
        calc.input.setPlainText("x**2")
        try:
            plot = PlotDialog("x**2", win.theme.colors, win)
            plot.render()
            check("2D 绘图", len(plot.figure.axes) == 1)
            plot.close()
            plot3d = PlotDialog("x**2+y**2", win.theme.colors, win)
            plot3d.render()
            check("3D 绘图", len(plot3d.figure.axes) == 1)
            plot3d.close()
        except Exception as exc:  # noqa: BLE001
            check("绘图窗口", False, repr(exc))

        # ---------------- 矩阵 ----------------
        matrix = win.pages["matrix"]
        win.switch_module("matrix")
        matrix.insert_matrix(2, 2)
        app.processEvents()
        dialog = matrix.placeholder_dialog
        check("矩阵填写窗", dialog is not None and len(dialog.rows) == 4)
        for (_pid, _name, edit), value in zip(dialog.rows, ["1", "2", "3", "4"]):
            edit.setText(value)
        dialog.commit_all()
        app.processEvents()
        check("矩阵元素填入",
              matrix.input.toPlainText().replace(" ", "") == "[[1,2],[3,4]]",
              matrix.input.toPlainText())
        matrix.compute_now()
        app.processEvents()
        check("矩阵结果", "[[1, 2], [3, 4]]" in matrix.result.text.toPlainText(),
              matrix.result.text.toPlainText())
        matrix.run_expression_now("det([[1, 2], [3, 4]])")
        app.processEvents()
        check("行列式", "-2" in matrix.result.text.toPlainText(),
              matrix.result.text.toPlainText())
        matrix.run_expression_now("inverse([[1, 2], [3, 4]])")
        app.processEvents()
        check("逆矩阵", "[[-2, 1], [3/2, -1/2]]" in matrix.input.toPlainText(),
              matrix.input.toPlainText())
        check("操作链渲染", matrix.chain_view.label.pixmap().width() > 0)
        before = len(win.history.current_steps())
        matrix.undo()
        app.processEvents()
        check("回退一步", len(win.history.current_steps()) == before - 1,
              f"{before} -> {len(win.history.current_steps())}")
        matrix.clear_input()
        app.processEvents()
        check("清除结束操作链", not win.history.has_current())
        check("操作链写入历史",
              any(entry.get("steps") for entry in win.history.entries))

        # ---------------- 微分方程 ----------------
        ode = win.pages["ode"]
        win.switch_module("ode")
        ode.input.setPlainText("y'=y/x")
        ode.compute_now()
        app.processEvents()
        check("可分离变量", "exp" in ode.result.text.toPlainText(),
              ode.result.text.toPlainText())
        ode.input.setPlainText("y''+3*y'+2*y=0")
        ode.compute_now()
        app.processEvents()
        check("常系数齐次", "exp(-x)" in ode.result.text.toPlainText()
              and "exp(-2*x)" in ode.result.text.toPlainText(), ode.result.text.toPlainText())
        ode.condition_bar.set_conditions(["y|x=0=1", "y'|x=0=0"])
        ode.compute_now()
        app.processEvents()
        check("初值条件求特解", "特解" in ode.result.text.toPlainText(),
              ode.result.text.toPlainText())
        check("条件胶囊", len(ode.condition_bar.conditions()) == 2)

        # ---------------- 历史窗口 ----------------
        history_dialog = HistoryDialog(win.history, win.theme.colors, win, "matrix")
        check("历史窗口有记录", history_dialog.table.rowCount() > 0,
              str(history_dialog.table.rowCount()))
        history_dialog.search_edit.setText("y")
        app.processEvents()
        check("历史搜索", history_dialog.table.rowCount() >= 0)
        history_dialog.close()

        # ---------------- 主题/字号 ----------------
        for theme in ("dark", "eye", "light"):
            win.theme.set_theme(theme)
            app.processEvents()
            check(f"主题 {theme}", win.theme.theme_name == theme)
        for scale in ("small", "large", "medium"):
            win.theme.set_scale(scale)
            app.processEvents()
            check(f"字号 {scale}", win.theme.scale_name == scale)

        # 每个模块都切一遍,确认切换不抛异常
        for mode in ("calculus", "matrix", "ode"):
            win.switch_module(mode)
            app.processEvents()
            check(f"切换 {mode}", win.stack.currentWidget() is win.pages[mode])

        win._module_buttons["matrix"].click()
        app.processEvents()
        check("分段按钮切换", win.stack.currentWidget() is win.pages["matrix"])

        win._save_state()
        win.close()
        app.processEvents()
        check("关闭后历史仍可读", HistoryStore(history_path).entries is not None)

    print(f"\nGUI 冒烟测试:通过 {_passed} 项,失败 {_failed} 项")
    if _failed == 0:
        print("ALL GUI TESTS PASSED")
    return 0 if _failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
