"""发现新版本时的更新提示窗。"""

from __future__ import annotations

import html

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QPushButton,
    QTextBrowser, QVBoxLayout,
)

from ..core.updater import UpdateInfo
from .icons import app_icon


class UpdateDialog(QDialog):
    """显示版本号、更新说明和下载入口。"""

    def __init__(self, info: UpdateInfo, current: str, parent=None):
        super().__init__(parent)
        self.info = info
        self.action = "later"          # later / download / release
        self.skip = False
        self.setWindowTitle("检查更新")
        self.setModal(True)
        self.resize(560, 440)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(12)
        icon = QLabel()
        icon.setPixmap(app_icon().pixmap(44, 44))
        header.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("发现新版本")
        title.setObjectName("titleLabel")
        title.setStyleSheet("font-size: 20px;")
        title_box.addWidget(title)
        version = QLabel(f"当前 v{current}  →  最新 {info.version}")
        version.setObjectName("hintLabel")
        title_box.addWidget(version)
        header.addLayout(title_box, 1)
        badge = QLabel(str(info.version))
        badge.setObjectName("badge")
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(header)

        source = QLabel(f"更新源:{info.source}")
        source.setObjectName("hintLabel")
        layout.addWidget(source)

        notes = QTextBrowser()
        notes.setObjectName("updateNotes")
        notes.setFrameShape(QFrame.Shape.NoFrame)
        notes.setOpenLinks(False)
        notes.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse)
        notes.setStyleSheet(
            "QTextBrowser { background: transparent; border: none; padding: 0; }")
        notes.setMinimumHeight(150)
        items = "".join(
            f"<li>{html.escape(note)}</li>" for note in info.notes)
        body = items or "<li>暂无更新说明。</li>"
        notes.setHtml(
            f"<p style='margin:0 0 6px 0;color:#98a1b8;'>更新内容</p>"
            f"<ul style='margin-top:0;'>{body}</ul>")
        layout.addWidget(notes, 1)

        footer = QHBoxLayout()
        self.skip_box = QCheckBox("跳过此版本")
        footer.addWidget(self.skip_box)
        footer.addStretch(1)
        self.release_btn = QPushButton("打开发布页")
        self.release_btn.setObjectName("linkBtn")
        self.release_btn.clicked.connect(self._open_release)
        footer.addWidget(self.release_btn)
        later = QPushButton("稍后")
        later.setObjectName("fnBtn")
        later.clicked.connect(self.reject)
        footer.addWidget(later)
        self.download_btn = QPushButton("下载更新")
        self.download_btn.setObjectName("accentBtn")
        self.download_btn.clicked.connect(self._download)
        self.download_btn.setEnabled(bool(info.download_urls))
        footer.addWidget(self.download_btn)
        layout.addLayout(footer)

    def _download(self) -> None:
        self.action = "download"
        self.skip = self.skip_box.isChecked()
        self.accept()

    def _open_release(self) -> None:
        self.action = "release"
        self.skip = self.skip_box.isChecked()
        self.accept()

    def reject(self) -> None:
        self.skip = self.skip_box.isChecked()
        super().reject()
