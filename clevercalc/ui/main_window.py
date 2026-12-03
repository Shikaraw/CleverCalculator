"""统一主窗口:标题栏 / 模块切换 / 菜单 / 状态栏 / 主题与字号。

三个子项目原本各有 top-level MainWindow(560 / 840 / 630 行)与各自的菜单、
工具栏、关闭确认。合并后:
- 菜单只保留一份,模块专属项(绘图/求导/条件)按当前页面自动启用;
- 顶部用分段按钮在微积分 / 矩阵 / 微分方程之间切换(Ctrl+1/2/3),
  窗口标题、强调色、状态栏同步变化,每个模块保留自己的输入与结果;
- 主题(白天/夜间/护眼)与字号统一管理并持久化;
- 关闭确认可勾选"不再询问",避免每次退出都被打断;
- 窗口大小/位置/上次模块记住。
"""

from __future__ import annotations

import os
import time
from pathlib import Path

from PySide6.QtCore import QSettings, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QActionGroup, QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QFrame, QHBoxLayout, QLabel,
    QMainWindow, QMessageBox, QPushButton, QStackedWidget,
    QStatusBar, QVBoxLayout, QWidget,
)

from .. import __version__
from ..core.history import HistoryStore
from ..core.updater import is_newer
from .async_runner import TaskRunner
from .context import AppContext
from .dialogs import AboutDialog, HelpDialog, HistoryDialog
from .icons import app_icon, module_icon
from .pages.calculus import CalculusPage
from .pages.matrix import MatrixPage
from .pages.ode import OdePage
from .theme import MODULE_LABELS, PALETTES, SCALE_LABELS, ThemeManager
from .update_check import UpdateSignals, start_update_check
from .update_dialog import UpdateDialog

MODULE_KEYS = ["calculus", "matrix", "ode"]
PAGE_CLASSES = {
    "calculus": CalculusPage,
    "matrix": MatrixPage,
    "ode": OdePage,
}


class MainWindow(QMainWindow):
    def __init__(self, app: QApplication, settings: QSettings | None = None,
                 history_path: Path | str | None = None):
        super().__init__()
        self.app = app
        self.settings = settings or QSettings("CleverCalculator", "CleverCalculator")

        theme_name = str(self.settings.value("theme", "light"))
        module = str(self.settings.value("module", "calculus"))
        scale = str(self.settings.value("font_scale", "medium"))
        self.theme = ThemeManager(app, self.settings, theme_name, module, scale)
        self._history_override = history_path is not None
        self.history = HistoryStore(history_path)
        self._migrate_history()
        self.runner = TaskRunner(self)
        self.ctx = AppContext(app, self.settings, self.history, self.theme, self.runner)
        self._update_checking = False
        self._update_manual = False
        self._update_signals: UpdateSignals | None = None
        self._update_thread = None

        self.pages: dict[str, QWidget] = {}
        self._current = module if module in MODULE_KEYS else "calculus"
        self._module_buttons: dict[str, QPushButton] = {}

        self._build_ui()
        self._build_menu()
        self._connect_signals()
        self._restore_geometry()
        self.setWindowIcon(app_icon())
        self.switch_module(self._current, initial=True)
        self._refresh_chrome()
        self.statusBar().showMessage("就绪 · 输入表达式后按 Enter 计算", 4000)
        # 启动后延迟检查,避免和首次布局/绘图抢资源
        QTimer.singleShot(2200, self._auto_check_updates)

    # ============================================================== 界面

    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("central")
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._build_header())

        self.stack = QStackedWidget()
        self.stack.setContentsMargins(0, 0, 0, 0)
        for key in MODULE_KEYS:
            page = PAGE_CLASSES[key](self.ctx)
            page.statusMessage.connect(self._on_page_status)
            page.busyChanged.connect(self._on_busy_changed)
            page.historyChanged.connect(self._on_history_changed)
            self.pages[key] = page
            self.stack.addWidget(page)
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(central)

        status = QStatusBar()
        status.setSizeGripEnabled(True)
        self.setStatusBar(status)
        self._busy_label = QLabel("")
        self._busy_label.setObjectName("busyLabel")
        self._busy_label.hide()
        self._module_label = QLabel("")
        self._module_label.setObjectName("hintLabel")
        self._history_label = QLabel("")
        self._history_label.setObjectName("hintLabel")
        self._theme_label = QLabel("")
        self._theme_label.setObjectName("hintLabel")
        status.addPermanentWidget(self._busy_label)
        status.addPermanentWidget(self._module_label)
        status.addPermanentWidget(self._history_label)
        status.addPermanentWidget(self._theme_label)
        self._update_history_label()

    def _build_header(self) -> QWidget:
        header = QFrame()
        header.setObjectName("header")
        header.setFixedHeight(62)
        row = QHBoxLayout(header)
        row.setContentsMargins(16, 9, 16, 9)
        row.setSpacing(12)

        brand_icon = QLabel()
        brand_icon.setPixmap(app_icon().pixmap(32, 32))
        brand_icon.setFixedSize(32, 32)
        row.addWidget(brand_icon)
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        title = QLabel("CleverCalculator")
        title.setObjectName("appTitle")
        subtitle = QLabel("微积分 · 矩阵 · 微分方程")
        subtitle.setObjectName("appSubtitle")
        brand_text.addWidget(title)
        brand_text.addWidget(subtitle)
        row.addLayout(brand_text)
        row.addSpacing(10)

        self._module_group = QButtonGroup(self)
        self._module_group.setExclusive(True)
        for index, key in enumerate(MODULE_KEYS):
            button = QPushButton(MODULE_LABELS[key])
            button.setObjectName("segBtn")
            button.setCheckable(True)
            button.setMinimumHeight(34)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setIconSize(QSize(18, 18))
            button.setToolTip(f"{MODULE_LABELS[key]}(Ctrl+{index + 1})")
            self._module_group.addButton(button, index)
            row.addWidget(button)
            self._module_buttons[key] = button
        self._module_group.idClicked.connect(
            lambda index: self.switch_module(MODULE_KEYS[index]))

        row.addStretch(1)
        self._font_button = QPushButton("Aa")
        self._font_button.setObjectName("iconBtn")
        self._font_button.setToolTip("调整界面字号")
        self._font_button.setCursor(Qt.CursorShape.PointingHandCursor)
        row.addWidget(self._font_button)

        self._theme_button = QPushButton("🌙 夜间")
        self._theme_button.setObjectName("iconBtn")
        self._theme_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._theme_button.clicked.connect(self.theme.cycle_theme)
        row.addWidget(self._theme_button)

        help_button = QPushButton("?")
        help_button.setObjectName("iconBtn")
        help_button.setToolTip("使用帮助 (F1)")
        help_button.setCursor(Qt.CursorShape.PointingHandCursor)
        help_button.setMinimumWidth(32)
        help_button.clicked.connect(self.open_help)
        row.addWidget(help_button)
        return header

    # ============================================================== 菜单

    def _build_menu(self) -> None:
        bar = self.menuBar()
        self._scale_actions: dict[str, QAction] = {}

        file_menu = bar.addMenu("文件(&F)")
        self.act_clear = QAction("清空当前输入(&L)", self)
        self.act_clear.setShortcut("Ctrl+L")
        self.act_clear.triggered.connect(self._clear_current)
        file_menu.addAction(self.act_clear)
        self.act_history = QAction("历史记录(&H)…", self)
        self.act_history.setShortcut("Ctrl+H")
        self.act_history.triggered.connect(self.open_history)
        file_menu.addAction(self.act_history)
        self.act_copy = QAction("复制结果(&C)", self)
        self.act_copy.setShortcut("Ctrl+Shift+C")
        self.act_copy.triggered.connect(self._copy_result)
        file_menu.addAction(self.act_copy)
        file_menu.addSeparator()
        self.act_confirm_exit = QAction("退出时确认", self)
        self.act_confirm_exit.setCheckable(True)
        try:
            self.act_confirm_exit.setChecked(
                bool(self.settings.value("confirm_exit", True, type=bool)))
        except TypeError:
            self.act_confirm_exit.setChecked(True)
        self.act_confirm_exit.toggled.connect(
            lambda checked: self.settings.setValue("confirm_exit", bool(checked)))
        file_menu.addAction(self.act_confirm_exit)
        file_menu.addSeparator()
        quit_action = QAction("退出(&X)", self)
        quit_action.setShortcut("Ctrl+Q")
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        tool_menu = bar.addMenu("工具(&T)")
        self.act_calculate = QAction("计算(&Enter)", self)
        self.act_calculate.setShortcut("F5")
        self.act_calculate.triggered.connect(self._calculate_current)
        tool_menu.addAction(self.act_calculate)
        self.act_plot = QAction("绘图(&P)…", self)
        self.act_plot.setShortcut("Ctrl+P")
        self.act_plot.triggered.connect(self._plot_current)
        tool_menu.addAction(self.act_plot)
        self.act_derivative = QAction("求导设置(&D)…", self)
        self.act_derivative.setShortcut("Ctrl+D")
        self.act_derivative.triggered.connect(self._derivative_current)
        tool_menu.addAction(self.act_derivative)
        self.act_conditions = QAction("求解条件(&E)…", self)
        self.act_conditions.setShortcut("Ctrl+E")
        self.act_conditions.triggered.connect(self._conditions_current)
        tool_menu.addAction(self.act_conditions)

        module_menu = bar.addMenu("模块(&M)")
        module_group = QActionGroup(self)
        module_group.setExclusive(True)
        self._module_actions: dict[str, QAction] = {}
        for index, key in enumerate(MODULE_KEYS):
            action = QAction(MODULE_LABELS[key], self)
            action.setCheckable(True)
            action.setShortcut(f"Ctrl+{index + 1}")
            action.triggered.connect(
                lambda _=False, k=key: self.switch_module(k))
            module_group.addAction(action)
            module_menu.addAction(action)
            self._module_actions[key] = action

        view_menu = bar.addMenu("视图(&V)")
        theme_menu = view_menu.addMenu("主题")
        theme_group = QActionGroup(self)
        theme_group.setExclusive(True)
        self._theme_actions: dict[str, QAction] = {}
        for key, palette in PALETTES.items():
            action = QAction(palette["label"], self)
            action.setCheckable(True)
            action.triggered.connect(lambda _=False, k=key: self.theme.set_theme(k))
            theme_group.addAction(action)
            theme_menu.addAction(action)
            self._theme_actions[key] = action
        cycle = QAction("切换下一个主题", self)
        cycle.setShortcut("Ctrl+T")
        cycle.triggered.connect(self.theme.cycle_theme)
        view_menu.addAction(cycle)
        view_menu.addSeparator()
        scale_menu = view_menu.addMenu("字号")
        self._scale_group = QActionGroup(self)
        self._scale_group.setExclusive(True)
        for key, label in SCALE_LABELS.items():
            action = QAction(f"字号 {label}", self)
            action.setCheckable(True)
            action.triggered.connect(lambda _=False, k=key: self.theme.set_scale(k))
            self._scale_group.addAction(action)
            scale_menu.addAction(action)
            self._scale_actions[key] = action
        self._font_button.setMenu(scale_menu)

        help_menu = bar.addMenu("帮助(&H)")
        self.act_update = QAction("检查更新(&U)…", self)
        self.act_update.triggered.connect(lambda: self.check_updates(manual=True))
        help_menu.addAction(self.act_update)
        self.act_auto_update = QAction("启动时检查更新", self)
        self.act_auto_update.setCheckable(True)
        try:
            self.act_auto_update.setChecked(
                bool(self.settings.value("update/auto_check", True, type=bool)))
        except TypeError:
            self.act_auto_update.setChecked(True)
        self.act_auto_update.toggled.connect(
            lambda checked: self.settings.setValue(
                "update/auto_check", bool(checked)))
        help_menu.addAction(self.act_auto_update)
        help_menu.addSeparator()
        help_action = QAction("使用帮助(&F1)", self)
        help_action.setShortcut("F1")
        help_action.triggered.connect(self.open_help)
        help_menu.addAction(help_action)
        about_action = QAction("关于(&A)", self)
        about_action.triggered.connect(self._open_about)
        help_menu.addAction(about_action)

    # ============================================================== 信号

    def _connect_signals(self) -> None:
        self.theme.changed.connect(self._refresh_chrome)

    # ============================================================== 模块

    def active_page(self):
        return self.pages.get(self._current)

    def switch_module(self, mode: str, initial: bool = False) -> None:
        if mode not in self.pages:
            return
        page = self.pages[mode]
        if mode != self._current:
            for key, other in self.pages.items():
                if key != mode and other.placeholder_open():
                    other.placeholder_dialog.hide()
            self._current = mode
            if not initial:
                self.theme.set_module(mode)
            self.stack.setCurrentWidget(page)
            self.settings.setValue("module", mode)
            self.setWindowTitle(f"CleverCalculator · {MODULE_LABELS[mode]}")

        self.stack.setCurrentWidget(page)
        self._module_buttons[mode].setChecked(True)
        self._module_actions[mode].setChecked(True)
        self._update_page_actions()
        self._refresh_chrome()
        page.focus_input()
        self.statusBar().showMessage(f"已切换到{MODULE_LABELS[mode]}", 2500)
        if initial:
            self.setWindowTitle(f"CleverCalculator · {MODULE_LABELS[mode]}")

    def _update_page_actions(self) -> None:
        page = self.active_page()
        state = page.menu_state() if page is not None else {}
        self.act_plot.setEnabled(bool(state.get("plot")))
        self.act_derivative.setEnabled(bool(state.get("derivative")))
        self.act_conditions.setEnabled(bool(state.get("conditions")))

    # ============================================================== 外观

    def _refresh_chrome(self) -> None:
        dark = self.theme.is_dark()
        for key, button in self._module_buttons.items():
            button.setIcon(module_icon(key, dark))
        for key, action in self._theme_actions.items():
            action.setChecked(key == self.theme.theme_name)
        self._scale_actions[self.theme.scale_name].setChecked(True)

        order = list(PALETTES)
        next_key = order[(order.index(self.theme.theme_name) + 1) % len(order)]
        icons = {"light": "☀", "dark": "🌙", "eye": "🌿"}
        current = PALETTES[self.theme.theme_name]
        self._theme_button.setText(f"{icons[self.theme.theme_name]} {current['label']}")
        self._theme_button.setToolTip(
            f"当前:{current['label']} · "
            f"点击切换到{PALETTES[next_key]['label']}")
        self._module_label.setText(f"模块:{MODULE_LABELS[self._current]}")
        self._theme_label.setText(
            f"主题:{PALETTES[self.theme.theme_name]['label']} · "
            f"字号:{SCALE_LABELS[self.theme.scale_name]}")
        self._update_history_label()
        self._update_page_actions()

    def _update_history_label(self) -> None:
        self._history_label.setText(f"历史 {len(self.history)} 条")

    def _on_history_changed(self) -> None:
        self._update_history_label()

    def _on_busy_changed(self, busy: bool) -> None:
        self._busy_label.setText("计算中…" if busy else "")
        self._busy_label.setVisible(busy)
        if busy:
            self.statusBar().showMessage("计算中…")

    def _on_page_status(self, message: str) -> None:
        self.statusBar().showMessage(message, 8000)

    # ============================================================== 动作

    def _calculate_current(self) -> None:
        page = self.active_page()
        if page is not None:
            page.calculate()

    def _clear_current(self) -> None:
        page = self.active_page()
        if page is not None:
            page.clear_input()

    def _copy_result(self) -> None:
        page = self.active_page()
        if page is not None:
            page.result.copy()

    def _plot_current(self) -> None:
        page = self.active_page()
        if page is not None and hasattr(page, "open_plot"):
            page.open_plot()

    def _derivative_current(self) -> None:
        page = self.active_page()
        if page is not None and hasattr(page, "open_derivative"):
            page.open_derivative()

    def _conditions_current(self) -> None:
        page = self.active_page()
        if page is not None and hasattr(page, "open_conditions"):
            page.open_conditions()

    # ============================================================== 历史

    def open_history(self) -> None:
        dialog = HistoryDialog(self.history, self.theme.colors, self, "all")
        dialog.fillRequested.connect(self._history_fill)
        dialog.recalcRequested.connect(self._history_recalc)
        dialog.exec()
        self._update_history_label()
        page = self.active_page()
        if page is not None:
            page.focus_input()

    def _history_fill(self, text: str, mode: str) -> None:
        self._prepare_history_target(text, mode, recalc=False)

    def _history_recalc(self, text: str, mode: str) -> None:
        self._prepare_history_target(text, mode, recalc=True)

    def _prepare_history_target(self, text: str, mode: str, recalc: bool) -> None:
        if mode in self.pages:
            self.switch_module(mode)
        page = self.active_page()
        if page is None:
            return
        page.input.setPlainText(text)
        page.update_preview()
        page.focus_input()
        if recalc:
            page.calculate()
        else:
            self.statusBar().showMessage("已回填到输入框", 4000)

    # ============================================================== 帮助/关于

    def open_help(self) -> None:
        HelpDialog(self).exec()

    def _open_about(self) -> None:
        AboutDialog(self, self.theme.colors).exec()

    # ============================================================== 更新检查

    def _auto_check_updates(self) -> None:
        if self._history_override:
            return
        if os.environ.get("CLEVERCALC_NO_UPDATE_CHECK", "").lower() in {
                "1", "true", "yes", "on"}:
            return
        try:
            enabled = bool(self.settings.value(
                "update/auto_check", True, type=bool))
        except TypeError:
            enabled = True
        if not enabled:
            return
        try:
            last = float(self.settings.value("update/last_check", 0) or 0)
        except (TypeError, ValueError):
            last = 0.0
        if time.time() - last < 12 * 3600:
            return
        self.check_updates(manual=False)

    def check_updates(self, manual: bool = False) -> None:
        if self._update_checking:
            if manual:
                self.statusBar().showMessage("正在检查更新,请稍候…", 3000)
            return
        self._update_checking = True
        self._update_manual = manual
        self.act_update.setEnabled(False)
        self.statusBar().showMessage("正在检查更新…")
        self._update_signals, self._update_thread = start_update_check(
            self._on_update_checked)

    def _on_update_checked(self, info, error: str) -> None:
        self._update_checking = False
        self.act_update.setEnabled(True)
        manual = self._update_manual
        self.settings.setValue("update/last_check", time.time())
        if error:
            if manual:
                QMessageBox.warning(
                    self, "检查更新",
                    "检查更新失败,请确认网络连接后重试。\n\n"
                    + error[:500])
                self.statusBar().showMessage("检查更新失败", 5000)
            else:
                self.statusBar().showMessage(
                    "自动检查更新失败,可在“帮助 → 检查更新”中重试", 5000)
            return
        if info is None:
            self.statusBar().showMessage("未获取到更新信息", 5000)
            return
        try:
            newer = is_newer(info.version, __version__)
        except ValueError:
            if manual:
                QMessageBox.warning(
                    self, "检查更新",
                    f"更新信息中的版本号无法识别:{info.version}")
            return
        if not newer:
            if manual:
                QMessageBox.information(
                    self, "检查更新",
                    f"当前已是最新版本 v{__version__}。")
            else:
                self.statusBar().showMessage(
                    f"已是最新版本 v{__version__}", 4000)
            return

        skipped = str(self.settings.value("update/skipped_version", "") or "")
        if not manual and skipped == info.version:
            self.statusBar().showMessage(
                f"新版本 {info.version} 已跳过,可在帮助菜单手动检查", 5000)
            return

        dialog = UpdateDialog(info, __version__, self)
        self.statusBar().showMessage(f"发现新版本 {info.version}", 0)
        dialog.exec()
        if dialog.skip:
            self.settings.setValue("update/skipped_version", info.version)
            self.statusBar().showMessage(
                f"已跳过新版本 {info.version}", 5000)
        elif dialog.action == "download" and info.download_urls:
            self.statusBar().showMessage(
                f"已打开 {info.version} 的下载入口", 6000)
        elif dialog.action == "release":
            self.statusBar().showMessage(
                f"已打开 {info.version} 的发布页", 6000)
        else:
            self.statusBar().showMessage(
                f"新版本 {info.version} 可用,可从帮助菜单再次检查", 6000)
        if dialog.action == "download" and info.download_urls:
            url = info.download_urls[0]
            if not QDesktopServices.openUrl(QUrl(url)):
                QMessageBox.warning(self, "打开下载页", f"无法打开链接:\n{url}")
        elif dialog.action == "release":
            if not QDesktopServices.openUrl(QUrl(info.release_url)):
                QMessageBox.warning(
                    self, "打开发布页", f"无法打开链接:\n{info.release_url}")

    # ============================================================== 窗口状态

    def _restore_geometry(self) -> None:
        geometry = self.settings.value("window/geometry")
        if geometry is not None:
            try:
                if self.restoreGeometry(geometry):
                    return
            except TypeError:
                pass
        screen = QGuiApplication.primaryScreen()
        available = screen.availableGeometry() if screen else None
        if available is not None:
            width = max(1020, min(1240, available.width() - 60))
            height = max(660, min(980, available.height() - 60))
        else:
            width, height = 1200, 920
        self.setMinimumSize(1000, 640)
        self.resize(width, height)
        if available is not None:
            self.move(available.center().x() - width // 2,
                      max(available.top(), available.center().y() - height // 2))

    def _save_state(self) -> None:
        self.settings.setValue("window/geometry", self.saveGeometry())
        self.settings.setValue("module", self._current)
        self.settings.setValue("theme", self.theme.theme_name)
        self.settings.setValue("font_scale", self.theme.scale_name)
        self.settings.sync()

    def _migrate_history(self) -> None:
        # 显式传入临时历史路径(测试/多用户)时不做旧数据迁移
        if self._history_override:
            return
        root = Path(__file__).resolve().parents[2]
        sources = {}
        for mode, folder in (("calculus", "Calculus"), ("matrix", "Matrix"),
                             ("ode", "DifferentialEquation")):
            for base in (root, root / "legacy"):
                path = base / folder / "hiscal.json"
                if path.exists():
                    sources[mode] = path
                    break
        if sources:
            self.history.migrate_legacy(sources)

    def closeEvent(self, event) -> None:  # noqa: N802
        confirm = True
        try:
            confirm = bool(self.settings.value("confirm_exit", True, type=bool))
        except TypeError:
            confirm = bool(self.settings.value("confirm_exit", True))
        if getattr(self, "_skip_close_confirm", False):
            confirm = False
        if confirm:
            box = QMessageBox(self)
            box.setWindowTitle("退出")
            box.setIcon(QMessageBox.Icon.Question)
            box.setText("要关闭 CleverCalculator 吗?")
            box.setInformativeText("矩阵操作链与计算结果会自动写入历史记录。")
            box.setStandardButtons(
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            box.setDefaultButton(QMessageBox.StandardButton.No)
            box.button(QMessageBox.StandardButton.Yes).setText("退出")
            box.button(QMessageBox.StandardButton.No).setText("取消")
            remember = QCheckBox("下次不再询问")
            box.setCheckBox(remember)
            if box.exec() != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            if remember.isChecked():
                self.settings.setValue("confirm_exit", False)
        for page in self.pages.values():
            page.dispose()
            if page.placeholder_open():
                page.placeholder_dialog.hide()
        if self._update_signals is not None:
            try:
                self._update_signals.checked.disconnect(self._on_update_checked)
            except (RuntimeError, TypeError):
                pass
        self._save_state()
        event.accept()
