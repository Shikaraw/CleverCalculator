"""生成 Windows 可执行文件/安装程序使用的应用图标。

运行:
    python tools/make_icon.py
输出:
    assets/app.png   256×256
    assets/app.ico   16/24/32/48/64/128/256 多尺寸
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.name == "nt":
    os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PIL import Image  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

from clevercalc.ui.icons import _rounded_icon  # noqa: E402

ASSETS = ROOT / "assets"


def main() -> int:
    ASSETS.mkdir(parents=True, exist_ok=True)
    app = QGuiApplication([])  # noqa: F841 - Qt 需要应用实例才能渲染
    icon = _rounded_icon("C", True, "#5b6cf5", "#8b5cf6",
                         size=256, font_ratio=0.54)
    pix = icon.pixmap(256, 256)
    png_path = ASSETS / "app.png"
    pix.save(str(png_path), "PNG")

    image = Image.open(png_path).convert("RGBA")
    ico_path = ASSETS / "app.ico"
    image.save(ico_path, format="ICO",
               sizes=[(16, 16), (24, 24), (32, 32), (48, 48),
                      (64, 64), (128, 128), (256, 256)])
    print(f"wrote {png_path} ({pix.width()}×{pix.height()})")
    print(f"wrote {ico_path} ({ico_path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
