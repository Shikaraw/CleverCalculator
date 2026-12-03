"""主题系统:白天 / 夜间 两套 QSS 样式与调色板。"""

from __future__ import annotations

LIGHT = {
    "name": "白天",
    "colors": {
        "bg": "#eef1f7",
        "panel": "#ffffff",
        "panel2": "#f7f8fc",
        "accent": "#4a6cf7",
        "accent_hover": "#5f7ef8",
        "accent_pressed": "#3d5ce0",
        "text": "#1e2430",
        "text_dim": "#6b7280",
        "border": "#d8dce8",
        "key": "#ffffff",
        "key_hover": "#e8ecf8",
        "key_pressed": "#d5dbee",
        "key_fn": "#e3e8f7",
        "sidebar": "#f0f2f9",
        "sidebar_active": "#e0e6ff",
        "placeholder_bg": "#fff3bf",
        "placeholder_border": "#e0b400",
        "placeholder_text": "#6b4e00",
        "result_bg": "#f4f7ff",
        "error": "#d64545",
        "selection": "#c7d2fe",
        "menu_bg": "#ffffff",
    },
    "qss": """
* { font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI", sans-serif; }
QMainWindow, QDialog { background: %(bg)s; }
QMenuBar { background: %(panel)s; color: %(text)s; border-bottom: 1px solid %(border)s; padding: 2px; }
QMenuBar::item { padding: 5px 12px; border-radius: 6px; background: transparent; color: %(text)s; }
QMenuBar::item:selected { background: %(key_hover)s; color: %(text)s; }
QMenu { background: %(menu_bg)s; border: 1px solid %(border)s; border-radius: 8px; padding: 6px; }
QMenu::item { padding: 6px 28px 6px 16px; border-radius: 6px; }
QMenu::item:selected { background: %(accent)s; color: white; }
QToolBar { background: %(panel)s; border: none; border-bottom: 1px solid %(border)s; padding: 4px; spacing: 6px; }
QToolButton { background: %(key)s; border: 1px solid %(border)s; border-radius: 8px; padding: 6px 12px; }
QToolButton:hover { background: %(key_hover)s; }
QStatusBar { background: %(panel)s; color: %(text_dim)s; border-top: 1px solid %(border)s; }
QTextEdit#inputEdit, QLineEdit#inputEdit, QLineEdit { background: %(panel)s; color: %(text)s;
  border: 2px solid %(border)s; border-radius: 10px; padding: 8px;
  selection-background-color: %(selection)s; selection-color: %(text)s; font-size: 16px; }
QTextEdit#inputEdit:focus, QLineEdit:focus { border: 2px solid %(accent)s; }
QLabel#resultLabel { background: %(result_bg)s; color: %(text)s; border: 1px solid %(border)s;
  border-radius: 10px; padding: 10px; font-size: 14px; }
QLabel#titleLabel { color: %(text)s; font-size: 18px; font-weight: bold; }
QLabel#hintLabel { color: %(text_dim)s; font-size: 12px; }
QPushButton#keyBtn { background: %(key)s; color: %(text)s; border: 1px solid %(border)s;
  border-radius: 10px; font-size: 16px; font-weight: 500; }
QPushButton#keyBtn:hover { background: %(key_hover)s; border-color: %(accent)s; }
QPushButton#keyBtn:pressed { background: %(key_pressed)s; }
QPushButton#fnBtn { background: %(key_fn)s; color: %(text)s; border: 1px solid %(border)s;
  border-radius: 10px; font-size: 14px; }
QPushButton#fnBtn:hover { background: %(key_hover)s; border-color: %(accent)s; }
QPushButton#fnBtn:pressed { background: %(key_pressed)s; }
QPushButton#symbolBtn { background: %(key_fn)s; color: %(text)s; border: 1px solid %(border)s;
  border-radius: 10px; font-size: 22px; font-weight: 600; }
QPushButton#symbolBtn:hover { background: %(key_hover)s; border-color: %(accent)s; }
QPushButton#symbolBtn:pressed { background: %(key_pressed)s; }
QPushButton#symbolBtnXl { background: %(key_fn)s; color: %(text)s; border: 1px solid %(border)s;
  border-radius: 10px; font-size: 26px; font-weight: 600; }
QPushButton#symbolBtnXl:hover { background: %(key_hover)s; border-color: %(accent)s; }
QPushButton#symbolBtnXl:pressed { background: %(key_pressed)s; }
QPushButton#accentBtn { background: %(accent)s; color: white; border: none; border-radius: 10px; font-size: 16px; font-weight: bold; }
QPushButton#accentBtn:hover { background: %(accent_hover)s; }
QPushButton#accentBtn:pressed { background: %(accent_pressed)s; }
QPushButton#sideBtn { background: transparent; color: %(text)s; border: 1px solid transparent;
  border-radius: 10px; padding: 10px 6px; font-size: 16px; }
QPushButton#sideBtn:hover { background: %(key_hover)s; }
QPushButton#sideBtn:checked { background: %(sidebar_active)s; border: 1px solid %(accent)s; color: %(accent)s; }
QFrame#sidebar { background: %(sidebar)s; border-right: 1px solid %(border)s; border-radius: 12px; }
QFrame#keypad { background: %(panel)s; border: 1px solid %(border)s; border-radius: 14px; }
QGroupBox { color: %(text)s; border: 1px solid %(border)s; border-radius: 10px; margin-top: 14px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 6px; color: %(accent)s; font-weight: bold; }
QTableWidget { background: %(panel)s; color: %(text)s; border: 1px solid %(border)s; border-radius: 8px; }
QHeaderView::section { background: %(panel2)s; color: %(text)s; border: none; border-bottom: 1px solid %(border)s; padding: 6px; }
QTableWidget::item:selected { background: %(selection)s; color: %(text)s; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: %(border)s; border-radius: 5px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: %(text_dim)s; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: %(border)s; border-radius: 5px; min-width: 30px; }
QScrollBar::corner { background: transparent; border: none; }
QScrollArea { background: %(panel2)s; }
QScrollArea > QWidget#qt_scrollarea_viewport { background: %(panel2)s; }
QMessageBox { background: %(panel)s; }
QMessageBox QLabel { color: %(text)s; }
QSpinBox, QComboBox { background: %(panel)s; color: %(text)s; border: 1px solid %(border)s; border-radius: 8px; padding: 4px; }
QCheckBox { color: %(text)s; }
""",
}

DARK = {
    "name": "夜间",
    "colors": {
        "bg": "#16181f",
        "panel": "#21242e",
        "panel2": "#1a1d26",
        "accent": "#6d8dff",
        "accent_hover": "#83a0ff",
        "accent_pressed": "#5a76e0",
        "text": "#e8eaf2",
        "text_dim": "#9aa1b5",
        "border": "#383d4e",
        "key": "#2a2e3d",
        "key_hover": "#38405a",
        "key_pressed": "#454e6e",
        "key_fn": "#2f3550",
        "sidebar": "#1d2029",
        "sidebar_active": "#333c66",
        "placeholder_bg": "#5a5520",
        "placeholder_border": "#d8c04a",
        "placeholder_text": "#f3e9a8",
        "result_bg": "#1c2135",
        "error": "#ff7a7a",
        "selection": "#3a4a8f",
        "menu_bg": "#21242e",
    },
    "qss": """
* { font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI", sans-serif; }
QMainWindow, QDialog { background: %(bg)s; }
QMenuBar { background: %(panel)s; color: %(text)s; border-bottom: 1px solid %(border)s; padding: 2px; }
QMenuBar::item { padding: 5px 12px; border-radius: 6px; background: transparent; color: %(text)s; }
QMenuBar::item:selected { background: %(key_hover)s; color: %(text)s; }
QMenu { background: %(menu_bg)s; border: 1px solid %(border)s; border-radius: 8px; padding: 6px; }
QMenu::item { padding: 6px 28px 6px 16px; border-radius: 6px; }
QMenu::item:selected { background: %(accent)s; color: white; }
QToolBar { background: %(panel)s; border: none; border-bottom: 1px solid %(border)s; padding: 4px; spacing: 6px; }
QToolButton { background: %(key)s; border: 1px solid %(border)s; border-radius: 8px; padding: 6px 12px; color: %(text)s; }
QToolButton:hover { background: %(key_hover)s; }
QStatusBar { background: %(panel)s; color: %(text_dim)s; border-top: 1px solid %(border)s; }
QTextEdit#inputEdit, QLineEdit#inputEdit, QLineEdit { background: %(panel)s; color: %(text)s;
  border: 2px solid %(border)s; border-radius: 10px; padding: 8px;
  selection-background-color: %(selection)s; selection-color: %(text)s; font-size: 16px; }
QTextEdit#inputEdit:focus, QLineEdit:focus { border: 2px solid %(accent)s; }
QLabel#resultLabel { background: %(result_bg)s; color: %(text)s; border: 1px solid %(border)s;
  border-radius: 10px; padding: 10px; font-size: 14px; }
QLabel#titleLabel { color: %(text)s; font-size: 18px; font-weight: bold; }
QLabel#hintLabel { color: %(text_dim)s; font-size: 12px; }
QPushButton#keyBtn { background: %(key)s; color: %(text)s; border: 1px solid %(border)s;
  border-radius: 10px; font-size: 16px; font-weight: 500; }
QPushButton#keyBtn:hover { background: %(key_hover)s; border-color: %(accent)s; }
QPushButton#keyBtn:pressed { background: %(key_pressed)s; }
QPushButton#fnBtn { background: %(key_fn)s; color: %(text)s; border: 1px solid %(border)s;
  border-radius: 10px; font-size: 14px; }
QPushButton#fnBtn:hover { background: %(key_hover)s; border-color: %(accent)s; }
QPushButton#fnBtn:pressed { background: %(key_pressed)s; }
QPushButton#symbolBtn { background: %(key_fn)s; color: %(text)s; border: 1px solid %(border)s;
  border-radius: 10px; font-size: 22px; font-weight: 600; }
QPushButton#symbolBtn:hover { background: %(key_hover)s; border-color: %(accent)s; }
QPushButton#symbolBtn:pressed { background: %(key_pressed)s; }
QPushButton#symbolBtnXl { background: %(key_fn)s; color: %(text)s; border: 1px solid %(border)s;
  border-radius: 10px; font-size: 26px; font-weight: 600; }
QPushButton#symbolBtnXl:hover { background: %(key_hover)s; border-color: %(accent)s; }
QPushButton#symbolBtnXl:pressed { background: %(key_pressed)s; }
QPushButton#accentBtn { background: %(accent)s; color: white; border: none; border-radius: 10px; font-size: 16px; font-weight: bold; }
QPushButton#accentBtn:hover { background: %(accent_hover)s; }
QPushButton#accentBtn:pressed { background: %(accent_pressed)s; }
QPushButton#sideBtn { background: transparent; color: %(text)s; border: 1px solid transparent;
  border-radius: 10px; padding: 10px 6px; font-size: 16px; }
QPushButton#sideBtn:hover { background: %(key_hover)s; }
QPushButton#sideBtn:checked { background: %(sidebar_active)s; border: 1px solid %(accent)s; color: %(accent)s; }
QFrame#sidebar { background: %(sidebar)s; border-right: 1px solid %(border)s; border-radius: 12px; }
QFrame#keypad { background: %(panel)s; border: 1px solid %(border)s; border-radius: 14px; }
QGroupBox { color: %(text)s; border: 1px solid %(border)s; border-radius: 10px; margin-top: 14px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 6px; color: %(accent)s; font-weight: bold; }
QTableWidget { background: %(panel)s; color: %(text)s; border: 1px solid %(border)s; border-radius: 8px; }
QHeaderView::section { background: %(panel2)s; color: %(text)s; border: none; border-bottom: 1px solid %(border)s; padding: 6px; }
QTableWidget::item:selected { background: %(selection)s; color: %(text)s; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: %(border)s; border-radius: 5px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: %(text_dim)s; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: %(border)s; border-radius: 5px; min-width: 30px; }
QScrollBar::corner { background: transparent; border: none; }
QScrollArea { background: %(panel2)s; }
QScrollArea > QWidget#qt_scrollarea_viewport { background: %(panel2)s; }
QMessageBox { background: %(panel)s; }
QMessageBox QLabel { color: %(text)s; }
QSpinBox, QComboBox { background: %(panel)s; color: %(text)s; border: 1px solid %(border)s; border-radius: 8px; padding: 4px; }
QCheckBox { color: %(text)s; }
""",
}

THEMES = {"light": LIGHT, "dark": DARK}


def apply_theme(app, name: str) -> dict:
    """把主题应用到 QApplication,返回该主题的完整字典(含 name/colors/qss)。"""
    theme = THEMES.get(name, LIGHT)
    app.setStyleSheet(theme["qss"] % theme["colors"])
    return theme
