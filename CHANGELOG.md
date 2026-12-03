# Changelog

## [Unreleased]

- 新增 Android 版：Kotlin + Jetpack Compose + Chaquopy，复用微积分/矩阵/微分方程核心；
- Android 端使用本地 KaTeX 渲染公式，支持历史记录与深色主题；
- 新增桌面小部件（AppWidget）：显示最近结果，一键打开对应模块并支持刷新；
- 新增 Android GitHub Actions 构建工作流与 Python 桥接测试。

## [0.1.0] - 2026-12-03

首个合并版本。

- 将微积分、矩阵、微分方程三个独立 PySide6 应用合并为一个 `clevercalc` 应用；
- 统一主题（白天/夜间/护眼）、字号、键盘、手写预览、结果卡和历史记录；
- 修复合同判断重特征值、相似判断约当块、`zoo` 除零提示、矩阵操作链终点等问题；
- 增加后台计算、占位符批量填写、三模块统一历史与旧数据迁移、矩阵回退、2D/3D 绘图改进；
- 提供 PyInstaller one-dir 构建、绿色版 zip 和 Inno Setup 简体中文安装程序；
- 初始化 Git 仓库，并以本版本作为 `v0.1.0`。
