"""CleverCalculator 统一入口:微积分 / 矩阵 / 微分方程三合一计算器。

用法:
    python main.py

数据(历史记录)默认保存在项目 data/hiscal.json;
若该目录不可写,则自动改用用户数据目录(可用 CLEVERCALC_DATA_DIR 覆盖)。
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile

from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import QApplication

from clevercalc import __app_name__, __app_title__, __version__
from clevercalc.ui.main_window import MainWindow


def _run_self_test(window) -> int:
    """打包后的深度自检:引擎、手写渲染、矩阵、ODE、绘图都走一遍。"""
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    try:
        calc = window.pages["calculus"]
        window.switch_module("calculus")
        calc.input.setPlainText("∫(x**2, x, 0, 1)")
        calc.compute_now()
        app.processEvents()
        assert "1/3" in calc.result.text.toPlainText(), calc.result.text.toPlainText()
        calc.result.math.flush()
        assert calc.result.math.has_pixmap(), "mathtex did not render"

        matrix = window.pages["matrix"]
        window.switch_module("matrix")
        matrix.input.setPlainText("[[1, 2], [3, 4]]")
        matrix.compute_now()
        matrix.run_expression_now("inverse([[1, 2], [3, 4]])")
        app.processEvents()
        assert "-2" in matrix.result.text.toPlainText(), matrix.result.text.toPlainText()

        ode = window.pages["ode"]
        window.switch_module("ode")
        ode.input.setPlainText("y''+3*y'+2*y=0")
        ode.compute_now()
        app.processEvents()
        assert "exp" in ode.result.text.toPlainText(), ode.result.text.toPlainText()

        from clevercalc.core.updater import is_newer
        assert is_newer("0.2.0", "0.1.0"), "version comparison failed"
        if os.environ.get("CLEVERCALC_SELF_TEST_UPDATE") == "1":
            # CI 可显式打开网络自检,避免离线构建时误报失败
            from clevercalc.core.updater import fetch_update_info
            assert fetch_update_info(timeout=10).version, "update fetch failed"

        from clevercalc.ui.plotter import PlotDialog
        plot = PlotDialog("x**2", window.theme.colors, window)
        plot.render()
        assert len(plot.figure.axes) == 1, "plot axes missing"
        plot.close()
        return 0
    except Exception:  # noqa: BLE001
        import traceback
        from pathlib import Path
        log = Path(tempfile.gettempdir()) / "CleverCalculator-selftest.log"
        log.write_text(traceback.format_exc(), encoding="utf-8")
        return 1
    finally:
        window._skip_close_confirm = True
        window.close()
        app.processEvents()


def main() -> int:
    # 高 DPI:125% / 150% 缩放下保持布局清晰(PySide6 6.x 默认已启用缩放)
    try:
        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    except Exception:  # noqa: BLE001 - 老版本 Qt 没有该接口
        pass

    smoke = "--smoke-test" in sys.argv
    self_test = "--self-test" in sys.argv
    app = QApplication(sys.argv)
    app.setApplicationName(__app_name__)
    app.setApplicationDisplayName(__app_title__)
    app.setOrganizationName("CleverCalculator")
    app.setApplicationVersion(__version__)
    # Fusion 风格让 QSS 在三套主题下表现一致(原生 Windows 风格会忽略部分样式)
    app.setStyle("Fusion")
    app.setFont(QFont("Microsoft YaHei UI", 10))

    settings = QSettings("CleverCalculator", "CleverCalculator")
    history_path = None
    temp_dir = None
    if smoke or self_test:
        # 自检使用临时 QSettings/历史,不碰用户真实配置和数据
        temp_dir = tempfile.mkdtemp(prefix="clevercalc-selftest-")
        settings = QSettings(os.path.join(temp_dir, "settings.ini"),
                             QSettings.Format.IniFormat)
        history_path = os.path.join(temp_dir, "hiscal.json")
    window = MainWindow(app, settings, history_path=history_path)
    window.show()
    if self_test:
        code = _run_self_test(window)
        shutil.rmtree(temp_dir, ignore_errors=True)
        return code
    if smoke:
        window._skip_close_confirm = True
        # 走正常 closeEvent,让三个页面 dispose/结束后台线程
        QTimer.singleShot(1200, window.close)
    code = app.exec()
    if temp_dir:
        shutil.rmtree(temp_dir, ignore_errors=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
