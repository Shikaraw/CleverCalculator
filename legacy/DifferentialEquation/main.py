"""微分方程求解器入口:CleverCalculator 多功能计算器的子项目(当前独立运行)。

用法:
    python main.py
"""

import sys

from PySide6.QtWidgets import QApplication

from differential_equation.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("微分方程求解器")
    app.setOrganizationName("CleverCalculator")
    win = MainWindow(app)
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
