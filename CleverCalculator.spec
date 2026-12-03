# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller one-dir build spec for CleverCalculator v0.1.0."""

from PyInstaller.utils.hooks import collect_submodules

# 引擎大量使用 SymPy 的动态导入,静态分析无法全部发现;
# 收集子模块,但必须排除 tests/benchmarks:某些 SymPy 测试会 import
# torch/tensorflow,会让 PyInstaller 把整个 ML 环境拖进包里。
def _needed_sympy(name: str) -> bool:
    if ".tests" in name or ".benchmarks" in name:
        return False
    if name.startswith(("sympy.testing", "sympy.utilities.pytest",
                        "sympy.utilities.runtests")):
        return False
    return True


sympy_modules = [name for name in collect_submodules("sympy")
                 if _needed_sympy(name)]

hiddenimports = sympy_modules + [
    "matplotlib.backends.backend_agg",
    "matplotlib.backends.backend_qtagg",
]

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=[("assets/app.ico", "assets")],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter", "pytest", "IPython", "PyQt5", "PyQt6", "PySide2", "wx",
        "torch", "torchvision", "torchaudio", "tensorflow", "onnxruntime",
        "pandas", "scipy", "numba", "llvmlite", "pyarrow", "win32com",
        "sympy.testing", "sympy.benchmarks",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="CleverCalculator",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="assets/app.ico",
    version="installer/version_info.txt",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="CleverCalculator",
)
